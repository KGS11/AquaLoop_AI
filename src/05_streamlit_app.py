"""
HydroCortex / AquaLoop AI - 9-module Neo-Brutalism industrial dashboard.
Install: pip install streamlit pandas numpy plotly scikit-learn
Run:     python -m streamlit run src/05_streamlit_app.py
Data:    data/processed/ml_test.csv (historical), data/live/esp32.csv (live), else simulated.
"""
from pathlib import Path
import sys
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
from notification_engine import (
    FILTER_CATEGORIES,
    NotificationStore,
    evaluate_decision_with_safety,
)
from ui_theme import (
    BAR_FILLS,
    CHART_SERIES,
    inject_theme_css,
    nb_bar_fig,
    nb_gauge_fig,
    nb_line_fig,
    render_alert_box,
    render_browser_notification_controls,
    render_hero_banner,
    render_kpi_grid,
    render_mobile_bottom_nav,
    render_mobile_more_sheet,
    render_mobile_topbar,
    render_notification_card,
    render_routing_banner,
    render_routing_matrix,
    render_section_header,
    render_sidebar_brand,
    render_sidebar_status,
    render_treatment_cards,
    style_plotly,
)

try:
    from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
    SKLEARN_AVAILABLE = True
except (ImportError, OSError):
    SKLEARN_AVAILABLE = False

    class _NumpyRidgeRegressor:
        """Pure-NumPy ridge regression fallback when scikit-learn DLLs are unavailable."""
        def __init__(self, alpha=1.0, **_kwargs):
            self.alpha = alpha
            self.col_mean_ = None
            self.col_std_ = None
            self.coef_ = None
            self.intercept_ = 0.0

        def _prep(self, X, fit=False):
            arr = np.asarray(X, dtype=float)
            if arr.ndim == 1:
                arr = arr.reshape(-1, 1)
            if fit:
                with np.errstate(all="ignore"):
                    mean = np.nanmean(arr, axis=0)
                mean = np.where(np.isfinite(mean), mean, 0.0)
                filled = np.where(np.isfinite(arr), arr, mean)
                std = filled.std(axis=0)
                std = np.where(std > 1e-8, std, 1.0)
                self.col_mean_, self.col_std_ = mean, std
            else:
                filled = np.where(np.isfinite(arr), arr, self.col_mean_)
            return (filled - self.col_mean_) / self.col_std_

        def fit(self, X, y):
            Xn = self._prep(X, fit=True)
            yn = np.asarray(y, dtype=float)
            mask = np.isfinite(yn)
            Xn, yn = Xn[mask], yn[mask]
            if len(yn) == 0:
                self.coef_ = np.zeros(Xn.shape[1])
                self.intercept_ = 0.0
                return self
            self.intercept_ = float(yn.mean())
            yc = yn - self.intercept_
            a = Xn.T @ Xn + self.alpha * np.eye(Xn.shape[1])
            self.coef_ = np.linalg.solve(a, Xn.T @ yc)
            return self

        def predict(self, X):
            Xn = self._prep(X, fit=False)
            return self.intercept_ + Xn @ self.coef_

    HistGradientBoostingRegressor = _NumpyRidgeRegressor
    RandomForestRegressor = _NumpyRidgeRegressor

st.set_page_config(page_title="AquaLoop AI | HydroCortex", page_icon="💧", layout="wide")
inject_theme_css()

S = st.session_state
HIST_CSV = Path("data/processed/ml_test.csv")
_PRO_HAC_CSV = Path(r"C:\Users\hp\Desktop\pro_hac_1\sensor_data.csv")
LIVE_CSV = _PRO_HAC_CSV if _PRO_HAC_CSV.exists() else Path("data/live/esp32.csv")
PARAMS = {"ph": ("pH", ""), "tds": ("TDS", "mg/L"), "turb": ("Turbidity", "NTU"),
          "temp": ("Temperature", "°C"), "ec": ("Conductivity", "µS/cm")}
ALIASES = {"ts": ["Timestamp", "timestamp"], "system": ["cooling_system_id"],
           "ph": ["Feed_pH", "pH"], "tds": ["Feed_TDS_mgL", "TDS", "tds_ppm"],
           "turb": ["Feed_Turbidity_NTU", "turbidity"], "temp": ["Water_Temp_C", "temperature", "temperature_c"],
           "ec": ["Conductivity_uScm", "electrical_conductivity"],
           "flow": ["Inlet_Flow_Lh", "flow_rate"], "makeup": ["makeup_water"],
           "blowdown": ["blowdown_volume"], "it_kw": ["IT_load"],
           "amb_temp": ["ambient_temperature"], "amb_rh": ["ambient_humidity"],
           "demand": ["Cooling_Water_Demand_Lh"], "saved": ["Freshwater_Saved_L"],
           "recovery": ["Recovery_Rate_Pct"], "wue": ["WUE_L_per_kWh"],
           "wqi": ["Water_Quality_Index", "wqi"]}


# ================= DATA =================
def simulate(n=4320):
    r = np.random.default_rng(7)
    ts = pd.date_range(end=pd.Timestamp.now().floor("10min"), periods=n, freq="10min")
    day = np.sin(2 * np.pi * (ts.hour + ts.minute / 60 - 9) / 24)
    tds = 850 + 250 * np.sin(np.arange(n) / 180) + r.normal(0, 25, n)
    it = 500 + 80 * day + r.normal(0, 10, n)
    amb, rh = 27 + 5 * day + r.normal(0, .5, n), 65 - 15 * day + r.normal(0, 2, n)
    use = it * (1.4 + .03 * (amb - 27) - .004 * (rh - 65))
    return pd.DataFrame({
        "ts": ts, "ph": 7.6 + .35 * np.sin(np.arange(n) / 250) + r.normal(0, .05, n),
        "tds": tds, "turb": np.clip(6 + 3 * np.sin(np.arange(n) / 90) + r.normal(0, .8, n), 0, None),
        "temp": 31 + 3 * day + r.normal(0, .3, n), "ec": tds / .65 + r.normal(0, 20, n),
        "flow": use * 1.1, "makeup": use, "blowdown": use / 4, "it_kw": it,
        "amb_temp": amb, "amb_rh": rh, "demand": use})


@st.cache_data(ttl=3)
def load(source, evap, coc, turb_clear_v=3.45, assume_ph=True):
    path = {"Historical": HIST_CSV, "Live ESP32": LIVE_CSV}.get(source)
    d = pd.read_csv(path) if path else simulate()
    for new, names in ALIASES.items():
        found = next((c for c in names if c in d.columns), None)
        if found and new not in d:
            d[new] = d[found]
    est = []

    def fill(col, values, note=True):
        if col not in d:
            d[col] = values
            if note:
                est.append(col)

    d["ts"] = pd.to_datetime(d["ts"])
    d = d.sort_values("ts").reset_index(drop=True)
    # Derive turbidity (NTU) from ESP32 analog turbidity sensor voltage using clear-water baseline
    if "turb" not in d and ("turbidity_sensor_out_v" in d or "turbidity_esp32_v" in d):
        v_out = pd.to_numeric(
            d["turbidity_sensor_out_v"] if "turbidity_sensor_out_v" in d else d["turbidity_esp32_v"] * 2.0,
            errors="coerce",
        )
        span = max(turb_clear_v - 2.0, 0.5)
        ntu = np.where(
            v_out.isna(),
            np.nan,
            np.where(
                v_out >= turb_clear_v,
                0.0,
                np.clip(((turb_clear_v - v_out) / span) * 100.0, 0.0, 3000.0),
            ),
        )
        d["turb"] = ntu
        est.append(f"turb (0 NTU @ {turb_clear_v:.2f}V)")
    if source == "Live ESP32" and "ph" not in d and assume_ph:
        d["ph"] = 7.0
        est.append("ph (assumed 7.0)")
    for c in ["ph", "tds", "turb", "temp"]:
        fill(c, np.nan)
        d[c] = pd.to_numeric(d[c], errors="coerce")
    fill("system", "ESP32-Loop" if source == "Live ESP32" else "Loop-A", False)
    fill("ec", d["tds"] / .65)
    fill("flow", d.get("demand", 1000.0))
    fill("demand", d["flow"])
    if "it_kw" not in d:
        fill("it_kw", d["demand"] / d["wue"].replace(0, np.nan) if "wue" in d else 500.0)
    e = d["it_kw"] * evap
    fill("blowdown", e / (coc - 1))
    fill("makeup", e + d["blowdown"])
    fill("wue", d["makeup"] / d["it_kw"])
    fill("recovery", 70.0)
    fill("amb_temp", np.nan)
    fill("amb_rh", np.nan)
    step = d.groupby("system")["ts"].diff().median()
    step_h = step.total_seconds() / 3600 if pd.notna(step) and step.total_seconds() > 0 else 1 / 30
    fill("saved", np.where(d["tds"] <= 1000, d["flow"], d["flow"] * d["recovery"] / 100) * step_h)
    return d, est, step_h


