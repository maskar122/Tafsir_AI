
import os
import json
import time
import traceback
from pathlib import Path
from datetime import datetime

import pymupdf
import requests


# ============================================================
# CONFIGURATION
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

BOOKS_DIR = PROJECT_ROOT / "data" / "books"
OUTPUT_DIR = PROJECT_ROOT / "data" / "ocr_results"

PROGRESS_FILE = OUTPUT_DIR / "progress.json"

OCR_URL = "https://api.ocr.space/parse/image"

OCR_LANGUAGE = "auto"
OCR_ENGINE = 3

PDF_ZOOM = 2.0

REQUEST_TIMEOUT = 180
MAX_RETRIES = 3

REQUEST_DELAY = 2
RETRY_DELAYS = [5, 10, 20]


# ============================================================
# CUSTOM EXCEPTIONS
# ============================================================

class RateLimitError(Exception):
    pass


# ============================================================
# DIRECTORIES
# ============================================================

BOOKS_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# ============================================================
# API KEY
# ============================================================

def get_api_key():

    api_key = os.getenv("OCR_SPACE_API_KEY")

    if not api_key:
        raise RuntimeError(
            "OCR_SPACE_API_KEY is missing.\n"
            "Set the environment variable in PowerShell."
        )

    return api_key


# ============================================================
# PDF DISCOVERY
# ============================================================

def get_pdf_path():

    pdf_files = list(BOOKS_DIR.glob("*.pdf"))

    if not pdf_files:
        raise FileNotFoundError(
            f"No PDF files found in: {BOOKS_DIR}"
        )

    if len(pdf_files) > 1:
        raise RuntimeError(
            "Multiple PDF files found in data/books.\n"
            "Keep only the target PDF inside this folder."
        )

    return pdf_files[0]


# ============================================================
# PAGE NUMBER NORMALIZATION
# ============================================================

def normalize_page_numbers(pages, total_pages):

    normalized = set()

    if not isinstance(pages, (list, tuple, set)):
        return []

    for page in pages:

        try:
            page_number = int(page)

        except (ValueError, TypeError):
            continue

        if 1 <= page_number <= total_pages:
            normalized.add(page_number)

    return sorted(normalized)


# ============================================================
# PROGRESS MANAGEMENT
# ============================================================

def create_empty_progress(total_pages=0):

    return {
        "total_pages": total_pages,
        "completed_pages": [],
        "failed_pages": [],
        "last_processed_page": 0,
        "updated_at": None
    }


def load_progress(total_pages):

    if not PROGRESS_FILE.exists():

        return create_empty_progress(total_pages)

    try:

        with open(
            PROGRESS_FILE,
            "r",
            encoding="utf-8"
        ) as file:

            progress = json.load(file)

        if not isinstance(progress, dict):
            raise ValueError("Invalid progress JSON structure.")

        completed_pages = normalize_page_numbers(
            progress.get("completed_pages", []),
            total_pages
        )

        failed_pages = normalize_page_numbers(
            progress.get("failed_pages", []),
            total_pages
        )

        # A completed page must not remain in failed_pages.
        failed_pages = [
            page
            for page in failed_pages
            if page not in completed_pages
        ]

        last_page = progress.get("last_processed_page", 0)

        try:
            last_page = int(last_page)
        except (ValueError, TypeError):
            last_page = 0

        return {
            "total_pages": total_pages,
            "completed_pages": completed_pages,
            "failed_pages": failed_pages,
            "last_processed_page": last_page,
            "updated_at": progress.get("updated_at")
        }

    except (json.JSONDecodeError, ValueError) as error:

        backup_path = OUTPUT_DIR / (
            f"progress_corrupted_{int(time.time())}.json"
        )

        PROGRESS_FILE.rename(backup_path)

        print(
            f"Warning: Invalid progress file backed up to "
            f"{backup_path.name}"
        )

        print(f"Reason: {error}")

        return create_empty_progress(total_pages)


def update_progress(progress):

    progress["updated_at"] = datetime.now().isoformat(
        timespec="seconds"
    )

    temp_file = PROGRESS_FILE.with_suffix(".tmp")

    with open(
        temp_file,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            progress,
            file,
            ensure_ascii=False,
            indent=4
        )

    os.replace(temp_file, PROGRESS_FILE)


