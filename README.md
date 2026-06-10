# 📚 PDF Chatbot — Production-Ready RAG over your documents

Chat with your PDFs. Upload one or many documents, and ask natural-language
questions. Answers are generated with **Retrieval-Augmented Generation (RAG)**
and are grounded strictly in your documents — every answer comes with **source
citations (filename + page + snippet)**.

Built with **FastAPI + LangChain + OpenAI + ChromaDB** on the backend and a
clean **Streamlit** chat UI on the frontend.

---

## ✨ Features

| # | Feature | Where |
|---|---------|-------|
| 1 | Upload single & multiple PDFs (drag-and-drop) | `frontend/streamlit_app.py`, `routes/upload.py` |
| 2 | PDF text extraction (PyPDFLoader / pypdf) | `services/pdf_service.py` |
| 3 | Intelligent chunking (RecursiveCharacterTextSplitter, 1000/200) | `services/pdf_service.py` |
| 4 | OpenAI embeddings | `services/vectorstore_service.py` |
| 5 | Persistent vector storage in ChromaDB | `services/vectorstore_service.py` |
| 6 | Semantic similarity search (top-k = 4) | `services/vectorstore_service.py` |
| 7 | Question answering grounded in PDFs | `services/rag_service.py` |
| 8 | Chat-style UI | `frontend/streamlit_app.py` |
| 9 | Conversation memory (per session) | `services/rag_service.py` |
| 10 | Source citations + page numbers | `services/rag_service.py`, frontend |
| 11 | Large-PDF handling (streamed upload + threaded parsing) | `utils/file_utils.py`, `routes/upload.py` |
| 12 | Local persistent vector DB | `chroma_db/` |
| 13 | Clean modular architecture | `backend/app/...` |
| 14 | `.env` configuration | `config/settings.py` |
| 15 | Structured error handling & logging | `utils/`, `main.py` |
| 16 | Async API | FastAPI + `async` routes |
| 17 | Docker & docker-compose | `Dockerfile`, `docker-compose.yml` |
| 18 | Requirements files | `backend/`, `frontend/` |
| 19 | This README | — |
| 20 | Type hints, docstrings, validation | throughout |

---

## 🗂️ Project structure

```
pdf-chatbot/
├── backend/
│   ├── app/
│   │   ├── main.py                # FastAPI app, lifespan, CORS, error handlers
│   │   ├── dependencies.py        # Cached service singletons (DI)
│   │   ├── config/
│   │   │   └── settings.py        # pydantic-settings, .env loading
│   │   ├── models/
│   │   │   └── schemas.py         # Request/response models (API contract)
│   │   ├── routes/
│   │   │   ├── health.py          # GET /api/health
│   │   │   ├── upload.py          # POST /api/upload
│   │   │   ├── chat.py            # POST /api/chat, DELETE /api/chat/{id}
│   │   │   └── documents.py       # GET/DELETE /api/documents
│   │   ├── services/
│   │   │   ├── pdf_service.py         # Load + chunk PDFs
│   │   │   ├── vectorstore_service.py # Chroma + embeddings + registry
│   │   │   └── rag_service.py         # History-aware RAG chain
│   │   └── utils/
│   │       ├── logger.py          # Central logging
│   │       ├── exceptions.py      # Domain exceptions
│   │       └── file_utils.py      # Validation, hashing, safe streaming
│   ├── tests/                     # Unit tests (no API key required)
│   ├── requirements.txt
│   ├── Dockerfile
│   └── .env.example
├── frontend/
│   ├── streamlit_app.py           # Chat UI + upload sidebar
│   ├── .streamlit/config.toml     # Theme
│   ├── requirements.txt
│   └── Dockerfile
├── data/                          # Uploaded PDFs (runtime, git-ignored)
├── chroma_db/                     # Persistent vector store (runtime)
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## 🚀 Quick start (local, no Docker)

### 0. Prerequisites
- Python 3.11+
- An OpenAI API key

### 1. Clone & configure
```bash
git clone <your-repo-url> pdf-chatbot
cd pdf-chatbot

# Backend env
cp backend/.env.example backend/.env
#   then edit backend/.env and set OPENAI_API_KEY=sk-...
```

### 2. Run the backend
```bash
cd backend
python -m venv .venv

