
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHUNKS_FILE = ROOT / "data" / "processed" / "chunks_clean.jsonl"

SEPARATOR_CHARS = set("ـ_—–-─━═")


def is_separator_line(line):
    compact = re.sub(r"\s+", "", line)

    if len(compact) < 15:
        return False

    ratio = sum(c in SEPARATOR_CHARS for c in compact) / len(compact)
    return ratio >= 0.80


def main():
    with open(CHUNKS_FILE, "r", encoding="utf-8") as f:
        chunks = [json.loads(line) for line in f if line.strip()]

    sizes = []
    empty_chunks = []
    suspicious_chunks = []
    oversized_chunks = []
    page_312 = []

    for chunk in chunks:
        text = chunk.get("text", "")
        size = len(text)
        sizes.append(size)

        if not text.strip():
            empty_chunks.append(chunk["chunk_id"])

        if size > 1000:
            oversized_chunks.append(chunk["chunk_id"])

        arabic_count = len(re.findall(r"[\u0600-\u06FF]", text))
        arabic_ratio = arabic_count / max(size, 1)

        separator_lines = [
            line for line in text.splitlines()
            if is_separator_line(line)
        ]

        if separator_lines or arabic_ratio < 0.30:
            suspicious_chunks.append({
                "id": chunk["chunk_id"],
                "page": chunk["page_number"],
                "size": size,
                "arabic_ratio": round(arabic_ratio, 3),
                "separator_lines": len(separator_lines),
                "preview": text[:250]
            })

        if chunk["page_number"] == 312:
            page_312.append(chunk)

    print("=" * 60)
    print("CLEAN CHUNK VALIDATION")
    print("=" * 60)

    print(f"Total chunks: {len(chunks)}")
    print(f"Average size: {sum(sizes) / len(sizes):.1f}")
    print(f"Minimum size: {min(sizes)}")
    print(f"Maximum size: {max(sizes)}")
    print(f"Empty chunks: {len(empty_chunks)}")
    print(f"Oversized chunks: {len(oversized_chunks)}")
    print(f"Suspicious chunks: {len(suspicious_chunks)}")

    print("\n--- SUSPICIOUS CHUNKS ---")

    for item in suspicious_chunks[:20]:
        print("\n", item)

    print("\n--- PAGE 312 CHUNKS ---")

    for chunk in page_312:
        print(
            f"\n{chunk['chunk_id']} | "
            f"Size: {chunk['character_count']}"
        )
        print(chunk["text"][:700])

    print("\n--- FINAL STATUS ---")

    if not empty_chunks and not oversized_chunks:
        print("Basic structural checks: PASSED")
    else:
        print("Basic structural checks: NEED REVIEW")

    if not suspicious_chunks:
        print("OCR noise checks: PASSED")
    else:
        print("OCR noise checks: NEED REVIEW")


if __name__ == "__main__":
    main()