def mark_completed(progress, page_number):

    completed = set(progress["completed_pages"])
    completed.add(page_number)

    progress["completed_pages"] = sorted(completed)

    failed = set(progress["failed_pages"])
    failed.discard(page_number)

    progress["failed_pages"] = sorted(failed)

    progress["last_processed_page"] = page_number

    update_progress(progress)


def mark_failed(progress, page_number):

    failed = set(progress["failed_pages"])
    failed.add(page_number)

    progress["failed_pages"] = sorted(failed)

    progress["last_processed_page"] = page_number

    update_progress(progress)


# ============================================================
# OUTPUT MANAGEMENT
# ============================================================

def get_output_path(page_number):

    return OUTPUT_DIR / f"page_{page_number:03d}.txt"


def page_already_processed(page_number):

    output_path = get_output_path(page_number)

    if not output_path.exists():
        return False

    try:

        return bool(
            output_path.read_text(
                encoding="utf-8"
            ).strip()
        )

    except OSError:
        return False


def save_page_text(page_number, extracted_text):

    output_path = get_output_path(page_number)

    temp_path = output_path.with_suffix(".tmp")

    with open(
        temp_path,
        "w",
        encoding="utf-8"
    ) as file:

        file.write(extracted_text.strip())

    os.replace(temp_path, output_path)


# ============================================================
# PDF RENDERING
# ============================================================

def render_page(pdf_document, page_number):

    page = pdf_document.load_page(page_number - 1)

    matrix = pymupdf.Matrix(
        PDF_ZOOM,
        PDF_ZOOM
    )

    pixmap = page.get_pixmap(
        matrix=matrix,
        alpha=False
    )

    return pixmap.tobytes("png")


# ============================================================
# OCR REQUEST
# ============================================================

def perform_ocr(image_bytes, api_key):

    headers = {
        "apikey": api_key
    }

    data = {
        "language": OCR_LANGUAGE,
        "OCREngine": str(OCR_ENGINE),
        "scale": "true",
        "detectOrientation": "true",
        "isOverlayRequired": "false"
    }

    files = {
        "file": (
            "page.png",
            image_bytes,
            "image/png"
        )
    }

    response = requests.post(
        OCR_URL,
        headers=headers,
        data=data,
        files=files,
        timeout=REQUEST_TIMEOUT
    )

    # Stop immediately if rate limit is detected.
    if response.status_code == 429:

        try:
            error_data = response.json()

        except ValueError:
            error_data = {
                "raw_response": response.text
            }

        retry_after = response.headers.get("Retry-After")

        raise RateLimitError(
            "\nOCR.space HTTP 429\n"
            f"Retry-After: {retry_after}\n"
            f"Server response: {error_data}"
        )

    response.raise_for_status()

    result = response.json()

    if result.get("IsErroredOnProcessing"):

        raise RuntimeError(
            f"OCR processing error: "
            f"{result.get('ErrorMessage')}"
        )

    parsed_results = result.get("ParsedResults") or []

    if not parsed_results:

        raise RuntimeError(
            "OCR returned no ParsedResults."
        )

    extracted_text = "\n".join(
        item.get("ParsedText", "")
        for item in parsed_results
    ).strip()

    if not extracted_text:

        raise RuntimeError(
            "OCR returned empty text."
        )

    return extracted_text


# ============================================================
# PROCESS SINGLE PAGE
# ============================================================

