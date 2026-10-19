# Traditional RAG (baseline)

This is the **original / traditional RAG** project: a FastAPI help-desk chatbot that loads local PDFs and TXT files, retrieves chunks, and generates answers with a Groq LLM.

Use this repo as the **baseline**. The upgraded codebase (**RAG Up**) is a separate project. Keep the two READMEs side by side so the stacks stay easy to tell apart.

> **Repository:** https://github.com/omalmaleesha/HelpDesk-RAG-Chatbot

![System Architecture](images/diagram.png)

Swagger UI: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

---

## Traditional RAG vs RAG Up

| | **This repo — Traditional RAG** | **RAG Up (upgraded project)** |
|---|---|---|
| Role | Baseline help-desk RAG | Next-generation RAG (separate repo) |
| Ingest | Local `storage/` PDFs and TXT only | Typically broader sources, loaders, or pipelines |
| Chunking | Fixed sliding window (size 500, overlap 100) | Typically semantic / structure-aware chunking |
| Retrieval | Hybrid: Chroma dense vectors + BM25, then cross-encoder rerank | Typically extra stages (rewrite, multi-query, agents, graphs, etc.) |
| Generation | One Groq chat completion on the top reranked chunks | Typically richer orchestration |
| Quality loop | Embedding similarity check; escalate to a human UI | Typically automated eval / agent loops |
| Cache | In-memory cosine semantic cache | Typically persistent or shared cache |
| UI | Next.js `human-agent` (docs, query, chat, escalations) | Its own frontend / agent surfaces |

**What “traditional” means here:** load documents → split → embed → store → retrieve → (optional rerank) → stuff context into a prompt → one LLM answer. Extra pieces in this repo (hybrid search, rerank, cache, human fallback, timing reports) still sit on that classic retrieve-then-generate loop.

---

## What this project does

1. **Load** `.pdf` / `.txt` from `storage/`
2. **Chunk** with a character sliding window
3. **Embed** with HuggingFace `sentence-transformers/all-MiniLM-L6-v2`
4. **Persist** vectors in on-disk Chroma (`chroma_db/`)
5. **Index** the same texts with BM25
6. On query: **semantic cache** → **hybrid retrieve** (vector + BM25) → **cross-encoder rerank** (top 3) → **Groq LLM** → **similarity verification** → **human escalation** if needed → **cache write** and a **performance report**

---

## Tech stack

| Layer | Choice |
|---|---|
| API | FastAPI |
| Vector store | ChromaDB + LangChain-Chroma |
| Embeddings | `sentence-transformers/all-MiniLM-L6-v2` |
| Sparse retrieval | `rank-bm25` |
| Reranker | `cross-encoder/ms-marco-MiniLM-L-6-v2` |
| LLM | Groq OpenAI-compatible API (`openai/gpt-oss-20b`) |
| Frontend | Next.js 16 (`human-agent/`) |
| Python | 3.12+, `uv` / `pyproject.toml` |

---

## Project layout

```
RAG/
├── app/
│   ├── main.py                 # FastAPI app, CORS, routers
│   ├── api/route.py            # /documents/load, /documents/verify, /query
│   ├── api/agent.py            # /human-assist (simple demo queue)
│   ├── core/                   # load, split, embed, BM25, rerank, LLM, cache
│   ├── db/chromaDB.py          # persistent Chroma client
│   ├── agents/human_agent.py   # POST/poll Next.js escalations
│   ├── utils/                  # answer verification + performance report
│   └── metrics/                # generated performance_report.txt
├── human-agent/                # Next.js UI (documents, query, chat, history)
├── storage/                    # Put PDFs/TXT here
├── chroma_db/                  # Created at runtime
└── images/diagram.png
```

---

## Prerequisites

- Python 3.12+
- Node.js 18+ (for the UI)
- Groq API key as `GROQ_API_KEY`
- Documents in `storage/` (`.pdf` or `.txt`)

---

## Setup (Windows PowerShell)

From the repo root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1

pip install --upgrade pip
pip install -e .

# or, if you use uv:
# uv sync

setx GROQ_API_KEY "<your_groq_api_key>"
```

`setx` applies after you open a new terminal. For the current session:

```powershell
$env:GROQ_API_KEY = "<your_groq_api_key>"
```

---

## Run locally

### 1. API

Run from the **repo root** so the `app` package imports correctly:

```powershell
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload
```

- Health: [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)
- Docs: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

### 2. Human-agent UI (optional)

```powershell
cd human-agent
npm install
npm run dev
```

UI: [http://localhost:3000](http://localhost:3000)

Set `NEXT_PUBLIC_RAG_BASE_URL` if FastAPI is not at `http://127.0.0.1:8000`.  
Set `HUMAN_AGENT_BASE_URL` on the API (default `http://localhost:3000`) for escalations.

| Page | Purpose |
|---|---|
| Documents | `GET /documents/load` and `/documents/verify` |
| Query | `GET /query?user_query=...` |
| Chat | Same query endpoint, chat-style UI |
| History | Escalations waiting for a human answer |

---

## API usage

1. **Load documents** — `GET /documents/load`  
   Reads `storage/`, chunks, embeds, writes Chroma, builds BM25.
2. **Verify** — `GET /documents/verify`  
   Document count plus sample texts, vectors, and metadata.
3. **Query** — `GET /query?user_query=your question`  
   Full traditional pipeline plus timings. Writes `app/metrics/performance_report.txt`.

```powershell
curl "http://127.0.0.1:8000/documents/load"
curl "http://127.0.0.1:8000/query?user_query=What%20is%20in%20the%20docs?"
```

If verification similarity is below threshold, the API posts an escalation to the Next.js app and waits for a corrected answer (`app/agents/human_agent.py`).

---

## Data & persistence

| Path | Role |
|---|---|
| `storage/` | Source PDFs / TXT |
| `chroma_db/` | On-disk Chroma vectors |
| Semantic cache | In-memory only (lost on restart) |
| BM25 index | In-memory; rebuilt on load or lazily from Chroma |

The loader currently points at `C:\icet\RAG\storage`. Change `STORAGE_PATH` in `app/core/document_service.py` if the repo lives elsewhere.

---

## Common issues

- `ModuleNotFoundError: No module named 'app'` — start uvicorn from the repo root: `uvicorn app.main:app --reload`
- Missing Groq key — set `GROQ_API_KEY` before starting the server
- Empty retrieval — put files in `storage/` and call `/documents/load` first
- Query hangs on “human agent” — start `human-agent` (`npm run dev`) or the API waits for an escalation reply

---

## Identity for the other README

When you write the **RAG Up** README, treat this project as:

> Traditional RAG: local files, fixed-size chunks, Chroma + BM25 hybrid retrieval, cross-encoder rerank, single Groq generation, cosine verification, optional human fallback.
