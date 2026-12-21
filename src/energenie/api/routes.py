"""FastAPI REST routes for EnerGenie."""

from typing import Any, Optional

from fastapi import APIRouter, File, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel, Field

from energenie.agents.advisor import EnergyAdvisorService
from energenie.api.pdf_report import generate_audit_pdf
from energenie.calculators.carbon_calc import calculate_carbon_impact
from energenie.calculators.finance_calc import calculate_finance_roi
from energenie.calculators.usage_calc import analyze_usage
from energenie.config import get_logger
from energenie.db.repository import AuditRepository, DuplicateFacilityError
from energenie.ingestion.bill_extractor import BillExtractionError, extract_bill_from_text, extract_partial_bill_from_text
from energenie.ingestion.pdf_parser import BillPDFError, extract_text_from_pdf
from energenie.models.bill import BillData, FacilityProfile
from energenie.models.calculations import FinanceConfig, SolarSizingConfig, SolarSizingResult

logger = get_logger("api.routes")
router = APIRouter(prefix="/api/v1", tags=["advisory"])

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB

_advisor_service: Optional[EnergyAdvisorService] = None
_repository: Optional[AuditRepository] = None


def get_advisor_service() -> EnergyAdvisorService:
    global _advisor_service
    if _advisor_service is None:
        _advisor_service = EnergyAdvisorService()
    return _advisor_service


def get_repository() -> AuditRepository:
    global _repository
    if _repository is None:
        _repository = AuditRepository()
    return _repository


class ChatRequest(BaseModel):
    audit_id: str = Field(..., min_length=1)
    question: str = Field(..., min_length=2, max_length=1000)


class ChatResponse(BaseModel):
    answer: str
    model_id: str
    is_mock_llm: bool
    policy_citations: list[dict[str, Any]]


class SolarWhatIfRequest(BaseModel):
    audit_id: str = Field(..., min_length=1)
    capacities_kw: list[float] = Field(..., min_length=1, max_length=10)
    available_rooftop_sqm: Optional[float] = Field(default=None, gt=0)
    export_tariff_inr_per_kwh: Optional[float] = Field(default=None, ge=0)


