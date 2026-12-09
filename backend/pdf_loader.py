
import fitz
from pathlib import Path
from typing import List, Dict


class PDFLoader:

    def __init__(self, min_text_length: int = 30):
        self.min_text_length = min_text_length

    def load(self, pdf_path: str) -> Dict:

        pdf_path = Path(pdf_path)

        if not pdf_path.exists():
            raise FileNotFoundError(
                f"PDF file not found: {pdf_path}"
            )

        if pdf_path.suffix.lower() != ".pdf":
            raise ValueError("Only PDF files are supported.")

        pages = []

        with fitz.open(pdf_path) as document:

            for page_index, page in enumerate(document):

                text = page.get_text("text").strip()

                needs_ocr = len(text) < self.min_text_length

                pages.append({
                    "page_number": page_index + 1,
                    "text": text,
                    "needs_ocr": needs_ocr,
                    "char_count": len(text)
                })

        total_pages = len(pages)

        extracted_pages = [
            page for page in pages
            if not page["needs_ocr"]
        ]

        ocr_pages = [
            page for page in pages
            if page["needs_ocr"]
        ]

        full_text = "\n\n".join(
            f"[Page {page['page_number']}]\n{page['text']}"
            for page in extracted_pages
        )

        return {
            "file_name": pdf_path.name,
            "total_pages": total_pages,
            "extracted_pages": len(extracted_pages),
            "pages_needing_ocr": len(ocr_pages),
            "pages": pages,
            "full_text": full_text
        }


if __name__ == "__main__":

    import sys

    if len(sys.argv) < 2:
        print("Usage: python -m backend.pdf_loader <file.pdf>")
        sys.exit(1)

    loader = PDFLoader()

    result = loader.load(sys.argv[1])

    print("\n========== PDF ANALYSIS ==========")

    print(f"File: {result['file_name']}")
    print(f"Total Pages: {result['total_pages']}")
    print(f"Text Pages: {result['extracted_pages']}")
    print(f"OCR Required: {result['pages_needing_ocr']}")

    print("\n========== PAGE DETAILS ==========")

    for page in result["pages"]:

        status = (
            "NEEDS OCR"
            if page["needs_ocr"]
            else "TEXT EXTRACTED"
        )

        print(
            f"Page {page['page_number']}: "
            f"{page['char_count']} characters | {status}"
        )

    print("\n========== TEXT PREVIEW ==========")

    print(result["full_text"][:2000])