# Windows (PowerShell)
.venv\Scripts\Activate.ps1
# macOS / Linux
# source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
Backend is now at **http://localhost:8000** — interactive docs at
**http://localhost:8000/docs**.

### 3. Run the frontend (new terminal)
```bash
cd frontend
python -m venv .venv
# activate as above
pip install -r requirements.txt
streamlit run streamlit_app.py
```
Open **http://localhost:8501**, upload PDFs in the sidebar, and start chatting.

> The frontend talks to the backend at `http://localhost:8000` by default.
> Override with the `BACKEND_URL` environment variable.

---

## 🐳 Docker deployment

The fastest path to a running stack:

```bash
# 1. Provide your key for compose
cp .env.example .env          # then edit .env -> OPENAI_API_KEY=sk-...

# 2. Build & launch both services
docker compose up --build
```

- Frontend → **http://localhost:8501**
- Backend  → **http://localhost:8000/docs**

Embeddings and uploaded PDFs persist in named Docker volumes
(`chroma_data`, `pdf_data`) across restarts. Stop with `docker compose down`
(add `-v` to also wipe the volumes).

---

## 🔌 API reference

| Method | Path | Description |
|--------|------|-------------|
| `GET`  | `/api/health` | Service status + indexed-vector count |
| `POST` | `/api/upload` | Upload & ingest one or more PDFs (`multipart/form-data`, field `files`) |
| `POST` | `/api/chat` | Ask a question (`{"question": "...", "session_id": "..."}`) |
| `DELETE` | `/api/chat/{session_id}` | Clear a conversation's memory |
| `GET`  | `/api/documents` | List indexed documents |
| `DELETE` | `/api/documents` | Reset the knowledge base |

Example chat request:
```bash
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"question":"What is the refund policy?","session_id":"demo"}'
```

Example response:
```json
{
  "answer": "Refunds are available within 30 days of purchase...",
  "citations": [
    {"source": "policy.pdf", "page": 4, "snippet": "Refunds are available...", "score": null}
  ],
  "session_id": "demo"
}
```

---

## 🖼️ Example screenshots

> Add your own screenshots to a `docs/` folder and reference them here, e.g.:

```
docs/
├── screenshot-chat.png      # Chat conversation with citations expanded
└── screenshot-upload.png    # Sidebar with multiple PDFs processed
```

```markdown
![Chat UI](docs/screenshot-chat.png)
![Upload sidebar](docs/screenshot-upload.png)
```

---

## 🧪 Tests

```bash
cd backend
pip install pytest
pytest
```
The included tests cover filename sanitisation, upload validation and settings
parsing — none require an OpenAI key or network access.

---

# 🧠 How it all works

## How RAG (Retrieval-Augmented Generation) works
A plain LLM only knows what it was trained on and will *hallucinate* about your
private documents. RAG fixes this by splitting the problem into **retrieve →
augment → generate**:

1. **Ingest (offline):** PDFs are split into small chunks, each chunk is turned
   into an embedding vector, and the vectors are stored in a vector database.
2. **Retrieve (per question):** the user's question is embedded with the *same*
   model, and the database returns the `top_k` most similar chunks.
3. **Augment:** those chunks are injected into the LLM prompt as **context**.
4. **Generate:** the LLM answers using *only* that context, so answers are
   grounded, current, and citable.

This app additionally makes the retriever **history-aware**: a follow-up like
"and what about refunds?" is first rewritten into a standalone question using
the chat history before retrieval, so memory and retrieval work together.

## How embeddings work
An **embedding** maps a piece of text to a high-dimensional vector (e.g. 1536
dims for `text-embedding-3-small`) such that *semantically similar* text lands
*near* in vector space. "car" and "automobile" end up close; "car" and "banana"
end up far apart. Similarity is measured with cosine/L2 distance. Because the
question and the chunks share the same vector space, retrieval becomes a nearest
-neighbour search — meaning is matched, not just keywords.

## How ChromaDB works
ChromaDB is an open-source **vector database**. It stores each chunk's vector
alongside its raw text and metadata (here: `source` filename + `page`). On a
query it performs an **Approximate Nearest Neighbour (ANN)** search to return
the closest vectors fast, even across millions of chunks. We run it in
**persistent mode** (`persist_directory=./chroma_db`), so embeddings survive
restarts and don't need to be recomputed (saving time and API cost).

