# EnerGenie — Complete Technical Architecture Proposal (Revised)

**Project:** EnerGenie (Agentic AI Energy Advisor for Small and Medium Industries)  
**Hackathon:** IBM Innovision AP 2026  
**Status:** Revised Proposal (Awaiting Explicit Approval — No Application Code Written Yet)

---

## 0. Workspace Inspection Findings

- **Current State:** `d:\EnerGenie` is currently **empty** (0 files, 0 subdirectories).
- **Assessment:** Because this is a greenfield workspace, we have a clean slate to establish a modular, maintainable, and testable structure from day one.
- **Improvement Needed:** We should adopt a clear separation between:
  - `src/energenie/` (core backend, deterministic calculation engines, RAG, Granite client, and multi-agent orchestrator),
  - `frontend/` (Streamlit UI),
  - `data/` (genuine government policy documents, sample bills, and local ChromaDB/SQLite storage),
  - `tests/` (unit, integration, invalid-input, and calculation accuracy tests), and
  - `docs/` (architecture, API specs, and setup guides).

---

## 1. Complete System Architecture

EnerGenie follows a **Modular Layered + Multi-Agent Architecture** with a strict **separation between deterministic numerical calculations and LLM-based AI reasoning**:

1. **Presentation Layer (Frontend):** **Streamlit** web application for uploading electricity bills, entering facility parameters, viewing interactive savings/ROI/carbon charts, and reviewing cited recommendations.
2. **API / Application Service Layer (Backend):** **FastAPI** REST service handling request validation, file ingestion, session state, and orchestrating workflows.
3. **Deterministic Calculation Engine:** Pure **Python** + **Pandas** modules (with `pydantic` schemas) for bill/usage diagnostics, solar sizing, financial ROI/payback, and carbon impact math. **LLMs never perform raw arithmetic.**
4. **Multi-Agent Orchestration Layer:** A central **Orchestrator** (using **LangChain** + structured Pydantic outputs) coordinates four specialist AI agents:
   - **Usage Analyzer Agent**
   - **Solar Sizing Agent**
   - **Finance & ROI Agent**
   - **Carbon Impact Agent**
5. **RAG & Knowledge Layer:** **ChromaDB** + **LangChain** document loaders/retrievers + sentence-transformer embeddings indexing **genuine government documents** (e.g., MNRE, BEE, CEA, state DISCOM/SERC tariff & solar policies), returning **traceable policy metadata** (document name, official source URL, publication/update date, eligibility conditions, and relevant extracted information).
6. **LLM Gateway (IBM Granite):** Dedicated adapter for IBM watsonx.ai (`ibm/granite-*` models) with strict schema validation, retry/timeout handling, and a **mock/offline fallback interface** for local testing when IBM API credentials are not present.
7. **Persistence Layer:** **SQLite** (for audit history, bill records, and generated reports) + local filesystem/ChromaDB persistence.

---

## 2. Recommended Folder and Module Structure

