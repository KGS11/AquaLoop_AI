"""
AquaLoop AI - Decision Engine (04_decision_engine.py)
Actions: REUSE | TREAT | HOLD_VERIFY | DISCHARGE
Rules-based, deterministic, explainable.
"""
from dataclasses import dataclass
import pandas as pd
from pathlib import Path


# ============================================================
# CONFIGURATION
# ============================================================

@dataclass
class Thresholds:
    # ---- Water quality (industrial-wastewater range) ----
    tds_reuse_max:   float = 1800.0
    tds_treat_max:   float = 2600.0
    ph_min:          float = 5.5
    ph_max:          float = 8.5
    turbidity_reuse_max: float = 3.0
    turbidity_treat_max: float = 20.0

    # ---- Sensor reliability ----
    spike_pct:      float = 0.50   # >50% worse-quality jump → suspect
    spike_drop_pct: float = 0.90   # >90% drop in TDS → physically implausible
    recent_window:  int   = 10

    # ---- Economics ----
    freshwater_cost_inr_per_l:      float = 0.05
    freshwater_energy_kwh_per_l:    float = 0.0008
    treatment_cost_inr_per_l:       float = 0.03
    treatment_energy_kwh_per_l:     float = 0.0004
    discharge_fee_inr_per_l:        float = 0.02

    # ---- Confidence ----
    near_threshold_pct: float = 0.10


# ============================================================
# OUTPUT
# ============================================================

@dataclass
class Decision:
    action: str
    confidence: str
    reason: str
    details: dict
    savings_water_l:    float = 0.0
    savings_energy_kwh: float = 0.0
    savings_cost_inr:   float = 0.0


# ============================================================
# STEP 1 — Sensor reliability (DIRECTIONAL)
# ============================================================

def assess_reliability(recent: pd.DataFrame, current: dict, th: Thresholds):
    """
    Only flag physically implausible or danger-indicating changes:
      - TDS rose sharply (>spike_pct) → getting dirtier fast
      - TDS dropped implausibly (>spike_drop_pct) → sensor glitch
      - Turbidity rose sharply → getting dirtier fast
      - pH moved >1 unit → suspicious
    Quality improvements (turbidity dropping, pH moving toward 7) are NOT flagged.
    """
    issues = []

    # TDS
    if "Feed_TDS_mgL" in recent.columns:
        hist = recent["Feed_TDS_mgL"].dropna()
        if len(hist) >= 3:
            med = hist.median()
            if med > 0:
                change = (current["Feed_TDS_mgL"] - med) / med
                if change > th.spike_pct:
                    issues.append(
                        f"TDS spiked +{change:.0%} from recent median "
                        f"({med:.0f} → {current['Feed_TDS_mgL']:.0f})"
                    )
                elif change < -th.spike_drop_pct:
                    issues.append(
                        f"TDS dropped {change:.0%} from recent median — physically implausible"
                    )

    # Turbidity (only flag INCREASES; drops are OK — water settles)
    if "Feed_Turbidity_NTU" in recent.columns:
        hist = recent["Feed_Turbidity_NTU"].dropna()
        if len(hist) >= 3:
            med = hist.median()
            if med > 0.5:
                change = (current["Feed_Turbidity_NTU"] - med) / med
                if change > th.spike_pct * 2:  # turbidity is noisier → 2x threshold
                    issues.append(
                        f"Turbidity spiked +{change:.0%} from recent median "
                        f"({med:.1f} → {current['Feed_Turbidity_NTU']:.1f})"
                    )

    # pH (flag only if moves >1 full unit)
    if "Feed_pH" in recent.columns:
        hist = recent["Feed_pH"].dropna()
        if len(hist) >= 3:
            med = hist.median()
            if abs(current["Feed_pH"] - med) > 1.0:
                issues.append(
                    f"pH changed {abs(current['Feed_pH']-med):.2f} units from median {med:.2f}"
                )

    if issues:
        return False, "; ".join(issues)
    return True, "consistent with recent history"


# ============================================================
# STEP 2 — Quality classification
# ============================================================

