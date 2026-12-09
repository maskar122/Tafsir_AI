
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

INPUT_FILE = ROOT / "data" / "processed" / "main_book.jsonl"
OUTPUT_FILE = ROOT / "data" / "processed" / "main_book_clean.jsonl"
REPORT_FILE = ROOT / "data" / "processed" / "cleaning_report.json"

# Characters commonly used by OCR as horizontal separators
SEPARATOR_CHARS = set(
    "ـ_—–-─━═"
)

def is_separator_line(line):
    """
    Detect lines that consist almost entirely of repeated
    separator characters.
    """
    compact = re.sub(r"\s+", "", line)

    if len(compact) < 15:
        return False

    separator_count = sum(
        char in SEPARATOR_CHARS for char in compact
    )

    ratio = separator_count / len(compact)

    return ratio >= 0.80


def clean_text(text):
    original_lines = text.splitlines()

    cleaned_lines = []
    removed_lines = 0
    removed_characters = 0

    for line in original_lines:
        if is_separator_line(line):
            removed_lines += 1
            removed_characters += len(line)
            continue

        cleaned_lines.append(line.rstrip())

    # Collapse excessive blank lines without changing paragraph order
    cleaned_text = "\n".join(cleaned_lines)
    cleaned_text = re.sub(r"\n{3,}", "\n\n", cleaned_text)

    return cleaned_text.strip(), removed_lines, removed_characters


def main():
    if not INPUT_FILE.exists():
        raise FileNotFoundError(INPUT_FILE)

    documents = []

    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                documents.append(json.loads(line))

    total_removed_lines = 0
    total_removed_chars = 0
    cleaned_documents = []

    for document in documents:
        cleaned = document.copy()

        text = cleaned.get("text", "")

        cleaned_text, removed_lines, removed_chars = clean_text(text)

        cleaned["text"] = cleaned_text
        cleaned["character_count"] = len(cleaned_text)

        total_removed_lines += removed_lines
        total_removed_chars += removed_chars

        cleaned_documents.append(cleaned)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        for document in cleaned_documents:
            f.write(
                json.dumps(document, ensure_ascii=False) + "\n"
            )

    report = {
        "source_documents": len(documents),
        "cleaned_documents": len(cleaned_documents),
        "removed_separator_lines": total_removed_lines,
        "removed_separator_characters": total_removed_chars,
        "input_file": str(INPUT_FILE),
        "output_file": str(OUTPUT_FILE)
    }

    with open(REPORT_FILE, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=4)

    print("=" * 60)
    print("OCR CLEANING COMPLETED")
    print("=" * 60)

    for key, value in report.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