## How retrieval works (in this codebase)
1. `VectorStoreService.as_retriever()` builds a similarity retriever with
   `k = TOP_K` (default 4).
2. `create_history_aware_retriever` rewrites the question using chat history.
3. `create_stuff_documents_chain` stuffs the retrieved chunks into the QA prompt.
4. `create_retrieval_chain` ties them together and returns both the `answer` and
   the `context` documents — we turn that context into the **citations** you see
   in the UI.
5. The prompt enforces: *"answer only from context; otherwise say
   'I could not find this information in the uploaded documents.'"*

---

# 📈 How to scale the application

The included design is single-node and great for demos and small teams. To scale:

**Stateless API tier.** Run multiple FastAPI workers/replicas behind a load
balancer (`uvicorn --workers N` or k8s Deployment). Keep the API stateless.

**Externalise chat memory.** In-process memory (current default) doesn't survive
across replicas. Swap `ChatMessageHistory` for `RedisChatMessageHistory` so any
worker can serve any session.

**Use a managed/distributed vector DB.** Embedded Chroma is perfect locally; for
scale move to **Chroma in client/server mode**, or a managed store
(Pinecone, Weaviate, Qdrant, pgvector/Postgres, Milvus). This decouples storage
from compute and enables horizontal scaling + backups.

**Offload ingestion.** Large-PDF parsing/embedding should run on a **background
worker queue** (Celery / RQ / Arq + Redis, or cloud queues). The API just
accepts the file and returns a job id; the UI polls for status.

**Cache aggressively.** Cache embeddings by content hash (already deduped here),
cache frequent query results, and reuse HTTP connections (the frontend already
pools a `requests.Session`).

**Control cost & latency.** Batch embeddings, pick the smallest model that meets
quality (`text-embedding-3-small`, `gpt-4o-mini`), set token/`top_k` budgets,
and add rate limiting (e.g. `slowapi`) + per-tenant quotas.

**Observability.** Add structured JSON logs, request tracing (OpenTelemetry),
metrics (Prometheus/Grafana), and an LLM eval/observability tool (LangSmith,
Langfuse) to track answer quality and retrieval hit-rate.

---

# 🔭 Future improvements

- **Streaming responses** (token-by-token) via Server-Sent Events for a faster
  feel.
- **Hybrid search** (BM25 keyword + vector) and a **re-ranker** (e.g. Cohere
  Rerank / cross-encoder) for higher answer precision.
- **OCR fallback** (Tesseract / Unstructured) for scanned/image PDFs.
- **Per-page click-through** that opens the cited PDF at the exact page.
- **Authentication & multi-tenancy** (JWT + per-user collections).
- **More formats**: DOCX, PPTX, HTML, Markdown, web URLs.
- **Evaluation harness** (RAGAS) to measure faithfulness & relevance in CI.
- **Configurable models / BYO key** per user from the UI.

---

# 🤖 MCP (Model Context Protocol) integration ideas

MCP lets the assistant call standardized external **tools/resources** through a
common protocol — turning this from a closed RAG box into an extensible agent:

- **Expose this RAG as an MCP server.** Publish `search_documents`,
  `ask_pdf`, and `list_documents` as MCP tools so *any* MCP-compatible client
  (IDEs, desktop assistants, other agents) can query your document corpus.
- **Consume MCP tools inside answers.** Let the chatbot enrich PDF answers with
  live data via MCP servers — e.g. a **web-search** server for recency, a
  **database/SQL** server for live metrics, a **Jira/Confluence** server for
  internal context, or a **filesystem** server for local docs.
- **Resource subscriptions.** Use MCP resources to auto-reindex when a watched
  folder / SharePoint / S3 bucket changes.
- **Standardised auth & governance.** MCP gives one consistent place to manage
  tool permissions and audit which sources an answer touched.

---

# 👥 Multi-agent enhancement ideas

Replace the single chain with a small crew of specialised agents (LangGraph /
CrewAI / AutoGen):

- **Router agent** — classifies the query and decides: answer from PDFs, do web
  search, run a calculation, or ask a clarifying question.
- **Retriever/Researcher agent** — performs hybrid retrieval, re-ranks, and
  gathers the best evidence (optionally across multiple stores).
- **Answer/Writer agent** — synthesises a grounded, well-structured answer with
  citations.
