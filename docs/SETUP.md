# EnerGenie 2.0 — Windows Setup Guide

## 1. Virtual Environment & Dependencies
From `D:\EnerGenie` in Windows PowerShell:
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
```

## 2. Environment Configuration
Copy `.env.example` to `.env`:
```powershell
Copy-Item .env.example .env
```
Configure `GEMINI_API_KEY` securely using hidden input (never commit `.env`):
```powershell
.\scripts\configure_gemini.ps1
```
Default model in `.env.example`:
```ini
GEMINI_API_KEY=
GEMINI_MODEL_ID=gemini-3.5-flash-lite
```

## 3. Running Backend & Frontend
Start the FastAPI backend (port `8000`):
```powershell
.\.venv\Scripts\python.exe -m uvicorn energenie.api.main:app --host 127.0.0.1 --port 8000
```
In a second PowerShell terminal, start the Streamlit frontend (port `8501`):
```powershell
.\.venv\Scripts\streamlit.exe run frontend\app.py --server.port 8501
```
