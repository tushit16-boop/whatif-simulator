# 📦 Warehouse What-If Simulator

An interactive, enterprise-style what-if decision-support tool for warehouse
operations — built for the scenario of Sparsh (warehouse owner, Dubai) selling
toy cars to Shashank, but every variable is fully configurable so it works for
any order size, product, or route.

## Quick Start

```bash
pip install -r requirements.txt
streamlit run app.py
```

Then open the URL Streamlit prints (usually `http://localhost:8501`).

## What it does

Change any input in the left sidebar — order quantity, price, warehouse
capacity, delivery method, fuel price, discounts, unexpected disruptions,
seasonality, and more — and the entire dashboard recomputes instantly:
Revenue, Cost, Profit, Inventory, Warehouse Utilization, Delivery ETA,
Transportation Cost, Fulfillment Status, Customer Satisfaction, Risk Level,
and an AI-style recommendation ("Restock immediately", "Split shipment",
"Use express delivery", etc.) with a plain-English reason for each.

Beyond the live dashboard, four additional tabs cover the "Advanced
Features" from the brief:

| Tab | What it shows |
|---|---|
| 📊 Dashboard | Live KPIs, cost breakdown, delivery timeline, utilization/risk/satisfaction gauges, AI insights, PDF export |
| 🎲 Monte Carlo | Randomizes demand, fuel price, and disruption events across hundreds of runs to show Best / Expected / Worst case profit & delivery time, plus probability of loss |
| 📐 Sensitivity Analysis | Sweeps one variable at a time to show its effect on profit/cost, plus a tornado chart ranking which levers matter most |
| 🔮 Forecasting | Projects demand, inventory (with restock triggers), and delivery time forward over N future periods |
| 🆚 Scenario Comparison | Save named scenarios (e.g. "10 units" / "100 units" / "1000 units"), compare them side-by-side in a table + chart, get an AI narrative on *why* one wins, and export a comparison PDF |

## Project structure

```
warehouse_simulator/
├── app.py                        # Streamlit entry point - layout & wiring only
├── requirements.txt
├── logic/                        # Pure business logic - no Streamlit/Plotly imports
│   ├── config.py                 # Every configurable default, rate, and threshold lives here
│   ├── simulation_engine.py      # compute_kpis() - the core financial/operational model
│   ├── recommendation_engine.py  # Rule-based "AI" recommendations + plain-English narratives
│   ├── monte_carlo.py            # Randomized multi-run simulation
│   ├── sensitivity.py            # One-variable sweeps + tornado chart data
│   ├── forecasting.py            # Demand / inventory / delivery projections
│   └── scenario_manager.py       # Save / compare named scenarios (storage-agnostic)
├── ui/
│   ├── sidebar.py                # All editable input widgets
│   ├── charts.py                 # Every Plotly figure builder
│   └── styles.py                 # Custom CSS + badge helpers
└── utils/
    └── pdf_export.py             # One-click PDF executive summary / comparison report
```

**Why this split matters:** `logic/` has zero UI dependencies, so every
calculation can be (and was, during development) unit-tested directly from a
Python shell without touching Streamlit. `ui/` only renders — it never
computes a KPI itself. If you want to swap Streamlit for a different
front end later, only `app.py`, `ui/`, and `utils/pdf_export.py`'s call sites
would need to change.

## Configurability

Nothing is hardcoded into the math. Day-to-day inputs (quantity, price,
inventory, distance, discounts, tax, events, etc.) are editable directly in
the sidebar. The rarer "business rules" — delivery-method speeds and costs,
priority multipliers, risk thresholds — live in `logic/config.py` as defaults
and are also exposed for live editing under the sidebar's **⚙️ Advanced
Business Rules** expander, so a business user can recalibrate the model
without touching code.

## Notes on the model

- **Cost of goods** is derived as a configurable % of selling price rather
  than a separate hardcoded unit cost, so pricing and margin move together.
- **Warehouse rent** is allocated to an order proportionally to the share of
  capacity it consumes for one day — a simplifying assumption, documented
  inline in `simulation_engine.py`, that keeps small orders from being
  unfairly burdened with a full month's rent.
- **Break-even quantity** and **ROI** use standard contribution-margin
  formulas and are approximations suitable for what-if exploration, not a
  substitute for a full cost-accounting system.
- The recommendation engine is a transparent rules layer (if/then over the
  computed KPIs), not a black box — every suggestion comes with a reason, so
  a warehouse manager can see exactly why an action was suggested.
