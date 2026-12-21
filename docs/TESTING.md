# EnerGenie 2.0 — Testing Guide

## Test Suite Structure
- `tests/unit/`: Config, bill ingestion, agents/orchestrator, LLM & RAG (`test_llm_and_rag.py`).
- `tests/accuracy/`: Deterministic calculator accuracy, adversarial scenarios, and validation framework.
- `tests/integration/`: API routes, facilities & history, Solar Intelligence, Finance & ROI, Carbon Impact, tariff forwarding, and AI Advisor / PDF reports.

## Running Tests
Run Python syntax compilation:
```powershell
.\.venv\Scripts\python.exe -m py_compile src\energenie\api\routes.py frontend\app.py
```
Run the complete `pytest` suite:
```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## Latest Verification
- **65 passed, 0 failed** across all unit, accuracy, and integration suites.
