
import json
import re
from pathlib import Path
from html.parser import HTMLParser


# ==================================================
# CONFIGURATION
# ==================================================

ROOT = Path(__file__).resolve().parent.parent

OCR_DIR = ROOT / "data" / "ocr_results"
OUTPUT_DIR = ROOT / "data" / "processed"

MAIN_START = 1
MAIN_END = 426

TOC_START = 427
TOC_END = 452


# ==================================================
# HTML TEXT EXTRACTOR
# ==================================================

class HTMLTextExtractor(HTMLParser):

    BLOCK_TAGS = {
        "p", "div", "tr", "table",
        "li", "br", "section"
    }

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag.lower() in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data):
        self.parts.append(data)

    def get_text(self):
        return "\n".join(self.parts)


# ==================================================
# EMPTY PAGE DETECTION
# ==================================================

def is_empty_page(text):

    if not text:
        return True

    # Remove whitespace and Markdown decoration
    normalized = text.strip()
    normalized = normalized.replace("\ufeff", "")
    normalized = normalized.strip("*").strip()
    normalized = normalized.strip("_").strip()

    return normalized.lower() in {
        "",
        "[no text detected]"
    }


# ==================================================
# HTML CLEANING
# ==================================================

def remove_html(text):

    parser = HTMLTextExtractor()

    try:
        parser.feed(text)
        parser.close()
        return parser.get_text()

    except Exception:
        return text


# ==================================================
# TEXT NORMALIZATION
# ==================================================

def normalize_text(text, is_toc=False):

    if not text:
        return ""

    # Convert OCR HTML output into readable text
    if re.search(r"<(?:p|div|table|tr|td|br|li)\b", text, re.I):
        text = remove_html(text)

    # Normalize line endings
    text = text.replace("\r\n", "\n")
    text = text.replace("\r", "\n")

    # Remove null characters
    text = text.replace("\x00", "")

    # Remove long dot leaders in TOC only
    if is_toc:
        text = re.sub(
            r"[.\u2026\u00b7]{3,}",
            " ",
            text
        )

    # Normalize spaces
    text = re.sub(r"[ \t]+", " ", text)

    # Normalize excessive newlines
    text = re.sub(r"\n{3,}", "\n\n", text)

    # Clean individual lines
    lines = [
        line.strip()
        for line in text.splitlines()
    ]

    lines = [
        line for line in lines
        if line
    ]

    return "\n".join(lines).strip()


# ==================================================
# READ OCR PAGE
# ==================================================

def read_page(page_number):

    path = OCR_DIR / f"page_{page_number:03d}.txt"

    if not path.exists():
        return None

    return path.read_text(
        encoding="utf-8"
    )


# ==================================================
# PROCESS PAGE RANGE
# ==================================================

def process_range(start, end, section):

    documents = []
    empty_pages = []
    missing_pages = []

    is_toc = section == "table_of_contents"

    for page_number in range(start, end + 1):

        raw_text = read_page(page_number)

        # Missing file
        if raw_text is None:

            missing_pages.append(page_number)

            print(
                f"[MISSING] Page {page_number}"
            )

            continue

        # Empty OCR page
        if is_empty_page(raw_text):

            empty_pages.append(page_number)

            print(
                f"[EMPTY] Page {page_number}"
            )

            continue

        # Clean text
        cleaned_text = normalize_text(
            raw_text,
            is_toc=is_toc
        )

        # Check after cleaning
        if not cleaned_text:

            empty_pages.append(page_number)

            print(
                f"[EMPTY AFTER CLEANING] Page {page_number}"
            )

            continue

        # Save page document
        documents.append({

            "page_number": page_number,

            "section": section,

            "text": cleaned_text

        })

        print(
            f"[OK] Page {page_number} "
            f"| {len(cleaned_text):,} characters"
        )

    return (
        documents,
        empty_pages,
        missing_pages
    )


# ==================================================
# SAVE JSONL
# ==================================================

def save_jsonl(documents, filename):

    output_path = OUTPUT_DIR / filename

    with output_path.open(
        "w",
        encoding="utf-8"
    ) as file:

        for document in documents:

            file.write(
                json.dumps(
                    document,
                    ensure_ascii=False
                ) + "\n"
            )

    print(
        f"\nSaved: {output_path}"
    )


# ==================================================
# SAVE REPORT
# ==================================================

def save_report(
    main_docs,
    toc_docs,
    main_empty,
    toc_empty,
    main_missing,
    toc_missing
):

    report = {

        "source": "الفقه الميسر في ضوء الكتاب والسنة",

        "main_book": {

            "expected_pages": 426,

            "processed_pages": len(main_docs),

            "empty_pages": main_empty,

            "missing_pages": main_missing

        },

        "table_of_contents": {

            "expected_pages": 26,

            "processed_pages": len(toc_docs),

            "empty_pages": toc_empty,

            "missing_pages": toc_missing

        },

        "total_processed_documents": (
            len(main_docs) + len(toc_docs)
        )

    }

    report_path = (
        OUTPUT_DIR / "preparation_report.json"
    )

    report_path.write_text(
        json.dumps(
            report,
            ensure_ascii=False,
            indent=4
        ),
        encoding="utf-8"
    )

    print(
        f"\nSaved report: {report_path}"
    )


# ==================================================
# MAIN
# ==================================================

def main():

    print("=" * 60)
    print("TAFSIR AI - OCR DATA PREPARATION")
    print("=" * 60)

    # Validate source directory
    if not OCR_DIR.exists():

        raise FileNotFoundError(
            f"OCR directory not found: {OCR_DIR}"
        )

    # Create output directory
    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    # ----------------------------------------------
    # MAIN BOOK
    # ----------------------------------------------

    print("\n[1/2] PROCESSING MAIN BOOK")

    (
        main_docs,
        main_empty,
        main_missing
    ) = process_range(
        MAIN_START,
        MAIN_END,
        "main_book"
    )

    # ----------------------------------------------
    # TABLE OF CONTENTS
    # ----------------------------------------------

    print("\n[2/2] PROCESSING TABLE OF CONTENTS")

    (
        toc_docs,
        toc_empty,
        toc_missing
    ) = process_range(
        TOC_START,
        TOC_END,
        "table_of_contents"
    )

    # ----------------------------------------------
    # SAVE OUTPUT FILES
    # ----------------------------------------------

    save_jsonl(
        main_docs,
        "main_book.jsonl"
    )

    save_jsonl(
        toc_docs,
        "table_of_contents.jsonl"
    )

    # ----------------------------------------------
    # SAVE REPORT
    # ----------------------------------------------

    save_report(
        main_docs,
        toc_docs,
        main_empty,
        toc_empty,
        main_missing,
        toc_missing
    )

    # ----------------------------------------------
    # FINAL SUMMARY
    # ----------------------------------------------

    total_empty = (
        len(main_empty) + len(toc_empty)
    )

    total_missing = (
        len(main_missing) + len(toc_missing)
    )

    print("\n" + "=" * 60)
    print("PREPARATION COMPLETED")
    print("=" * 60)

    print(
        f"Main book pages: "
        f"{len(main_docs)} / 426"
    )

    print(
        f"Table of contents pages: "
        f"{len(toc_docs)} / 26"
    )

    print(
        f"Empty pages: {total_empty}"
    )

    print(
        f"Missing pages: {total_missing}"
    )

    print(
        f"Total processed documents: "
        f"{len(main_docs) + len(toc_docs)}"
    )

    print(
        f"\nOutput directory: {OUTPUT_DIR}"
    )

    print("=" * 60)


if __name__ == "__main__":
    main()
