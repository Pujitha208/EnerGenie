"""SQLite repository for persisting SME facility profiles, bills, and advisory audits."""

import json
import re
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from energenie.models.bill import FacilityProfile


class DuplicateFacilityError(ValueError):
    """Raised when a facility with the same name, city, and state already exists."""


_DATE_FORMATS = ("%d-%b-%Y", "%d-%m-%Y", "%Y-%m-%d", "%b-%Y", "%b %Y", "%Y-%m")


def _parse_billing_period_sort_key(billing_period: Optional[str], created_at: str) -> tuple[datetime, str]:
    """Parse billing_period into a chronological sort key, falling back to created_at."""
    if billing_period:
        text = billing_period.strip()
        # Extract start date if range like '01-Nov-2026 to 30-Nov-2026'
        start_part = re.split(r"\s+to\s+|\s*[-–]\s*(?=\d{2}-[A-Za-z]{3}-\d{4}|\d{4}-\d{2}-\d{2})", text, maxsplit=1)[0].strip()
        for fmt in _DATE_FORMATS:
            try:
                return (datetime.strptime(start_part, fmt).replace(tzinfo=timezone.utc), created_at)
            except ValueError:
                continue
    try:
        return (datetime.fromisoformat(created_at), created_at)
    except ValueError:
        return (datetime.min.replace(tzinfo=timezone.utc), created_at)


