
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

INPUT_FILE = ROOT / "data" / "processed" / "main_book_clean.jsonl"
OUTPUT_FILE = ROOT / "data" / "processed" / "chunks_clean.jsonl"

CHUNK_SIZE = 1000
CHUNK_OVERLAP = 150


def split_long_unit(text):
    """Split long text at whitespace without losing its content."""
    parts = []

    while len(text) > CHUNK_SIZE:
        split_at = text.rfind(" ", 0, CHUNK_SIZE)

        if split_at < CHUNK_SIZE // 2:
            split_at = CHUNK_SIZE

        parts.append(text[:split_at].strip())
        text = text[split_at:].strip()

    if text:
        parts.append(text)

    return parts


def split_page_into_units(text):
    """Split text into paragraphs and sentence-like units."""
    units = re.split(r"(?<=[.!؟؛])\s+|\n+", text)

    result = []

    for unit in units:
        unit = unit.strip()

        if not unit:
            continue

        if len(unit) > CHUNK_SIZE:
            result.extend(split_long_unit(unit))
        else:
            result.append(unit)

    return result


def create_page_chunks(page):
    page_number = page["page_number"]
    text = page["text"]

    units = split_page_into_units(text)

    chunks = []
    current_units = []
    current_length = 0

    for unit in units:
        separator_length = 1 if current_units else 0
        required_length = len(unit) + separator_length

        if current_units and current_length + required_length > CHUNK_SIZE:
            chunk_text = "\n".join(current_units).strip()

            chunks.append(chunk_text)

            # Preserve overlap without exceeding the chunk target.
            overlap = chunk_text[-CHUNK_OVERLAP:].strip()

            current_units = [overlap] if overlap else []
            current_length = len(overlap)

        separator_length = 1 if current_units else 0

        # If overlap plus the next unit exceeds the limit,
        # keep the next unit without overlap.
        if current_length + separator_length + len(unit) > CHUNK_SIZE:
            current_units = []
            current_length = 0

        # A single unit should never exceed the target.
        if len(unit) > CHUNK_SIZE:
            for part in split_long_unit(unit):
                if current_units:
                    chunks.append("\n".join(current_units).strip())
                    current_units = []
                    current_length = 0

                chunks.append(part)

            continue

        current_units.append(unit)
        current_length += len(unit) + (
            1 if len(current_units) > 1 else 0
        )

    if current_units:
        chunks.append("\n".join(current_units).strip())

    results = []

    for index, chunk_text in enumerate(chunks):
        if not chunk_text:
            continue

        results.append({
            "chunk_id": f"page_{page_number:03d}_chunk_{index:03d}",
            "page_number": page_number,
            "section": page.get("section", ""),
            "chunk_index": index,
            "text": chunk_text,
            "character_count": len(chunk_text)
        })

    return results


def main():
    if not INPUT_FILE.exists():
        raise FileNotFoundError(INPUT_FILE)

    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        pages = [
            json.loads(line)
            for line in f
            if line.strip()
        ]

    all_chunks = []

    for page in pages:
        all_chunks.extend(create_page_chunks(page))

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        for chunk in all_chunks:
            f.write(
                json.dumps(chunk, ensure_ascii=False) + "\n"
            )

    sizes = [chunk["character_count"] for chunk in all_chunks]

    print("=" * 60)
    print("CLEAN CHUNKING COMPLETED")
    print("=" * 60)
    print(f"Source pages: {len(pages)}")
    print(f"Total chunks: {len(all_chunks)}")
    print(f"Average chunk size: {sum(sizes) / len(sizes):.1f}")
    print(f"Minimum chunk size: {min(sizes)}")
    print(f"Maximum chunk size: {max(sizes)}")
    print(f"Chunks above target: {sum(s > CHUNK_SIZE for s in sizes)}")
    print(f"Chunk size target: {CHUNK_SIZE}")
    print(f"Overlap: {CHUNK_OVERLAP}")
    print(f"\nOutput: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