- **Verifier/Critic agent** — checks the answer against the retrieved context
  for faithfulness and flags/repairs hallucinations before returning.
- **Summarizer agent** — produces document-level summaries and "what changed"
  digests for large corpora.

A **LangGraph** state machine coordinates them with explicit retries, tool use,
and guardrails — improving accuracy on complex, multi-hop questions.

---

# 🏢 Enterprise production architecture

```
                         ┌──────────────────────────┐
        Users ──HTTPS──▶ │   CDN / WAF / API Gateway │  (auth, rate limit, TLS)
                         └────────────┬─────────────┘
                                      │
                   ┌──────────────────┴───────────────────┐
                   │      FastAPI (stateless, N replicas)  │  ◀── autoscaled (k8s/ECS)
                   └───┬─────────────┬──────────────┬──────┘
                       │             │              │
            ┌──────────▼──┐  ┌───────▼───────┐  ┌───▼────────────┐
            │ Redis       │  │ Vector DB      │  │ Object storage │
            │ (sessions,  │  │ (Qdrant/Milvus │  │ (S3/GCS for    │
            │  cache,     │  │  /pgvector,    │  │  raw PDFs)     │
            │  queues)    │  │  replicated)   │  └────────────────┘
            └──────┬──────┘  └────────────────┘
                   │
          ┌────────▼─────────┐        ┌───────────────────────────┐
          │ Ingestion workers │ ─────▶│ LLM / Embeddings provider │
          │ (Celery/Arq)      │        │ (OpenAI / Azure OpenAI /  │
          │ parse→chunk→embed │        │  self-hosted)             │
          └───────────────────┘        └───────────────────────────┘

Cross-cutting: SSO/RBAC · secrets manager (Vault/KMS) · PII redaction ·
audit logging · OpenTelemetry tracing · Prometheus/Grafana · LangSmith/Langfuse
evals · CI/CD · IaC (Terraform) · blue-green deploys.
```

**Key enterprise concerns addressed:**
- **Security:** SSO + RBAC, per-tenant data isolation, secrets in a vault, input
  validation & file-size limits (already implemented), virus scanning on upload,
  PII detection/redaction, encryption in transit and at rest.
- **Reliability:** stateless API + autoscaling, health checks (implemented),
  queue-based ingestion with retries, vector-DB replication & backups.
- **Governance & quality:** full audit trail of sources per answer, prompt &
  model versioning, automated eval gates (faithfulness/groundedness) in CI,
  human feedback loop.
- **Cost control:** embedding cache + dedup (implemented), model tiering,
  token/`top_k` budgets, per-tenant quotas and usage metering.

---

## ⚙️ Configuration reference

All settings are read from the environment / `.env` (see `backend/.env.example`):

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | — | **Required.** OpenAI API key |
| `EMBEDDING_MODEL` | `text-embedding-3-small` | Embedding model |
| `CHAT_MODEL` | `gpt-4o-mini` | Chat/answering model |
| `TEMPERATURE` | `0.0` | LLM temperature |
| `CHUNK_SIZE` | `1000` | Characters per chunk |
| `CHUNK_OVERLAP` | `200` | Overlap between chunks |
| `TOP_K` | `4` | Chunks retrieved per query |
| `CHROMA_DIR` | `./chroma_db` | Vector store path |
| `DATA_DIR` | `./data` | Uploaded-PDF path |
| `MAX_FILE_SIZE_MB` | `25` | Upload size limit |
| `ALLOWED_EXTENSIONS` | `pdf` | Permitted upload types |
| `CORS_ORIGINS` | `*` | Allowed origins (tighten in prod!) |
| `LOG_LEVEL` | `INFO` | Logging verbosity |

---

## 🔐 Security notes
- **API keys** live only in `.env` (git-ignored) — never in code or the client.
- **Uploads** are validated by extension, sanitised against path traversal, and
  **size-capped while streaming** so oversized files can't exhaust memory.
- **Duplicate detection** via SHA-256 avoids re-embedding identical content.
- For production, **restrict `CORS_ORIGINS`**, put the API behind auth + a rate
  limiter, and run the containers as the provided **non-root** user (already
  configured in the Dockerfiles).

---

## 📝 License
MIT — use freely. Replace with your organisation's license as needed.