class AuditRepository:
    """Lightweight SQLite persistence for facilities, bills, and audit reports."""

    def __init__(self, db_path: Optional[Path] = None) -> None:
        self.db_path = db_path or (Path(__file__).resolve().parents[3] / "data" / "energenie.db")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(str(self.db_path))

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS facilities (
                    id TEXT PRIMARY KEY,
                    facility_name TEXT NOT NULL,
                    industry_category TEXT,
                    state TEXT,
                    city TEXT,
                    is_msme_registered INTEGER NOT NULL DEFAULT 0,
                    sanctioned_load_kw REAL,
                    available_rooftop_sqm REAL,
                    tariff_category TEXT,
                    tariff_rate_inr_per_kwh REAL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS audits (
                    id TEXT PRIMARY KEY,
                    facility_id TEXT,
                    consumer_name TEXT,
                    bill_json TEXT NOT NULL,
                    advisory_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            cols = {row[1] for row in conn.execute("PRAGMA table_info(audits)").fetchall()}
            if "facility_id" not in cols:
                conn.execute("ALTER TABLE audits ADD COLUMN facility_id TEXT")
            try:
                conn.execute(
                    """
                    CREATE UNIQUE INDEX IF NOT EXISTS idx_facilities_unique_branch
                    ON facilities (
                        LOWER(TRIM(facility_name)),
                        LOWER(TRIM(COALESCE(city, ''))),
                        LOWER(TRIM(COALESCE(state, '')))
                    )
                    """
                )
            except sqlite3.IntegrityError:
                pass  # Preserve existing legacy duplicate rows without crashing startup
            conn.commit()

    # --- Facility CRUD ---

    def create_facility(self, profile: FacilityProfile) -> dict[str, Any]:
        """Persist a new SME facility profile and return the stored record."""
        if not profile.facility_name or not profile.facility_name.strip():
            raise ValueError("facility_name is required when creating a facility profile.")
        norm_name = profile.facility_name.strip().lower()
        norm_city = (profile.city or "").strip().lower()
        norm_state = (profile.state or "").strip().lower()

        facility_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            existing = conn.execute(
                """
                SELECT id FROM facilities
                WHERE LOWER(TRIM(facility_name)) = ?
                  AND LOWER(TRIM(COALESCE(city, ''))) = ?
                  AND LOWER(TRIM(COALESCE(state, ''))) = ?
                """,
                (norm_name, norm_city, norm_state),
            ).fetchone()
            if existing:
                raise DuplicateFacilityError(
                    f"Facility '{profile.facility_name.strip()}' in "
                    f"{profile.city or 'N/A'}, {profile.state or 'N/A'} is already registered."
                )
            try:
                conn.execute(
                    """
                    INSERT INTO facilities (
                        id, facility_name, industry_category, state, city,
                        is_msme_registered, sanctioned_load_kw, available_rooftop_sqm,
                        tariff_category, tariff_rate_inr_per_kwh, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        facility_id,
                        profile.facility_name.strip(),
                        profile.industry_category.strip() if profile.industry_category else None,
                        profile.state.strip() if profile.state else None,
                        profile.city.strip() if profile.city else None,
                        1 if profile.is_msme_registered else 0,
                        profile.sanctioned_load_kw,
                        profile.available_rooftop_sqm,
                        profile.tariff_category.strip() if profile.tariff_category else None,
                        profile.tariff_rate_inr_per_kwh,
                        now,
                        now,
                    ),
                )
                conn.commit()
            except sqlite3.IntegrityError as exc:
                raise DuplicateFacilityError(
                    f"Facility '{profile.facility_name.strip()}' in "
                    f"{profile.city or 'N/A'}, {profile.state or 'N/A'} is already registered."
                ) from exc
        return self.get_facility(facility_id)  # type: ignore[return-value]

    def get_facility(self, facility_id: str) -> Optional[dict[str, Any]]:
        """Retrieve a facility profile by ID."""
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT id, facility_name, industry_category, state, city,
                       is_msme_registered, sanctioned_load_kw, available_rooftop_sqm,
                       tariff_category, tariff_rate_inr_per_kwh, created_at, updated_at
                FROM facilities WHERE id = ?
                """,
                (facility_id,),
            ).fetchone()
        if not row:
            return None
        return {
            "id": row[0],
            "facility_name": row[1],
            "industry_category": row[2],
            "state": row[3],
            "city": row[4],
            "is_msme_registered": bool(row[5]),
            "sanctioned_load_kw": row[6],
            "available_rooftop_sqm": row[7],
            "tariff_category": row[8],
            "tariff_rate_inr_per_kwh": row[9],
            "created_at": row[10],
            "updated_at": row[11],
        }

    def update_facility(self, facility_id: str, profile: FacilityProfile) -> Optional[dict[str, Any]]:
        """Update an existing facility profile."""
        existing = self.get_facility(facility_id)
        if not existing:
            return None
        now = datetime.now(timezone.utc).isoformat()
        name = profile.facility_name.strip() if profile.facility_name else existing["facility_name"]
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE facilities SET
                    facility_name = ?, industry_category = ?, state = ?, city = ?,
                    is_msme_registered = ?, sanctioned_load_kw = ?, available_rooftop_sqm = ?,
                    tariff_category = ?, tariff_rate_inr_per_kwh = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    name,
                    profile.industry_category,
                    profile.state,
                    profile.city,
                    1 if profile.is_msme_registered else 0,
                    profile.sanctioned_load_kw,
                    profile.available_rooftop_sqm,
                    profile.tariff_category,
                    profile.tariff_rate_inr_per_kwh,
                    now,
                    facility_id,
                ),
            )
            conn.commit()
        return self.get_facility(facility_id)

    def list_facilities(self) -> list[dict[str, Any]]:
        """List all persisted facilities."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id FROM facilities ORDER BY created_at DESC"
            ).fetchall()
        return [f for (fid,) in rows if (f := self.get_facility(fid)) is not None]

    # --- Audits & Historical Intelligence ---

    def save_audit(
        self,
        consumer_name: Optional[str],
        bill_data: dict[str, Any],
        advisory_data: dict[str, Any],
        facility_id: Optional[str] = None,
    ) -> str:
        """Persist an audit record (optionally linked to a facility) and return its audit_id."""
        audit_id = str(uuid.uuid4())
        created_at = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO audits (id, facility_id, consumer_name, bill_json, advisory_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    audit_id,
                    facility_id,
                    consumer_name or "Unknown",
                    json.dumps(bill_data),
                    json.dumps(advisory_data),
                    created_at,
                ),
            )
            conn.commit()
        return audit_id

    def get_audit(self, audit_id: str) -> Optional[dict[str, Any]]:
        """Retrieve a persisted audit record by ID."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id, facility_id, consumer_name, bill_json, advisory_json, created_at FROM audits WHERE id = ?",
                (audit_id,),
            ).fetchone()
        if not row:
            return None
        return {
            "id": row[0],
            "facility_id": row[1],
            "consumer_name": row[2],
            "bill": json.loads(row[3]),
            "advisory": json.loads(row[4]),
            "created_at": row[5],
        }

    def list_audits(
        self,
        facility_id: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """List audit summaries with optional facility_id and ISO date filtering."""
        query = "SELECT id, facility_id, consumer_name, bill_json, created_at FROM audits WHERE 1=1"
        params: list[Any] = []
        if facility_id:
            query += " AND facility_id = ?"
            params.append(facility_id)
        if start_date:
            query += " AND created_at >= ?"
            params.append(start_date)
        if end_date:
            query += " AND created_at <= ?"
            params.append(end_date)
        query += " ORDER BY created_at ASC"

        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()

        results: list[dict[str, Any]] = []
        for row in rows:
            bill = json.loads(row[3])
            results.append(
                {
                    "id": row[0],
                    "facility_id": row[1],
                    "consumer_name": row[2],
                    "billing_period": bill.get("billing_period"),
                    "units_kwh": bill.get("units_kwh"),
                    "bill_amount_inr": bill.get("bill_amount_inr"),
                    "power_factor": bill.get("power_factor"),
                    "created_at": row[4],
                }
            )
        return results

    def get_facility_trends(self, facility_id: str) -> dict[str, Any]:
        """Return historical consumption, cost, and power factor trends ordered by billing_period chronology."""
        audits = self.list_audits(facility_id=facility_id)
        audits_sorted = sorted(
            audits,
            key=lambda a: _parse_billing_period_sort_key(a.get("billing_period"), a["created_at"]),
        )
        points = [
            {
                "audit_id": a["id"],
                "billing_period": a["billing_period"] or a["created_at"][:10],
                "units_kwh": a["units_kwh"],
                "bill_amount_inr": a["bill_amount_inr"],
                "power_factor": a["power_factor"],
                "created_at": a["created_at"],
            }
            for a in audits_sorted
        ]
        return {
            "facility_id": facility_id,
            "audit_count": len(points),
            "trends": points,
        }