def process_page(pdf_document, page_number, api_key):

    print(f"\nProcessing page {page_number}...")

    image_bytes = render_page(
        pdf_document,
        page_number
    )

    for attempt in range(MAX_RETRIES):

        try:

            extracted_text = perform_ocr(
                image_bytes,
                api_key
            )

            save_page_text(
                page_number,
                extracted_text
            )

            print(
                f"Page {page_number} completed successfully."
            )

            return extracted_text

        except RateLimitError:
            raise

        except requests.exceptions.HTTPError as error:

            status_code = (
                error.response.status_code
                if error.response is not None
                else None
            )

            # Do not retry permanent client errors.
            if status_code is not None and status_code < 500:
                raise

            if attempt == MAX_RETRIES - 1:
                raise

            delay = RETRY_DELAYS[attempt]

            print(f"Temporary HTTP error: {error}")
            print(f"Retrying in {delay} seconds...")

            time.sleep(delay)

        except (
            requests.exceptions.Timeout,
            requests.exceptions.ConnectionError
        ) as error:

            if attempt == MAX_RETRIES - 1:
                raise

            delay = RETRY_DELAYS[attempt]

            print(f"Connection error: {error}")
            print(f"Retrying in {delay} seconds...")

            time.sleep(delay)

    raise RuntimeError(
        f"Failed to process page {page_number}."
    )


# ============================================================
# MAIN PIPELINE
# ============================================================

def run_pipeline():

    print("\n" + "=" * 60)
    print("TAFSIR AI - OCR PIPELINE")
    print("=" * 60)

    api_key = get_api_key()

    pdf_path = get_pdf_path()

    print(f"\nPDF: {pdf_path.name}")

    pdf_document = pymupdf.open(pdf_path)

    total_pages = len(pdf_document)

    print(f"Total pages: {total_pages}")

    try:

        # Load and normalize old progress data.
        progress = load_progress(total_pages)

        # Recover completed pages from actual saved text files.
        # This also protects results if progress.json was not updated.

        completed_from_files = []

        for page_number in range(1, total_pages + 1):

            if page_already_processed(page_number):
                completed_from_files.append(page_number)

        completed_pages = set(
            progress["completed_pages"]
        )

        completed_pages.update(
            completed_from_files
        )

        progress["completed_pages"] = sorted(
            completed_pages
        )

        progress["failed_pages"] = [
            page
            for page in progress["failed_pages"]
            if page not in completed_pages
        ]

        update_progress(progress)

        completed_count = len(
            progress["completed_pages"]
        )

        remaining_count = (
            total_pages - completed_count
        )

        print("\n" + "-" * 60)
        print(f"Already completed: {completed_count}")
        print(f"Remaining pages:   {remaining_count}")
        print("-" * 60)

        if remaining_count == 0:

            print("\nAll pages are already processed.")

            return

        # Process missing pages.
        for page_number in range(1, total_pages + 1):

            if page_number in completed_pages:

                print(
                    f"[{page_number}/{total_pages}] "
                    "Already completed - skipping."
                )

                continue

            print(
                f"\n[{page_number}/{total_pages}] "
                "Starting OCR..."
            )

            try:

                process_page(
                    pdf_document,
                    page_number,
                    api_key
                )

                mark_completed(
                    progress,
                    page_number
                )

                completed_pages.add(page_number)

                print(
                    f"Progress: "
                    f"{len(completed_pages)}/{total_pages}"
                )

                time.sleep(REQUEST_DELAY)

            except RateLimitError as error:

                print("\n" + "=" * 60)
                print("OCR RATE LIMIT DETECTED")
                print("=" * 60)

                print(error)

                update_progress(progress)

                print("\nPipeline stopped safely.")
                print("All completed pages are preserved.")
                print(
                    "Restart only after understanding "
                    "the rate limit."
                )

                return

            except Exception as error:

                print(
                    f"\nPage {page_number} failed: {error}"
                )

                mark_failed(
                    progress,
                    page_number
                )

                print(
                    "Moving to the next page..."
                )

        # Final report.
        print("\n" + "=" * 60)
        print("OCR PIPELINE FINISHED")
        print("=" * 60)

        print(
            f"Completed pages: "
            f"{len(progress['completed_pages'])}/{total_pages}"
        )

        print(
            f"Failed pages: "
            f"{len(progress['failed_pages'])}"
        )

        print(
            f"\nOutput directory: {OUTPUT_DIR}"
        )

    finally:

        pdf_document.close()


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":

    try:

        run_pipeline()

    except KeyboardInterrupt:

        print("\nPipeline interrupted by user.")

    except Exception:

        print("\nFATAL ERROR")
        print("-" * 60)

        traceback.print_exc()