def extract_bill_bytes_sync(file_bytes: bytes, filename: Optional[str] = None) -> dict[str, Any]:
    """Extract and validate electricity bill fields from uploaded PDF/TXT bytes."""
    if len(file_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Uploaded file exceeds 10 MB limit.")
    fname = (filename or "").lower()
    try:
        if fname.endswith(".pdf"):
            raw_text = extract_text_from_pdf(file_bytes)
        else:
            raw_text = file_bytes.decode("utf-8", errors="strict")
        parsed = extract_partial_bill_from_text(raw_text)
        return parsed
    except (BillPDFError, BillExtractionError, UnicodeDecodeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/bills/extract")
async def extract_bill_endpoint(file: UploadFile = File(...)) -> dict[str, Any]:
    """Extract bill fields from an uploaded PDF/TXT file without running full analysis."""
    content = await file.read()
    return extract_bill_bytes_sync(file_bytes=content, filename=file.filename)


def analyze_bill_sync(
    file_bytes: Optional[bytes] = None,
    filename: Optional[str] = None,
    units_kwh: Optional[float] = None,
    bill_amount_inr: Optional[float] = None,
    consumer_name: Optional[str] = None,
    power_factor: Optional[float] = None,
    tariff_rate_inr_per_kwh: Optional[float] = None,
    billing_period: Optional[str] = None,
    billing_days: Optional[int] = None,
    available_rooftop_sqm: Optional[float] = None,
    facility_id: Optional[str] = None,
) -> dict[str, Any]:
    """Synchronous core logic for bill analysis, validation, persistence, and advisory."""
    missing_fields: list[str] = []

    if file_bytes is not None:
        if len(file_bytes) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="Uploaded file exceeds 10 MB limit.")
        fname = (filename or "").lower()
        try:
            if fname.endswith(".pdf"):
                raw_text = extract_text_from_pdf(file_bytes)
            else:
                raw_text = file_bytes.decode("utf-8", errors="strict")
            parsed = extract_bill_from_text(raw_text)
            bill = parsed.bill
            missing_fields = parsed.missing_fields
        except (BillPDFError, BillExtractionError, UnicodeDecodeError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    elif units_kwh is not None and bill_amount_inr is not None:
        try:
            bill = BillData(
                consumer_name=consumer_name,
                billing_period=billing_period,
                billing_days=billing_days if billing_days is not None else 30,
                units_kwh=units_kwh,
                bill_amount_inr=bill_amount_inr,
                power_factor=power_factor,
                tariff_rate_inr_per_kwh=tariff_rate_inr_per_kwh,
            )
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Invalid bill parameters: {exc}") from exc
    else:
        raise HTTPException(
            status_code=400,
            detail="Provide either a bill file (PDF/TXT) or both units_kwh and bill_amount_inr.",
        )

    facility: Optional[FacilityProfile] = None
    if facility_id:
        fac_record = get_repository().get_facility(facility_id)
        if not fac_record:
            raise HTTPException(status_code=404, detail=f"Facility ID '{facility_id}' not found.")
        facility = FacilityProfile(**fac_record)
    elif available_rooftop_sqm is not None:
        facility = FacilityProfile(available_rooftop_sqm=available_rooftop_sqm)

    advisory = get_advisor_service().generate_advisory(
        bill=bill,
        facility=facility,
        missing_bill_fields=missing_fields,
    )
    advisory_dict = advisory.model_dump()
    audit_id = get_repository().save_audit(
        consumer_name=bill.consumer_name,
        bill_data=bill.model_dump(),
        advisory_data=advisory_dict,
        facility_id=facility_id,
    )
    logger.info("Completed bill analysis audit_id=%s facility_id=%s", audit_id, facility_id)
    return {"audit_id": audit_id, "facility_id": facility_id, **advisory_dict}


@router.post("/bills/analyze")
async def analyze_bill_endpoint(
    file: Optional[UploadFile] = File(default=None),
    units_kwh: Optional[float] = Form(default=None),
    bill_amount_inr: Optional[float] = Form(default=None),
    consumer_name: Optional[str] = Form(default=None),
    power_factor: Optional[float] = Form(default=None),
    tariff_rate_inr_per_kwh: Optional[float] = Form(default=None),
    billing_period: Optional[str] = Form(default=None),
    billing_days: Optional[int] = Form(default=None),
    available_rooftop_sqm: Optional[float] = Form(default=None),
    facility_id: Optional[str] = Form(default=None),
) -> dict[str, Any]:
    """Analyze an uploaded PDF/TXT electricity bill or manual bill inputs."""
    file_bytes = await file.read() if file is not None else None
    filename = file.filename if file is not None else None
    return analyze_bill_sync(
        file_bytes=file_bytes,
        filename=filename,
        units_kwh=units_kwh,
        bill_amount_inr=bill_amount_inr,
        consumer_name=consumer_name,
        power_factor=power_factor,
        tariff_rate_inr_per_kwh=tariff_rate_inr_per_kwh,
        billing_period=billing_period,
        billing_days=billing_days,
        available_rooftop_sqm=available_rooftop_sqm,
        facility_id=facility_id,
    )


@router.post("/chat", response_model=ChatResponse)
def chat_endpoint(payload: ChatRequest) -> ChatResponse:
    """Answer a follow-up question grounded in a saved audit and verified policies."""
    record = get_repository().get_audit(payload.audit_id)
    if not record:
        raise HTTPException(status_code=404, detail=f"Audit ID '{payload.audit_id}' not found.")

    answer, citations, model_id, is_mock = get_advisor_service().answer_question(
        question=payload.question,
        advisory_context=record["advisory"].get("orchestrator", {}),
    )
    return ChatResponse(
        answer=answer,
        model_id=model_id,
        is_mock_llm=is_mock,
        policy_citations=[c.model_dump() for c in citations],
    )


@router.get("/reports/{audit_id}/pdf")
def download_pdf_report(audit_id: str) -> Response:
    """Generate and return a downloadable PDF energy advisory report."""
    record = get_repository().get_audit(audit_id)
    if not record:
        raise HTTPException(status_code=404, detail=f"Audit ID '{audit_id}' not found.")
    pdf_bytes = generate_audit_pdf(record)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="energenie_report_{audit_id[:8]}.pdf"'},
    )


@router.post("/solar/what-if")
def solar_what_if_endpoint(payload: SolarWhatIfRequest) -> dict[str, Any]:
    """Recalculate generation, cost, savings, payback, and carbon for custom solar capacities."""
    record = get_repository().get_audit(payload.audit_id)
    if not record:
        raise HTTPException(status_code=404, detail=f"Audit ID '{payload.audit_id}' not found.")

    bill = BillData(**record["bill"])
    usage = analyze_usage(bill)
    cfg = SolarSizingConfig()
    fin_cfg = (
        FinanceConfig(export_tariff_inr_per_kwh=payload.export_tariff_inr_per_kwh)
        if payload.export_tariff_inr_per_kwh is not None
        else FinanceConfig()
    )
    avail_sqm = payload.available_rooftop_sqm
    if avail_sqm is None and record.get("facility_id"):
        fac = get_repository().get_facility(record["facility_id"])
        if fac and fac.get("available_rooftop_sqm") is not None:
            avail_sqm = float(fac["available_rooftop_sqm"])

    scenarios: list[dict[str, Any]] = []
    for cap_kw in payload.capacities_kw:
        if cap_kw <= 0:
            raise HTTPException(status_code=400, detail="Solar capacity must be greater than 0 kW.")
        daily_kwh = round(cap_kw * cfg.specific_yield_kwh_per_kw_per_day, 2)
        annual_kwh = round(daily_kwh * 365.0, 2)
        monthly_kwh = round(annual_kwh / 12.0, 2)
        req_sqm = round(cap_kw * cfg.area_sqm_per_kw, 2)
        rooftop_constrained = avail_sqm is not None and req_sqm > avail_sqm
        rooftop_note = (
            f"Infeasible: requires {req_sqm} sq. m but only {avail_sqm} sq. m available."
            if rooftop_constrained
            else "Feasible within rooftop area." if avail_sqm is not None else "Rooftop area not specified."
        )
        solar = SolarSizingResult(
            recommended_capacity_kw=round(cap_kw, 2),
            estimated_daily_generation_kwh=daily_kwh,
            estimated_monthly_generation_kwh=monthly_kwh,
            estimated_annual_generation_kwh=annual_kwh,
            required_rooftop_sqm=req_sqm,
            required_rooftop_sqft=round(req_sqm * 10.7639, 2),
            estimated_installation_cost_inr=round(cap_kw * cfg.cost_inr_per_kw, 2),
            rooftop_constrained=rooftop_constrained,
        )
        fin = calculate_finance_roi(bill=bill, solar=solar, config=fin_cfg)
        carbon = calculate_carbon_impact(usage=usage, solar=solar)
        scenarios.append(
            {
                "capacity_kw": solar.recommended_capacity_kw,
                "monthly_generation_kwh": solar.estimated_monthly_generation_kwh,
                "annual_generation_kwh": solar.estimated_annual_generation_kwh,
                "rooftop_required_sqm": solar.required_rooftop_sqm,
                "available_rooftop_sqm": avail_sqm,
                "rooftop_constrained": rooftop_constrained,
                "rooftop_note": rooftop_note,
                "installation_cost_inr": fin.estimated_investment_inr,
                "self_consumed_annual_kwh": fin.self_consumed_annual_kwh,
                "exported_annual_kwh": fin.exported_annual_kwh,
                "export_annual_revenue_inr": fin.export_annual_revenue_inr,
                "monthly_savings_inr": fin.gross_monthly_savings_inr,
                "net_annual_savings_inr": fin.net_annual_savings_inr,
                "payback_years": fin.simple_payback_years,
                "annual_roi_pct": fin.annual_roi_pct,
                "avoided_annual_tco2e": carbon.avoided_annual_tco2e,
            }
        )
    return {"audit_id": payload.audit_id, "scenarios": scenarios}


@router.post("/facilities")
def create_facility_endpoint(profile: FacilityProfile) -> dict[str, Any]:
    """Create a persistent SME facility profile."""
    try:
        return get_repository().create_facility(profile)
    except DuplicateFacilityError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/facilities")
def list_facilities_endpoint() -> list[dict[str, Any]]:
    """List all persisted SME facility profiles."""
    return get_repository().list_facilities()


@router.get("/facilities/{facility_id}")
def get_facility_endpoint(facility_id: str) -> dict[str, Any]:
    """Retrieve a facility profile by ID."""
    fac = get_repository().get_facility(facility_id)
    if not fac:
        raise HTTPException(status_code=404, detail=f"Facility ID '{facility_id}' not found.")
    return fac


@router.put("/facilities/{facility_id}")
def update_facility_endpoint(facility_id: str, profile: FacilityProfile) -> dict[str, Any]:
    """Update an existing facility profile."""
    updated = get_repository().update_facility(facility_id, profile)
    if not updated:
        raise HTTPException(status_code=404, detail=f"Facility ID '{facility_id}' not found.")
    return updated


@router.get("/facilities/{facility_id}/trends")
def get_facility_trends_endpoint(facility_id: str) -> dict[str, Any]:
    """Return historical consumption, cost, and power factor trends for a facility."""
    if not get_repository().get_facility(facility_id):
        raise HTTPException(status_code=404, detail=f"Facility ID '{facility_id}' not found.")
    return get_repository().get_facility_trends(facility_id)


@router.get("/audits")
def list_audits_endpoint(
    facility_id: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> list[dict[str, Any]]:
    """List historical audits with optional facility_id and ISO date filtering."""
    return get_repository().list_audits(
        facility_id=facility_id,
        start_date=start_date,
        end_date=end_date,
    )


@router.get("/audits/{audit_id}")
def get_audit_endpoint(audit_id: str) -> dict[str, Any]:
    """Retrieve an exact saved audit record by ID without recalculating."""
    record = get_repository().get_audit(audit_id)
    if not record:
        raise HTTPException(status_code=404, detail=f"Audit ID '{audit_id}' not found.")
    return {
        "audit_id": record["id"],
        "facility_id": record["facility_id"],
        "consumer_name": record["consumer_name"],
        "bill": record["bill"],
        "created_at": record["created_at"],
        **record["advisory"],
    }
