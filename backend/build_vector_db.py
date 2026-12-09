
import json
import sys
import time
from pathlib import Path

import chromadb
import requests


# =========================
# Configuration
# =========================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

INPUT_FILE = PROJECT_ROOT / "data" / "processed" / "chunks_clean.jsonl"
DB_PATH = PROJECT_ROOT / "data" / "chroma_db_tafsir"

OLLAMA_URL = "http://localhost:11434/api/embed"
EMBEDDING_MODEL = "bge-m3"

COLLECTION_NAME = "tafsir_fiqh_bge_m3_v1"

BATCH_SIZE = 16
REQUEST_TIMEOUT = 120
EXPECTED_DIMENSION = 1024


# =========================
# Load chunks
# =========================

def load_chunks():
    if not INPUT_FILE.exists():
        raise FileNotFoundError(f"Input file not found: {INPUT_FILE}")

    chunks = []

    with INPUT_FILE.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            if not line.strip():
                continue

            chunk = json.loads(line)

            chunk_id = chunk.get("chunk_id")
            text = chunk.get("text")

            if not chunk_id or not isinstance(text, str) or not text.strip():
                raise ValueError(
                    f"Invalid chunk at line {line_number}. "
                    "Expected non-empty chunk_id and text."
                )

            if "page_number" not in chunk:
                raise ValueError(
                    f"Missing page_number at line {line_number}"
                )

            chunks.append(chunk)

    if not chunks:
        raise ValueError("No chunks found in input file.")

    return chunks


# =========================
# Generate embeddings
# =========================

def generate_embeddings(texts):
    response = requests.post(
        OLLAMA_URL,
        json={
            "model": EMBEDDING_MODEL,
            "input": texts,
        },
        timeout=REQUEST_TIMEOUT,
    )

    response.raise_for_status()

    result = response.json()
    embeddings = result.get("embeddings")

    if not embeddings or len(embeddings) != len(texts):
        raise ValueError(
            "Embedding count does not match input text count."
        )

    for index, embedding in enumerate(embeddings):
        if len(embedding) != EXPECTED_DIMENSION:
            raise ValueError(
                f"Unexpected embedding dimension in item {index}: "
                f"{len(embedding)}"
            )

    return embeddings


# =========================
# Build vector database
# =========================

def build_database():
    print("=" * 60)
    print("TAFSIR AI - VECTOR DATABASE BUILDER")
    print("=" * 60)

    chunks = load_chunks()

    print(f"Loaded chunks: {len(chunks)}")
    print(f"Embedding model: {EMBEDDING_MODEL}")
    print(f"Vector dimension: {EXPECTED_DIMENSION}")
    print(f"Batch size: {BATCH_SIZE}")

    client = chromadb.PersistentClient(
        path=str(DB_PATH)
    )

    existing_names = [
        collection.name
        for collection in client.list_collections()
    ]

    if COLLECTION_NAME in existing_names:
        existing = client.get_collection(COLLECTION_NAME)

        if existing.count() > 0:
            raise RuntimeError(
                f"Collection already contains {existing.count()} records. "
                "Build stopped to prevent duplicate insertion."
            )

        client.delete_collection(COLLECTION_NAME)

    collection = client.create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )

    total = len(chunks)
    start_time = time.time()

    for start in range(0, total, BATCH_SIZE):
        batch = chunks[start:start + BATCH_SIZE]

        texts = [
            chunk["text"]
            for chunk in batch
        ]

        embeddings = generate_embeddings(texts)

        ids = [
            chunk["chunk_id"]
            for chunk in batch
        ]

        metadatas = []

        for chunk in batch:
            metadatas.append({
                "page_number": int(chunk["page_number"]),
                "section": str(chunk.get("section") or "unknown"),
                "chunk_index": int(chunk.get("chunk_index", 0)),
                "character_count": int(
                    chunk.get("character_count", len(chunk["text"]))
                ),
            })

        collection.add(
            ids=ids,
            documents=texts,
            embeddings=embeddings,
            metadatas=metadatas,
        )

        processed = min(start + len(batch), total)

        print(
            f"Progress: {processed}/{total} "
            f"({processed / total * 100:.1f}%)"
        )

    elapsed = time.time() - start_time
    final_count = collection.count()

    print("\n" + "=" * 60)
    print("BUILD COMPLETED")
    print("=" * 60)
    print(f"Total chunks: {total}")
    print(f"Stored records: {final_count}")
    print(f"Embedding dimension: {EXPECTED_DIMENSION}")
    print(f"Elapsed time: {elapsed:.1f} seconds")
    print(f"Database path: {DB_PATH}")
    print(f"Collection: {COLLECTION_NAME}")

    if final_count != total:
        raise RuntimeError(
            f"Record count mismatch: expected {total}, got {final_count}"
        )


if __name__ == "__main__":
    try:
        build_database()
    except Exception as error:
        print(f"\nERROR: {error}")
        sys.exit(1)
