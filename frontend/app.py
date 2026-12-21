"""EnerGenie 2.0 — Enterprise SME Energy Intelligence Platform (Streamlit)."""

import os
from typing import Any, Optional

import httpx
import pandas as pd
import streamlit as st

def _resolve_backend_url() -> str:
    """Resolve backend URL from environment or Streamlit Secrets, stripping trailing slash."""
    env_url = os.getenv("BACKEND_URL", "").strip()
    if env_url:
        return env_url.rstrip("/")
    try:
        secret_url = str(st.secrets.get("BACKEND_URL", "")).strip()
        if secret_url:
            return secret_url.rstrip("/")
    except Exception:
        pass
    return "http://127.0.0.1:8000"


BACKEND_URL = _resolve_backend_url()

st.set_page_config(
    page_title="EnerGenie 2.0 — SME Energy Intelligence",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    /* Dark Futuristic Energy-Tech Theme */
    .stApp {
        background: radial-gradient(circle at 15% 15%, #0d1b2a 0%, #060b16 55%, #030712 100%);
        color: #e2e8f0;
    }
    .block-container { padding-top: 1.5rem; padding-bottom: 2.5rem; position: relative; z-index: 1; }

    /* Subtle Animated Glowing Orbs & Floating Energy Particles */
    .energy-bg {
        position: fixed; inset: 0; pointer-events: none; z-index: 0; overflow: hidden;
    }
    .orb {
        position: absolute; border-radius: 50%; filter: blur(80px); opacity: 0.18;
        animation: floatOrb 18s ease-in-out infinite alternate;
    }
    .orb-1 { width: 380px; height: 380px; background: #10b981; top: -80px; left: -60px; }
    .orb-2 { width: 420px; height: 420px; background: #06b6d4; bottom: -100px; right: -80px; animation-delay: -6s; }
    .orb-3 { width: 260px; height: 260px; background: #84cc16; top: 45%; left: 55%; opacity: 0.10; animation-delay: -11s; }
    @keyframes floatOrb {
        0% { transform: translate(0px, 0px) scale(1); }
        100% { transform: translate(35px, -25px) scale(1.08); }
    }

    /* Hero Banner */
    .hero-banner {
        background: linear-gradient(135deg, rgba(16, 185, 129, 0.14), rgba(6, 182, 212, 0.10));
        border: 1px solid rgba(16, 185, 129, 0.35);
        border-radius: 16px;
        padding: 1.5rem 1.8rem;
        margin-bottom: 1.4rem;
        backdrop-filter: blur(12px);
    }
    .hero-title {
        font-size: 1.85rem; font-weight: 800; letter-spacing: -0.02em;
        background: linear-gradient(90deg, #34d399, #22d3ee, #a3e635);
        -webkit-background-clip: text; -webkit-text-fill-color: transparent;
        margin-bottom: 0.25rem;
    }
    .hero-sub { color: #94a3b8; font-size: 0.95rem; }

    /* Glassmorphism Cards */
    [data-testid="stMetric"] {
        background: rgba(15, 23, 42, 0.65);
        border: 1px solid rgba(56, 189, 248, 0.22);
        border-radius: 12px;
        padding: 0.9rem 1.1rem;
        backdrop-filter: blur(10px);
        transition: transform 0.2s ease, border-color 0.2s ease;
    }
    [data-testid="stMetric"]:hover {
        transform: translateY(-2px);
        border-color: rgba(16, 185, 129, 0.65);
    }
    .agent-card {
        border: 1px solid rgba(34, 211, 238, 0.25);
        border-radius: 12px;
        padding: 1rem 1.2rem;
        background: rgba(15, 23, 42, 0.72);
        backdrop-filter: blur(10px);
        margin-bottom: 0.75rem;
        transition: border-color 0.2s ease, transform 0.2s ease;
    }
    .agent-card:hover { border-color: #10b981; transform: translateY(-2px); }
    .status-ok { color: #34d399; font-weight: 700; }
    .status-fail { color: #f87171; font-weight: 700; }
    </style>
    <div class="energy-bg">
        <div class="orb orb-1"></div>
        <div class="orb orb-2"></div>
        <div class="orb orb-3"></div>
    </div>
    """,
    unsafe_allow_html=True,
)


def _api_get(path: str, params: Optional[dict[str, Any]] = None) -> tuple[Optional[Any], Optional[str]]:
    try:
        resp = httpx.get(f"{BACKEND_URL}{path}", params=params, timeout=15.0)
        if resp.status_code != 200:
            return None, f"API error ({resp.status_code}): {resp.text}"
        return resp.json(), None
    except httpx.RequestError as exc:
        return None, f"Cannot connect to backend at {BACKEND_URL}: {exc}"


def _api_post_json(path: str, payload: dict[str, Any]) -> tuple[Optional[Any], Optional[str]]:
    try:
        resp = httpx.post(f"{BACKEND_URL}{path}", json=payload, timeout=60.0)
        if resp.status_code != 200:
            return None, f"API error ({resp.status_code}): {resp.text}"
        return resp.json(), None
    except httpx.RequestError as exc:
        return None, f"Cannot connect to backend at {BACKEND_URL}: {exc}"


if "audit_result" not in st.session_state:
    st.session_state.audit_result = None
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []
if "last_analysis_error" not in st.session_state:
    st.session_state.last_analysis_error = None
if "extracted_bill_preview" not in st.session_state:
    st.session_state.extracted_bill_preview = None
if "extracted_file_key" not in st.session_state:
    st.session_state.extracted_file_key = None

# --- Sidebar Navigation & Facility Context ---
st.sidebar.title("⚡ EnerGenie 2.0")
st.sidebar.caption("SME Energy Intelligence Platform")

facilities, fac_err = _api_get("/api/v1/facilities")
if fac_err:
    st.sidebar.error(fac_err)
    facilities = []

facility_options: dict[str, Optional[dict[str, Any]]] = {"All / Unassigned": None}
for f in facilities or []:
    label = f"{f['facility_name']} ({f.get('city') or f.get('state') or 'India'})"
    facility_options[label] = f

selected_fac_label = st.sidebar.selectbox("Active SME Facility", list(facility_options.keys()))
active_facility = facility_options[selected_fac_label]
active_facility_id = active_facility["id"] if active_facility else None

page = st.sidebar.radio(
    "Navigation",
    [
        "Command Center",
        "Facility Onboarding",
        "Bill Analysis",
        "Historical Intelligence",
        "Solar Intelligence",
        "AI Advisor & Reports",
    ],
)

st.sidebar.divider()
st.sidebar.caption("Single-tenant / local deployment. Calculations are 100% deterministic.")

# --- PAGE 1: SME COMMAND CENTER ---
if page == "Command Center":
    st.markdown(
        """
        <div class="hero-banner">
            <div class="hero-title">⚡ EnerGenie 2.0 — SME Energy Intelligence</div>
            <div class="hero-sub">Deterministic Energy Engineering • Four Specialist AI Agents • Verified Government Policy RAG</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    audits, aud_err = _api_get("/api/v1/audits", params={"facility_id": active_facility_id} if active_facility_id else None)
    st.caption(f"KPI Scope: **{selected_fac_label}**")
    if aud_err:
        st.error(aud_err)
    elif not audits:
        st.info("No persisted energy audits found for this selection. Go to **Bill Analysis** to upload or enter your first electricity bill.")
    else:
        latest = audits[-1]
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Total Audits", len(audits))
        k2.metric("Latest Monthly Usage", f"{latest.get('units_kwh', 0):,.0f} kWh")
        k3.metric("Latest Bill Cost", f"₹{latest.get('bill_amount_inr', 0):,.0f}")
        pf_val = latest.get("power_factor")
        k4.metric("Latest Power Factor", f"{pf_val:.2f}" if pf_val is not None else "N/A")

        st.subheader("Recent Energy Analyses")
        df_audits = pd.DataFrame(audits)[["id", "consumer_name", "billing_period", "units_kwh", "bill_amount_inr", "power_factor", "created_at"]]
        st.dataframe(df_audits, use_container_width=True, hide_index=True)

        audit_choices = {
            f"{a['consumer_name']} | {a.get('billing_period') or a['created_at'][:10]} | {a['units_kwh']} kWh ({a['id'][:8]})": a["id"]
            for a in reversed(audits)
        }
        sel_label = st.selectbox("Select Saved Audit to Load into Session", list(audit_choices.keys()))
        if st.button("Load Selected Audit", type="primary"):
            loaded, load_err = _api_get(f"/api/v1/audits/{audit_choices[sel_label]}")
            if load_err:
                st.error(load_err)
            else:
                st.session_state.audit_result = loaded
                st.session_state.chat_history = []
                st.session_state.last_analysis_error = None
                st.success(f"Loaded historical audit `{loaded['audit_id'][:8]}` ({loaded.get('consumer_name')}).")
                st.rerun()

    if st.session_state.audit_result:
        res = st.session_state.audit_result
        outputs = res["orchestrator"]["agent_outputs"]
        solar_m = outputs.get("Solar Sizing", {}).get("key_metrics", {})
        fin_m = outputs.get("Finance & ROI", {}).get("key_metrics", {})
        carbon_m = outputs.get("Carbon Impact", {}).get("key_metrics", {})
        st.subheader("Active Session Advisory Highlights")
        c1, c2, c3 = st.columns(3)
        c1.metric("Recommended Solar", f"{solar_m.get('recommended_capacity_kw', 0)} kW")
        c2.metric("Est. Annual Net Savings", f"₹{fin_m.get('net_annual_savings_inr', 0):,.0f}")
        c3.metric("CO₂ Avoided / yr", f"{carbon_m.get('avoided_annual_tco2e', 0):.2f} tCO₂e")

# --- PAGE 2: FACILITY ONBOARDING ---
elif page == "Facility Onboarding":
    st.title("SME Facility Onboarding")
    st.caption("Register your industrial facility once to link bills, rooftop constraints, and historical trends.")

    if "facility_flash" in st.session_state and st.session_state.facility_flash:
        st.success(st.session_state.facility_flash)
        st.session_state.facility_flash = None

    with st.form("facility_form"):
        c1, c2 = st.columns(2)
        with c1:
            fac_name = st.text_input("Business / Facility Name *")
            industry = st.text_input("Industry Category (e.g., Textiles, Cold Storage, Precision Works)")
            state = st.text_input("State")
            city = st.text_input("City")
        with c2:
            is_msme = st.checkbox("MSME / Udyam Registered")
            sanctioned_kw = st.number_input("Sanctioned Load (kW, optional)", min_value=0.0, value=0.0, step=10.0)
            rooftop_sqm = st.number_input("Available Rooftop Area (sq. m, optional)", min_value=0.0, value=0.0, step=50.0)
            tariff_cat = st.text_input("Tariff Category (e.g., HT-I, LT Industrial)")
            tariff_rate = st.number_input("Tariff Rate (INR/kWh, optional)", min_value=0.0, value=0.0, step=0.5)

        submitted = st.form_submit_button("Register Facility", type="primary")
        if submitted:
            if not fac_name.strip():
                st.error("Business / Facility Name is required.")
            else:
                payload: dict[str, Any] = {
                    "facility_name": fac_name.strip(),
                    "industry_category": industry.strip() or None,
                    "state": state.strip() or None,
                    "city": city.strip() or None,
                    "is_msme_registered": is_msme,
                    "sanctioned_load_kw": sanctioned_kw if sanctioned_kw > 0 else None,
                    "available_rooftop_sqm": rooftop_sqm if rooftop_sqm > 0 else None,
                    "tariff_category": tariff_cat.strip() or None,
                    "tariff_rate_inr_per_kwh": tariff_rate if tariff_rate > 0 else None,
                }
                created, err = _api_post_json("/api/v1/facilities", payload)
                if err:
                    if "409" in err:
                        st.warning(f"Duplicate facility: {err}")
                    else:
                        st.error(err)
                else:
                    st.session_state.facility_flash = (
                        f"Facility '{created['facility_name']}' registered (ID: {created['id']})."
                    )
                    st.rerun()

    if facilities:
        st.subheader("Registered Facilities")
        st.dataframe(pd.DataFrame(facilities), use_container_width=True)

# --- PAGE 3: BILL ANALYSIS & SPECIALIST AGENTS ---
elif page == "Bill Analysis":
    st.title("Intelligent Electricity Bill Analysis")
    st.caption("Upload a PDF/TXT bill or enter metrics manually. Missing fields are never fabricated.")

    col_in, col_out = st.columns([1, 1.4])
    with col_in:
        input_mode = st.radio(
            "Input Mode",
            ["Upload Electricity Bill (PDF / TXT)", "Manual Bill Entry"],
            horizontal=True,
        )

        uploaded_file = None
        preview = None
        ext_bill: dict[str, Any] = {}

        if input_mode == "Upload Electricity Bill (PDF / TXT)":
            uploaded_file = st.file_uploader("Upload Electricity Bill (PDF / TXT)", type=["pdf", "txt"])
            if uploaded_file is None:
                if st.session_state.extracted_file_key is not None or st.session_state.audit_result is not None:
                    st.session_state.extracted_file_key = None
                    st.session_state.extracted_bill_preview = None
                    st.session_state.audit_result = None
                    st.session_state.last_analysis_error = None
            else:
                file_key = f"{uploaded_file.name}:{len(uploaded_file.getvalue())}"
                if st.session_state.extracted_file_key != file_key:
                    st.session_state.audit_result = None
                    try:
                        files = {"file": (uploaded_file.name, uploaded_file.getvalue(), uploaded_file.type or "application/octet-stream")}
                        ext_resp = httpx.post(f"{BACKEND_URL}/api/v1/bills/extract", files=files, timeout=30.0)
                        if ext_resp.status_code == 200:
                            st.session_state.extracted_bill_preview = ext_resp.json()
                            st.session_state.last_analysis_error = None
                        else:
                            st.session_state.extracted_bill_preview = None
                            st.session_state.last_analysis_error = f"PDF extraction failed ({ext_resp.status_code}): {ext_resp.text}"
                    except httpx.RequestError as exc:
                        st.session_state.extracted_bill_preview = None
                        st.session_state.last_analysis_error = f"Cannot reach backend at {BACKEND_URL}: {exc}"
                    st.session_state.extracted_file_key = file_key

            preview = st.session_state.extracted_bill_preview
            ext_bill = preview.get("bill", {}) if preview else {}
            if preview:
                st.success(f"Extraction status: **{preview.get('status', 'complete').upper()}** (Source: Uploaded PDF/TXT)")
                preview_rows = [
                    {"Field": "Consumer Name", "Value": ext_bill.get("consumer_name"), "Status": "Extracted" if ext_bill.get("consumer_name") else "Missing"},
                    {"Field": "Billing Period", "Value": ext_bill.get("billing_period"), "Status": "Extracted" if ext_bill.get("billing_period") else "Missing"},
                    {"Field": "Billing Days", "Value": ext_bill.get("billing_days"), "Status": "Extracted" if ext_bill.get("billing_days") else "Missing"},
                    {"Field": "Units Consumed (kWh)", "Value": ext_bill.get("units_kwh"), "Status": "Extracted" if ext_bill.get("units_kwh") is not None else "Missing"},
                    {"Field": "Total Bill Amount (INR)", "Value": ext_bill.get("bill_amount_inr"), "Status": "Extracted" if ext_bill.get("bill_amount_inr") is not None else "Missing"},
                    {"Field": "Electricity Charges (INR)", "Value": ext_bill.get("electricity_charges_inr"), "Status": "Extracted" if ext_bill.get("electricity_charges_inr") is not None else "Missing"},
                    {"Field": "Power Factor", "Value": ext_bill.get("power_factor"), "Status": "Extracted" if ext_bill.get("power_factor") is not None else "Missing"},
                    {"Field": "Contract Demand (kVA)", "Value": ext_bill.get("contract_demand_kva"), "Status": "Extracted" if ext_bill.get("contract_demand_kva") is not None else "Missing"},
                    {"Field": "Max Demand (kVA)", "Value": ext_bill.get("max_demand_kva"), "Status": "Extracted" if ext_bill.get("max_demand_kva") is not None else "Missing"},
                ]
                st.dataframe(pd.DataFrame(preview_rows), use_container_width=True, hide_index=True)
        else:
            st.info("Manual Entry Mode: Enter your electricity bill metrics below (not from PDF extraction).")

        rooftop_override = st.number_input("Rooftop Area Override (sq. m, optional)", min_value=0.0, value=None, step=50.0, placeholder="Optional")
        st.divider()
        st.subheader("Bill Details")
        widget_suffix = st.session_state.extracted_file_key or ("manual" if input_mode == "Manual Bill Entry" else "no_file")
        manual_name = st.text_input(
            "Consumer Name",
            value=ext_bill.get("consumer_name") or "" if input_mode == "Upload Electricity Bill (PDF / TXT)" else "",
            key=f"name_{widget_suffix}",
        )
        manual_kwh = st.number_input(
            "Units Consumed (kWh) *",
            min_value=0.0,
            value=float(ext_bill["units_kwh"]) if (input_mode == "Upload Electricity Bill (PDF / TXT)" and ext_bill.get("units_kwh") is not None) else None,
            step=100.0,
            placeholder="Enter kWh",
            key=f"kwh_{widget_suffix}",
        )
        manual_amount = st.number_input(
            "Total Bill Amount (INR) *",
            min_value=0.0,
            value=float(ext_bill["bill_amount_inr"]) if (input_mode == "Upload Electricity Bill (PDF / TXT)" and ext_bill.get("bill_amount_inr") is not None) else None,
            step=500.0,
            placeholder="Enter INR",
            key=f"amt_{widget_suffix}",
        )
        manual_pf = st.number_input(
            "Power Factor (0.01 - 1.0, optional)",
            min_value=0.0,
            max_value=1.0,
            value=float(ext_bill["power_factor"]) if (input_mode == "Upload Electricity Bill (PDF / TXT)" and ext_bill.get("power_factor") is not None) else None,
            step=0.01,
            placeholder="Optional",
            key=f"pf_{widget_suffix}",
        )
        manual_period = st.text_input(
            "Billing Period (optional, e.g. 01-Nov-2026 to 30-Nov-2026)",
            value=ext_bill.get("billing_period") or "" if input_mode == "Upload Electricity Bill (PDF / TXT)" else "",
            key=f"period_{widget_suffix}",
        )
        manual_days = st.number_input(
            "Billing Days (optional)",
            min_value=1,
            max_value=366,
            value=int(ext_bill["billing_days"]) if (input_mode == "Upload Electricity Bill (PDF / TXT)" and ext_bill.get("billing_days") is not None) else None,
            step=1,
            placeholder="Optional",
            key=f"days_{widget_suffix}",
        )
        default_tariff = (
            float(ext_bill["tariff_rate_inr_per_kwh"])
            if (input_mode == "Upload Electricity Bill (PDF / TXT)" and ext_bill.get("tariff_rate_inr_per_kwh") is not None)
            else (float(active_facility["tariff_rate_inr_per_kwh"]) if active_facility and active_facility.get("tariff_rate_inr_per_kwh") else None)
        )
        manual_tariff = st.number_input(
            "Tariff Rate (INR/kWh, optional)",
            min_value=0.01,
            value=default_tariff,
            step=0.5,
            placeholder="Optional",
            key=f"tariff_{widget_suffix}",
        )
        confirm_partial = True
        if input_mode == "Upload Electricity Bill (PDF / TXT)" and uploaded_file is not None and preview and preview.get("status") == "partial":
            confirm_partial = st.checkbox("I confirm the manually corrected values for missing PDF fields.")
        can_run = (
            ((input_mode == "Upload Electricity Bill (PDF / TXT)" and uploaded_file is not None and preview is not None and confirm_partial)
             or input_mode == "Manual Bill Entry")
            and manual_kwh is not None
            and manual_kwh > 0
            and manual_amount is not None
            and manual_amount >= 0
        )
        run_btn = st.button("Run 4-Agent Energy Advisory", type="primary", use_container_width=True, disabled=not can_run)

    if run_btn:
        st.session_state.audit_result = None
        if uploaded_file is not None and preview is None:
            st.session_state.last_analysis_error = st.session_state.last_analysis_error or "PDF extraction failed. Please upload a valid text-based PDF or remove the file to enter values manually."
        elif uploaded_file is not None and not confirm_partial:
            st.session_state.last_analysis_error = "Please confirm the manually corrected values for missing PDF fields before running analysis."
        elif manual_kwh is None or manual_kwh <= 0 or manual_amount is None or manual_amount < 0:
            st.session_state.last_analysis_error = "Validation error: Units Consumed (> 0 kWh) and Total Bill Amount (>= 0 INR) are required."
        else:
            with st.status("Executing deterministic calculators, 4 specialist agents & policy RAG...", expanded=True) as status:
                try:
                    data: dict[str, str] = {}
                    if active_facility_id:
                        data["facility_id"] = active_facility_id
                    if rooftop_override is not None and rooftop_override > 0:
                        data["available_rooftop_sqm"] = str(rooftop_override)

                    data.update(
                        {
                            "units_kwh": str(manual_kwh),
                            "bill_amount_inr": str(manual_amount),
                        }
                    )
                    if manual_name.strip():
                        data["consumer_name"] = manual_name.strip()
                    if manual_pf is not None and manual_pf > 0:
                        data["power_factor"] = str(manual_pf)
                    if manual_period.strip():
                        data["billing_period"] = manual_period.strip()
                    if manual_days is not None:
                        data["billing_days"] = str(int(manual_days))
                    if manual_tariff is not None and manual_tariff > 0:
                        data["tariff_rate_inr_per_kwh"] = str(manual_tariff)
                    resp = httpx.post(f"{BACKEND_URL}/api/v1/bills/analyze", data=data, timeout=60.0)

                    if resp.status_code != 200:
                        err_msg = f"Backend error ({resp.status_code}): {resp.text}"
                        st.session_state.last_analysis_error = err_msg
                        status.update(label="Analysis failed", state="error")
                        st.error(err_msg)
                    else:
                        st.session_state.last_analysis_error = None
                        st.session_state.audit_result = resp.json()
                        st.session_state.chat_history = []
                        status.update(label="Analysis complete!", state="complete")
                except httpx.RequestError as exc:
                    err_msg = f"Cannot reach backend at {BACKEND_URL}: {exc}"
                    st.session_state.last_analysis_error = err_msg
                    status.update(label="Connection error", state="error")
                    st.error(err_msg)

    with col_out:
        if st.session_state.last_analysis_error:
            st.error(st.session_state.last_analysis_error)
        if st.session_state.audit_result:
            res = st.session_state.audit_result
            orch = res["orchestrator"]
            outputs = orch["agent_outputs"]
            if orch.get("missing_bill_fields"):
                st.info(f"Missing bill fields (never fabricated): {', '.join(orch['missing_bill_fields'])}")
            for name in ["Usage Analyzer", "Solar Sizing", "Finance & ROI", "Carbon Impact"]:
                out = outputs.get(name, {})
                status_str = out.get("status", "unknown").upper()
                cls = "status-ok" if status_str == "SUCCESS" else "status-fail"
                st.markdown(
                    f"<div class='agent-card'><b>{name}</b> — <span class='{cls}'>{status_str}</span><br/>"
                    f"<small>{out.get('summary', '')}</small></div>",
                    unsafe_allow_html=True,
                )
        else:
            st.info("Run an analysis on the left to view extracted bill details and specialist agent outputs.")

# --- PAGE 4: HISTORICAL ENERGY INTELLIGENCE ---
elif page == "Historical Intelligence":
    st.title("Historical Energy Intelligence")
    st.caption("Chronological consumption, cost, and power factor trends from persisted facility audits.")

    if not active_facility_id:
        st.info("Select a registered SME facility in the sidebar to view its historical energy trends.")
    else:
        trends_data, err = _api_get(f"/api/v1/facilities/{active_facility_id}/trends")
        if err:
            st.error(err)
        elif not trends_data or trends_data["audit_count"] == 0:
            st.info("No historical bills recorded for this facility yet.")
        else:
            df_t = pd.DataFrame(trends_data["trends"]).set_index("billing_period")
            c1, c2 = st.columns(2)
            with c1:
                st.subheader("Monthly Consumption (kWh)")
                st.bar_chart(df_t[["units_kwh"]])
            with c2:
                st.subheader("Monthly Bill Expense (INR)")
                st.bar_chart(df_t[["bill_amount_inr"]])
            if df_t["power_factor"].notna().any():
                st.subheader("Power Factor Trend")
                st.line_chart(df_t[["power_factor"]].dropna())
            st.dataframe(df_t, use_container_width=True)

# --- PAGE 5: SOLAR INTELLIGENCE ---
elif page == "Solar Intelligence":
    st.title("Solar What-If & Feasibility Simulator")
    st.caption("Compare capacities with rooftop feasibility, self-consumption vs. export tariff, payback, and CO₂ avoided.")

    if not st.session_state.audit_result:
        st.info("Run a **Bill Analysis** first to simulate solar capacities against your facility's consumption.")
    else:
        audit_id = st.session_state.audit_result["audit_id"]
        solar_m = st.session_state.audit_result.get("agent_outputs", {}).get("Solar Sizing", {})
        solar_metrics = solar_m.get("key_metrics", {})
        if solar_metrics:
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Recommended Solar", f"{solar_metrics.get('recommended_capacity_kw', 0)} kW")
            m2.metric("Est. Monthly Gen", f"{solar_metrics.get('estimated_monthly_generation_kwh', 0):,.0f} kWh")
            m3.metric("Required Rooftop", f"{solar_metrics.get('required_rooftop_sqm', 0):,.0f} sq. m")
            m4.metric("Est. Install Cost", f"INR {solar_metrics.get('estimated_installation_cost_inr', 0):,.0f}")
            with st.expander("Baseline Solar Sizing Assumptions"):
                for note in solar_m.get("assumptions", []):
                    st.write(f"- {note}")

        c1, c2, c3 = st.columns(3)
        selected_caps = c1.multiselect("Capacities (kW)", [10.0, 15.0, 20.0, 30.0, 50.0, 80.0], default=[10.0, 15.0, 20.0])
        custom_cap = c2.number_input("Custom Capacity (kW, optional)", min_value=0.0, value=0.0, step=5.0)
        export_tariff = c3.number_input("Export Tariff (INR/kWh)", min_value=0.0, value=3.5, step=0.5)
        default_roof = float(active_facility["available_rooftop_sqm"]) if active_facility and active_facility.get("available_rooftop_sqm") else 0.0
        roof_label = (
            f"Available Rooftop Area (sq. m, facility: {default_roof:.0f} sq. m, 0 = unspecified)"
            if default_roof > 0
            else "Available Rooftop Area (sq. m, optional; 0 = unspecified)"
        )
        roof_sqm = st.number_input(roof_label, min_value=0.0, value=default_roof, step=50.0)

        caps = sorted(set(selected_caps + ([custom_cap] if custom_cap > 0 else [])))
        if not caps:
            st.warning("Select at least one capacity or enter a custom capacity > 0 kW.")
        if caps and st.button("Run Solar Simulation", type="primary"):
            payload: dict[str, Any] = {
                "audit_id": audit_id,
                "capacities_kw": caps,
                "export_tariff_inr_per_kwh": export_tariff,
            }
            if roof_sqm > 0:
                payload["available_rooftop_sqm"] = roof_sqm
            sim_res, err = _api_post_json("/api/v1/solar/what-if", payload)
            if err:
                st.error(err)
            else:
                df_sim = pd.DataFrame(sim_res["scenarios"])
                st.dataframe(df_sim, use_container_width=True)
                st.bar_chart(df_sim.set_index("capacity_kw")[["net_annual_savings_inr", "installation_cost_inr"]])

# --- PAGE 6: AI ADVISOR & REPORTS ---
elif page == "AI Advisor & Reports":
    st.title("AI Energy Advisor & Business Reports")
    if not st.session_state.audit_result:
        st.info("Run a **Bill Analysis** first to chat with EnerGenie and download your PDF advisory report.")
    else:
        res = st.session_state.audit_result
        audit_id = res["audit_id"]

        if res.get("is_mock_llm"):
            st.warning(f"**Offline Mock Mode (`{res.get('model_id')}`):** Live Google Gemini credentials (`GEMINI_API_KEY`) are not configured.")
        else:
            st.success(f"**Live Gemini Connected (`{res.get('model_id')}`)**")

        c_left, c_right = st.columns([1.2, 1])
        with c_left:
            st.subheader("Executive Advisory & Policy Citations")
            st.write(res.get("ai_explanation", ""))
            for cit in res.get("policy_citations", []):
                with st.expander(f"{cit['document_name']} ({cit['publication_or_update_date']})"):
                    st.write(f"**Eligibility:** {cit['eligibility_conditions']}")
                    st.write(f"**Details:** {cit['relevant_extracted_information']}")
                    st.write(f"**Official Source:** {cit['official_source_url']}")
            st.divider()
            st.markdown(f"### [Download Branded PDF Report]({BACKEND_URL}/api/v1/reports/{audit_id}/pdf)")

        with c_right:
            st.subheader("Ask EnerGenie AI Advisor")
            user_q = st.text_input("Ask about your bill, solar sizing, ROI, or government policies:")
            if st.button("Send Question") and user_q.strip():
                ans, err = _api_post_json("/api/v1/chat", {"audit_id": audit_id, "question": user_q.strip()})
                if err:
                    st.error(err)
                else:
                    st.session_state.chat_history.append(
                        (user_q, ans["answer"], ans["is_mock_llm"], ans.get("policy_citations", []))
                    )
            for item in st.session_state.chat_history:
                q, a, is_mock = item[0], item[1], item[2]
                cits = item[3] if len(item) > 3 else []
                badge = " *(Offline Mock)*" if is_mock else " *(Gemini)*"
                st.markdown(f"**You:** {q}")
                st.markdown(f"**EnerGenie{badge}:** {a}")
                for cit in cits:
                    st.caption(
                        f"Source: {cit.get('document_name')} ({cit.get('publication_or_update_date')}) — {cit.get('official_source_url')}"
                    )
