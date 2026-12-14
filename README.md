# DataPilot AI — RAG-Based Knowledge Assistant

An AI-powered Data Knowledge Assistant built using Retrieval-Augmented Generation (RAG), Python, ChromaDB/Qdrant, the Google Gemini API, FastAPI, and React.

## 1. Overview

DataPilot AI is a question-answering application that retrieves information from both a SQLite database and technical documents, then generates context-aware answers using a large language model.

The project combines SQL querying, document ingestion, data cleaning, document chunking, local embeddings, vector search, and LLM-based answer generation in a modular Python architecture with a FastAPI backend and a React frontend.

## 2. Objectives

- Build an end-to-end RAG pipeline spanning SQL data and documents.
- Implement document ingestion and preprocessing.
- Generate embeddings locally.
- Store and retrieve document vectors using ChromaDB or Qdrant.
- Generate SQL from natural language and execute it safely (read-only).
- Generate answers using the Gemini API.
- Display SQL queries, data results, and source references alongside answers.
- Follow professional software and data engineering practices.

## 3. Key Features

- Document ingestion and text extraction (PDF, DOCX, TXT, MD)
- Data cleaning and validation
- Configurable document chunking (sentence-aware)
- Local embedding generation (Sentence Transformers)
- Persistent vector storage (ChromaDB local or Qdrant Cloud)
- Hybrid search (BM25 + dense) with cross-encoder reranking
- Semantic document retrieval
- Natural-language-to-SQL with read-only enforcement
- Multi-database support (all `.db` files in `data/database/`)
- Combined SQL + document answers
- Incremental indexing with progress tracking
- FastAPI backend with evaluation endpoint
- React + Vite frontend with chat UI
- Source attribution
- Rate limiting for the Gemini free tier
- Structured logging and exception handling

## 4. Architecture

```text
                 DATA INGESTION PIPELINE

Source Documents / SQLite DB(s)
       |
       v
Document Loader / DB Connection
       |
       v
Text Extraction and Cleaning
       |
       v
Data Validation
       |
       v
Document Chunking
       |
       v
Local Embedding Model
       |
       v
Vector Store (ChromaDB / Qdrant)


                QUERY PROCESSING PIPELINE

User Question
       |
       v
React Frontend
       |
       v
FastAPI Backend
       |
       v
Intent Router (SQL / Docs / Both)
       |
       +--> SQL Agent --> SQLite (read-only) --> Result + SQL Query
       |
       +--> Hybrid Retriever --> Vector Store --> Context
       |
       v
Google Gemini API
       |
       v
Generated Answer
       |
       v
Answer, SQL, Data Result, Source References
```

## 5. Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core application development |
| FastAPI | Backend REST API |
| Uvicorn | ASGI server |
| React + Vite | Frontend user interface |
| Pandas | Data handling |
| SQLite | Relational data storage |
| Sentence Transformers | Local embeddings + reranking |
| ChromaDB | Local vector storage |
| Qdrant | Cloud vector storage |
| rank-bm25 | Keyword search (hybrid) |
| Google Gemini API | Answer and SQL generation |
| httpx | Frontend HTTP client |
| Pytest | Automated testing (planned) |
| Git and GitHub | Version control |

## 6. Project Structure

```text
datapilot-ai/
├── backend/
│   └── main.py
├── config/                   # (legacy, moved to src/datapilot/config)
├── data/
│   ├── documents/
│   └── database/
│       └── *.db
├── frontend/
│   ├── src/
│   │   ├── App.jsx
│   │   ├── api.js
│   │   └── styles.css
│   └── package.json
├── src/
│   └── datapilot/
│       ├── config/
│       ├── database/
│       ├── documents/
│       ├── evaluation/
│       ├── llm/
│       ├── orchestration/
│       ├── retrieval/
│       └── utils/
├── scripts/
│   └── evaluate.py
├── vectorstore/
├── requirements.txt
├── pyproject.toml
├── .env.example
├── .gitignore
└── README.md
```

## 7. Installation and Setup

### Prerequisites

- Python 3.10+ (3.12 recommended)
- Node.js 18+ and npm
- Git
- Google Gemini API key
- Internet connection for initial model downloads and API requests

### Clone the repository

```bash
git clone <YOUR_REPOSITORY_URL>
cd datapilot-ai
```

### Create a virtual environment

**Windows:**

```powershell
python -m venv venv
venv\Scripts\activate
```

**Linux/macOS:**

```bash
python3 -m venv venv
source venv/bin/activate
```

### Install Python dependencies

```bash
pip install -r requirements.txt
```

### Install frontend dependencies

```bash
cd frontend
npm install
cd ..
```

## 8. Environment Configuration

Create a `.env` file in the project root (copy from `.env.example`).

```dotenv
GEMINI_API_KEY=your_api_key
GEMINI_MODEL=gemini-3.5-flash-lite
DOCUMENTS_DIR=data/documents
DATABASE_DIR=data/database
VECTORSTORE_DIR=vectorstore
VECTOR_STORE=chroma          # chroma | qdrant
CHUNK_SIZE=800
CHUNK_OVERLAP=150
TOP_K=5
GEMINI_RPM=12
GEMINI_RPD=1200
BACKEND_URL=http://localhost:8000

# Qdrant (optional, for cloud deployment)
QDRANT_URL=
QDRANT_API_KEY=
QDRANT_COLLECTION=datapilot
```

