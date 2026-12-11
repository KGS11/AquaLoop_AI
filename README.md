# 💧 AquaLoop AI (HydroCortex)

**AquaLoop AI** is an industrial cooling-water intelligence platform that combines time-series water-quality forecasting, a deterministic explainable routing decision engine, and a 9-module interactive Streamlit dashboard. It helps cooling-tower and data-center operators maximize water reuse, reduce freshwater intake, track Water Usage Effectiveness (WUE), and prevent equipment scaling or fouling.

---

## Architecture & Pipeline

```mermaid
flowchart LR
    A["Raw Sensor Data<br/>(data/raw/01_hydrocortex_master_dataset.csv)"] --> B["02_prepare_ml_data.py<br/>Lag & Cyclic Features + 70/15/15 Split"]
    B --> C["03_train_forecasting.py<br/>Benchmark Persistence vs ML Models"]
    C --> D["03b_deploy_models.py<br/>Strict >=10% Beat-Persistence Gate"]
    B --> E["04_decision_engine.py<br/>Deterministic Routing Rules"]
    D --> F["05_streamlit_app.py<br/>9-Module Interactive Dashboard"]
    E --> F
    G["Live ESP32 CSV / Simulated Data"] --> F
```

---

## Project Structure

```text
AquaLoop-AI/
├── data/
│   ├── raw/
│   │   └── 01_hydrocortex_master_dataset.csv   # Master time-series dataset
│   └── processed/
│       ├── ml_full.csv                         # Engineered features + 30m targets
│       ├── ml_train.csv                        # 70% chronological train split
│       ├── ml_val.csv                          # 15% chronological validation split
│       ├── ml_test.csv                         # 15% chronological test split
│       └── model_comparison.csv                # Validation & test metrics across models
├── models/
│   ├── y_Demand_30m__deployed.joblib
│   ├── y_pH_30m__deployed.joblib
│   ├── y_TDS_30m__deployed.joblib
│   ├── y_Turbidity_30m__deployed.joblib
│   └── y_WQI_30m__deployed.joblib
├── notebooks/                                  # Exploratory analysis notebooks
└── src/
    ├── 02_prepare_ml_data.py                   # Data cleaning, 30m targets, lags, splits
    ├── 03_train_forecasting.py                 # Multi-model training & benchmarking
    ├── 03b_deploy_models.py                    # Deployment gate (ML vs Persistence)
    ├── 04_decision_engine.py                   # Standalone explainable routing engine
    └── 05_streamlit_app.py                     # 9-module Streamlit dashboard
```

---

## Dashboard Modules (`src/05_streamlit_app.py`)

The Streamlit application supports **Historical** (`data/processed/ml_test.csv`), **Live ESP32** (`data/live/esp32.csv`), and **Simulated** data sources, with configurable water-quality limits, treatment economics, and time-period replay:

| # | Module | Description |
|---|---|---|
| **01** | **Overview** | Live KPI cards (pH, TDS, Turbidity, Temperature, Conductivity), flow/makeup/blowdown metrics, system status (`Normal` / `Warning` / `Critical`), 30-minute predicted limit crossings, and cumulative freshwater saved. |
| **02** | **Water Quality** | Historical trend charts against reuse and treatment thresholds across monitored parameters. |
| **03** | **AI Predictions** | 30-, 60-, and 180-minute forecasts with 10th–90th percentile uncertainty bands and model-vs-persistence MAE benchmarks. |
| **04** | **What-If Simulator** | Interactive sliders to test hypothetical water-quality readings and immediately inspect the resulting routing decision. |
| **05** | **Water Routing** | Active routing recommendation (`REUSE`, `TREAT`, `DISCHARGE`, or `HOLD / VERIFY`) with parameter-level explanations and rejected-route rationale. |
| **06** | **Treatment Comparison** | Economic and recovery comparison between direct reuse, multi-stage treatment (Filtration / RO / Carbon / UV), and blowdown discharge. |
| **07** | **Sustainability** | Cumulative freshwater savings, recovery rates, and conservation tracking over time. |
| **08** | **Alerts & Explanation** | Sensor fault detection (missing readings, TDS/EC disagreement, sudden >50% jumps), threshold violations, and actionable next steps. |
| **09** | **Consumption / WUE** | 24-hour Water Usage Effectiveness (L/kWh) vs design goal, daily makeup/blowdown totals, and a scenario projector based on IT load, ambient temperature, and humidity. |

---

## Decision Engine Logic

Both `src/04_decision_engine.py` and the integrated engine in `src/05_streamlit_app.py` enforce deterministic, auditable routing rules:

1. **`HOLD / VERIFY`** — Triggered when sensor readings are missing, TDS and electrical conductivity disagree, sudden implausible spikes occur, model uncertainty is too high, or a discharge permit is unverified.
2. **`REUSE`** — All current and forecasted parameters remain within reuse limits; water is recirculated directly to the cooling loop.
3. **`TREAT`** — Reuse limits are exceeded, but water is within treatable limits and treatment economics are favorable (`water_price * scarcity * ro_recovery >= treat_opex + treat_kwh * tariff`).
4. **`DISCHARGE`** — Water is outside the treatable range or uneconomic to treat, and discharge is permitted.

---

## ML Forecasting & Benchmarking

- **Targets (30-minute horizon):** `y_TDS_30m`, `y_pH_30m`, `y_Turbidity_30m`, `y_Demand_30m`, `y_WQI_30m`.
- **Features:** Raw sensor measurements, 1/2/3-step lag features, rolling averages (in dashboard), and cyclic hour-of-day / day-of-week encodings (`sin`/`cos`). Leaky `Predicted_*` and decision columns are stripped before training.
- **Chronological Split:** 70% Train / 15% Validation / 15% Test (no shuffling to prevent temporal leakage).
- **Models Compared:** `Persistence`, `LinearRegression`, `RandomForest`, `GradientBoosting`, `HistGradientBoosting`.
- **Deployment Gate (`03b_deploy_models.py`):** An ML model is deployed only if it beats the persistence baseline by at least **10%** on **both** validation and test MAE; otherwise, persistence is deployed to avoid overfitting.

---

## Setup & Usage

### 1. Create a Virtual Environment & Install Dependencies

```powershell
python -m venv venv_local
.\venv_local\Scripts\Activate.ps1
pip install streamlit pandas numpy plotly scikit-learn joblib
```

### 2. Run the Streamlit Dashboard

Run from the `AquaLoop-AI` directory so relative `data/` paths resolve correctly:

```powershell
python -m streamlit run src/05_streamlit_app.py
```

Then open **http://localhost:8501** in your browser.

> **Note for Windows Smart App Control:** If Windows Application Control blocks `scikit-learn`'s native `.pyd` extensions, `src/05_streamlit_app.py` automatically falls back to a built-in pure-NumPy Ridge Regressor (`_NumpyRidgeRegressor`) so the dashboard remains fully operational.

### 3. Re-run the Offline ML Pipeline (Optional)

Pre-processed datasets and deployment maps are already included in `data/processed/` and `models/`. To regenerate them from `data/raw/01_hydrocortex_master_dataset.csv`:

```powershell
python src/02_prepare_ml_data.py
python src/03_train_forecasting.py
python src/03b_deploy_models.py
python src/04_decision_engine.py
```
