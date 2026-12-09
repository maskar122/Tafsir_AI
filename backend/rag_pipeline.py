
import requests
import chromadb

from pathlib import Path


# ==========================================
# CONFIGURATION
# ==========================================

OLLAMA_URL = "http://localhost:11434"

EMBEDDING_MODEL = "bge-m3"
LLM_MODEL = "qwen3:1.7b"

DB_PATH = str(Path("data/chroma_db_tafsir"))
COLLECTION_NAME = "tafsir_fiqh_bge_m3_v1"

TOP_K = 5

# Cosine distance: lower means more similar.
# Based on the current retrieval evaluation.
MAX_DISTANCE = 0.50

REJECTION_MESSAGE = (
    "عذرًا، لا أستطيع الإجابة عن هذا السؤال "
    "لأنه خارج نطاق المعلومات المتاحة في الكتاب."
)


# ==========================================
# INITIALIZE VECTOR DATABASE
# ==========================================

client = chromadb.PersistentClient(path=DB_PATH)

collection = client.get_collection(
    name=COLLECTION_NAME
)


# ==========================================
# EMBEDDING
# ==========================================

def get_query_embedding(question: str):

    response = requests.post(
        f"{OLLAMA_URL}/api/embed",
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

def retrieve_context(question: str, top_k: int = TOP_K):

    embedding = get_query_embedding(question)

    results = collection.query(
        query_embeddings=[embedding],
        n_results=top_k,
        include=[
            "documents",
            "metadatas",
            "distances"
        ]
    )

    sources = []

    ids = results["ids"][0]
    documents = results["documents"][0]
    metadatas = results["metadatas"][0]
    distances = results["distances"][0]

    for chunk_id, document, metadata, distance in zip(
        ids,
        documents,
        metadatas,
        distances
    ):

        sources.append({
            "chunk_id": chunk_id,
            "page_number": metadata.get("page_number"),
            "distance": float(distance),
            "text": document
        })

    return sources


# ==========================================
# RETRIEVAL GATE
# ==========================================

def is_question_supported(sources: list):

    if not sources:
        return False

    best_distance = min(
        source["distance"]
        for source in sources
    )

    return best_distance <= MAX_DISTANCE


# ==========================================
# PROMPTS
# ==========================================

def build_prompts(question: str, sources: list):

    context_parts = []

    for source in sources:

        page = source["page_number"]

        context_parts.append(
            f"[صفحة {page}]\n{source['text']}"
        )

    context = "\n\n".join(context_parts)

    system_prompt = """
أنت مساعد متخصص في الإجابة عن الأسئلة الفقهية
اعتمادًا حصريًا على النصوص المقدمة من كتاب الفقه الميسر.

قواعد إلزامية:

1. استخدم النصوص الموجودة في السياق فقط.
2. ممنوع استخدام معلوماتك العامة أو معلومات من خارج الكتاب.
3. لا تخترع أحكامًا أو أدلة أو تفاصيل غير موجودة في النصوص.
4. إذا لم تتضمن النصوص معلومات كافية للإجابة عن السؤال،
   أجب بالنص التالي حرفيًا:

   لم أجد في النص المسترجع من الكتاب معلومات كافية للإجابة عن هذا السؤال.

5. لا تحاول إكمال المعلومات الناقصة من معرفتك.
6. أجب باللغة العربية الواضحة والمباشرة.
7. اذكر أرقام الصفحات التي اعتمدت عليها في نهاية الإجابة.
8. لا تنسب معلومة إلى الكتاب إلا إذا كانت موجودة فعلًا في النص المقدم.
"""

    user_prompt = f"""
السؤال:
{question}

النصوص المسترجعة من الكتاب:
{context}

أجب عن السؤال اعتمادًا على هذه النصوص فقط.
"""

    return system_prompt, user_prompt


# ==========================================
# LLM GENERATION
# ==========================================

def generate_answer(question: str, sources: list):

    system_prompt, user_prompt = build_prompts(
        question,
        sources
    )

    response = requests.post(
        f"{OLLAMA_URL}/api/chat",
        json={
            "model": LLM_MODEL,
            "messages": [
                {
                    "role": "system",
                    "content": system_prompt
                },
                {
                    "role": "user",
                    "content": user_prompt
                }
            ],
            "stream": False,
            "think": False,
            "options": {
                "temperature": 0.1
            }
        },
        timeout=300
    )

    response.raise_for_status()

    data = response.json()

    return data["message"]["content"].strip()


# ==========================================
# MAIN RAG PIPELINE
# ==========================================

def ask_question(question: str):

    question = question.strip()

    if not question:
        raise ValueError("Question cannot be empty.")

    # Step 1: Retrieve relevant book chunks
    sources = retrieve_context(question)

    # Step 2: Check retrieval confidence BEFORE LLM
    if not is_question_supported(sources):

        best_distance = (
            min(source["distance"] for source in sources)
            if sources else None
        )

        print("\n[RETRIEVAL GATE] Question rejected.")
        print(f"[RETRIEVAL GATE] Best distance: {best_distance}")
        print(f"[RETRIEVAL GATE] Threshold: {MAX_DISTANCE}")
        print("[RETRIEVAL GATE] Qwen3 was NOT called.")

        return {
            "answer": REJECTION_MESSAGE,
            "sources": [],
            "pages": [],
            "rejected": True,
            "best_distance": best_distance
        }

    # Step 3: Generate answer only for accepted questions
    print("\n[RETRIEVAL GATE] Question accepted.")
    print(
        "[RETRIEVAL GATE] Best distance:",
        f"{min(source['distance'] for source in sources):.4f}"
    )
    print("[LLM] Calling Qwen3...")

    answer = generate_answer(
        question,
        sources
    )

    pages = sorted({
        source["page_number"]
        for source in sources
        if source["page_number"] is not None
    })

    return {
        "answer": answer,
        "sources": sources,
        "pages": pages,
        "rejected": False,
        "best_distance": min(
            source["distance"]
            for source in sources
        )
    }


# ==========================================
# TEST
# ==========================================

if __name__ == "__main__":

    test_questions = [
        "ما حكم التداول بالعملات الرقمية؟",
        "ما حكم التأمين التجاري؟",
        "ما حكم زراعة الأعضاء؟",
        "ما حكم التدخين؟",
        "ما حكم الوضوء؟",
        "ما نواقض الوضوء؟",
        "ما شروط صحة الوضوء؟"
    ]

    for question in test_questions:

        print("\n" + "=" * 70)
        print("QUESTION:", question)
        print("=" * 70)

        try:
            result = ask_question(question)

            print("\nANSWER:")
            print(result["answer"])

            print("\nREJECTED:", result["rejected"])
            print("PAGES:", result["pages"])

        except Exception as error:
            print("\nERROR:", error)