# ================= MODELS =================
FEATS = ["ph", "tds", "turb", "temp", "ec", "flow", "makeup", "blowdown"]


def features(d):
    parts = [d[FEATS]]
    parts += [d[list(PARAMS)].shift(k).add_suffix(f"_lag{k}") for k in (1, 3, 6)]
    parts.append(d[list(PARAMS)].rolling(6, min_periods=1).mean().add_suffix("_mean"))
    return pd.concat(parts, axis=1)


@st.cache_resource(show_spinner="Training and benchmarking forecast models…")
def train(d, step_h):
    """Per target and horizon: gradient boosting is used only if it beats persistence."""
    d = d.tail(6000).reset_index(drop=True)
    X, out = features(d), {}
    for mins in (30, 60, 180):
        h = max(1, round(mins / 60 / step_h))
        for p in PARAMS:
            y = d[p].shift(-h)
            idx = np.where(y.notna() & d[p].notna())[0]
            if len(idx) < 100:
                out[p, mins] = dict(model=None, lo=0, hi=0, mae=np.nan, base=np.nan, rel=1)
                continue
            a, b = int(len(idx) * .7), int(len(idx) * .85)
            tr, va, te = idx[:max(a - h, 1)], idx[a:b - h], idx[b:]
            m = HistGradientBoostingRegressor(max_iter=60, max_depth=3, learning_rate=.08)
            m.fit(X.iloc[tr], y.iloc[tr] - d[p].iloc[tr])
            pred = d[p].iloc[va] + m.predict(X.iloc[va])
            use = (y.iloc[va] - pred).abs().mean() < .98 * (y.iloc[va] - d[p].iloc[va]).abs().mean()
            res = y.iloc[va] - (pred if use else d[p].iloc[va])
            test = d[p].iloc[te] + (m.predict(X.iloc[te]) if use else 0)
            mae = (y.iloc[te] - test).abs().mean()
            out[p, mins] = dict(
                model=m if use else None, lo=res.quantile(.1), hi=res.quantile(.9), mae=mae,
                base=(y.iloc[te] - d[p].iloc[te]).abs().mean(),
                rel=(res.quantile(.9) - res.quantile(.1)) / (abs(d[p].mean()) + 1e-9))
    return out


def forecast(window, models, mins):
    X = features(window).tail(1)
    out = {}
    for p in PARAMS:
        m, now = models[p, mins], window[p].iloc[-1]
        val = now + (m["model"].predict(X)[0] if m["model"] else 0)
        out[p] = (val, val + min(m["lo"], 0), val + max(m["hi"], 0))
    return out


def trend_hours(series, limit):
    s = series.dropna().tail(max(10, round(3 / STEP_H)))
    if len(s) < 10 or s.iloc[-1] >= limit:
        return None
    x = np.arange(len(s))
    slope = np.polyfit(x, s, 1)[0]
    fit = np.corrcoef(x, s)[0, 1] ** 2 if s.std() else 0
    return (limit - s.iloc[-1]) / slope * STEP_H if slope > 0 and fit > .5 else None


# ================= DECISION ENGINE =================
def violations(v, L):
    out = []
    if v["tds"] > L["tds_reuse"]:
        out.append(f"TDS {v['tds']:.0f} > {L['tds_reuse']} mg/L")
    if v["turb"] > L["turb_reuse"]:
        out.append(f"Turbidity {v['turb']:.1f} > {L['turb_reuse']} NTU")
    if not L["ph_min"] <= v["ph"] <= L["ph_max"]:
        out.append(f"pH {v['ph']:.2f} outside {L['ph_min']}–{L['ph_max']}")
    if v.get("temp", 0) > L["temp_max"]:
        out.append(f"Temperature {v['temp']:.1f} > {L['temp_max']} °C")
    if v.get("ec", 0) > L["ec_max"]:
        out.append(f"EC {v['ec']:.0f} > {L['ec_max']} µS/cm")
    return out


def sensor_issues(v, prev=None):
    out = [f"{PARAMS[p][0]} reading missing" for p in ("ph", "tds", "turb") if pd.isna(v[p])]
    if v.get("ec", 0) > 0 and not .4 <= v["tds"] / v["ec"] <= .9:
        out.append("TDS and conductivity disagree")
    if prev is not None:
        out += [f"Sudden {PARAMS[p][0]} jump (>50%)" for p in ("tds", "turb", "ph")
                if prev[p] > 0 and abs(v[p] - prev[p]) / prev[p] > .5 and abs(v[p] - prev[p]) > 1]
    return out


def treat_economics(L):
    value = L["water_price"] * L["scarcity"] * L["ro_recovery"]
    cost = L["treat_opex"] + L["treat_kwh"] * L["tariff"]
    return value, cost


def decide(v, L, fc=None, prev=None, uncertain=False):
    faults = sensor_issues(v, prev)
    if faults or uncertain:
        why = faults or ["Model uncertainty is high"]
        return dict(action="HOLD / VERIFY", issues=why, why="; ".join(why),
                    rejected="Routing cannot be trusted until verified.",
                    next="Check and recalibrate sensors, then re-evaluate.")
    worst = dict(v)
    if fc:  # act on the worse of current and forecast values
        for p in ("tds", "turb", "temp", "ec"):
            worst[p] = max(v[p], fc[p][0])
        mid = (L["ph_min"] + L["ph_max"]) / 2
        worst["ph"] = max(v["ph"], fc["ph"][0], key=lambda x: abs(x - mid))
    issues = violations(worst, L)
    value, cost = treat_economics(L)
    recoverable = (worst["tds"] <= L["tds_treat"] and worst["turb"] <= L["turb_treat"]
                   and 5.5 <= worst["ph"] <= 9.5)
    if not issues:
        return dict(action="REUSE", issues=[], why="All parameters are within reuse limits.",
                    rejected="Treatment adds cost with no need; discharge wastes water.",
                    next="Recirculate to the cooling tower loop.")
    if recoverable and value >= cost:
        return dict(action="TREAT", issues=issues, why="; ".join(issues),
                    rejected="Reuse breaches a limit; discharge would waste recoverable water.",
                    next="Route through Filtration / RO / Carbon / UV, then retest.")
    reason = "outside the treatable range" if not recoverable else "uneconomic to treat"
    if not L["permit"]:
        return dict(action="HOLD / VERIFY", issues=issues, why="Discharge permit is unverified.",
                    rejected=f"Reuse unsafe; treatment {reason}.",
                    next="Verify the discharge permit before releasing water.")
    return dict(action="DISCHARGE", issues=issues, why="; ".join(issues),
                rejected=f"Reuse unsafe; treatment {reason}.",
                next="Blow down within permitted environmental limits.")


# ================= PRESENTATION HELPERS =================
def show(fig, key):
    st.plotly_chart(fig, width="stretch", key=key)


def table(df):
    st.dataframe(df, width="stretch", hide_index=True)


def _trend(curr, prev_val):
    if pd.isna(curr) or pd.isna(prev_val) or prev_val == 0:
        return "● No prior delta"
    pct = (curr - prev_val) / abs(prev_val) * 100
    if abs(pct) < 0.05:
        return "● 0.0% vs prev"
    arrow = "▲" if pct > 0 else "▼"
    return f"{arrow} {pct:+.1f}% vs prev"


def _param_status(p, val, L):
    if pd.isna(val):
        return "HOLD"
    if p == "ph":
        if not (L["ph_min"] <= val <= L["ph_max"]):
            return "CRIT"
        if val <= L["ph_min"] + 0.2 or val >= L["ph_max"] - 0.2:
            return "WARN"
        return "OK"
    mx = {"tds": L["tds_reuse"], "turb": L["turb_reuse"], "temp": L["temp_max"], "ec": L["ec_max"]}[p]
    if val > mx:
        return "CRIT"
    if val >= mx * 0.9:
        return "WARN"
    return "OK"


def _fmt(val, fmt=".1f"):
    return "N/A" if pd.isna(val) else format(float(val), fmt)


