# EnerGenie 2.0 — Technology Stack

| Layer | Technology / Library | Purpose |
| :--- | :--- | :--- |
| **Language** | Python 3.11 | Core runtime |
| **API Framework** | FastAPI, Uvicorn | REST endpoints, OpenAPI docs, ASGI server |
| **Validation & Config** | Pydantic v2, `pydantic-settings` | Request/response schemas and `.env` loading |
| **Frontend** | Streamlit, Pandas, `httpx` | Interactive dashboard and backend HTTP client |
| **LLM** | Google GenAI SDK (`google-genai`) | Live `gemini-3.5-flash-lite` advisory synthesis |
| **Vector Store / RAG** | ChromaDB (`chromadb`) | Verified government policy indexing and retrieval |
| **PDF Processing** | `pypdf`, `fpdf2` | Electricity bill text extraction and PDF report generation |
| **Database** | SQLite (`sqlite3`) | Local persistence for facilities and energy audits |
| **Testing** | `pytest` | Unit, accuracy, and integration test suite |
