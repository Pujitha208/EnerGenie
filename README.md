# EnerGenie

**Agentic AI Energy Advisor for Small and Medium Industries**  
*IBM Innovision AP 2026*

## Architecture

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the complete system architecture, module structure, and design decisions.

## Local Setup (Windows)

1. **Create and activate a virtual environment:**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. **Install dependencies (including dev tools):**
   ```powershell
   pip install -e ".[dev]"
   ```

3. **Configure environment variables:**
   ```powershell
   Copy-Item .env.example .env
   ```
   Edit `.env` to add your IBM watsonx.ai credentials when ready (optional for offline/mock testing).

4. **Run tests:**
   ```powershell
   pytest
   ```

5. **Run the FastAPI backend:**
   ```powershell
   uvicorn energenie.api.main:app --reload
   ```

6. **Run the Streamlit frontend (in a separate terminal):**
   ```powershell
   streamlit run frontend/app.py
   ```

## Docker Deployment

1. **Validate compose configuration:**
   ```powershell
   docker compose config
   ```
2. **Build and start backend + frontend:**
   ```powershell
   docker compose up --build -d
   ```
   - Backend API: `http://localhost:8000` (`/health`)
   - Frontend UI: `http://localhost:8501`
   - Persistent SQLite & ChromaDB data are mounted at `./data:/app/data`.

## API Endpoints (v1)

- `GET /health` — Service health check
- `POST /api/v1/facilities` — Create SME facility profile
- `GET /api/v1/facilities` — List all facility profiles
- `GET /api/v1/facilities/{facility_id}` — Get a facility profile
- `PUT /api/v1/facilities/{facility_id}` — Update a facility profile
- `GET /api/v1/facilities/{facility_id}/trends` — Monthly consumption, cost, and power factor trends
- `POST /api/v1/bills/analyze` — Analyze PDF/TXT bill or manual inputs (accepts optional `facility_id`)
- `GET /api/v1/audits` — List historical audits (supports `facility_id`, `start_date`, `end_date`)
- `POST /api/v1/chat` — Follow-up Q&A grounded in audit context & government policy RAG
- `GET /api/v1/reports/{audit_id}/pdf` — Download PDF advisory report
- `POST /api/v1/solar/what-if` — Compare custom solar capacities with rooftop & export tariff checks

## Database Schema (SQLite)

- `facilities`: `id`, `facility_name`, `industry_category`, `state`, `city`, `is_msme_registered`, `sanctioned_load_kw`, `available_rooftop_sqm`, `tariff_category`, `tariff_rate_inr_per_kwh`, `created_at`, `updated_at`
- `audits`: `id`, `facility_id`, `consumer_name`, `bill_json`, `advisory_json`, `created_at`

## Security & Multi-Tenant Readiness

> **Important:** The current EnerGenie deployment is **single-tenant / local** and is **not** ready for public multi-tenant SaaS use without an authentication layer.

- **Cross-Facility Endpoints:** `GET /api/v1/facilities` and `GET /api/v1/audits` (when called without `facility_id`) return records across all stored facilities.
- **Endpoints Requiring Auth Before Public Deployment:** All `/api/v1/facilities*`, `/api/v1/audits*`, `/api/v1/bills/analyze`, `/api/v1/chat`, `/api/v1/reports/*`, and `/api/v1/solar/what-if` endpoints.
- **Future Ownership Enforcement:** Add JWT/OAuth2 user authentication, store `owner_user_id` on `facilities`, and enforce `facility.owner_user_id == current_user.id` on every facility, audit, chat, and PDF query.