def _compute_wqi(row_obj, L):
    if "wqi" in row_obj and pd.notna(row_obj["wqi"]):
        return float(row_obj["wqi"])
    penalties = []
    if pd.notna(row_obj["tds"]):
        penalties.append(max(0.0, (float(row_obj["tds"]) / max(L["tds_reuse"], 1) - 0.6) * 40))
    if pd.notna(row_obj["turb"]):
        penalties.append(max(0.0, (float(row_obj["turb"]) / max(L["turb_reuse"], 1) - 0.6) * 30))
    if pd.notna(row_obj["ph"]):
        penalties.append(abs(float(row_obj["ph"]) - (L["ph_min"] + L["ph_max"]) / 2) * 18)
    if pd.notna(row_obj["temp"]):
        penalties.append(max(0.0, (float(row_obj["temp"]) / max(L["temp_max"], 1) - 0.75) * 30))
    return float(np.clip(100.0 - sum(penalties), 0.0, 100.0)) if penalties else 0.0


# ================= SIDEBAR =================
render_sidebar_brand()

NAV_ITEMS = [
    ("01", "▣  01 · Overview"),
    ("02", "◈  02 · Water Quality"),
    ("03", "⟁  03 · AI Predictions"),
    ("04", "⊞  04 · What-If Simulator"),
    ("05", "⇄  05 · Water Routing"),
    ("06", "⛨  06 · Treatment Compare"),
    ("07", "♻  07 · Sustainability"),
    ("08", "⚑  08 · Alerts & Audit"),
    ("09", "◧  09 · Consumption / WUE"),
]
VALID_PAGES = {code for code, _ in NAV_ITEMS}
q_mod = st.query_params.get("mod", "")
q_notif = st.query_params.get("notif", "")
if q_notif == "1":
    S.notif_open = True
    S.mobile_more = False
elif q_notif == "0":
    S.notif_open = False
if q_mod == "more":
    S.mobile_more = True
    S.notif_open = False
elif q_mod in VALID_PAGES:
    S.page = q_mod
    S.mobile_more = False
    if q_notif != "1":
        S.notif_open = False
S.setdefault("page", "01")
S.setdefault("mobile_more", False)
S.setdefault("notif_open", False)

st.sidebar.markdown(
    "<div style='font-family:JetBrains Mono,monospace;font-size:0.70rem;font-weight:700;"
    "letter-spacing:0.1em;color:#A7F3D0;margin:4px 0 8px 2px;'>MODULES</div>",
    unsafe_allow_html=True,
)
for code, lbl in NAV_ITEMS:
    if st.sidebar.button(
        lbl,
        key=f"nav_{code}",
        type="primary" if S.page == code else "secondary",
        width="stretch",
    ):
        S.page = code
        S.mobile_more = False
        S.notif_open = False
        st.query_params["mod"] = code
        if "notif" in st.query_params:
            del st.query_params["notif"]
        st.rerun()
page = S.page

st.sidebar.markdown(
    "<div style='border-top:1.5px solid rgba(167,243,208,0.28);margin:14px 0 10px 0;'></div>",
    unsafe_allow_html=True,
)
sources = [n for n, p in [("Live ESP32", LIVE_CSV), ("Historical", HIST_CSV)] if p.exists()]
source = st.sidebar.selectbox("Data source", sources + ["Simulated"])

with st.sidebar.expander("Limits & assumptions"):
    num = st.number_input
    L = dict(
        tds_reuse=num("TDS reuse limit (mg/L)", value=1000), tds_treat=num("TDS treat limit", value=3000),
        turb_reuse=num("Turbidity reuse limit (NTU)", value=10), turb_treat=num("Turbidity treat limit", value=50),
        ph_min=num("pH minimum", value=6.5), ph_max=num("pH maximum", value=8.5),
        temp_max=num("Temperature limit (°C)", value=40), ec_max=num("EC limit (µS/cm)", value=2300),
        water_price=num("Freshwater price (₹/m³)", value=50.0), treat_opex=num("Treatment OPEX (₹/m³)", value=30.0),
        treat_kwh=num("Treatment energy (kWh/m³)", value=0.8), tariff=num("Energy tariff (₹/kWh)", value=8.0),
        ro_recovery=num("Treatment recovery (%)", 1, 95, 70) / 100,
        scarcity={"Low": 1.0, "Medium": 1.3, "High": 1.8}[
            st.selectbox("Water scarcity", ["Low", "Medium", "High"], index=1)],
        permit=st.checkbox("Discharge permit verified", True))
    evap = num("Evaporation (L per IT kWh)", value=1.4)
    coc = num("Cycles of concentration", 1.5, 10.0, 4.0)
    wue_goal = num("WUE design goal (L/kWh)", value=1.8)

turb_clear_v, assume_ph = 3.45, True
if source == "Live ESP32":
    with st.sidebar.expander("ESP32 sensor calibration", expanded=False):
        turb_clear_v = st.number_input("Clear-water turbidity baseline (V)", 2.5, 4.8, 3.45, step=0.05)
        assume_ph = st.checkbox("Assume neutral pH 7.0 (no pH probe)", value=True)

with st.sidebar.expander("Notification settings", expanded=False):
    notif_stability = st.number_input("Stability window (readings)", 1, 10, 2, key="notif_stab")
    notif_cooldown = st.number_input("Repeat alert cooldown (sec)", 10, 3600, 120, step=10, key="notif_cool")
    notif_stale_s = st.number_input("Live stale limit (sec)", 15, 1800, 120, step=15, key="notif_stale")

data, estimated, STEP_H = load(source, evap, coc, turb_clear_v, assume_ph)
system = st.sidebar.selectbox("Cooling-water system", sorted(data["system"].astype(str).unique()))
data = data[data["system"].astype(str) == system].reset_index(drop=True)
if len(data) < 20:
    st.error("This system needs at least 20 readings.")
    st.stop()
period = st.sidebar.selectbox("Time period", ["6 hours", "24 hours", "7 days", "30 days", "All"], index=1)

if source == "Live ESP32":
    idx = len(data) - 1
    auto_live = st.sidebar.toggle("Auto-refresh live data", value=True, key="auto_live")
    poll_sec = st.sidebar.selectbox("Update interval (sec)", [2, 3, 5, 10], index=0, key="poll_sec")
    st.sidebar.button("Refresh live data", on_click=load.clear, width="stretch")

    if auto_live:
        @st.fragment(run_every=poll_sec)
        def _watch_live_csv():
            sig = (LIVE_CSV.stat().st_mtime_ns, LIVE_CSV.stat().st_size) if LIVE_CSV.exists() else (0, 0)
            prev_sig = S.get("_live_csv_sig")
            S["_live_csv_sig"] = sig
            if prev_sig is not None and sig != prev_sig:
                load.clear()
                st.rerun(scope="app")

        _watch_live_csv()
else:
    S.row = min(max(S.get("row", len(data) - 1), 10), len(data) - 1)
    idx = st.sidebar.number_input("Replay row", 10, len(data) - 1, key="row")

upto = data.iloc[:idx + 1]
row, prev = upto.iloc[-1], upto.iloc[-2]
hours = {"6 hours": 6, "24 hours": 24, "7 days": 168, "30 days": 720}.get(period)
view = upto if hours is None else upto[upto["ts"] > row["ts"] - pd.Timedelta(hours=hours)]
now = {p: float(row[p]) for p in PARAMS}

models = train(data, STEP_H)
context = upto.tail(12)
FC = forecast(context, models, 30)
uncertain = pd.notna(models["tds", 30]["mae"]) and models["tds", 30]["rel"] > .5
D = decide(now, L, FC, prev, uncertain)
future_v = violations({p: FC[p][0] for p in PARAMS}, L)
sys_status_key = "CRITICAL" if D["action"] in ("DISCHARGE", "HOLD / VERIFY") else "WARNING" if D["issues"] or future_v else "NORMAL"
sys_status_label = f"SYSTEM {sys_status_key}"

render_sidebar_status(source, row["ts"], system)
if estimated:
    st.sidebar.caption("Estimated fields: " + ", ".join(estimated))

# ---- Smart Water Notification Engine (uses existing data, AI forecast & safety rules) ----
notif_store = NotificationStore()
extra_diag = {"temperature_status": row["temperature_status"]} if "temperature_status" in row else None
notif_eval = evaluate_decision_with_safety(
    now,
    L,
    FC,
    prev,
    uncertain,
    decide_fn=decide,
    violations_fn=violations,
    sensor_issues_fn=sensor_issues,
    is_live=(source == "Live ESP32"),
    reading_ts=row["ts"],
    stale_seconds=int(notif_stale_s),
    extra_diagnostics=extra_diag,
)
reading_key = f"{system}|{idx}|{row['ts']}"
new_notif = notif_store.process_evaluation(
    notif_eval,
    data_source=source,
    reading_key=reading_key,
    stability_window=int(notif_stability),
    cooldown_seconds=int(notif_cooldown),
)
if new_notif:
    st.toast(f"🔔 {new_notif['authorised_route']}: {new_notif['message']}")