```text
EnerGenie/
├── docs/
│   └── ARCHITECTURE.md              # System architecture & design decisions
├── data/
│   ├── knowledge_base/              # Genuine government PDFs/docs (MNRE, BEE, CEA, SERC)
│   ├── sample_bills/                # Anonymized sample SME electricity bills for testing
│   └── vector_store/                # Persisted ChromaDB collection (gitignored)
├── src/
│   └── energenie/
│       ├── __init__.py
│       ├── config/
│       │   ├── __init__.py
│       │   └── settings.py          # Pydantic BaseSettings (env vars, paths, model IDs)
│       ├── models/
│       │   ├── __init__.py
│       │   ├── bill.py              # Pydantic schemas for parsed bill data
│       │   ├── calculations.py      # Schemas for usage, solar, finance, carbon outputs
│       │   └── recommendation.py    # Schemas for agent outputs & policy citations
│       ├── ingestion/
│       │   ├── __init__.py
│       │   ├── pdf_parser.py        # PDF/text extraction (pypdf / pdfplumber)
│       │   └── bill_extractor.py    # Regex + structured field extraction & validation
│       ├── calculators/
│       │   ├── __init__.py
│       │   ├── usage_calc.py        # Usage, load factor, PF penalty & tariff math (Pandas)
│       │   ├── solar_calc.py        # Solar capacity (kW), generation, area & cost math
│       │   ├── finance_calc.py      # Investment, monthly/annual savings, payback math
│       │   └── carbon_calc.py       # Baseline & avoided CO2e using official emission factors
│       ├── rag/
│       │   ├── __init__.py
│       │   ├── loader.py            # Government doc chunking with mandatory metadata
│       │   ├── vector_store.py      # ChromaDB indexing & similarity search
│       │   └── retriever.py         # LangChain retriever + policy citation formatting
│       ├── llm/
│       │   ├── __init__.py
│       │   ├── base.py              # Abstract LLMClient interface
│       │   └── granite_client.py    # IBM watsonx.ai Granite implementation + Mock client
│       ├── agents/
│       │   ├── __init__.py
│       │   ├── orchestrator.py      # Central orchestrator coordinating all 4 agents
│       │   ├── usage_analyzer.py    # Agent 1: Usage Analyzer Agent
│       │   ├── solar_sizing.py      # Agent 2: Solar Sizing Agent
│       │   ├── finance_roi.py       # Agent 3: Finance & ROI Agent
│       │   └── carbon_impact.py     # Agent 4: Carbon Impact Agent
│       ├── db/
│       │   ├── __init__.py
│       │   └── repository.py        # SQLite CRUD for bills, audits, and reports
│       └── api/
│           ├── __init__.py
│           ├── main.py              # FastAPI app entrypoint
│           └── routes.py            # REST endpoints (/health, /bills/analyze, /chat)
├── frontend/
│   ├── app.py                       # Streamlit main UI
│   └── components/                  # Reusable UI widgets (upload, charts, citations)
├── tests/
│   ├── unit/                        # Unit tests (parsers, RAG, agents)
│   ├── accuracy/                    # Calculation accuracy tests against verified benchmarks
│   ├── validation/                  # Invalid-input & edge-case tests
│   └── integration/                 # End-to-end API & workflow tests
├── .env.example                     # Template for required environment variables
├── .gitignore
├── pyproject.toml                   # Dependencies, pytest config, ruff/black settings
└── README.md
```

---

## 3. Frontend-Backend Interaction

- **Technology:** **Streamlit** (Frontend) + **FastAPI** (Backend) communicating over HTTP/JSON.
  - *Why needed:* Streamlit enables rapid, clean, data-rich dashboards (file uploaders, metric cards, Pandas-backed tables, Plotly/Altair charts, expandable policy citation panels). FastAPI decouples business logic, enforces Pydantic request/response contracts, and allows independent API testing.
- **Interaction Flow:**
  1. User uploads a bill (PDF/CSV) or enters manual bill metrics and facility details in Streamlit.
  2. Streamlit sends `POST /api/v1/bills/analyze` to FastAPI.
  3. FastAPI validates input, runs the deterministic calculators + central multi-agent orchestrator, and returns a structured JSON response containing:
     - Parsed bill metrics,
     - Deterministic usage, solar, financial, and carbon calculations,
     - Structured insights from all four specialist agents,
     - Traceable government policy citations.
  4. Streamlit renders the dashboard and stores `audit_id` in `st.session_state` for follow-up Q&A via `POST /api/v1/chat`.

---

## 4. Electricity Bill Processing Workflow