Obtain a Gemini API key from Google AI Studio:

https://aistudio.google.com/

Select a model available to your account and check the applicable free-tier quota.

Never commit your `.env` file or API key to GitHub.

## 9. Running the Application

### Step 1: Add data

- Place your SQLite database(s) at `data/database/` (any `.db` file).
- Place documents (PDF, DOCX, TXT, MD) in `data/documents/`.

### Step 2: Start the backend

```bash
venv\Scripts\activate
uvicorn backend.main:app --reload --port 8000
```

### Step 3: Start the frontend

```bash
cd frontend
npm run dev
```

Open http://localhost:5173 in your browser.

### Step 4: Index documents

Click **🔄 Reindex documents** in the sidebar to build the vector index.

### Step 5: Ask questions

Enter a question related to your data or documents and inspect the generated answer, SQL query, data result, and supporting sources.

## 10. Example Questions

- What was the total sales in 2025?
- Why were sales low in 2025?
- What was the total sales in 2025 and why were they low?
- Which region had the highest revenue?

Actual responses depend on the documents and database available in the index.

## 11. Testing

Automated tests are planned. Recommended:

```bash
pytest -v
```

Unit tests should not require live Gemini API calls. Mock external services where appropriate.

## 12. Evaluation

### 12.1 Regression test suite

The project includes a pytest suite (`tests/`) covering SQL correctness, routing, and retrieval:

```bash
PYTHONPATH=src pytest -v
```

Latest run (8 tests, all passing):

| Test | Result |
|---|---|
| `test_easy_customers_and_orders` | PASS |
| `test_medium_region_net_delivered_sales` | PASS |
| `test_medium_annual_target_aggregation` | PASS |
| `test_hard_top5_customers` | PASS |
| `test_hybrid_retrieval_returns_relevant_docs` | PASS |
| `test_retrieval_source_dedup` | PASS |
| `test_router_decomposes_multi_part` | PASS |
| `test_router_docs_only` | PASS |

### 12.2 SQL regression expected values

- Easy: 40 customers, 339 sales orders in 2025.
- Medium: highest-sales region in 2025 = North (net delivered sales 8,125,942.50).
- Hard (top 5 by net delivered sales 2025):
  1. SummitCare Clinics 2 — 2,404,887.50 (66 units, 9 delivered orders, 0 cancelled)
  2. Eastgate Services — 1,600,780.00 (43 units, 5 delivered, 3 cancelled)
  3. Cedarline Hospitals 2 — 1,586,241.50 (51 units, 6 delivered, 0 cancelled)
  4. Crownstone Textiles 2 — 1,572,070.00 (45 units, 7 delivered, 4 cancelled)
  5. Redwood Engineering — 1,525,356.25 (47 units, 6 delivered, 1 cancelled)

### 12.3 Retrieval evaluation

Available via the built-in harness:

```bash
python scripts/evaluate.py cases.json
```

Or via the backend endpoint `POST /evaluate` with a JSON body of cases (`question` + `relevant_sources`).

Metrics: Recall@k, Precision@k, MRR, nDCG@k.

Retrieval uses hybrid BM25 + dense vector search with cross-encoder reranking and source-level dedup (max 2 chunks per source).

### 12.4 Limitations

- Retrieval quality depends on document quality and embedding configuration.
- Gemini requires internet access and may enforce usage limits.
- Local embedding models consume disk space and computing resources.
- Retrieved context may not always contain sufficient evidence.
- Source references do not guarantee that generated answers are correct.
- SQL generation depends on schema clarity and may require retries.
- Tests run against the real Northstar database; results depend on that data.

## 13. Data Engineering Practices

- Separate raw and processed data.
- Validate records before indexing.
- Detect duplicate documents.
- Use stable document and chunk identifiers.
- Make ingestion repeatable (incremental indexing).
- Preserve source metadata.
- Implement structured logging and exception handling.
- Test individual pipeline components.
- Keep configuration separate from business logic.
- Enforce read-only SQL access for safety.

## 14. Cost and Privacy

The project is designed to minimize costs:

- Local embeddings using Sentence Transformers
- Local persistent vector storage using ChromaDB
- Cloud vector storage via Qdrant free tier
- Gemini API usage within the available free tier
- Rate limiting to respect free-tier quotas

Free-tier quotas and model availability may change. Use public or synthetic documents and review Google's data-use terms before submitting sensitive information.

## 15. Limitations

- Retrieval quality depends on document quality and embedding configuration.
- Gemini requires internet access and may enforce usage limits.
- Local embedding models consume disk space and computing resources.
- Retrieved context may not always contain sufficient evidence.
- Source references do not guarantee that generated answers are correct.
- SQL generation depends on schema clarity and may require retries.

## 16. Future Enhancements

- PDF ingestion and improved extraction
- Incremental document processing
- Advanced retrieval and reranking
- Data quality monitoring dashboard
- Retrieval and answer evaluation reports
- Optional cloud deployment
- Automated test suite

## 17. License

Choose and add an appropriate open-source license before distributing the project.

## Author

DataPilot AI — AI Data Engineering Portfolio Project

Built to explore data engineering, semantic search, SQL, and Retrieval-Augmented Generation.