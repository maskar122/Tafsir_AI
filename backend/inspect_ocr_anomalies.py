
import re
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parent.parent
OCR_DIR = ROOT / "data" / "ocr_results"

SUSPICIOUS_PAGES = [
    148, 290, 340, 360, 386, 396, 416,
    427, 428, 429, 432, 433, 434, 436,
    437, 438, 441, 442, 443, 444, 445,
    447, 448, 450
]


def inspect_page(page_number):

    path = OCR_DIR / f"page_{page_number:03d}.txt"

    if not path.exists():
        print(f"\nPAGE {page_number}: FILE NOT FOUND")
        return

    text = path.read_text(encoding="utf-8")

    lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip()
    ]

    line_counts = Counter(lines)

    repeated_lines = {
        line: count
        for line, count in line_counts.items()
        if count >= 3 and len(line) > 15
    }

    arabic_count = len(
        re.findall(r"[\u0600-\u06FF]", text)
    )

    ratio = (
        arabic_count / len(text) * 100
        if text else 0
    )

    print("\n" + "=" * 65)
    print(f"PAGE {page_number}")
    print("=" * 65)

    print(f"Characters: {len(text):,}")
    print(f"Lines: {len(lines):,}")
    print(f"Unique lines: {len(line_counts):,}")
    print(f"Arabic ratio: {ratio:.2f}%")
    print(f"Repeated lines (3+ times): {len(repeated_lines)}")

    if repeated_lines:

        print("\nMost repeated lines:")

        for line, count in sorted(
            repeated_lines.items(),
            key=lambda item: item[1],
            reverse=True
        )[:5]:

            print(f"[{count} times] {line[:150]}")

    print("\nFIRST 500 CHARACTERS:")
    print(text[:500])

    print("\nLAST 300 CHARACTERS:")
    print(text[-300:])


if __name__ == "__main__":

    for page in SUSPICIOUS_PAGES:
        inspect_page(page)

    print("\nINSPECTION FINISHED")
