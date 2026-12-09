
import chromadb
import requests
from pathlib import Path


# =========================
# Configuration
# =========================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

DB_PATH = PROJECT_ROOT / "data" / "chroma_db_tafsir"

COLLECTION_NAME = "tafsir_fiqh_bge_m3_v1"

OLLAMA_URL = "http://localhost:11434/api/embed"
EMBEDDING_MODEL = "bge-m3"

TOP_K = 5


# =========================
# Generate query embedding
# =========================

def get_query_embedding(question):
    response = requests.post(
        OLLAMA_URL,
        json={
            "model": EMBEDDING_MODEL,
            "input": question,
        },
        timeout=120,
    )

    response.raise_for_status()

    embeddings = response.json()["embeddings"]

    if not embeddings or len(embeddings[0]) != 1024:
        raise ValueError("Invalid query embedding.")

    return embeddings[0]


# =========================
# Semantic search
# =========================

def semantic_search(question):
    client = chromadb.PersistentClient(
        path=str(DB_PATH)
    )

    collection = client.get_collection(
        name=COLLECTION_NAME
    )

    print(f"\nDatabase records: {collection.count()}")
    print(f"Question: {question}")
    print("\nSearching...\n")

    query_embedding = get_query_embedding(question)

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=min(TOP_K, collection.count()),
        include=[
            "documents",
            "metadatas",
            "distances",
        ],
    )

    documents = results["documents"][0]
    metadatas = results["metadatas"][0]
    distances = results["distances"][0]
    ids = results["ids"][0]

    print("=" * 70)
    print("SEMANTIC SEARCH RESULTS")
    print("=" * 70)

    for index, (doc, metadata, distance, chunk_id) in enumerate(
        zip(documents, metadatas, distances, ids),
        start=1,
    ):
        print(f"\nResult #{index}")
        print("-" * 70)
        print(f"Chunk ID: {chunk_id}")
        print(f"Book page: {metadata['page_number']}")
        print(f"Section: {metadata['section']}")
        print(f"Distance: {distance:.4f}")
        print("\nContent:")
        print(doc[:1200])
        print("\n")

    print("=" * 70)
    print("SEARCH COMPLETED")
    print("=" * 70)


if __name__ == "__main__":
    question = "على من يجب الوضوء ومتى يجب ؟"

    semantic_search(question)
