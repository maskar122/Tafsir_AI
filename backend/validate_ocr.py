
import re
from pathlib import Path
from collections import Counter

OCR_DIR = Path(__file__).resolve().parent.parent / "data" / "ocr_results"

files = sorted(
    OCR_DIR.glob("page_*.txt"),
    key=lambda p: int(re.search(r"\d+", p.stem).group())
)

print("=" * 60)
print("TAFSIR AI - OCR QUALITY VALIDATION")
print("=" * 60)

arabic_pattern = re.compile(r"[\u0600-\u06FF]")
arabic_chars = 0
total_chars = 0
short_pages = []
low_arabic_pages = []
samples = [1, 50, 100, 150, 200, 250, 300, 350, 400, 452]

for file in files:
    text = file.read_text(encoding="utf-8")

    chars = len(text)
    arabic_count = len(arabic_pattern.findall(text))

    total_chars += chars
    arabic_chars += arabic_count

    page_number = int(re.search(r"\d+", file.stem).group())

    if chars < 100:
        short_pages.append((page_number, chars))

    if chars > 0 and arabic_count / chars < 0.30:
        low_arabic_pages.append(
            (page_number, chars, arabic_count)
        )

print(f"\nTotal files: {len(files)}")
print(f"Total characters: {total_chars:,}")
print(f"Arabic characters: {arabic_chars:,}")

ratio = arabic_chars / total_chars * 100 if total_chars else 0

print(f"Arabic character ratio: {ratio:.2f}%")

print("\nShort pages (<100 characters):")
print(short_pages if short_pages else "None")

print("\nPages with low Arabic ratio:")
print(low_arabic_pages if low_arabic_pages else "None")

print("\n" + "=" * 60)
print("SAMPLE PAGES")
print("=" * 60)

for page_number in samples:

    path = OCR_DIR / f"page_{page_number:03d}.txt"

    if not path.exists():
        continue

    text = path.read_text(encoding="utf-8")

    print(f"\n--- PAGE {page_number} ---")
    print(text[:1000])

print("\n" + "=" * 60)
print("VALIDATION FINISHED")
print("=" * 60)
