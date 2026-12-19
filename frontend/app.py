"""EnerGenie 2.0 — Enterprise SME Energy Intelligence Platform (Streamlit)."""

import os
from typing import Any, Optional

import httpx
import pandas as pd
import streamlit as st

BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000")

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
        df_audits = pd.DataFrame(audits)[["consumer_name", "billing_period", "units_kwh", "bill_amount_inr", "power_factor", "created_at"]]
        st.dataframe(df_audits, use_container_width=True)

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
                    st.error(err)
                else:
                    st.success(f"Facility '{created['facility_name']}' registered (ID: {created['id']}). Select it in the sidebar!")

    if facilities:
        st.subheader("Registered Facilities")
        st.dataframe(pd.DataFrame(facilities), use_container_width=True)

# --- PAGE 3: BILL ANALYSIS & SPECIALIST AGENTS ---
elif page == "Bill Analysis":
    st.title("Intelligent Electricity Bill Analysis")
    st.caption("Upload a PDF/TXT bill or enter metrics manually. Missing fields are never fabricated.")

    col_in, col_out = st.columns([1, 1.4])
    with col_in:
        uploaded_file = st.file_uploader("Upload Electricity Bill (PDF / TXT)", type=["pdf", "txt"])
        rooftop_override = st.number_input("Rooftop Area Override (sq. m, optional)", min_value=0.0, value=0.0, step=50.0)
        st.divider()
        st.subheader("Manual Entry (Fallback)")
        manual_name = st.text_input("Consumer Name", value=active_facility["facility_name"] if active_facility else "")
        manual_kwh = st.number_input("Units Consumed (kWh)", min_value=0.0, value=12000.0, step=500.0)
        manual_amount = st.number_input("Total Bill Amount (INR)", min_value=0.0, value=118500.0, step=1000.0)
        manual_pf = st.number_input("Power Factor (0.0 - 1.0, optional)", min_value=0.0, max_value=1.0, value=0.86, step=0.01)
        run_btn = st.button("Run 4-Agent Energy Advisory", type="primary", use_container_width=True)

    if run_btn:
        with st.status("Executing deterministic calculators, 4 specialist agents & policy RAG...", expanded=True) as status:
            try:
                data: dict[str, str] = {}
                if active_facility_id:
                    data["facility_id"] = active_facility_id
                if rooftop_override > 0:
                    data["available_rooftop_sqm"] = str(rooftop_override)

                if uploaded_file is not None:
                    files = {"file": (uploaded_file.name, uploaded_file.getvalue(), uploaded_file.type or "application/octet-stream")}
                    resp = httpx.post(f"{BACKEND_URL}/api/v1/bills/analyze", data=data, files=files, timeout=60.0)
                else:
                    data.update(
                        {
                            "consumer_name": manual_name,
                            "units_kwh": str(manual_kwh),
                            "bill_amount_inr": str(manual_amount),
                            "power_factor": str(manual_pf) if manual_pf > 0 else "",
                        }
                    )
                    resp = httpx.post(f"{BACKEND_URL}/api/v1/bills/analyze", data=data, timeout=60.0)

                if resp.status_code != 200:
                    status.update(label="Analysis failed", state="error")
                    st.error(f"Backend error ({resp.status_code}): {resp.text}")
                else:
                    st.session_state.audit_result = resp.json()
                    st.session_state.chat_history = []
                    status.update(label="Analysis complete!", state="complete")
            except httpx.RequestError as exc:
                status.update(label="Connection error", state="error")
                st.error(f"Cannot reach backend at {BACKEND_URL}: {exc}")

    with col_out:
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
        c1, c2, c3 = st.columns(3)
        selected_caps = c1.multiselect("Capacities (kW)", [10.0, 15.0, 20.0, 30.0, 50.0, 80.0], default=[10.0, 15.0, 20.0])
        custom_cap = c2.number_input("Custom Capacity (kW, optional)", min_value=0.0, value=0.0, step=5.0)
        export_tariff = c3.number_input("Export Tariff (INR/kWh)", min_value=0.0, value=3.5, step=0.5)
        default_roof = float(active_facility["available_rooftop_sqm"]) if active_facility and active_facility.get("available_rooftop_sqm") else 0.0
        roof_sqm = st.number_input("Available Rooftop Area (sq. m, 0 = unspecified)", min_value=0.0, value=default_roof, step=50.0)

        caps = sorted(set(selected_caps + ([custom_cap] if custom_cap > 0 else [])))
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
            st.warning(f"**Offline Mock Mode (`{res.get('model_id')}`):** Live IBM Granite credentials are not configured.")
        else:
            st.success(f"**Live IBM Granite Connected (`{res.get('model_id')}`)**")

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
                    st.session_state.chat_history.append((user_q, ans["answer"], ans["is_mock_llm"]))
            for q, a, is_mock in st.session_state.chat_history:
                badge = " *(Offline Mock)*" if is_mock else " *(IBM Granite)*"
                st.markdown(f"**You:** {q}")
                st.markdown(f"**EnerGenie{badge}:** {a}")
