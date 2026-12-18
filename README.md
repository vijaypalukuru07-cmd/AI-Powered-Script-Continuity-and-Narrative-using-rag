# AI-Powered Script Continuity and Narrative Consistency Analysis System Using RAG

A full-stack, RAG-powered episodic script supervision platform that ingests multi-episode screenplays (`.pdf`, `.docx`, `.txt`), segments them into structured scenes, indexes scene embeddings into isolated Qdrant collections using Hugging Face Sentence Transformers and LlamaIndex, and runs multi-dimensional continuity analysis and grounded Q&A using Google Gemini 2.5 Flash.

---

## Key Features

- **Project & Episode Management:** Isolated series workspaces with season/episode tracking and strict per-project Qdrant vector collections.
- **Document Processing & Scene Segmentation:** Extracts text from PDF (PyMuPDF, preserving page numbers), DOCX (python-docx, paragraphs & tables), and TXT files with screenplay slugline parsing (`INT.` / `EXT.`) plus non-destructive fallback segmentation.
- **RAG Pipeline (LlamaIndex + Qdrant + Hugging Face):** Generates dense embeddings (`sentence-transformers/all-MiniLM-L6-v2`), indexes scene metadata, and retrieves semantically related prior scenes with metadata filtering.
- **5-Dimensional Continuity Analysis (Gemini 2.5 Flash):**
  - Character & Relationship / Knowledge / Appearance contradictions
  - Object & Prop continuity errors
  - Timeline & Chronological conflicts
  - Storyline & Plot contradictions
  - Location & Scene inconsistencies
  - Nuance-aware rules distinguishing flashbacks, dreams, plot twists, and dialogue-explained changes from genuine errors.
- **Source Grounding & Structured JSON Validation:** Pydantic schema enforcement with automated JSON repair/retry and strict DB scene ID verification (hallucinated scene IDs are rejected).
- **Interactive Supervisor Workflow & Exports:** Accept/reject/resolve issues, add reviewer comments, chat with the RAG assistant, and export reports to **PDF**, **CSV**, and **JSON**.

---

## Architecture

```text
User
  │
  ▼
Streamlit Frontend (12-page Cinematic UI, Plotly Analytics)
  │  REST API (HTTP / JSON)
  ▼
FastAPI Backend
  ├── Projects, Episodes & Scripts APIs
  ├── Document Processor (PyMuPDF / python-docx / TXT)
  ├── Scene Extractor & Heuristic Tagger
  ├── Hugging Face Embeddings (all-MiniLM-L6-v2)
  ├── Qdrant Vector Store (Per-project collections + LlamaIndex)
  ├── RAG Retrieval Engine & Grounded Chat
  ├── Character Profile Extractor (Gemini 2.5 Flash)
  ├── Continuity Analysis Engine (Gemini 2.5 Flash + Pydantic)
  └── Report Generator (PDF / CSV / JSON)
  │
  ▼
SQLite Database (SQLAlchemy ORM — PostgreSQL-ready)
```

---

## Project Structure

```text
c:\RAG\
├── frontend/
│   ├── app.py
│   ├── components/        # sidebar.py, cards.py
│   ├── pages/             # 12 UI pages (dashboard, projects, upload, scenes, characters, analysis, chatbot, reports, analytics, settings, etc.)
│   ├── styles/            # theme.py (dark cinematic CSS)
│   └── utils/             # api_client.py
├── backend/
│   ├── main.py
│   ├── config.py
│   ├── dependencies.py
│   ├── api/               # REST routers
│   ├── models/            # SQLAlchemy ORM models
│   ├── schemas/           # Pydantic schemas
│   ├── services/          # Document, scene, embedding, Qdrant, RAG, Gemini, analyzer, report modules
│   ├── prompts/           # Injection-hardened Gemini prompt templates
│   ├── database/          # SQLite/PostgreSQL engine & session management
│   └── utils/             # File validation, prompt security, JSON repair
├── sample_scripts/        # Multi-episode demo scripts with intentional errors & explained twists
├── tests/                 # Pytest unit & integration suite
├── uploads/
├── reports/
├── .env.example
├── requirements.txt
└── run.py                 # Single-command backend + frontend launcher
```

