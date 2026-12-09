
import os
import re
import json
import time
import traceback
from pathlib import Path
from datetime import datetime
from getpass import getpass

import pymupdf
import requests


# ============================================================
# CONFIGURATION
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

BOOKS_DIR = PROJECT_ROOT / "data" / "books" / "qurtubi"
OUTPUT_ROOT = PROJECT_ROOT / "data" / "ocr_results" / "qurtubi"

OCR_URL = "https://api.ocr.space/parse/image"

OCR_LANGUAGE = "auto"
OCR_ENGINE = 3

PDF_ZOOM = 2.0

REQUEST_TIMEOUT = 180
MAX_RETRIES = 3

REQUEST_DELAY = 2
RETRY_DELAYS = [5, 10, 20]


# ============================================================
# EXCEPTIONS
# ============================================================

class RateLimitError(Exception):
    pass


# ============================================================
# API KEY
# ============================================================

def get_api_key():

    api_key = getpass("Enter your OCR.space API Key: ").strip()

    if not api_key:
        raise RuntimeError("API Key cannot be empty.")

    return api_key


# ============================================================
# PDF DISCOVERY
# ============================================================

def get_pdf_sort_number(pdf_path):

    match = re.search(r"\((\d+)\)\s*$", pdf_path.stem)

    if match:
        return int(match.group(1))

    return 0


def discover_pdfs():

    if not BOOKS_DIR.exists():
        raise FileNotFoundError(
            f"Books directory not found: {BOOKS_DIR}"
        )

    pdf_files = sorted(
        BOOKS_DIR.glob("*.pdf"),
        key=get_pdf_sort_number
    )

    if not pdf_files:
        raise FileNotFoundError(
            f"No PDF files found in: {BOOKS_DIR}"
        )

    return pdf_files


# ============================================================
# PROGRESS MANAGEMENT
# ============================================================

def create_empty_progress(total_pages, pdf_name):

    return {
        "source_pdf": pdf_name,
        "total_pages": total_pages,
        "completed_pages": [],
        "failed_pages": [],
        "last_processed_page": 0,
        "updated_at": None
    }


def normalize_pages(pages, total_pages):

    normalized = set()

    if not isinstance(pages, (list, tuple, set)):
        return []

    for page in pages:

        try:
            page = int(page)
        except (ValueError, TypeError):
            continue

        if 1 <= page <= total_pages:
            normalized.add(page)

    return sorted(normalized)


def load_progress(progress_file, total_pages, pdf_name):

    if not progress_file.exists():

        return create_empty_progress(
            total_pages,
            pdf_name
        )

    try:

        with open(
            progress_file,
            "r",
            encoding="utf-8"
        ) as file:

            progress = json.load(file)

        if not isinstance(progress, dict):
            raise ValueError("Invalid progress structure.")

        # Prevent accidental reuse of another PDF's progress.
        if progress.get("source_pdf") != pdf_name:
            raise ValueError(
                "Progress file belongs to another PDF."
            )

        completed = normalize_pages(
            progress.get("completed_pages", []),
            total_pages
        )

        failed = normalize_pages(
            progress.get("failed_pages", []),
            total_pages
        )

        failed = [
            page for page in failed
            if page not in completed
        ]

        return {
            "source_pdf": pdf_name,
            "total_pages": total_pages,
            "completed_pages": completed,
            "failed_pages": failed,
            "last_processed_page": progress.get(
                "last_processed_page", 0
            ),
            "updated_at": progress.get("updated_at")
        }

    except Exception as error:

        backup_path = progress_file.with_name(
            f"progress_corrupted_{int(time.time())}.json"
        )

        progress_file.rename(backup_path)

        print(
            f"WARNING: Corrupted progress backed up to "
            f"{backup_path.name}"
        )

        print(f"Reason: {error}")

        return create_empty_progress(
            total_pages,
            pdf_name
        )


def update_progress(progress, progress_file):

    progress["updated_at"] = datetime.now().isoformat(
        timespec="seconds"
    )

    temp_file = progress_file.with_suffix(".tmp")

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

    os.replace(temp_file, progress_file)


def mark_completed(progress, page_number, progress_file):

    completed = set(progress["completed_pages"])
    completed.add(page_number)

    progress["completed_pages"] = sorted(completed)

    failed = set(progress["failed_pages"])
    failed.discard(page_number)

    progress["failed_pages"] = sorted(failed)

    progress["last_processed_page"] = page_number

    update_progress(progress, progress_file)


def mark_failed(progress, page_number, progress_file):

    failed = set(progress["failed_pages"])
    failed.add(page_number)

    progress["failed_pages"] = sorted(failed)

    progress["last_processed_page"] = page_number

    update_progress(progress, progress_file)


# ============================================================
# OUTPUT MANAGEMENT
# ============================================================

def get_page_output_path(output_dir, page_number):

    return output_dir / f"page_{page_number:04d}.txt"


def page_already_processed(output_dir, page_number):

    output_path = get_page_output_path(
        output_dir,
        page_number
    )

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


