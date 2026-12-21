"""Integration tests for M2: SME Facility Profiles, Audit History, and Trends."""

from pathlib import Path

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from energenie.agents.advisor import EnergyAdvisorService
from energenie.api import routes
from energenie.db.repository import AuditRepository
from energenie.llm.granite_client import MockGraniteClient
from energenie.models.bill import FacilityProfile
from energenie.rag.retriever import PolicyRetriever


def _setup_m2_services(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    db_path = tmp_path / "m2_test.db"
    advisor = EnergyAdvisorService(
        retriever=PolicyRetriever(ephemeral=True),
        llm_client=MockGraniteClient(),
    )
    repo = AuditRepository(db_path=db_path)
    monkeypatch.setattr(routes, "_advisor_service", advisor)
    monkeypatch.setattr(routes, "_repository", repo)
    return db_path


def test_facility_crud_and_persistence(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify facility creation, retrieval, update, and persistence across repository instances."""
    db_path = _setup_m2_services(tmp_path, monkeypatch)

    created = routes.create_facility_endpoint(
        FacilityProfile(
            facility_name="Vijayawada Spinning Mills",
            industry_category="Textiles",
            state="Andhra Pradesh",
            city="Vijayawada",
            is_msme_registered=True,
            sanctioned_load_kw=120.0,
            available_rooftop_sqm=600.0,
            tariff_category="HT-I",
            tariff_rate_inr_per_kwh=8.5,
        )
    )
    fid = created["id"]
    assert created["facility_name"] == "Vijayawada Spinning Mills"
    assert created["is_msme_registered"] is True

    updated = routes.update_facility_endpoint(
        fid,
        FacilityProfile(
            facility_name="Vijayawada Spinning Mills Unit-2",
            industry_category="Textiles",
            state="Andhra Pradesh",
            city="Vijayawada",
            is_msme_registered=True,
            sanctioned_load_kw=150.0,
            available_rooftop_sqm=750.0,
        ),
    )
    assert updated["facility_name"] == "Vijayawada Spinning Mills Unit-2"
    assert updated["available_rooftop_sqm"] == 750.0

    # Verify persistence across a fresh AuditRepository instance
    fresh_repo = AuditRepository(db_path=db_path)
    reloaded = fresh_repo.get_facility(fid)
    assert reloaded is not None
    assert reloaded["sanctioned_load_kw"] == 150.0


def test_invalid_facility_inputs_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify invalid facility inputs raise ValidationError / HTTP 400 / HTTP 404."""
    _setup_m2_services(tmp_path, monkeypatch)

    with pytest.raises(ValidationError):
        FacilityProfile(facility_name="Bad Load", sanctioned_load_kw=-10.0)

    with pytest.raises(HTTPException) as exc_missing_name:
        routes.create_facility_endpoint(FacilityProfile(facility_name=None))
    assert exc_missing_name.value.status_code == 400

    with pytest.raises(HTTPException) as exc_not_found:
        routes.get_facility_endpoint("non-existent-id")
    assert exc_not_found.value.status_code == 404


def test_audit_history_filtering_and_trends(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify multiple bills for a facility, date/facility filtering, trends, and empty history."""
    _setup_m2_services(tmp_path, monkeypatch)

    fac = routes.create_facility_endpoint(
        FacilityProfile(facility_name="Guntur Cold Storage", available_rooftop_sqm=400.0)
    )
    fid = fac["id"]

    # Empty history before any bills
    empty_trends = routes.get_facility_trends_endpoint(fid)
    assert empty_trends["audit_count"] == 0
    assert empty_trends["trends"] == []

    # Analyze two bills for the same facility
    routes.analyze_bill_sync(
        units_kwh=10000.0,
        bill_amount_inr=90000.0,
        consumer_name="Guntur Cold Storage",
        power_factor=0.85,
        facility_id=fid,
    )
    routes.analyze_bill_sync(
        units_kwh=12000.0,
        bill_amount_inr=108000.0,
        consumer_name="Guntur Cold Storage",
        power_factor=0.92,
        facility_id=fid,
    )

    audits = routes.list_audits_endpoint(facility_id=fid)
    assert len(audits) == 2
    assert audits[0]["units_kwh"] == 10000.0
    assert audits[1]["units_kwh"] == 12000.0

    # Date filter excluding future dates
    future_audits = routes.list_audits_endpoint(facility_id=fid, start_date="2099-01-01")
    assert future_audits == []

    trends = routes.get_facility_trends_endpoint(fid)
    assert trends["audit_count"] == 2
    assert [t["power_factor"] for t in trends["trends"]] == [0.85, 0.92]


def test_legacy_m1_sqlite_migration_preserves_records(tmp_path: Path) -> None:
    """Verify initializing AuditRepository on a legacy M1 DB adds facility_id and preserves old rows."""
    import json
    import sqlite3

    legacy_db = tmp_path / "legacy_m1.db"
    with sqlite3.connect(str(legacy_db)) as conn:
        conn.execute(
            """
            CREATE TABLE audits (
                id TEXT PRIMARY KEY,
                consumer_name TEXT,
                bill_json TEXT NOT NULL,
                advisory_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            "INSERT INTO audits (id, consumer_name, bill_json, advisory_json, created_at) VALUES (?, ?, ?, ?, ?)",
            (
                "legacy-audit-1",
                "Legacy SME",
                json.dumps({"units_kwh": 5000.0, "bill_amount_inr": 42500.0}),
                json.dumps({"ai_explanation": "Legacy summary"}),
                "2026-10-01T10:00:00+00:00",
            ),
        )
        conn.commit()

    repo = AuditRepository(db_path=legacy_db)
    with sqlite3.connect(str(legacy_db)) as conn:
        cols = {row[1] for row in conn.execute("PRAGMA table_info(audits)").fetchall()}
    assert "facility_id" in cols

    loaded = repo.get_audit("legacy-audit-1")
    assert loaded is not None
    assert loaded["consumer_name"] == "Legacy SME"
    assert loaded["facility_id"] is None
    assert loaded["bill"]["units_kwh"] == 5000.0


def test_facility_trends_chronological_billing_order(tmp_path: Path) -> None:
    """Verify get_facility_trends orders by billing_period chronology even when uploaded out of order."""
    repo = AuditRepository(db_path=tmp_path / "chrono.db")
    fac = repo.create_facility(FacilityProfile(facility_name="Chrono Mills"))
    fid = fac["id"]

    # Upload Dec first, then Oct, then Nov
    repo.save_audit("Chrono Mills", {"billing_period": "01-Dec-2026 to 31-Dec-2026", "units_kwh": 13000.0, "bill_amount_inr": 110000.0}, {}, facility_id=fid)
    repo.save_audit("Chrono Mills", {"billing_period": "01-Oct-2026 to 31-Oct-2026", "units_kwh": 10000.0, "bill_amount_inr": 85000.0}, {}, facility_id=fid)
    repo.save_audit("Chrono Mills", {"billing_period": "01-Nov-2026 to 30-Nov-2026", "units_kwh": 11500.0, "bill_amount_inr": 98000.0}, {}, facility_id=fid)

    trends = repo.get_facility_trends(fid)
    assert [t["units_kwh"] for t in trends["trends"]] == [10000.0, 11500.0, 13000.0]


def test_duplicate_facility_branch_rules_and_concurrency(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify normalized (name, city, state) uniqueness, multi-branch allowance, and 409 handling."""
    from concurrent.futures import ThreadPoolExecutor

    _setup_m2_services(tmp_path, monkeypatch)

    first = routes.create_facility_endpoint(
        FacilityProfile(facility_name="GridNova Technologies Pvt. Ltd.", city="Vijayawada", state="Andhra Pradesh")
    )
    assert first["id"]

    # a. Same name, same city and state -> 409
    with pytest.raises(HTTPException) as exc_dup:
        routes.create_facility_endpoint(
            FacilityProfile(facility_name="GridNova Technologies Pvt. Ltd.", city="Vijayawada", state="Andhra Pradesh")
        )
    assert exc_dup.value.status_code == 409

    # b. Different capitalization & whitespace -> 409
    with pytest.raises(HTTPException) as exc_case:
        routes.create_facility_endpoint(
            FacilityProfile(facility_name="  gridnova technologies pvt. ltd. ", city="vijayawada ", state=" ANDHRA PRADESH")
        )
    assert exc_case.value.status_code == 409

    # c. Different city -> allowed
    diff_city = routes.create_facility_endpoint(
        FacilityProfile(facility_name="GridNova Technologies Pvt. Ltd.", city="Visakhapatnam", state="Andhra Pradesh")
    )
    assert diff_city["id"] != first["id"]

    # d. Different state -> allowed
    diff_state = routes.create_facility_endpoint(
        FacilityProfile(facility_name="GridNova Technologies Pvt. Ltd.", city="Vijayawada", state="Telangana")
    )
    assert diff_state["id"] != first["id"]

    # e. Existing records remain untouched (3 distinct branches)
    assert len(routes.list_facilities_endpoint()) == 3

    # f. Concurrent duplicate registration -> only 1 succeeds, others get 409
    def _attempt(_: int) -> int:
        try:
            routes.create_facility_endpoint(
                FacilityProfile(facility_name="Concurrent Corp", city="Pune", state="Maharashtra")
            )
            return 200
        except HTTPException as exc:
            return exc.status_code

    with ThreadPoolExecutor(max_workers=4) as pool:
        statuses = list(pool.map(_attempt, range(4)))
    assert statuses.count(200) == 1
    assert statuses.count(409) == 3


def test_get_audit_by_id_and_reload_isolation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify GET /api/v1/audits/{audit_id} returns exact saved data and 404 on missing."""
    _setup_m2_services(tmp_path, monkeypatch)

    a1 = routes.analyze_bill_sync(units_kwh=8000.0, bill_amount_inr=68000.0, consumer_name="Audit One")
    a2 = routes.analyze_bill_sync(units_kwh=16000.0, bill_amount_inr=144000.0, consumer_name="Audit Two")

    loaded_1 = routes.get_audit_endpoint(a1["audit_id"])
    loaded_2 = routes.get_audit_endpoint(a2["audit_id"])

    assert loaded_1["audit_id"] == a1["audit_id"]
    assert loaded_1["bill"]["units_kwh"] == 8000.0
    assert loaded_2["audit_id"] == a2["audit_id"]
    assert loaded_2["bill"]["units_kwh"] == 16000.0

    with pytest.raises(HTTPException) as exc_404:
        routes.get_audit_endpoint("missing-audit-id")
    assert exc_404.value.status_code == 404
