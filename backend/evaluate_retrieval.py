
import requests
import chromadb

from pathlib import Path
from statistics import mean


# ==========================================
# CONFIGURATION
# ==========================================

OLLAMA_URL = "http://localhost:11434/api/embed"
EMBEDDING_MODEL = "bge-m3"

DB_PATH = str(Path("data/chroma_db_tafsir"))
COLLECTION_NAME = "tafsir_fiqh_bge_m3_v1"

TOP_K = 5


# ==========================================
# TEST DATASET
# ==========================================

TEST_QUESTIONS = {
    "IN_DOMAIN": [
        "على من يجب الوضوء ومتى يجب؟",
        "ما أقسام الطهارة؟",
        "ما شروط صحة الوضوء؟",
        "ما الحالات التي يستحب فيها الوضوء؟",
        "ما الذي ينقض الوضوء؟",
        "متى يجوز قصر الصلاة في السفر؟",
        "ما حكم زيارة مسجد النبي؟",
    ],

    "OUT_OF_DOMAIN": [
        "ما هي عاصمة فرنسا؟",
        "كيف يتم تدريب نموذج YOLO؟",
        "ما الفرق بين Python و C++؟",
        "كيف تعمل الشبكات العصبية؟",
        "ما هو قانون نيوتن الثاني؟",
    ],
}


# ==========================================
# INITIALIZE DATABASE
# ==========================================

client = chromadb.PersistentClient(path=DB_PATH)

collection = client.get_collection(
    name=COLLECTION_NAME
)


# ==========================================
# EMBEDDING
# ==========================================

def get_embedding(question: str):

    response = requests.post(
        OLLAMA_URL,
        json={
            "model": EMBEDDING_MODEL,
            "input": question
        },
        timeout=120
    )

    response.raise_for_status()

    data = response.json()

    return data["embeddings"][0]


# ==========================================
# RETRIEVAL
# ==========================================

def retrieve(question: str):

    embedding = get_embedding(question)

    results = collection.query(
        query_embeddings=[embedding],
        n_results=TOP_K,
        include=["documents", "metadatas", "distances"]
    )

    distances = results["distances"][0]
    documents = results["documents"][0]
    metadatas = results["metadatas"][0]

    return {
        "distances": distances,
        "documents": documents,
        "metadatas": metadatas
    }


# ==========================================
# EVALUATION
# ==========================================

def evaluate_group(group_name: str, questions: list):

    print("\n" + "=" * 80)
    print(f" {group_name}")
    print("=" * 80)

    best_distances = []
    second_distances = []
    average_top3_distances = []

    for index, question in enumerate(questions, start=1):

        print(f"\n[{index}] Question: {question}")

        try:
            result = retrieve(question)

            distances = result["distances"]
            documents = result["documents"]
            metadatas = result["metadatas"]

            best = distances[0]
            second = distances[1] if len(distances) > 1 else None

            avg_top3 = mean(distances[:3])

            best_distances.append(best)

            if second is not None:
                second_distances.append(second)

            average_top3_distances.append(avg_top3)

            print(f"Best distance:       {best:.4f}")

            if second is not None:
                print(f"Second distance:     {second:.4f}")

            print(f"Average top 3:       {avg_top3:.4f}")

            print("\nRetrieved chunks:")

            for rank, (distance, document, metadata) in enumerate(
                zip(distances, documents, metadatas),
                start=1
            ):

                page = metadata.get("page_number", "Unknown")

                preview = document[:180].replace("\n", " ")

                print(
                    f"\n  {rank}. Page: {page} | "
                    f"Distance: {distance:.4f}"
                )

                print(f"     {preview}...")

        except Exception as error:

            print(f"ERROR: {error}")

    print("\n" + "-" * 80)
    print(f"{group_name} SUMMARY")

    if best_distances:

        print(
            "Average best distance: ",
            f"{mean(best_distances):.4f}"
        )

        print(
            "Average second distance: ",
            f"{mean(second_distances):.4f}"
            if second_distances else "N/A"
        )

        print(
            "Average top 3 distance: ",
            f"{mean(average_top3_distances):.4f}"
        )

        print(
            "Minimum best distance: ",
            f"{min(best_distances):.4f}"
        )

        print(
            "Maximum best distance: ",
            f"{max(best_distances):.4f}"
        )

    return best_distances


# ==========================================
# MAIN
# ==========================================

def main():

    print("=" * 80)
    print("TAFSIR AI - RETRIEVAL EVALUATION")
    print("=" * 80)

    print(f"Collection: {COLLECTION_NAME}")
    print(f"Embedding model: {EMBEDDING_MODEL}")
    print(f"Top K: {TOP_K}")

    in_domain_distances = evaluate_group(
        "IN-DOMAIN QUESTIONS",
        TEST_QUESTIONS["IN_DOMAIN"]
    )

    out_domain_distances = evaluate_group(
        "OUT-OF-DOMAIN QUESTIONS",
        TEST_QUESTIONS["OUT_OF_DOMAIN"]
    )

    print("\n" + "=" * 80)
    print("FINAL COMPARISON")
    print("=" * 80)

    if in_domain_distances and out_domain_distances:

        print(
            "IN-DOMAIN average best distance: ",
            f"{mean(in_domain_distances):.4f}"
        )

        print(
            "OUT-OF-DOMAIN average best distance: ",
            f"{mean(out_domain_distances):.4f}"
        )

        print("\nEvaluation completed.")

    else:

        print("Not enough results to compare.")


if __name__ == "__main__":
    main()