def save_page_text(output_dir, page_number, text):

    output_path = get_page_output_path(
        output_dir,
        page_number
    )

    temp_path = output_path.with_suffix(".tmp")

    with open(
        temp_path,
        "w",
        encoding="utf-8"
    ) as file:

        file.write(text.strip())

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

    if response.status_code == 429:

        try:
            error_data = response.json()
        except ValueError:
            error_data = response.text

        retry_after = response.headers.get("Retry-After")

        raise RateLimitError(
            f"OCR.space HTTP 429\n"
            f"Retry-After: {retry_after}\n"
            f"Response: {error_data}"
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

def process_page(
    pdf_document,
    page_number,
    api_key,
    output_dir
):

    print(f"Processing page {page_number}...")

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
                output_dir,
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

            if status_code is not None and status_code < 500:
                raise

            if attempt == MAX_RETRIES - 1:
                raise

            delay = RETRY_DELAYS[attempt]

            print(f"HTTP error: {error}")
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
# PROCESS ONE PDF
# ============================================================

def process_pdf(pdf_path, api_key):

    print("\n" + "=" * 75)
    print(f"PDF: {pdf_path.name}")
    print("=" * 75)

    output_dir = OUTPUT_ROOT / pdf_path.stem
    output_dir.mkdir(parents=True, exist_ok=True)

    progress_file = output_dir / "progress.json"

    pdf_document = pymupdf.open(pdf_path)
    total_pages = len(pdf_document)

    print(f"Total pages: {total_pages}")

    try:

        progress = load_progress(
            progress_file,
            total_pages,
            pdf_path.name
        )

        # Recover completed pages from saved text files.
        completed_from_files = []

        for page_number in range(1, total_pages + 1):

            if page_already_processed(
                output_dir,
                page_number
            ):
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
            page for page in progress["failed_pages"]
            if page not in completed_pages
        ]

        update_progress(
            progress,
            progress_file
        )

        completed_count = len(completed_pages)
        remaining_count = total_pages - completed_count

        print(f"Already completed: {completed_count}")
        print(f"Remaining pages: {remaining_count}")

        if remaining_count == 0:

            print("All pages already processed.")
            return "completed"

        for page_number in range(1, total_pages + 1):

            if page_number in completed_pages:
                continue

            print(
                f"\n[{page_number}/{total_pages}] "
                f"{pdf_path.name}"
            )

            try:

                process_page(
                    pdf_document,
                    page_number,
                    api_key,
                    output_dir
                )

                mark_completed(
                    progress,
                    page_number,
                    progress_file
                )

                completed_pages.add(page_number)

                print(
                    f"Progress: "
                    f"{len(completed_pages)}/{total_pages}"
                )

                time.sleep(REQUEST_DELAY)

            except RateLimitError as error:

                print("\n" + "=" * 65)
                print("OCR RATE LIMIT DETECTED")
                print("=" * 65)

                print(error)

                update_progress(
                    progress,
                    progress_file
                )

                print("\nPipeline stopped safely.")
                print("All completed pages are preserved.")

                return "rate_limited"

            except Exception as error:

                print(
                    f"Page {page_number} failed: {error}"
                )

                mark_failed(
                    progress,
                    page_number,
                    progress_file
                )

                print("Moving to next page...")

        print("\nPDF processing report:")
        print(
            f"Completed: "
            f"{len(progress['completed_pages'])}/{total_pages}"
        )
        print(
            f"Failed: {len(progress['failed_pages'])}"
        )

        return (
            "failed"
            if progress["failed_pages"]
            else "completed"
        )

    finally:

        pdf_document.close()


# ============================================================
# MAIN PIPELINE
# ============================================================

def run_pipeline():

    print("\n" + "=" * 75)
    print("TAFSIR AI - QURTUBI OCR PIPELINE")
    print("=" * 75)

    pdf_files = discover_pdfs()

    print(f"\nPDF files found: {len(pdf_files)}")

    total_pages = 0

    print("\nPDF inventory:")

    for index, pdf_path in enumerate(pdf_files, start=1):

        with pymupdf.open(pdf_path) as document:
            pages = len(document)

        total_pages += pages

        print(
            f"{index:02d}. {pdf_path.name} "
            f"({pages} pages)"
        )

    print(f"\nTotal pages: {total_pages:,}")

    print("\nThe API key will not be saved.")
    api_key = get_api_key()

    print("\nStarting OCR processing...")

    summary = {
        "completed": 0,
        "failed": 0,
        "rate_limited": 0
    }

    for index, pdf_path in enumerate(pdf_files, start=1):

        print("\n" + "#" * 75)
        print(f"BOOK PART {index}/{len(pdf_files)}")
        print("#" * 75)

        status = process_pdf(
            pdf_path,
            api_key
        )

        if status == "rate_limited":

            summary["rate_limited"] += 1
            break

        elif status == "failed":

            summary["failed"] += 1

        else:

            summary["completed"] += 1

    print("\n" + "=" * 75)
    print("QURTUBI OCR SESSION SUMMARY")
    print("=" * 75)

    print(f"Completed PDF parts: {summary['completed']}")
    print(f"Parts with failed pages: {summary['failed']}")
    print(f"Rate limit interruptions: {summary['rate_limited']}")

    print(f"\nOutput directory: {OUTPUT_ROOT}")

    print("\nYou can safely restart this script later.")
    print("Previously completed pages will be skipped.")


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":

    try:

        run_pipeline()

    except KeyboardInterrupt:

        print("\nPipeline interrupted by user.")
        print("Completed pages have been preserved.")

    except Exception:

        print("\nFATAL ERROR")
        print("-" * 75)

        traceback.print_exc()