---

## Setup & Installation

### 1. Create Virtual Environment & Install Dependencies

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

*(If using `uv`: `uv venv .venv --python 3.11` and `uv pip install -r requirements.txt`.)*

### 2. Environment Configuration

Copy `.env.example` to `.env` and fill in your credentials:

```env
GEMINI_API_KEY=your_google_gemini_api_key_here
GEMINI_MODEL=gemini-2.5-flash

# Use "local" for embedded Qdrant disk persistence, or "http://localhost:6333" for a Qdrant server
QDRANT_URL=local
QDRANT_API_KEY=
QDRANT_LOCAL_PATH=./qdrant_data

# SQLite default; swap to PostgreSQL URL when scaling
DATABASE_URL=sqlite:///./script_continuity.db

EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
```

### 3. Qdrant Configuration

- **Zero-dependency Local Persistence (Default):** Keep `QDRANT_URL=local` in `.env`. Qdrant stores isolated per-project vector collections in `./qdrant_data`.
- **Standalone Qdrant Server (Optional):** Run Qdrant via Docker (`docker run -p 6333:6333 qdrant/qdrant`) and set `QDRANT_URL=http://localhost:6333`.

### 4. Gemini API Configuration

1. Obtain an API key from Google AI Studio.
2. Set `GEMINI_API_KEY=...` in `.env`.
3. Verify on the **Settings** page in the UI (or `GET /api/health`) that `gemini.configured` is `true`.

### 5. Database Configuration (SQLite & PostgreSQL Upgrade)

- By default, `DATABASE_URL=sqlite:///./script_continuity.db` initializes automatically on startup.
- To upgrade to PostgreSQL, install `psycopg2-binary` and set:
  `DATABASE_URL=postgresql+psycopg2://user:password@localhost:5432/script_continuity`

---

## Running the Application

Run both FastAPI and Streamlit with a single command:

```powershell
.\.venv\Scripts\python.exe run.py
```

Default addresses:
- **Streamlit Frontend:** http://localhost:8501
- **FastAPI Backend:** http://localhost:8000
- **Interactive Swagger API Docs:** http://localhost:8000/docs

To run services separately:

```powershell
# Terminal 1 (Backend)
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000

# Terminal 2 (Frontend)
.\.venv\Scripts\python.exe -m streamlit run frontend/app.py --server.port 8501
```

---

## Using the System

1. **Create a Project:** Navigate to **Create Project**, enter a series title, genre, and premise.
2. **Upload Scripts:** Open **Script Upload**, add episodes (e.g., S01E01, S01E02, S01E03), and upload `.pdf`, `.docx`, or `.txt` scripts (sample scripts are provided in `sample_scripts/`).
3. **Explore Scenes:** Use **Scene Explorer** to inspect segmented scenes or test Qdrant semantic search.
4. **Run Continuity Analysis:** Open **Continuity Analysis**, select a single episode or the entire series, configure `Top-K`, and run Gemini 2.5 Flash analysis.
5. **Review & Chat:** Triage issues (`Accept` / `Reject` / `Resolve` + comments), query canon via **RAG Chat Assistant**, and export **PDF / CSV / JSON** reports from **Contradiction Reports**.

---

## Running Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

---

## Troubleshooting

- **`GEMINI_API_KEY is not configured` (HTTP 503):** Add a valid `GEMINI_API_KEY` to `.env` and restart `run.py`. The app deliberately refuses to fabricate Gemini analysis results when no key is available.
- **First-time Embedding Model Download:** On the very first script upload or semantic search, `sentence-transformers/all-MiniLM-L6-v2` (~90 MB) downloads from Hugging Face Hub and caches locally.
- **Qdrant Local Lock Error:** Only one process should access `./qdrant_data` when `QDRANT_URL=local`. Always let the FastAPI backend own Qdrant access (Streamlit communicates exclusively over REST).
