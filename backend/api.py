
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from backend.rag_pipeline import ask_question

app = FastAPI(
    title="Tafsir AI API",
    description="Book-grounded Arabic Fiqh AI Assistant",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class QuestionRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


@app.get("/")
def home():
    return {
        "status": "online",
        "application": "Tafsir AI API",
    }


@app.get("/api/health")
def health():
    return {"status": "healthy"}


@app.post("/api/ask")
def ask(request: QuestionRequest):
    try:
        result = ask_question(request.question)

        return {
            "success": True,
            "answer": result["answer"],
            "pages": result.get("pages", []),
            "rejected": result.get("rejected", False),
            "sources": [
                {
                    "page_number": source["page_number"],
                    "chunk_id": source["chunk_id"],
                    "distance": source["distance"],
                    "text": source["text"],
                }
                for source in result.get("sources", [])
            ],
        }

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=str(error),
        )
