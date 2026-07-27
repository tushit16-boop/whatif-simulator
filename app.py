"""
app.py
-------
Entry point for the Warehouse What-If Simulator.

Run with:
    streamlit run app.py

Layout follows the brief:
    Left panel   -> editable inputs           (ui/sidebar.py)
    Middle       -> graphs                    (this file, using ui/charts.py)
    Right panel  -> KPIs                       (this file)
    Bottom       -> AI insights                (this file, using logic/recommendation_engine.py)

This file is intentionally "thin": it wires the pieces together and lays out
the page. All calculations live in logic/, all chart construction lives in
ui/charts.py, and PDF generation lives in utils/pdf_export.py.
"""

from __future__ import annotations
import copy
import streamlit as st
import pandas as pd

from logic.config import (
    SimulationConfig, DEFAULT_INPUTS, DEFAULT_IDENTITY, DELIVERY_METHODS,
    PRIORITY_LEVELS, SEASONAL_LEVELS, UNEXPECTED_EVENTS, THRESHOLDS,
    MONTE_CARLO_DEFAULTS, SENSITIVITY_VARIABLES,
)
from logic.simulation_engine import compute_kpis, merge_with_defaults
from logic.recommendation_engine import generate_recommendations, generate_narrative, compare_scenarios_narrative
from logic.monte_carlo import run_monte_carlo
from logic.sensitivity import run_sensitivity, run_tornado
from logic.forecasting import forecast_demand, forecast_inventory, forecast_delivery
from logic.scenario_manager import save_scenario, delete_scenario, comparison_table, get_kpis_by_scenario

from ui.sidebar import render_sidebar
from ui.styles import CUSTOM_CSS, priority_badge, risk_badge
from ui import charts
from utils.pdf_export import build_scenario_pdf, build_comparison_pdf


# ----------------------------------------------------------------------
# Page setup
# ----------------------------------------------------------------------
st.set_page_config(page_title="Warehouse What-If Simulator", page_icon="📦", layout="wide")
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


# ----------------------------------------------------------------------
# Session state initialisation (runs once per browser session)
# ----------------------------------------------------------------------
def _init_state():
    if "initialized" in st.session_state:
        return
    st.session_state["initialized"] = True
    st.session_state["inputs"] = copy.deepcopy(DEFAULT_INPUTS)
    st.session_state["config_overrides"] = {
        "delivery_methods": copy.deepcopy(DELIVERY_METHODS),
        "thresholds": copy.deepcopy(THRESHOLDS),
    }
    st.session_state["scenarios"] = {}
    st.session_state["mc_result"] = None
    st.session_state["scenario_name_input"] = "Scenario (10 units)"


_init_state()


def build_config() -> SimulationConfig:
    """Assemble a SimulationConfig from defaults + any advanced-panel overrides."""
    overrides = st.session_state["config_overrides"]
    return SimulationConfig(
        delivery_methods=overrides["delivery_methods"],
        priority_levels=PRIORITY_LEVELS,
        seasonal_levels=SEASONAL_LEVELS,
        unexpected_events=UNEXPECTED_EVENTS,
        thresholds=overrides["thresholds"],
    )


# ----------------------------------------------------------------------
# Sidebar (left panel - editable inputs)
# ----------------------------------------------------------------------
render_sidebar()

if st.session_state.get("action_reset"):
    st.session_state["inputs"] = copy.deepcopy(DEFAULT_INPUTS)
    st.session_state["config_overrides"] = {
        "delivery_methods": copy.deepcopy(DELIVERY_METHODS),
        "thresholds": copy.deepcopy(THRESHOLDS),
    }
    st.toast("Inputs reset to defaults.", icon="🔄")
    st.rerun()

config = build_config()
inputs = merge_with_defaults(st.session_state["inputs"])
kpis = compute_kpis(inputs, config)

if st.session_state.get("action_run"):
    st.toast("Simulation recomputed with the current inputs.", icon="▶️")
narrative = generate_narrative(inputs, kpis)
recommendations = generate_recommendations(inputs, kpis, config)

if st.session_state.get("action_save_scenario"):
    name = st.session_state["scenario_name_input"].strip() or f"Scenario ({int(inputs['order_quantity'])} units)"
    save_scenario(st.session_state["scenarios"], name, inputs, config)
    st.toast(f"Saved '{name}'. See the Scenario Comparison tab.", icon="💾")

if st.session_state.get("action_goto_compare"):
    st.toast("Scroll to the 'Scenario Comparison' tab below.", icon="📊")


# ----------------------------------------------------------------------
# Header
# ----------------------------------------------------------------------
st.title("📦 Warehouse What-If Simulator")
st.caption(
    f"Owner: **{DEFAULT_IDENTITY['warehouse_owner']}** · Customer: **{DEFAULT_IDENTITY['customer_name']}** · "
    f"Product: **{DEFAULT_IDENTITY['product_name']}** · Location: **{DEFAULT_IDENTITY['location']}** — "
    f"enterprise-grade decision support, modeled on the tools used by DHL, Amazon, and Maersk."
)

