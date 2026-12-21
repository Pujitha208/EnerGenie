# EnerGenie 2.0 — SME Energy Intelligence Platform

EnerGenie 2.0 is an AI-powered Energy Intelligence platform for Small and Medium Enterprises (SMEs). It extracts electricity bill data from PDF/TXT bills, runs four deterministic specialist agents, retrieves verified Indian government solar/energy policies via RAG, synthesizes executive advisories with Google Gemini (with a transparent offline fallback), and generates downloadable PDF reports.

## Problem Statement
SMEs often lack dedicated energy engineers to interpret utility bills, size rooftop solar PV systems within physical roof constraints, evaluate self-consumption vs. grid-export ROI, and navigate government solar policies. EnerGenie automates this workflow with deterministic calculations and grounded AI explanations.

## Key Features
- **Bill PDF/TXT Extraction**: Extracts consumer name, billing period, billing days, units (`kWh`), bill amount (`INR`), tariff rate, and power factor without fabricating missing fields.
- **Four Specialist Agents**:
  1. **Usage Analyzer**: Consumption normalization, effective tariff, and anomaly detection.
  2. **Solar Sizing**: Rooftop PV capacity (`kW`), daily/monthly/annual generation, required rooftop area (`sq. m` / `sq. ft`), and turnkey installation cost.
  3. **Finance & ROI**: CapEx, self-consumption vs. grid-export revenue, O&M, net annual savings, simple payback, and annual ROI%.
  4. **Carbon Impact**: Scope 2 baseline and avoided emissions (`tCO2e` and `kgCO2e`) using CEA v19.0 (`0.716 tCO2/MWh`, FY 2022–23 historical factor).
- **Solar What-If Simulator**: Compare custom capacities, export tariffs, and optional rooftop area constraints.
- **Gemini AI Advisor & Policy RAG**: Grounded executive summaries and Q&A using `google-genai` (`gemini-3.5-flash-lite`) and ChromaDB policy retrieval, with automatic `Offline Mock Mode` fallback.
- **Branded PDF Reports**: Downloadable multi-page PDF reports with Bill Summary, all 4 agent outputs, assumptions, and verified policy citations.

## Technology Stack
- **Backend**: Python 3.11, FastAPI, Uvicorn, Pydantic v2
- **Frontend**: Streamlit, Pandas, httpx
- **AI & RAG**: Google GenAI SDK (`google-genai`), ChromaDB (`chromadb`)
- **PDF & Persistence**: `pypdf`, `fpdf2`, SQLite (`energenie.db`)
- **Testing**: `pytest`

## Quick Start
1. Create and activate a virtual environment, then install dependencies (see [docs/SETUP.md](docs/SETUP.md)).
2. Configure `.env` from `.env.example` (set `GEMINI_API_KEY` via `.\scripts\configure_gemini.ps1`).
3. Start the backend:
   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn energenie.api.main:app --host 127.0.0.1 --port 8000
   ```
4. Start the frontend:
   ```powershell
   .\.venv\Scripts\streamlit.exe run frontend\app.py --server.port 8501
   ```
5. Open `http://localhost:8501`, upload an electricity bill PDF (or enter values manually) in **Bill Analysis**, and click **Run 4-Agent Energy Advisory**.

## Documentation
- [Architecture](docs/ARCHITECTURE.md)
- [Tech Stack](docs/TECH_STACK.md)
- [Setup Guide](docs/SETUP.md)
- [Testing Guide](docs/TESTING.md)