unread_total = notif_store.unread_count()

render_mobile_topbar(source, sys_status_key, row["ts"], unread_count=unread_total)

# Desktop Notification Bell Strip (compact, non-intrusive top action bar)
_nb_sp, _nb_btn = st.columns([4.5, 1.5])
with _nb_btn:
    bell_lbl = f"🔔 Alerts ({unread_total} unread)" if unread_total > 0 else "🔔 Notifications (0)"
    if st.button(bell_lbl, key="toggle_notif_centre", width="stretch"):
        S.notif_open = not S.get("notif_open", False)
        if S.notif_open:
            st.query_params["notif"] = "1"
        elif "notif" in st.query_params:
            del st.query_params["notif"]
        st.rerun()

if S.get("notif_open"):
    render_section_header("🔔", "Smart Notification Centre", f"{unread_total} unread · persistent audit log")
    render_browser_notification_controls(new_event=new_notif)
    st.caption(
        "Browser notifications work while this dashboard tab is open. "
        "Streamlit does not run a background Web Push service worker, so notifications cannot be delivered when the browser is closed; "
        "all events remain stored in the in-app Notification Centre."
    )

    # Post-Treatment Retest Lifecycle Controls (Events E, F, G)
    rt1, rt2, rt3 = st.columns([1.2, 1.4, 0.8])
    with rt1:
        if st.button("Log Treatment Completed", key="btn_treat_done", width="stretch"):
            ev = notif_store.record_treatment_completed(data_source=source, sensor_readings=now, ai_prediction=FC)
            st.toast(f"🔔 {ev['message']}")
            st.rerun()
    with rt2:
        if st.button("Run Post-Treatment Retest", key="btn_run_retest", width="stretch"):
            ev = notif_store.record_post_treatment_retest(
                data_source=source, v=now, L=L, violations_fn=violations, sensor_issues_fn=sensor_issues, ai_prediction=FC
            )
            st.toast(f"🔔 {ev['authorised_route']}: {ev['message']}")
            st.rerun()
    with rt3:
        if st.button("Close Panel ✕", key="btn_close_notif", width="stretch"):
            S.notif_open = False
            if "notif" in st.query_params:
                del st.query_params["notif"]
            st.rerun()

    # Filters & Bulk Actions
    f1, f2, f3, f4, f5 = st.columns([1.6, 1.0, 1.0, 1.0, 1.0])
    notif_cat = f1.selectbox("Filter category", FILTER_CATEGORIES, key="notif_cat_filter")
    show_arch = f2.checkbox("Show archived", value=False, key="notif_show_arch")
    if f3.button("Mark all read", key="btn_mark_all_read", width="stretch"):
        notif_store.mark_all_read()
        st.rerun()
    if f4.button("Archive read", key="btn_arch_read", width="stretch"):
        notif_store.archive_read()
        st.rerun()
    if f5.button("Clear all", key="btn_clear_all", width="stretch"):
        notif_store.clear_all()
        st.rerun()

    items = notif_store.list_notifications(category=notif_cat, include_archived=show_arch, limit=50)
    if not items:
        render_alert_box("info", "NO NOTIFICATIONS", f"No notifications found for category '{notif_cat}'.")
    else:
        for it in items:
            render_notification_card(it)
            ac1, ac2, _ac3 = st.columns([1, 1, 4])
            if not it["is_read"]:
                if ac1.button("Mark Read", key=f"mr_{it['event_id']}", width="stretch"):
                    notif_store.mark_read(it["event_id"])
                    st.rerun()
            if not it["is_archived"]:
                if ac2.button("Archive", key=f"ar_{it['event_id']}", width="stretch"):
                    notif_store.archive_event(it["event_id"])
                    st.rerun()
    st.markdown("<div style='border-bottom:2.5px solid #102A27;margin:14px 0 18px 0;'></div>", unsafe_allow_html=True)

if S.get("mobile_more"):
    render_mobile_more_sheet(page)

if source == "Simulated":
    render_alert_box("warn", "SIMULATION MODE", "Displaying synthetic cooling-loop telemetry. Not live plant measurements.")


# ================= 01 OVERVIEW =================
if page == "01":
    render_hero_banner(
        title="WATER INTELLIGENCE",
        subtitle="Monitor. Predict. Reuse. Sustain.",
        status_text=sys_status_label,
        status_key=sys_status_key,
        source=source,
        ts=row["ts"],
        system_name=system,
    )

    wqi_now = _compute_wqi(row, L)
    wqi_prev = _compute_wqi(prev, L)
    wqi_status = "OK" if wqi_now >= 75 else "WARN" if wqi_now >= 50 else "CRIT"
    cum_saved = upto["saved"].sum()
    status_card_bg = "#A7F3D0" if sys_status_key == "NORMAL" else "#F5F7F2" if sys_status_key == "WARNING" else "#102A27"

    render_section_header("01", "Live Telemetry & System KPIs", "Current loop readings vs reuse thresholds")
    render_kpi_grid([
        {"label": "pH Level", "value": _fmt(now["ph"], ".2f"), "unit": "pH",
         "status": _param_status("ph", now["ph"], L), "trend": _trend(now["ph"], prev["ph"]),
         "sub": f"{L['ph_min']}–{L['ph_max']}"},
        {"label": "TDS", "value": _fmt(now["tds"], ",.1f"), "unit": "mg/L",
         "status": _param_status("tds", now["tds"], L), "trend": _trend(now["tds"], prev["tds"]),
         "sub": f"LIM {L['tds_reuse']:,.0f}"},
        {"label": "Turbidity", "value": _fmt(now["turb"], ",.1f"), "unit": "NTU",
         "status": _param_status("turb", now["turb"], L), "trend": _trend(now["turb"], prev["turb"]),
         "sub": f"LIM {L['turb_reuse']:.0f}"},
        {"label": "Temperature", "value": _fmt(now["temp"], ".1f"), "unit": "°C",
         "status": _param_status("temp", now["temp"], L), "trend": _trend(now["temp"], prev["temp"]),
         "sub": f"LIM {L['temp_max']:.0f}°C"},
        {"label": "Conductivity", "value": _fmt(now["ec"], ",.0f"), "unit": "µS/cm",
         "status": _param_status("ec", now["ec"], L), "trend": _trend(now["ec"], prev["ec"]),
         "sub": f"LIM {L['ec_max']:,.0f}"},
        {"label": "Water Quality Index", "value": f"{wqi_now:.1f}", "unit": "/ 100",
         "status": wqi_status, "trend": _trend(wqi_now, wqi_prev), "sub": "COMPOSITE"},
        {"label": "Freshwater Saved", "value": f"{cum_saved:,.0f}", "unit": "L",
         "status": "OK", "trend": f"+{row['saved']:,.0f} L this step", "sub": "CUMULATIVE", "bg": "#A7F3D0"},
        {"label": "System Status", "value": sys_status_key, "unit": "",
         "status": sys_status_key, "trend": f"ROUTE: {D['action']}", "sub": f"{len(D['issues'])} issues", "bg": status_card_bg},
    ], cols=4)

    if source == "Live ESP32" and "tds_raw_adc" in row:
        t_stat = str(row.get("temperature_status", "N/A"))
        render_section_header("ESP32", "Hardware Sensor Diagnostics", f"Live CSV: {LIVE_CSV.name}")
        render_kpi_grid([
            {"label": "DS18B20 Temp Probe", "value": t_stat, "unit": "",
             "status": "OK" if t_stat == "OK" else "CRIT",
             "trend": "Check GPIO 4 wiring" if t_stat != "OK" else f"{_fmt(now['temp'], '.2f')} °C"},
            {"label": "TDS Sensor Voltage", "value": _fmt(row.get("tds_voltage_v"), ".3f"), "unit": "V",
             "status": "LIVE", "trend": f"ADC: {_fmt(row.get('tds_raw_adc'), '.0f')} / 4095"},
            {"label": "Turbidity ESP32 Input", "value": _fmt(row.get("turbidity_esp32_v"), ".3f"), "unit": "V",
             "status": "LIVE", "trend": f"ADC: {_fmt(row.get('turbidity_raw_adc'), '.0f')} / 4095"},
            {"label": "Turbidity Sensor OUT", "value": _fmt(row.get("turbidity_sensor_out_v"), ".3f"), "unit": "V",
             "status": "INFO", "trend": "2x voltage divider"},
        ], cols=4)

    render_section_header("02", "Hydraulic Flow Balance", "Real-time cooling loop circulation & makeup")
    render_kpi_grid([
        {"label": "Loop Circulation Flow", "value": f"{row['flow']:,.0f}", "unit": "L/h",
         "status": "LIVE", "trend": _trend(row["flow"], prev["flow"]), "sub": "INLET"},
        {"label": "Freshwater Makeup", "value": f"{row['makeup']:,.0f}", "unit": "L/h",
         "status": "INFO", "trend": _trend(row["makeup"], prev["makeup"]), "sub": f"WUE {row['wue']:.2f}"},
        {"label": "Tower Blowdown", "value": f"{row['blowdown']:,.0f}", "unit": "L/h",
         "status": "WARN" if D["action"] == "DISCHARGE" else "OK",
         "trend": _trend(row["blowdown"], prev["blowdown"]), "sub": f"COC {coc:.1f}x"},
    ], cols=3)

    render_section_header("03", "Routing Recommendation & AI Forecast Summary", "Explainable decision engine + 30-min outlook")
    col_l, col_r = st.columns([1.25, 1])
    with col_l:
        render_routing_banner(D, show_explanation=True)
    with col_r:
        if future_v:
            render_alert_box("warn", "30-MIN AI FORECAST", "; ".join(future_v))
        else:
            render_alert_box("ok", "30-MIN AI FORECAST", "No reuse-limit crossings predicted in the next 30 minutes.")
        faults_now = sensor_issues(now, prev)
        if faults_now:
            for flt in faults_now:
                render_alert_box("crit", "SENSOR FAULT", flt)
        elif D["issues"]:
            for iss in D["issues"]:
                render_alert_box("warn", "ACTIVE THRESHOLD", iss)
        else:
            render_alert_box("ok", "ALERTS & SENSORS", "All sensors healthy. No active water-quality alerts.")

    render_section_header("04", "Water Quality Trend", f"TDS concentration over selected window ({period})")
    fig = nb_line_fig(view["ts"], {"TDS (mg/L)": view["tds"]}, title="Feed TDS vs Thresholds", ytitle="mg/L", height=320)
    fig.add_hline(y=L["tds_reuse"], line_dash="dash", line_color="#102A27", line_width=2,
                  annotation_text=f"Reuse Limit ({L['tds_reuse']})", annotation_position="top left")
    fig.add_hline(y=L["tds_treat"], line_dash="dot", line_color="#102A27", line_width=2,
                  annotation_text=f"Treat Limit ({L['tds_treat']})", annotation_position="bottom left")
    show(fig, "ov")


