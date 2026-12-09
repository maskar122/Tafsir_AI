import pypandoc

readme = r'''# Tafsir_AI
### A Local Arabic Book-Grounded Question Answering System

Tafsir_AI is a locally powered Retrieval-Augmented Generation (RAG) application designed to answer Arabic questions using information retrieved from Islamic books.

The system combines PDF text extraction, OCR-based document processing, text cleaning, chunking, semantic embeddings, vector search, and a local language model. Answers are grounded in retrieved book passages, with page references, rather than relying freely on the model's general knowledge.

> **Current implementation:** The active RAG pipeline is configured for *Al-Fiqh Al-Muyassar fi Daw' Al-Kitab wa Al-Sunnah*. Additional book-processing work is ongoing.

---

## Key Features

- **Arabic question answering:** Ask questions in Arabic through a web interface.
- **Local LLM inference:** Generate answers using Qwen3 through Ollama.
- **Semantic retrieval:** Retrieve relevant passages using BGE-M3 embeddings and ChromaDB.
- **Source-grounded responses:** Include retrieved source passages and page references.
- **Retrieval confidence gate:** Reject questions when the best retrieval distance exceeds the configured threshold, instead of sending unsupported questions to the LLM.
- **PDF processing pipeline:** Extract text from PDF pages and identify pages that may require OCR.
- **Text chunking:** Split cleaned Arabic text into overlapping chunks while preserving page metadata.
- **REST API:** Expose the question-answering pipeline through FastAPI.

## Architecture

```text
             Arabic User Question
                      |
                      v
             React Web Interface
                      |
                      v
                FastAPI API
                      |
                      v
            BGE-M3 (Ollama Embed)
                      |
                      v
             ChromaDB Vector Search
                      |
                      v
             Retrieval Confidence Gate
                 /           \
          Supported        Unsupported
              |                 |
              v                 v
        Retrieved Text      Rejection Message
              |
              v
       Qwen3 (Ollama Chat)
              |
              v
      Grounded Arabic Answer
       + Referenced Pages
```

## Technology Stack

| Component | Technology |
|---|---|
| Backend API | Python, FastAPI, Uvicorn |
| Frontend | React, Vite, JavaScript |
| LLM runtime | Ollama |
| Language model | Qwen3 `1.7b` |
| Embedding model | BGE-M3 |
| Vector database | ChromaDB |
| PDF text extraction | PyMuPDF |
| API communication | REST, HTTP requests |

## Project Structure

```text
Tafsir_AI/
├── backend/
│   ├── api.py
│   ├── rag_pipeline.py
│   ├── pdf_loader.py
│   ├── chunking.py
│   ├── clean_ocr_data.py
│   ├── prepare_ocr_data.py
│   ├── build_vector_db.py
│   ├── ocr_pipeline.py
│   ├── ocr_qurtubi_pipeline.py
│   ├── evaluate_retrieval.py
│   ├── test_semantic_search.py
│   └── ...
├── frontend/
│   ├── src/
│   ├── public/
│   ├── package.json
│   └── vite.config.js
├── data/                  # Local data; excluded from Git
├── .gitignore
└── README.md
```

## How It Works

### 1. Document Processing
PDF pages are processed to extract available text. Pages with insufficient extracted text are identified for OCR processing. The project also includes OCR and data-cleaning scripts for preparing book content.

### 2. Text Chunking
Cleaned page text is divided into smaller chunks. The current chunking configuration uses a target size of **1,000 characters** and an overlap of **150 characters**. Page numbers and chunk metadata are preserved.

### 3. Embedding Generation and Indexing
The BGE-M3 model generates vector embeddings locally through Ollama. The vectors and their corresponding text and metadata are stored in a persistent ChromaDB collection.

### 4. Semantic Retrieval
When a user submits a question, the system generates a query embedding and retrieves the **top 5** most relevant chunks from ChromaDB.

### 5. Retrieval Confidence Gate
The system checks the best cosine distance before generating an answer. The current maximum accepted distance is **0.50**. If the retrieved context does not pass this threshold, the question is rejected and the LLM is not called.

### 6. Grounded Answer Generation
For accepted questions, Qwen3 receives the question and retrieved passages. Its instructions require it to:
- Use only the supplied book excerpts.
- Avoid adding unsupported information from its general knowledge.
- Respond in clear Arabic.
- Mention the page numbers used in the answer.
- State when the retrieved text does not contain enough information.

---

## Getting Started

### Prerequisites

Install the following before running the project:

- Python 3.10+
- Node.js and npm
- [Ollama](https://ollama.com/)
- Git

### 1. Clone the Repository

```bash
git clone https://github.com/maskar122/Tafsir_AI.git
cd Tafsir_AI
```

### 2. Set Up the Python Environment

**Windows PowerShell:**

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**Install backend packages:**

```bash
pip install fastapi uvicorn pydantic requests chromadb pymupdf
```

If you use a different Python version, make sure it is compatible with the installed dependencies.

### 3. Set Up Ollama

Install and start Ollama, then pull the models used by the application:

```bash
ollama pull qwen3:1.7b
ollama pull bge-m3
```

Make sure Ollama is running and accessible at:

```text
http://localhost:11434
```

### 4. Prepare the Book Data and Vector Database

The repository does **not** include the original PDF books, processed OCR files, or generated ChromaDB data. These are excluded from Git because of their size and data-management considerations.

To build the vector database, prepare the source book data using the processing scripts. The vector database builder expects the following file:

```text
data/processed/chunks_clean.jsonl
```

Then run:

```bash
python -m backend.build_vector_db
```

The builder generates embeddings with BGE-M3 through Ollama and creates the ChromaDB collection used by the RAG pipeline.

> The active RAG pipeline expects the collection `tafsir_fiqh_bge_m3_v1` under `data/chroma_db_tafsir`. The API will not be ready to answer questions until this collection has been created and populated.

### 5. Install Frontend Dependencies

Open a terminal in the frontend directory:

```bash
cd frontend
npm install
```

### 6. Run the Application

Start the backend from the project root:

```bash
python -m uvicorn backend.api:app --reload --host 127.0.0.1 --port 8000
```

In a separate terminal, start the frontend:

```bash
cd frontend
npm run dev
```

Open the frontend at:

```text
http://localhost:5173/
```

Backend API documentation:

```text
http://127.0.0.1:8000/docs
```

Health check:

```text
http://127.0.0.1:8000/api/health
```

---

## API

### `POST /api/ask`

Submit an Arabic question.

**Request body:**

```json
{
  "question": "ما حكم الوضوء؟"
}
```

**Response structure:**

```json
{
  "success": true,
  "answer": "Generated answer in Arabic...",
  "pages": [12, 13],
  "rejected": false,
  "sources": [
    {
      "page_number": 12,
      "chunk_id": "page_012_chunk_000",
      "distance": 0.31,
      "text": "Retrieved passage..."
    }
  ]
}
```

The values above are illustrative; actual answers, page numbers, chunks, and distances depend on the indexed book and submitted question.

---

## Configuration

The active RAG settings are defined in `backend/rag_pipeline.py`:

| Setting | Current value |
|---|---|
| Ollama URL | `http://localhost:11434` |
| LLM | `qwen3:1.7b` |
| Embedding model | `bge-m3` |
| ChromaDB collection | `tafsir_fiqh_bge_m3_v1` |
| Retrieval top-k | `5` |
| Maximum accepted cosine distance | `0.50` |

These values can be adjusted in the backend configuration.

## Data and Privacy

- The LLM and embedding inference are performed locally through Ollama.
- Book PDFs, OCR outputs, processed datasets, and the persistent vector database are excluded from this repository.
- You must provide and process your own source documents before using the RAG question-answering endpoint.
- If you enable an external OCR provider, its API key should be stored securely in an environment variable and must never be committed to Git.

## Current Scope and Limitations

- The active question-answering configuration is built around one indexed book.
- Answer quality depends on OCR quality, text cleaning, chunking, retrieval relevance, and the selected threshold.
- A retrieval distance threshold is a practical filtering mechanism, not a guarantee that every generated answer is correct.
- Additional book ingestion and evaluation are ongoing.

## Future Improvements

- Expand the indexed collection to support multiple books.
- Improve Arabic OCR quality and document preprocessing.
- Add richer source navigation and passage highlighting in the frontend.
- Expand retrieval evaluation and question-answering tests.
- Improve configuration management and provide a reproducible dependency file.

## License

No license has been specified yet. All rights to source books and their contents remain with their respective owners.
'''

output_path = "/mnt/data/README.md"
pypandoc.convert_text(readme, "md", format="md", outputfile=output_path, extra_args=["--standalone"])
print(f"Created: {output_path}")