1. **Upload & Validation:** Accept PDF (and CSV/JSON for structured testing). Validate file size, MIME type, and non-empty content.
2. **Text Extraction:** Use `pdfplumber` / `pypdf` to extract raw text and tables from the bill.
3. **Structured Field Extraction:** Extract key fields using deterministic regex/table rules:
   - Consumer ID, Billing Period, DISCOM / State, Tariff Category (e.g., HT/LT Industrial),
   - Total Units Consumed (kWh), Recorded Maximum Demand (kVA), Contract Demand (kVA),
   - Power Factor (PF), Fixed/Demand Charges, Energy Charges, PF Penalty/Rebate, Taxes/Duties, Total Amount.
4. **Schema Validation:** Validate extracted fields against `BillData` (Pydantic). Reject or flag invalid values (e.g., `PF > 1.0`, `PF < 0`, negative `kWh`, missing required fields).
5. **Deterministic Diagnostics:** Pass `BillData` to `usage_calc.py` (using Python + Pandas) to compute effective cost/kWh, demand charge ratio, PF penalty/rebate, and load factor.

---

## 5. Four Specialist AI Agent Responsibilities & Orchestration

A **Central Orchestrator (`orchestrator.py`)** coordinates all four specialist agents and combines their structured Pydantic outputs into a unified advisory report. Each agent receives **pre-computed deterministic numbers** and **retrieved RAG policy context**:

1. **Usage Analyzer Agent (`usage_analyzer.py`)**
   - *Responsibilities:* Diagnoses consumption patterns, peak demand/contract demand gaps, power factor penalties, and tariff slab impacts using `usage_calc.py` outputs.
   - *Output:* Structured usage diagnosis, anomaly alerts, and operational load-management recommendations.

2. **Solar Sizing Agent (`solar_sizing.py`)**
   - *Responsibilities:* Explains and contextualizes deterministic solar sizing from `solar_calc.py`, including:
     - **Recommended solar capacity (kW)**
     - **Estimated electricity generation** (monthly/annual kWh)
     - **Rooftop area estimation** (sq. ft. / sq. m.)
     - **Installation cost estimation** (INR)
     - **Solar generation assumptions** (e.g., specific yield kWh/kWp/day, performance ratio, shading/tilt assumptions)

3. **Finance & ROI Agent (`finance_roi.py`)**
   - *Responsibilities:* Translates financial metrics from `finance_calc.py` and retrieved government subsidy policies into an actionable business case, including:
     - **Estimated investment** (gross & net CapEx)
     - **Monthly and annual savings** (INR)
     - **Payback period** (years/months)
     - **Subsidy eligibility** (strictly grounded in retrieved genuine government documents)
     - **Financial assumptions and limitations** (tariff escalation, O&M, degradation, financing exclusions)

4. **Carbon Impact Agent (`carbon_impact.py`)**
   - *Responsibilities:* Presents environmental impact from `carbon_calc.py`, including:
     - **Baseline electricity emissions** (tCO₂e/year)
     - **Estimated emissions avoided** (tCO₂e/year)
     - **Emission factor source** (e.g., CEA CO₂ Baseline Database for the Indian Power Sector, with version/year)
     - **Transparent calculation methodology** (explicit formula: `kWh × Grid Emission Factor = tCO₂e`)

---

## 6. IBM Granite Integration Architecture

- **Technology:** `ibm-watsonx-ai` SDK (integrated via **LangChain** / `LLMClient` adapter) targeting **IBM Granite** models (e.g., `ibm/granite-3-8b-instruct`).
- **Architecture:**
  - Abstract `LLMClient` in `src/energenie/llm/base.py`.
  - `GraniteClient` in `src/energenie/llm/granite_client.py` reading `WATSONX_API_KEY`, `WATSONX_PROJECT_ID`, and `WATSONX_URL` from `settings.py`.
  - **No-Assumed-Access Safeguard:** Live IBM API access is **not** assumed. A `MockGraniteClient` is provided for unit/integration tests and offline verification, and missing credentials raise clear configuration errors.

---

## 7. RAG Pipeline and Vector Database Design