# ================= 02 WATER QUALITY =================
elif page == "02":
    render_hero_banner(
        title="WATER QUALITY MONITOR",
        subtitle="Multi-parameter telemetry, compliance gauges & threshold analytics.",
        status_text=sys_status_label,
        status_key=sys_status_key,
        source=source,
        ts=row["ts"],
        system_name=system,
        kicker="MODULE 02 · QUALITY ANALYTICS",
    )

    mode = st.radio("Display Mode", ["Current reading", "Historical average"], horizontal=True)
    vals = now if mode == "Current reading" else view[list(PARAMS)].mean().to_dict()
    limits = {
        "ph": (4, 10, L["ph_min"], L["ph_max"], None),
        "tds": (0, L["tds_treat"] * 1.3, None, L["tds_reuse"], L["tds_treat"]),
        "turb": (0, L["turb_treat"] * 1.5, None, L["turb_reuse"], L["turb_treat"]),
        "temp": (0, 60, None, L["temp_max"], None),
        "ec": (0, L["ec_max"] * 2, None, L["ec_max"], None),
    }
    S.setdefault("inspect", "tds")

    short_lbl = {"ph": "pH", "tds": "TDS", "turb": "Turbidity", "temp": "Temp", "ec": "EC"}
    render_section_header("01", "Parameter Gauges", "Click Inspect to drill into any parameter trend")
    for col, (p, (lo, hi, mn, mx, _tr)) in zip(st.columns(5), limits.items()):
        g_val = 0.0 if pd.isna(vals[p]) else float(vals[p])
        fig = nb_gauge_fig(g_val, f"{PARAMS[p][0]} ({PARAMS[p][1]})" if PARAMS[p][1] else PARAMS[p][0], lo, hi, mn, mx)
        with col:
            show(fig, f"g{p}")
            if st.button(f"Inspect {short_lbl[p]}", key=f"b{p}", width="stretch"):
                S.inspect = p

    p = S.inspect
    lo, hi, mn, mx, treat_lim = limits[p]

    v_list = violations(now, L)
    for v_ in v_list:
        render_alert_box("crit", "LIMIT VIOLATION", v_)
    for q, (_, _, qmn, qmx, _) in limits.items():
        if (qmx * .9 <= now[q] <= qmx) or (qmn and qmn <= now[q] <= qmn * 1.03):
            render_alert_box("warn", "APPROACHING LIMIT", f"{PARAMS[q][0]} is within 10% of its configured limit.")

    render_section_header("02", f"Historical Trend · {PARAMS[p][0]}", f"Reuse & treatment threshold lines ({period})")
    fig = nb_line_fig(view["ts"], {PARAMS[p][0]: view[p]}, title=f"{PARAMS[p][0]} Time Series", ytitle=PARAMS[p][1], height=330)
    if mn is not None:
        fig.add_hline(y=mn, line_dash="dash", line_color="#102A27", line_width=2,
                      annotation_text=f"Min ({mn})", annotation_position="bottom left")
    if mx is not None:
        fig.add_hline(y=mx, line_dash="dash", line_color="#102A27", line_width=2,
                      annotation_text=f"Reuse Limit ({mx})", annotation_position="top left")
    if treat_lim is not None:
        fig.add_hline(y=treat_lim, line_dash="dot", line_color="#102A27", line_width=2,
                      annotation_text=f"Treat Limit ({treat_lim})", annotation_position="top right")
    show(fig, "trend")

    monthly = upto.groupby(upto["ts"].dt.strftime("%Y-%m"))[p].mean()
    mfig = nb_bar_fig(list(monthly.index), list(monthly.values), title=f"Monthly Average {PARAMS[p][0]}", ytitle=PARAMS[p][1], height=270)
    mfig.update_xaxes(type="category")
    show(mfig, "month")

    c1, c2 = st.columns([1, 1.4])
    with c1:
        render_section_header("03", "Compliance Summary")
        comp = []
        for q, (_, _, qmn, qmx, _) in limits.items():
            s = view[q].dropna()
            ok = s.between(qmn if qmn else -np.inf, qmx).sum()
            comp.append([PARAMS[q][0], ok, len(s), f"{100 * ok / max(len(s), 1):.1f}%"])
        table(pd.DataFrame(comp, columns=["Parameter", "Compliant", "Total", "Compliance"]))
    with c2:
        render_section_header("04", "Recent Readings (Latest 15)")
        table(view[["ts", *PARAMS]].tail(15).iloc[::-1])