# Top-line KPI strip
k1, k2, k3, k4, k5, k6 = st.columns(6)
k1.metric("Revenue", f"{kpis['revenue']:,.2f}")
k2.metric("Total Cost", f"{kpis['total_cost']:,.2f}")
k3.metric("Profit", f"{kpis['profit']:,.2f}", delta=f"{kpis['roi_pct']:.1f}% ROI")
k4.metric("Fulfillment", kpis["fulfillment_status"])
k5.metric("Delivery ETA", f"{kpis['total_delivery_hours']:.1f} h")
k6.metric("Satisfaction", f"{kpis['customer_satisfaction']:.0f}/100")

st.markdown("---")


# ----------------------------------------------------------------------
# Tabs
# ----------------------------------------------------------------------
tab_dash, tab_mc, tab_sens, tab_forecast, tab_compare = st.tabs(
    ["📊 Dashboard", "🎲 Monte Carlo", "📐 Sensitivity Analysis", "🔮 Forecasting", "🆚 Scenario Comparison"]
)


# ================= DASHBOARD TAB =================
with tab_dash:
    col_main, col_kpi = st.columns([2, 1])

    with col_main:
        r1c1, r1c2 = st.columns(2)
        r1c1.plotly_chart(charts.revenue_cost_profit_bar(kpis), use_container_width=True)
        r1c2.plotly_chart(charts.cost_breakdown_pie(kpis), use_container_width=True)

        r2c1, r2c2 = st.columns(2)
        r2c1.plotly_chart(charts.delivery_timeline(kpis), use_container_width=True)
        r2c2.plotly_chart(charts.inventory_dashboard(kpis, inputs["warehouse_capacity"]), use_container_width=True)

    with col_kpi:
        st.plotly_chart(charts.warehouse_utilization_gauge(kpis["utilization_before_pct"], config.thresholds["high_utilization_pct"], config.thresholds["critical_utilization_pct"]), use_container_width=True)
        st.plotly_chart(charts.risk_meter_gauge(kpis["risk_factors"]), use_container_width=True)
        st.plotly_chart(charts.satisfaction_gauge(kpis["customer_satisfaction"]), use_container_width=True)

        st.markdown("##### Full KPI Sheet")
        kpi_table = pd.DataFrame({
            "Metric": [
                "Effective Demand", "Fulfillable Qty", "Shortfall", "Inventory Remaining",
                "Transportation Cost", "Trips Required", "Warehouse Utilization %",
                "Break-even Qty", "Risk Level",
            ],
            "Value": [
                f"{kpis['effective_demand']:.0f}", f"{kpis['fulfillable_qty']:.0f}", f"{kpis['shortfall']:.0f}",
                f"{kpis['inventory_remaining']:.0f}", f"{kpis['transportation_cost']:.2f}", f"{kpis['trips']}",
                f"{kpis['utilization_before_pct']:.1f}%", f"{kpis['break_even_qty']:.1f}", kpis["risk_level"],
            ],
        })
        st.dataframe(kpi_table, hide_index=True, use_container_width=True)

    st.markdown("### 🧠 AI Insights")
    st.markdown(f'<div class="insight-box">{narrative} {risk_badge(kpis["risk_level"])}</div>', unsafe_allow_html=True)

    st.markdown("##### Suggested Actions")
    for rec in recommendations:
        st.markdown(f'{priority_badge(rec["priority"])} **{rec["action"]}** — {rec["reason"]}', unsafe_allow_html=True)

    st.markdown("---")
    pdf_bytes = build_scenario_pdf(DEFAULT_IDENTITY, inputs, kpis, narrative, recommendations, st.session_state["scenario_name_input"])
    st.download_button("⬇️ Export PDF (this scenario)", data=pdf_bytes, file_name="warehouse_scenario_report.pdf", mime="application/pdf")


# ================= MONTE CARLO TAB =================
with tab_mc:
    st.markdown("#### Monte Carlo Simulation")
    st.caption("Randomizes demand and fuel price, and rolls the dice on unexpected events, across many simulated runs to show a realistic range of outcomes rather than a single point estimate.")

    c1, c2, c3, c4 = st.columns(4)
    n_sim = c1.slider("Number of simulations", 100, 2000, MONTE_CARLO_DEFAULTS["n_simulations"], step=100)
    demand_vol = c2.slider("Demand volatility %", 0.0, 50.0, MONTE_CARLO_DEFAULTS["demand_volatility_pct"])
    fuel_vol = c3.slider("Fuel price volatility %", 0.0, 50.0, MONTE_CARLO_DEFAULTS["fuel_volatility_pct"])
    event_prob = c4.slider("Chance any event fires %", 0.0, 100.0, MONTE_CARLO_DEFAULTS["event_probability_pct"])

    if st.button("🎲 Run Monte Carlo Simulation"):
        with st.spinner("Running simulations..."):
            st.session_state["mc_result"] = run_monte_carlo(inputs, config, n_sim, demand_vol, fuel_vol, event_prob)

    mc_result = st.session_state.get("mc_result")
    if mc_result:
        s = mc_result["summary"]
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Worst Case Profit (5th pct)", f"{s['worst_case_profit']:,.2f}")
        m2.metric("Expected Profit (median)", f"{s['expected_profit']:,.2f}")
        m3.metric("Best Case Profit (95th pct)", f"{s['best_case_profit']:,.2f}")
        m4.metric("Probability of Loss", f"{s['probability_of_loss_pct']:.1f}%")

        cc1, cc2 = st.columns(2)
        cc1.plotly_chart(charts.monte_carlo_histogram(mc_result["runs"], "profit", "Profit Distribution"), use_container_width=True)
        cc2.plotly_chart(charts.monte_carlo_histogram(mc_result["runs"], "total_delivery_hours", "Delivery Time Distribution"), use_container_width=True)
        st.caption(f"Expected delivery time: {s['expected_delivery_hours']:.1f}h · Worst case (95th pct): {s['worst_case_delivery_hours']:.1f}h · Best case: {s['best_case_delivery_hours']:.1f}h")
    else:
        st.info("Set your parameters and click 'Run Monte Carlo Simulation' to see the range of possible outcomes.")