- **Vector Database & Framework:** **ChromaDB** (persisted in `data/vector_store/`) + **LangChain** document loaders/retrievers + `sentence-transformers` (`all-MiniLM-L6-v2`).
- **Genuine Government Documents Only:** Only verified, official government documents (e.g., MNRE, BEE, CEA, state SERC/DISCOM orders) are indexed. **Policy information is never fabricated.**
- **Mandatory Policy Metadata:** Every chunk and every retrieved policy result must include:
  1. `document_name`
  2. `official_source_url`
  3. `publication_or_update_date`
  4. `eligibility_conditions`
  5. `relevant_extracted_information`

---

## 8. Data Flow Between All Components

```text
[User / Streamlit UI]
        │  (1) Upload Bill PDF + Facility Info
        ▼
[FastAPI Backend (/bills/analyze)]
        │  (2) Extract & Validate
        ▼
[Ingestion: pdf_parser + bill_extractor] ──► BillData (Pydantic)
        │
        ├──────────────────────────────────────┐
        ▼ (3) Deterministic Math (Python/Pandas) ▼ (4) Policy Search (LangChain + ChromaDB)
[Calculators: usage, solar, finance, carbon]   [RAG Retriever (Genuine Govt Docs)]
        │  (Exact numbers)                     │  (Traceable policy metadata)
        └──────────────────┬───────────────────┘
                           ▼ (5) Central Orchestrator
                [Agent Orchestrator (LangChain)]
                 ├── Usage Analyzer Agent   ──► [IBM Granite Client]
                 ├── Solar Sizing Agent     ──► [IBM Granite Client]
                 ├── Finance & ROI Agent    ──► [IBM Granite Client]
                 └── Carbon Impact Agent    ──► [IBM Granite Client]
                           │ (6) Combined Structured Report + Citations
                           ▼
                [SQLite Repository] (Persist audit)
                           │
                           ▼ (7) JSON Response
                [Streamlit Dashboard] (Charts, Metrics, Policy Citations)
```

---

## 9. Database Requirements

- **Technology:** **SQLite** (built-in `sqlite3` / `SQLAlchemy`).
- **Core Tables:**
  - `bills` (`id`, `consumer_id`, `billing_period`, `raw_json`, `created_at`)
  - `audits` (`id`, `bill_id`, `calculations_json`, `agent_outputs_json`, `citations_json`, `created_at`)

---

## 10. Security and API Key Management

- All credentials (`WATSONX_API_KEY`, `WATSONX_PROJECT_ID`, `WATSONX_URL`) are loaded exclusively from environment variables / `.env` via `pydantic-settings`.
- `.env`, `data/vector_store/`, and `*.db` are in `.gitignore`; only `.env.example` is committed.
- Strict file-type/size validation on uploads, Pydantic validation on all payloads, and sanitized error responses.

---

## 11. Testing Strategy

- **Framework:** `pytest` + `pytest-cov` + `httpx` (FastAPI `TestClient`).
- **Test Categories:**
  1. **Unit Tests (`tests/unit/`):** Bill parser/extractor, RAG metadata preservation, agent orchestration with `MockGraniteClient`.
  2. **Calculation Accuracy Tests (`tests/accuracy/`):** Verify usage, solar sizing, financial payback/ROI, and carbon emission math against hand-calculated benchmarks.
  3. **Invalid-Input Tests (`tests/validation/`):** Test malformed PDFs, negative kWh, `PF > 1.0`, zero/negative rooftop area, and missing required fields.
  4. **Integration Tests (`tests/integration/`):** End-to-end FastAPI route tests (`/health`, `/bills/analyze`, `/chat`).

---

## 12. Deployment Architecture

- **Local / Hackathon Demo:** FastAPI (`uvicorn energenie.api.main:app --reload`) + Streamlit (`streamlit run frontend/app.py`).
- **Containerized:** `Dockerfile` + `docker-compose.yml` (`backend` on port 8000, `frontend` on port 8501) with a shared volume for `data/` and runtime `.env` injection.