# ================= 03 PREDICTIONS =================
elif page == "03":
    render_hero_banner(
        title="AI PREDICTIONS",
        subtitle="30-, 60-, and 180-minute water-quality forecasting with 80% confidence bands.",
        status_text="FORECAST ACTIVE",
        status_key="INFO",
        source=source,
        ts=row["ts"],
        system_name=system,
        kicker="MODULE 03 · PREDICTIVE ENGINE",
    )

    p = st.selectbox("Target Parameter", list(PARAMS), index=1, format_func=lambda k: PARAMS[k][0])
    fcs = {m: forecast(context, models, m) for m in (30, 60, 180)}
    times = [row["ts"] + pd.Timedelta(minutes=m) for m in (0, 30, 60, 180)]
    path = [now[p]] + [fcs[m][p][0] for m in fcs]
    unit = PARAMS[p][1]

    render_section_header("01", f"Multi-Horizon Forecast · {PARAMS[p][0]}", "Point prediction & 80% uncertainty band")
    fc_cards = []
    for m in (30, 60, 180):
        val, lo_v, hi_v = fcs[m][p]
        method_tag = "ML MODEL" if models[p, m]["model"] else "PERSIST"
        fc_cards.append({
            "label": f"+{m} MIN FORECAST",
            "value": f"{val:.2f}" if p == "ph" else f"{val:,.1f}",
            "unit": unit,
            "status": _param_status(p, val, L),
            "trend": f"80% CI: {lo_v:.1f} – {hi_v:.1f}",
            "sub": method_tag,
            "bg": "#A7F3D0" if m == 30 else "#FFFFFF",
        })
    render_kpi_grid(fc_cards, cols=3)

    hist = upto.tail(max(20, round(6 / STEP_H)))
    fig = nb_line_fig(hist["ts"], {"Historical": hist[p]}, title=f"{PARAMS[p][0]} Historical vs Multi-Horizon Forecast", ytitle=unit, height=390)
    upper_y = [now[p]] + [fcs[m][p][2] for m in fcs]
    lower_y = [now[p]] + [fcs[m][p][1] for m in fcs]
    fig.add_scatter(x=times, y=upper_y, name="80% Upper", line=dict(dash="dot", width=1.5, color="#102A27"))
    fig.add_scatter(x=times, y=lower_y, name="80% Lower", fill="tonexty", fillcolor="rgba(167,243,208,0.45)",
                    line=dict(dash="dot", width=1.5, color="#102A27"))
    fig.add_scatter(x=times, y=path, name="Forecast", mode="lines+markers",
                    line=dict(dash="dash", width=3, color="#102A27"),
                    marker=dict(size=9, color="#A7F3D0", line=dict(color="#102A27", width=2)))
    fig.add_scatter(x=[row["ts"]], y=[now[p]], name="Now", mode="markers",
                    marker=dict(size=12, color="#102A27", symbol="square"))
    lim = {"ph": [L["ph_min"], L["ph_max"]], "tds": [L["tds_reuse"]], "turb": [L["turb_reuse"]],
           "temp": [L["temp_max"]], "ec": [L["ec_max"]]}[p]
    for y in lim:
        fig.add_hline(y=y, line_color="#102A27", line_width=2, line_dash="dash",
                      annotation_text="Reuse Limit", annotation_position="top left")
    for t_pt, y_pt in zip(times[1:], path[1:]):
        if y_pt > lim[-1] or (p == "ph" and y_pt < lim[0]):
            fig.add_scatter(x=[t_pt], y=[y_pt], mode="markers", name="Limit Crossing",
                            marker=dict(symbol="x", size=14, color="#102A27", line=dict(width=2, color="#102A27")))
    show(fig, "fc")

    eta = trend_hours(upto[p], lim[-1])
    if eta is not None and eta < 48:
        render_alert_box("warn", "TIME-TO-LIMIT ESTIMATE", f"Based on the observed trend, the {PARAMS[p][0]} limit may be reached in about {eta:.1f} hours.")
    else:
        render_alert_box("info", "TIME-TO-LIMIT ESTIMATE", "No reliable time-to-limit estimate (no consistent rising trend, or already above the limit).")

    render_section_header("02", "Model vs Persistence Benchmark", "Held-out test MAE comparison (30-min horizon & full matrix)")
    b_params = [PARAMS[q][0] for q in PARAMS]
    mae_fig = go.Figure(data=[
        go.Bar(name="Deployed Model MAE", x=b_params, y=[models[q, 30]["mae"] for q in PARAMS],
               marker=dict(color="#A7F3D0", line=dict(color="#102A27", width=2))),
        go.Bar(name="Persistence Baseline MAE", x=b_params, y=[models[q, 30]["base"] for q in PARAMS],
               marker=dict(color="#102A27", line=dict(color="#102A27", width=2))),
    ])
    mae_fig.update_layout(barmode="group")
    show(style_plotly(mae_fig, title="30-Min Test MAE: Deployed Model vs Persistence", ytitle="MAE", height=290), "mae_cmp")

    res = pd.DataFrame([{"Horizon (min)": m, "Parameter": PARAMS[q][0], "Forecast": round(fcs[m][q][0], 2),
                         "Method": "Gradient boosting" if models[q, m]["model"] else "Persistence",
                         "Test MAE": round(models[q, m]["mae"], 3), "Persistence MAE": round(models[q, m]["base"], 3)}
                        for m in fcs for q in PARAMS])
    table(res)
    st.download_button("Save forecasts (CSV)", res.to_csv(index=False), "forecasts.csv")


# ================= 04 WHAT-IF =================
elif page == "04":
    render_hero_banner(
        title="WHAT-IF SIMULATOR",
        subtitle="Stress-test hypothetical water quality, flow cuts, scarcity & energy tariffs.",
        status_text="SANDBOX READY",
        status_key="INFO",
        source=source,
        ts=row["ts"],
        system_name=system,
        kicker="MODULE 04 · SCENARIO LAB",
    )

    render_section_header("01", "Configure Hypothetical Scenario", "Adjust parameters and run the 30-min forecast & routing engine")
    with st.form("sim"):
        a, b = st.columns(2)
        sc = dict(ph=a.number_input("pH", 0.0, 14.0, round(float(np.nan_to_num(now["ph"], nan=7)), 2)),
                  tds=a.slider("TDS (ppm)", 0, 8000, int(np.clip(np.nan_to_num(now["tds"]), 0, 8000))),
                  turb=a.slider("Turbidity (NTU)", 0.0, 150.0, float(np.clip(np.nan_to_num(now["turb"]), 0, 150))),
                  temp=a.slider("Temperature (°C)", 0.0, 70.0, float(np.clip(np.nan_to_num(now["temp"], nan=30), 0, 70))))
        cut = b.slider("Flow reduction (%)", 0, 90, 0)
        avail = b.slider("Makeup water available (%)", 10, 100, 100)
        tariff = b.slider("Treatment energy cost (₹/kWh)", 1.0, 30.0, float(np.clip(L["tariff"], 1, 30)))
        run = st.form_submit_button("Run Simulation")

    if run:
        sc["ec"] = sc["tds"] / .65
        w = context.copy()
        for k, v in sc.items():
            w[k] = v
        w["flow"] *= 1 - cut / 100
        w["makeup"] *= avail / 100
        fc = forecast(w, models, 30)
        scL = {**L, "tariff": tariff, "scarcity": L["scarcity"] * (1 + (100 - avail) / 100)}
        res = decide(sc, scL, fc)

        render_section_header("02", "Predicted Quality in 30 Minutes")
        render_kpi_grid([
            {"label": PARAMS[q][0], "value": f"{fc[q][0]:.2f}" if q == "ph" else f"{fc[q][0]:,.1f}",
             "unit": PARAMS[q][1], "status": _param_status(q, fc[q][0], L),
             "trend": f"Input: {sc[q]:.1f}"}
            for q in PARAMS
        ], cols=5)

        crossed = violations({q: fc[q][0] for q in PARAMS}, L)
        if crossed:
            render_alert_box("crit", "LIMITS EXCEEDED", "; ".join(crossed))
        else:
            render_alert_box("ok", "LIMITS CHECK", "No reuse limit exceeded in 30-minute projection.")

        render_section_header("03", "Simulated Routing Recommendation")
        render_routing_banner(res, show_explanation=True)

        render_section_header("04", "Scenario vs Baseline Comparison")
        base = {**now, "flow": row["flow"], "makeup": row["makeup"]}
        new = {**sc, "flow": row["flow"] * (1 - cut / 100), "makeup": row["makeup"] * avail / 100}
        table(pd.DataFrame({"Metric": list(base) + ["route"],
                            "Baseline": [f"{v:.2f}" for v in base.values()] + [D["action"]],
                            "Scenario": [f"{new[k]:.2f}" for k in base] + [res["action"]]}))
        st.caption("Values far outside the training data are less reliable.")


# ================= 05 ROUTING =================
elif page == "05":
    render_hero_banner(
        title="WATER ROUTING ENGINE",
        subtitle="Deterministic, explainable 4-state cooling-water routing control.",
        status_text=f"ROUTE: {D['action']}",
        status_key="OK" if D["action"] == "REUSE" else "WARN" if D["action"] == "TREAT" else "CRIT" if D["action"] == "DISCHARGE" else "HOLD",
        source=source,
        ts=row["ts"],
        system_name=system,
        kicker="MODULE 05 · DECISION CONTROL",
    )

    render_section_header("01", "Decision Matrix", "Active recommendation is highlighted below")
    render_routing_matrix(D["action"])

    render_section_header("02", "Active Route Reasoning", "Parameter-level evidence & rejected-route rationale")
    render_routing_banner(D, show_explanation=True)

    value, cost = treat_economics(L)
    margin = value - cost
    render_section_header("03", "Treatment Economics", "Marginal recovery value vs treatment operating cost")
    render_kpi_grid([
        {"label": "Recovered Water Value", "value": f"₹{value:.1f}", "unit": "/ m³",
         "status": "OK", "trend": f"Recovery {L['ro_recovery']:.0%} · Scarcity {L['scarcity']:.1f}x"},
        {"label": "Treatment Cost", "value": f"₹{cost:.1f}", "unit": "/ m³",
         "status": "INFO", "trend": f"OPEX ₹{L['treat_opex']:.0f} + Energy ₹{L['treat_kwh']*L['tariff']:.1f}"},
        {"label": "Net Treatment Margin", "value": f"₹{margin:+.1f}", "unit": "/ m³",
         "status": "OK" if margin >= 0 else "CRIT",
         "trend": "Economic to treat" if margin >= 0 else "Uneconomic to treat",
         "bg": "#A7F3D0" if margin >= 0 else "#102A27"},
    ], cols=3)

    render_section_header("04", "Routing State Reference")
    table(pd.DataFrame([
        ["REUSE", "Within reuse limits", "Recirculate"],
        ["TREAT", "Above reuse limit, recoverable", "Treat and retest"],
        ["DISCHARGE", "Not recoverable or uneconomic", "Permitted blowdown"],
        ["HOLD / VERIFY", "Bad sensors, high uncertainty, no permit", "Fail-safe hold"],
    ], columns=["State", "Meaning", "Action"]))


