"""
Re-save the winning models using a STRICTER deployment rule:
Only deploy ML if it beats persistence by >= 10% on BOTH val AND test.
Otherwise, deploy Persistence.
"""
import pandas as pd
import joblib
from pathlib import Path

PROC = Path("data/processed")
MODELS = Path("models")
MODELS.mkdir(exist_ok=True)

# Clear old model files so we don't confuse anyone
for f in MODELS.glob("*.joblib"):
    f.unlink()

results = pd.read_csv(PROC / "model_comparison.csv")

TARGETS = ["y_TDS_30m", "y_pH_30m", "y_Turbidity_30m", "y_Demand_30m", "y_WQI_30m"]
PERSISTENCE = {
    "y_TDS_30m":       "Feed_TDS_mgL",
    "y_pH_30m":        "Feed_pH",
    "y_Turbidity_30m": "Feed_Turbidity_NTU",
    "y_Demand_30m":    "Cooling_Water_Demand_Lh",
    "y_WQI_30m":       "Water_Quality_Index",
}

THRESHOLD = 0.10  # 10% improvement required

print(f"{'target':<20} {'deployed':<22} {'val_vs_persist':>16} {'test_vs_persist':>16}")
print("="*78)

for tgt in TARGETS:
    sub = results[results.target == tgt]
    persist = sub[sub.model == "Persistence"].iloc[0]
    ml_only = sub[sub.model != "Persistence"].copy()

    # Compute improvement % vs persistence for every ML model
    ml_only["val_improve"]  = (persist.val_MAE  - ml_only.val_MAE)  / persist.val_MAE
    ml_only["test_improve"] = (persist.test_MAE - ml_only.test_MAE) / persist.test_MAE

    # Candidate must beat persistence by THRESHOLD on BOTH val AND test
    qualified = ml_only[(ml_only.val_improve  >= THRESHOLD) &
                        (ml_only.test_improve >= THRESHOLD)]

    if len(qualified) > 0:
        winner = qualified.sort_values("test_MAE").iloc[0]
        deployed_name = winner["model"]
        val_imp, test_imp = winner["val_improve"], winner["test_improve"]
    else:
        deployed_name = "Persistence"
        val_imp, test_imp = 0.0, 0.0

    print(f"{tgt:<20} {deployed_name:<22} {val_imp:>+15.1%} {test_imp:>+15.1%}")

    # Save deployment map (model object is loaded by dashboard)
    joblib.dump({
        "target": tgt,
        "model_name": deployed_name,
        "persistence_source": PERSISTENCE[tgt],
        "val_improvement": val_imp,
        "test_improvement": test_imp,
        "use_persistence": deployed_name == "Persistence",
    }, MODELS / f"{tgt}__deployed.joblib")

print(f"\nThreshold: ML must beat persistence by >= {THRESHOLD:.0%} on both val and test.")
print(f"Saved {len(TARGETS)} deployment maps to {MODELS}/")