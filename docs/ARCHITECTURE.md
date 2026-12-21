# EnerGenie 2.0 — System Architecture

## Overview
EnerGenie separates deterministic engineering/financial calculations from LLM synthesis:
- **Frontend (`frontend/app.py`)**: Streamlit multi-page application communicating with FastAPI over HTTP (`httpx`).
- **Backend (`src/energenie/api/`)**: FastAPI REST API (`main.py`, `routes.py`) and PDF generator (`pdf_report.py`).
- **Specialist Agents (`src/energenie/agents/`)**: `EnergyOrchestrator` coordinates `UsageAnalyzerAgent`, `SolarSizingAgent`, `FinanceROIAgent`, and `CarbonImpactAgent`.
- **Calculators (`src/energenie/calculators/`)**: Pure deterministic Python functions (`usage_calc.py`, `solar_calc.py`, `finance_calc.py`, `carbon_calc.py`).
- **AI & RAG (`src/energenie/llm/`, `src/energenie/rag/`)**: `EnergyAdvisorService` (`advisor.py`) combines orchestrator outputs with ChromaDB policy retrieval (`PolicyRetriever`) and `GeminiClient` (with `MockGraniteClient` fallback).
- **Persistence (`src/energenie/db/repository.py`)**: SQLite database storing facility profiles and full audit records.

## Data Flows
1. **Bill Extraction**: `POST /api/v1/bills/extract` -> `pypdf` (`pdf_parser.py`) -> regex/field parser (`bill_extractor.py`).
2. **4-Agent Analysis**: `POST /api/v1/bills/analyze` -> `EnergyAdvisorService.generate_advisory()` -> `EnergyOrchestrator.run()` -> `PolicyRetriever.retrieve()` -> `GeminiClient.generate()` -> `AuditRepository.save_audit()`.
3. **Solar What-If**: `POST /api/v1/solar/what-if` loads saved audit + linked facility rooftop area (or optional override) and recomputes solar, finance, and carbon metrics.
4. **AI Advisor Q&A**: `POST /api/v1/chat` loads saved audit context, retrieves top-3 policies, and answers via `GeminiClient` (or deterministic offline fallback).
5. **PDF Report**: `GET /api/v1/reports/{audit_id}/pdf` renders a multi-page `fpdf2` PDF from the saved audit record.