# ================= 06 TREATMENT =================
elif page == "06":
    render_hero_banner(
        title="TREATMENT COMPARISON",
        subtitle="10-year CAPEX/OPEX, energy intensity & freshwater recovery across pathways.",
        status_text=f"FLOW {view['flow'].mean():,.0f} L/h",
        status_key="INFO",
        source=source,
        ts=row["ts"],
        system_name=system,
        kicker="MODULE 06 · PROCESS ECONOMICS",
    )

    c_in1, c_in2 = st.columns(2)
    capex_a = c_in1.number_input("RO + UF capital cost (₹)", value=1500000)
    capex_b = c_in2.number_input("RO + EDI/UF capital cost (₹)", value=2500000)

    flow = view["flow"].mean()
    yearly = flow * 8760 / 1000
    rows = []
    for name, kwh, opex, rec, capex, ok in [
            ("Direct reuse", .1, 0, 1.0, 0, not violations(now, L)),
            ("Filtration / RO + UF", L["treat_kwh"], L["treat_opex"], L["ro_recovery"], capex_a, now["tds"] <= L["tds_treat"]),
            ("RO + EDI/UF + Carbon/UV", L["treat_kwh"] * 1.35, L["treat_opex"] * 1.3, min(L["ro_recovery"] + .08, .95), capex_b, now["tds"] <= L["tds_treat"]),
            ("Discharge (Blowdown)", 0.0, L["water_price"], 0.0, 0, L["permit"])]:
        running = yearly * (opex + kwh * L["tariff"])
        avoided = yearly * rec if ok else 0
        rows.append({
            "Strategy": name,
            "Energy (kWh/m³)": kwh,
            "10-year cost (₹ lakh)": (capex + 10 * running) / 1e5,
            "Recoverable (L/h)": flow * rec,
            "Freshwater avoided (m³/yr)": avoided,
            "Net saving (₹ lakh/yr)": (avoided * L["water_price"] - running) / 1e5,
            "Compliance": "Permitted" if name.startswith("Discharge") and ok else ("Pass after retest" if ok and capex else "Pass" if ok else "Fail"),
        })
    res = pd.DataFrame(rows)

    render_section_header("01", "Strategy Comparison Cards", "Direct reuse vs multi-stage treatment vs discharge")
    render_treatment_cards(rows)

    render_section_header("02", "Cost, Energy & Recovery Charts")
    cols = st.columns(2)
    for i, m in enumerate(res.columns[1:-1]):
        with cols[i % 2]:
            show(nb_bar_fig(list(res["Strategy"]), list(res[m]), title=m, ytitle=m, height=270), f"t{i}")

    render_section_header("03", "Full Strategy Matrix")
    table(res)
    st.caption("Assumptions: continuous operation; pumping 0.1 kWh/m³; EDI/Carbon/UV adds 35% energy, 30% OPEX and 8 recovery points; "
               "discharge replaces lost volume at freshwater price; capital and OPEX are estimates; no discounting. Replace with vendor data.")


# ================= 07 SUSTAINABILITY =================
elif page == "07":
    render_hero_banner(
        title="SUSTAINABILITY & SAVINGS",
        subtitle="Closed-loop water balance, recovery potential & cumulative conservation impact.",
        status_text=f"RECOVERY {L['ro_recovery']:.0%}",
        status_key="OK",
        source=source,
        ts=row["ts"],
        system_name=system,
        kicker="MODULE 07 · CONSERVATION ANALYTICS",
    )

    tot = lambda c: (view[c] * STEP_H).sum()
    evaporated = ((view["makeup"] - view["blowdown"]).clip(lower=0) * STEP_H).sum()
    treated = tot("blowdown") if D["action"] == "TREAT" else 0
    recovered = treated * L["ro_recovery"]
    avoided = view["saved"].sum()
    items = {"Entering system (makeup)": tot("makeup"), "Evaporated (estimate)": evaporated,
             "Blowdown": tot("blowdown"), "Routed to treatment": treated, "Recovered and reused": recovered,
             "Freshwater avoided": avoided}

    render_section_header("01", f"Period Water Balance ({period})", "Volume breakdown across cooling loop")
    render_kpi_grid([
        {"label": k, "value": f"{v:,.0f}", "unit": "L",
         "status": "OK" if "saved" in k.lower() or "avoided" in k.lower() or "recovered" in k.lower() else "INFO"}
        for k, v in items.items()
    ], cols=3)

    render_section_header("02", "Cumulative Impact & Treatment Energy")
    cum_litres = upto["saved"].sum()
    cum_inr = cum_litres / 1000 * L["water_price"]
    render_kpi_grid([
        {"label": "Cumulative Freshwater Saved", "value": f"{cum_litres:,.0f}", "unit": "L",
         "status": "OK", "bg": "#A7F3D0", "trend": "Lifetime replay total"},
        {"label": "Cumulative Water Value Saved", "value": f"₹{cum_inr:,.0f}", "unit": "INR",
         "status": "OK", "bg": "#F5F7F2", "trend": f"@ ₹{L['water_price']:.0f}/m³"},
        {"label": "Target Recovery Rate", "value": f"{L['ro_recovery']*100:.0f}", "unit": "%",
         "status": "INFO", "trend": f"Potential: {tot('blowdown') * L['ro_recovery']:,.0f} L"},
        {"label": "Est. Treatment Energy", "value": f"{treated / 1000 * L['treat_kwh']:,.1f}", "unit": "kWh",
         "status": "INFO", "trend": f"@ {L['treat_kwh']:.2f} kWh/m³"},
    ], cols=4)

    render_alert_box(
        "ok",
        "RECOVERABILITY POTENTIAL",
        f"Of the estimated blowdown volume, {L['ro_recovery']:.0%} is potentially recoverable ({tot('blowdown') * L['ro_recovery']:,.0f} L) under the selected treatment scenario.",
    )

    c1, c2 = st.columns(2)
    with c1:
        show(nb_bar_fig(list(items), list(items.values()), title="Water Balance Breakdown (L)", ytitle="Litres", height=320), "bal")
    with c2:
        show(nb_line_fig(upto["ts"], {"Cumulative litres saved": upto["saved"].cumsum()}, title="Cumulative Freshwater Saved", ytitle="Litres", height=320), "cum")
    st.caption("Routed and recovered volumes assume the current route applies to the whole period.")


