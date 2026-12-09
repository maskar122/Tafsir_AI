
import os
import sys
import io
import json
import requests
import fitz

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
BOOKS_DIR = PROJECT_ROOT / "data" / "books"
OUTPUT_DIR = PROJECT_ROOT / "data" / "ocr_results"

OCR_URL = "https://api.ocr.space/parse/image"


def find_pdf():

    if len(sys.argv) > 1:
        pdf_path = Path(sys.argv[1])

        if not pdf_path.is_absolute():
            pdf_path = PROJECT_ROOT / pdf_path

        return pdf_path

    pdf_files = list(BOOKS_DIR.glob("*.pdf"))

    if len(pdf_files) == 0:
        raise FileNotFoundError(
            f"No PDF files found inside: {BOOKS_DIR}"
        )

    if len(pdf_files) > 1:
        print("Multiple PDF files found:")

        for pdf in pdf_files:
            print(f"- {pdf.name}")

        raise ValueError(
            "Pass the required PDF filename as an argument."
        )

    return pdf_files[0]


def render_first_page(pdf_path):

    with fitz.open(pdf_path) as document:

        if len(document) == 0:
            raise ValueError("The PDF contains no pages.")

        page = document[0]

        # Render page at 2x resolution
        pixmap = page.get_pixmap(
            matrix=fitz.Matrix(2, 2),
            colorspace=fitz.csRGB,
            alpha=False
        )

        image_bytes = pixmap.tobytes("png")

        return image_bytes


def extract_text_with_ocr(image_bytes, api_key):

    headers = {
        "apikey": api_key
    }

    data = {
        "language": "auto",
        "OCREngine": "3",
        "scale": "true",
        "detectOrientation": "true",
        "isOverlayRequired": "false"
    }

    files = {
        "file": (
            "page_1.png",
            image_bytes,
            "image/png"
        )
    }

    print("\nSending page to OCR.space...")

    response = requests.post(
        OCR_URL,
        headers=headers,
        data=data,
        files=files,
        timeout=180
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
            f"No OCR results returned: {json.dumps(result, ensure_ascii=False)}"
        )

    extracted_text = "\n".join(
        item.get("ParsedText", "")
        for item in parsed_results
    ).strip()

    if not extracted_text:
        raise RuntimeError(
            "OCR completed but no text was extracted."
        )

    return extracted_text, result


def main():

    api_key = os.getenv("OCR_SPACE_API_KEY")

    if not api_key:
        raise EnvironmentError(
            "OCR_SPACE_API_KEY is missing. "
            "Set it in PowerShell first."
        )

    pdf_path = find_pdf()

    if not pdf_path.exists():
        raise FileNotFoundError(pdf_path)

    print("=" * 50)
    print("TAFSIR AI - OCR TEST")
    print("=" * 50)

    print(f"PDF: {pdf_path.name}")

    image_bytes = render_first_page(pdf_path)

    print(
        f"Image size: {len(image_bytes) / 1024:.2f} KB"
    )

    extracted_text, result = extract_text_with_ocr(
        image_bytes,
        api_key
    )

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    output_file = OUTPUT_DIR / "page_1.txt"

    output_file.write_text(
        extracted_text,
        encoding="utf-8"
    )

    print("\n========== OCR RESULT ==========")

    print(f"OCR Exit Code: {result.get('OCRExitCode')}")
    print(f"Extracted Characters: {len(extracted_text)}")

    print("\n========== EXTRACTED TEXT ==========\n")

    print(extracted_text[:3000])

    print("\n===================================")

    print(f"\nSaved to: {output_file}")


if __name__ == "__main__":

    try:
        main()

    except Exception as error:

        print("\nERROR:")
        print(error)

        sys.exit(1)