def classify_quality(tds: float, ph: float, turb: float, th: Thresholds):
    tds_problem = turb_problem = ph_problem = None

    if tds > th.tds_treat_max:      tds_problem  = "BAD"
    elif tds > th.tds_reuse_max:    tds_problem  = "FAIR"

    if turb > th.turbidity_treat_max:    turb_problem = "BAD"
    elif turb > th.turbidity_reuse_max:  turb_problem = "FAIR"

    if ph < th.ph_min or ph > th.ph_max: ph_problem   = "FAIR"

    problems = [p for p in [tds_problem, turb_problem, ph_problem] if p]

    if not problems:
        return "GOOD", "all parameters within reuse limits"

    if "BAD" in problems:
        parts = []
        if tds_problem == "BAD":  parts.append(f"TDS {tds:.0f} mg/L > {th.tds_treat_max:.0f}")
        if turb_problem == "BAD": parts.append(f"Turbidity {turb:.1f} NTU > {th.turbidity_treat_max:.0f}")
        return "BAD", "; ".join(parts)

    parts = []
    if tds_problem == "FAIR":  parts.append(f"TDS {tds:.0f} mg/L above reuse limit {th.tds_reuse_max:.0f}")
    if turb_problem == "FAIR": parts.append(f"Turbidity {turb:.1f} NTU above reuse limit {th.turbidity_reuse_max:.1f}")
    if ph_problem == "FAIR":   parts.append(f"pH {ph:.2f} outside {th.ph_min}-{th.ph_max}")
    return "FAIR", "; ".join(parts)


# ============================================================
# STEP 3 — Confidence
# ============================================================

def compute_confidence(current: dict, recent: pd.DataFrame, th: Thresholds) -> str:
    tds  = current["Feed_TDS_mgL"]
    turb = current["Feed_Turbidity_NTU"]

    for val, limit in [(tds, th.tds_reuse_max), (tds, th.tds_treat_max),
                       (turb, th.turbidity_reuse_max), (turb, th.turbidity_treat_max)]:
        if limit and abs(val - limit) / limit < th.near_threshold_pct:
            return "LOW"

    if len(recent) >= 5 and "Feed_TDS_mgL" in recent.columns:
        mean = recent["Feed_TDS_mgL"].mean()
        std  = recent["Feed_TDS_mgL"].std()
        if mean > 0 and (std / mean) > 0.15:
            return "MEDIUM"

    return "HIGH"


# ============================================================
# STEP 4 — Savings
# ============================================================

def savings_reuse(demand, th):
    return demand, demand * th.freshwater_energy_kwh_per_l, demand * th.freshwater_cost_inr_per_l

def savings_treat(demand, th):
    return (demand,
            demand * (th.freshwater_energy_kwh_per_l - th.treatment_energy_kwh_per_l),
            demand * (th.freshwater_cost_inr_per_l  - th.treatment_cost_inr_per_l))


# ============================================================
# STEP 5 — Main decision
# ============================================================

def decide(current: dict, recent: pd.DataFrame, th: Thresholds = None) -> Decision:
    th = th or Thresholds()

    reliable, rel_msg = assess_reliability(recent, current, th)
    if not reliable:
        return Decision(
            action="HOLD_VERIFY", confidence="LOW",
            reason=f"Sensor reading unreliable: {rel_msg}. Recommend manual verification before acting.",
            details={"reliability": rel_msg},
        )

    tds    = float(current["Feed_TDS_mgL"])
    ph     = float(current["Feed_pH"])
    turb   = float(current["Feed_Turbidity_NTU"])
    demand = float(current.get("Cooling_Water_Demand_Lh", 0.0))

    category, issue = classify_quality(tds, ph, turb, th)
    confidence      = compute_confidence(current, recent, th)

    if category == "GOOD":
        w, e, c = savings_reuse(demand, th)
        reason = (f"Water quality within reuse limits (TDS={tds:.0f} mg/L, pH={ph:.2f}, "
                  f"Turbidity={turb:.1f} NTU). Direct reuse recommended — displaces freshwater consumption.")
        action = "REUSE"
    elif category == "FAIR":
        w, e, c = savings_treat(demand, th)
        reason = (f"Water requires treatment before reuse: {issue}. "
                  f"RO/UF treatment recommended — still cheaper than freshwater.")
        action = "TREAT"
    else:
        w, e, c = 0.0, 0.0, -demand * th.discharge_fee_inr_per_l
        reason = (f"Water exceeds treatment capacity: {issue}. "
                  f"Safe disposal required — reuse not feasible with current processes.")
        action = "DISCHARGE"

    return Decision(
        action=action, confidence=confidence, reason=reason,
        details={"tds_mgL": round(tds, 2), "ph": round(ph, 2),
                 "turbidity_NTU": round(turb, 2), "demand_Lh": round(demand, 2),
                 "category": category, "issue": issue},
        savings_water_l=round(w, 2), savings_energy_kwh=round(e, 4), savings_cost_inr=round(c, 2),
    )