# ================= 08 ALERTS =================
elif page == "08":
    render_hero_banner(
        title="ALERTS & EXPLANATION",
        subtitle="Sensor diagnostics, threshold violations, uncertainty bands & decision audit trail.",
        status_text=f"{len(D['issues'])} ACTIVE ISSUES" if D["issues"] else "ALL CLEAR",
        status_key="CRIT" if D["issues"] else "OK",
        source=source,
        ts=row["ts"],
        system_name=system,
        kicker="MODULE 08 · DIAGNOSTICS & AUDIT",
    )

    render_section_header("01", "Live Diagnostic Summary")
    treat_ok = now["tds"] <= L["tds_treat"] and now["turb"] <= L["turb_treat"]
    if D["issues"]:
        render_alert_box("crit", "POTENTIAL WATER-QUALITY DETERIORATION DETECTED", "; ".join(D["issues"]))
    else:
        render_alert_box("ok", "NO DETERIORATION DETECTED", "All monitored parameters are currently stable within limits.")

    rising = [f"{PARAMS[q][0]} forecast {FC[q][0]:.1f} {PARAMS[q][1]}" for q in ("tds", "turb", "temp") if FC[q][0] > now[q] * 1.02]
    if rising:
        render_alert_box("warn", "RISING TREND DETECTED", " · ".join(rising))

    render_alert_box("ok" if treat_ok else "crit", "TREATMENT FEASIBILITY",
                     "Water is within treatable TDS & turbidity limits." if treat_ok else "Exceeds treatable range for TDS or turbidity.")

    for fault in sensor_issues(now, prev):
        render_alert_box("crit", "SENSOR FAULT", fault)
    for q in ("tds", "turb"):
        lim_v = L[f"{q}_reuse"]
        if lim_v * .9 <= now[q] <= lim_v:
            render_alert_box("warn", "APPROACHING LIMIT", f"{PARAMS[q][0]} is within 10% of its reuse limit.")

    render_routing_banner(D, show_explanation=True)

    c1, c2 = st.columns(2)
    with c1:
        render_section_header("02", "Confidence Bands (80%, 30 min)")
        table(pd.DataFrame([[PARAMS[q][0], round(FC[q][0], 2), round(FC[q][1], 2), round(FC[q][2], 2)] for q in PARAMS],
                           columns=["Parameter", "Forecast", "Low (10%)", "High (90%)"]))
    with c2:
        render_section_header("03", "Parameter Load (% of Reuse Limit)")
        share = {
            "TDS": 0.0 if pd.isna(now["tds"]) else now["tds"] / L["tds_reuse"],
            "Turbidity": 0.0 if pd.isna(now["turb"]) else now["turb"] / L["turb_reuse"],
            "pH": 0.0 if pd.isna(now["ph"]) else now["ph"] / L["ph_max"],
            "Temperature": 0.0 if pd.isna(now["temp"]) else now["temp"] / L["temp_max"],
            "EC": 0.0 if pd.isna(now["ec"]) else now["ec"] / L["ec_max"],
        }
        pct_vals = [100 * v for v in share.values()]
        bar_cols = ["#102A27" if v > 100 else "#E5E7EB" if v >= 85 else "#A7F3D0" for v in pct_vals]
        sfig = nb_bar_fig(list(share), pct_vals, title="Current Value as % of Reuse Limit", ytitle="% of Limit", height=270, colors=bar_cols)
        sfig.add_hline(y=100, line_dash="dash", line_color="#102A27", line_width=2,
                       annotation_text="100% Limit", annotation_position="top left")
        show(sfig, "share")

    render_section_header("04", "Decision Audit Log", "Last 300 readings replayed against current limits")
    log, recs = upto.tail(301), []
    for i in range(1, len(log)):
        r = log.iloc[i]
        d = decide({q: r[q] for q in PARAMS}, L, prev=log.iloc[i - 1])
        recs.append([r["ts"], d["action"], d["why"]])
    audit = pd.DataFrame(recs[::-1], columns=["Time", "Decision", "Reason"])
    q_txt = st.text_input("Search the audit log")
    if q_txt:
        audit = audit[audit.astype(str).apply(lambda c: c.str.contains(q_txt, case=False, regex=False)).any(axis=1)]
    table(audit)
    st.download_button("Download log (CSV)", audit.to_csv(index=False), "audit_log.csv")
    st.caption("The log replays the last 300 readings against current limits, using measured values only.")


# ================= 09 WUE =================
else:
    last_day = upto[upto["ts"] > row["ts"] - pd.Timedelta(days=1)]
    wue = last_day["makeup"].sum() / last_day["it_kw"].sum()
    wue_delta = wue - wue_goal
    wue_ok = wue <= wue_goal

    render_hero_banner(
        title="CONSUMPTION & WUE",
        subtitle="Water Usage Effectiveness (L/kWh), 24-hour demand & IT-load scenario projections.",
        status_text=f"24H WUE {wue:.2f} L/kWh",
        status_key="OK" if wue_ok else "WARN",
        source=source,
        ts=row["ts"],
        system_name=system,
        kicker="MODULE 09 · EFFICIENCY & DEMAND",
    )

    render_section_header("01", "24-Hour Consumption & WUE KPIs")
    render_kpi_grid([
        {"label": "Consumption (24 h)", "value": f"{(last_day['makeup'] * STEP_H).sum():,.0f}", "unit": "L",
         "status": "INFO", "trend": "Rolling 24-hour makeup"},
        {"label": "Makeup Demand", "value": f"{row['makeup']:,.0f}", "unit": "L/h",
         "status": "LIVE", "trend": _trend(row["makeup"], prev["makeup"])},
        {"label": "Blowdown (24 h)", "value": f"{(last_day['blowdown'] * STEP_H).sum():,.0f}", "unit": "L",
         "status": "INFO", "trend": f"COC {coc:.1f}x"},
        {"label": "Cooling Demand", "value": f"{row['demand']:,.0f}", "unit": "L/h",
         "status": "LIVE", "trend": _trend(row["demand"], prev["demand"])},
        {"label": "Live WUE", "value": f"{row['wue']:.2f}", "unit": "L/kWh",
         "status": "OK" if row["wue"] <= wue_goal else "WARN", "trend": f"Goal ≤ {wue_goal:.2f}"},
        {"label": "24-Hour WUE vs Goal", "value": f"{wue:.2f}", "unit": "L/kWh",
         "status": "OK" if wue_ok else "CRIT", "trend": f"{wue_delta:+.2f} vs goal",
         "bg": "#A7F3D0" if wue_ok else "#102A27"},
    ], cols=3)

    render_section_header("02", "WUE & Daily Consumption Trends")
    c1, c2 = st.columns(2)
    with c1:
        fig = nb_line_fig(view["ts"], {"Actual WUE (L/kWh)": view["wue"], "IT load (MW)": view["it_kw"] / 1000},
                          title="Actual WUE vs IT Load", ytitle="L/kWh · MW", height=320)
        fig.add_hline(y=wue_goal, line_dash="dash", line_color="#102A27", line_width=2,
                      annotation_text=f"Design goal ({wue_goal})", annotation_position="top left")
        show(fig, "wue")
    with c2:
        daily = (upto.set_index("ts")[["makeup", "blowdown"]] * STEP_H).resample("D").sum().tail(30)
        show(nb_line_fig(daily.index, {"Makeup (L/day)": daily["makeup"], "Blowdown (L/day)": daily["blowdown"]},
                         title="30-Day Daily Makeup vs Blowdown", ytitle="L/day", height=320), "daily")

    render_section_header("03", "Scenario Projection", "Model consumption under varying IT load & weather")
    s1, s2, s3 = st.columns(3)
    it = s1.slider("IT load (kW)", 50, 2000, int(np.clip(np.nan_to_num(row["it_kw"], nan=500), 50, 2000)))
    t = s2.slider("Ambient temperature (°C)", 10, 48, 30)
    rh = s3.slider("Ambient humidity (%)", 10, 100, 60)
    train_set = data[["it_kw", "amb_temp", "amb_rh", "makeup"]].dropna()
    real = not set(estimated) & {"it_kw", "makeup", "amb_temp", "amb_rh"}
    if real and len(train_set) > 100:
        rf = RandomForestRegressor(n_estimators=60, min_samples_leaf=5, random_state=0)
        cut = int(len(train_set) * .8)
        X, y = train_set.iloc[:, :3], train_set["makeup"]
        rf.fit(X.iloc[:cut], y.iloc[:cut])
        mae = (rf.predict(X.iloc[cut:]) - y.iloc[cut:]).abs().mean()
        use = rf.predict(pd.DataFrame([[it, t, rh]], columns=X.columns))[0]
        model_note = f"Consumption model active · held-out MAE {mae:,.0f} L/h."
    else:
        use = it * evap * max(.5, 1 + .03 * (t - 27) - .004 * (rh - 65)) * coc / (coc - 1)
        model_note = "Engineering estimate: IT load, weather or makeup data is missing, so no model was trained."

    render_kpi_grid([
        {"label": "Projected Hourly Use", "value": f"{use:,.0f}", "unit": "L/h", "status": "INFO", "bg": "#A7F3D0"},
        {"label": "Projected Daily Use", "value": f"{use * 24:,.0f}", "unit": "L/day", "status": "INFO"},
        {"label": "Projected WUE", "value": f"{use / it:.2f}", "unit": "L/kWh",
         "status": "OK" if (use / it) <= wue_goal else "WARN", "bg": "#A7F3D0" if (use / it) <= wue_goal else "#102A27"},
    ], cols=3)
    st.caption(model_note)

render_mobile_bottom_nav(page, more_open=S.get("mobile_more", False))