# ================= SENSITIVITY TAB =================
with tab_sens:
    st.markdown("#### Sensitivity Analysis")
    st.caption("See how Profit and Total Cost respond as a single variable moves, holding everything else constant.")

    var_choice = st.selectbox("Variable to test", SENSITIVITY_VARIABLES, format_func=lambda v: v.replace("_", " ").title())
    pct_range = st.slider("Sweep range (± %)", 10, 90, 50)

    sens_df = run_sensitivity(inputs, config, var_choice, pct_range=pct_range, steps=11)
    st.plotly_chart(charts.sensitivity_line(sens_df, var_choice.replace("_", " ").title()), use_container_width=True)

    st.markdown("##### Tornado Chart — Which Levers Matter Most to Profit?")
    tornado_df = run_tornado(inputs, config, SENSITIVITY_VARIABLES, pct_swing=20.0)
    st.plotly_chart(charts.tornado_chart(tornado_df), use_container_width=True)


# ================= FORECASTING TAB =================
with tab_forecast:
    st.markdown("#### Demand, Inventory & Delivery Forecast")
    fc1, fc2, fc3 = st.columns(3)
    periods = fc1.slider("Periods to project", 3, 24, 12)
    growth = fc2.slider("Demand growth per period %", -20.0, 50.0, 2.0)
    drift = fc3.slider("Distance/network drift per period %", -10.0, 10.0, 0.0)

    demand_df = forecast_demand(inputs, config, periods, growth)
    inventory_df = forecast_inventory(inputs, config, periods, growth)
    delivery_df = forecast_delivery(inputs, config, periods, drift)

    fcol1, fcol2, fcol3 = st.columns(3)
    fcol1.plotly_chart(charts.forecast_line(demand_df, "period", "forecast_demand", "Demand Forecast"), use_container_width=True)
    fcol2.plotly_chart(charts.forecast_line(inventory_df, "period", "projected_inventory", "Inventory Forecast"), use_container_width=True)
    fcol3.plotly_chart(charts.forecast_line(delivery_df, "period", "forecast_delivery_hours", "Delivery Time Forecast"), use_container_width=True)

    restocks = inventory_df[inventory_df["restocked_this_period"]]["period"].tolist()
    if restocks:
        st.caption(f"Projected restock triggers at period(s): {', '.join(str(int(p)) for p in restocks)}")


# ================= SCENARIO COMPARISON TAB =================
with tab_compare:
    st.markdown("#### Baseline vs Scenario Comparison")
    st.caption("Save scenarios from the sidebar (e.g. 10 / 100 / 1000 toy cars) and compare them side by side.")

    scenarios = st.session_state["scenarios"]
    if not scenarios:
        st.info("No scenarios saved yet. Set your inputs in the sidebar, name the scenario, and click 'Save Scenario'.")
    else:
        comp_df = comparison_table(scenarios)
        st.dataframe(comp_df, use_container_width=True)

        metric_choice = st.selectbox("Chart metric", ["Profit", "Revenue", "Total Cost", "ROI %", "Delivery Hours", "Satisfaction"])
        st.plotly_chart(charts.scenario_comparison_bar(comp_df, metric_choice), use_container_width=True)

        st.markdown("##### AI Comparison Insight")
        comp_narrative = compare_scenarios_narrative(get_kpis_by_scenario(scenarios))
        st.markdown(f'<div class="insight-box">{comp_narrative}</div>', unsafe_allow_html=True)

        comp_pdf = build_comparison_pdf(DEFAULT_IDENTITY, comp_df, comp_narrative)
        st.download_button("⬇️ Export PDF (comparison)", data=comp_pdf, file_name="warehouse_scenario_comparison.pdf", mime="application/pdf")

        st.markdown("##### Manage Scenarios")
        del_choice = st.selectbox("Delete a scenario", ["-"] + list(scenarios.keys()))
        if del_choice != "-" and st.button(f"🗑️ Delete '{del_choice}'"):
            delete_scenario(scenarios, del_choice)
            st.rerun()