# ============================================================
# TEST DRIVER — full test set scan + sample output
# ============================================================

if __name__ == "__main__":
    test_path = Path("data/processed/ml_test.csv")
    if not test_path.exists():
        raise SystemExit(f"Missing {test_path}. Run 02_prepare_ml_data.py first.")

    test_df = pd.read_csv(test_path)
    th = Thresholds()

    print("=" * 78)
    print(f"SCANNING ALL {len(test_df):,} TEST ROWS")
    print("=" * 78)

    action_counts = {}
    conf_counts   = {}
    totals        = {"water_L": 0.0, "energy_kwh": 0.0, "cost_inr": 0.0}

    for idx in range(len(test_df)):
        row = test_df.iloc[idx]
        recent = test_df.iloc[max(0, idx - th.recent_window):idx + 1]
        current = {
            "Feed_TDS_mgL":            row["Feed_TDS_mgL"],
            "Feed_pH":                 row["Feed_pH"],
            "Feed_Turbidity_NTU":      row["Feed_Turbidity_NTU"],
            "Cooling_Water_Demand_Lh": row["Cooling_Water_Demand_Lh"],
        }
        d = decide(current, recent, th)
        action_counts[d.action]        = action_counts.get(d.action, 0) + 1
        conf_counts[d.confidence]      = conf_counts.get(d.confidence, 0) + 1
        totals["water_L"]    += d.savings_water_l
        totals["energy_kwh"] += d.savings_energy_kwh
        totals["cost_inr"]   += d.savings_cost_inr

    print("\nACTION DISTRIBUTION (full test set)")
    print("-" * 78)
    for action in ["REUSE", "TREAT", "HOLD_VERIFY", "DISCHARGE"]:
        n = action_counts.get(action, 0)
        pct = n / len(test_df) * 100
        bar = "█" * int(pct / 2)
        print(f"  {action:<14} {n:>5}  ({pct:>5.1f}%)  {bar}")

    print("\nCONFIDENCE DISTRIBUTION")
    print("-" * 78)
    for c in ["HIGH", "MEDIUM", "LOW"]:
        n = conf_counts.get(c, 0)
        pct = n / len(test_df) * 100
        print(f"  {c:<14} {n:>5}  ({pct:>5.1f}%)")

    print("\nAGGREGATE SAVINGS (if we applied this policy for the full test period)")
    print("-" * 78)
    print(f"  Water saved   : {totals['water_L']:>12,.0f} L")
    print(f"  Energy saved  : {totals['energy_kwh']:>12,.2f} kWh")
    print(f"  Cost saved    : ₹{totals['cost_inr']:>11,.2f}")

    print("\n" + "=" * 78)
    print("SAMPLE ROWS (one per action, if available)")
    print("=" * 78)

    seen = set()
    for idx in range(len(test_df)):
        row = test_df.iloc[idx]
        recent = test_df.iloc[max(0, idx - th.recent_window):idx + 1]
        current = {
            "Feed_TDS_mgL":            row["Feed_TDS_mgL"],
            "Feed_pH":                 row["Feed_pH"],
            "Feed_Turbidity_NTU":      row["Feed_Turbidity_NTU"],
            "Cooling_Water_Demand_Lh": row["Cooling_Water_Demand_Lh"],
        }
        d = decide(current, recent, th)
        if d.action in seen:
            continue
        seen.add(d.action)
        print(f"\n--- {d.action}  @ row {idx}  ({row['Timestamp']}) ---")
        print(f"  Inputs : TDS={current['Feed_TDS_mgL']:.1f}  pH={current['Feed_pH']:.2f}  Turb={current['Feed_Turbidity_NTU']:.1f}  Demand={current['Cooling_Water_Demand_Lh']:.0f} L/h")
        print(f"  Confidence: {d.confidence}")
        print(f"  Reason : {d.reason}")
        print(f"  Savings: {d.savings_water_l:.0f} L/h  |  {d.savings_energy_kwh:.3f} kWh/h  |  ₹{d.savings_cost_inr:.2f}/h")
        if len(seen) == 4:
            break

    print("\n" + "=" * 78)
    print("Done.")
    print("=" * 78)