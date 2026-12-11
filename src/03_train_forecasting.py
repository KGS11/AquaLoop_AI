"""
AquaLoop AI - Train 30-minute-ahead forecasting models.
Compares: Persistence, LinearRegression, RandomForest, GradientBoosting, HistGradientBoosting.
Picks winner per target based on VALIDATION MAE, reports on TEST set.
Saves best model per target to models/.
"""
import pandas as pd
import numpy as np
import joblib
from pathlib import Path
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import (
    RandomForestRegressor,
    GradientBoostingRegressor,
    HistGradientBoostingRegressor,
)
from sklearn.metrics import mean_absolute_error, root_mean_squared_error, r2_score

PROC = Path("data/processed")
MODELS = Path("models")
MODELS.mkdir(exist_ok=True)

# ---------- 1. Load three splits ----------
train = pd.read_csv(PROC / "ml_train.csv")
val   = pd.read_csv(PROC / "ml_val.csv")
test  = pd.read_csv(PROC / "ml_test.csv")
print(f"Train: {len(train):,}  Val: {len(val):,}  Test: {len(test):,}")

# ---------- 2. Feature and target lists ----------
TARGETS = ["y_TDS_30m", "y_pH_30m", "y_Turbidity_30m", "y_Demand_30m", "y_WQI_30m"]
DROP_FROM_X = ["Timestamp", "split"] + TARGETS
FEATURES = [c for c in train.columns if c not in DROP_FROM_X]
print(f"Features: {len(FEATURES)}  |  Targets: {len(TARGETS)}")

# ---------- 3. Persistence baseline mapping ----------
PERSISTENCE = {
    "y_TDS_30m":       "Feed_TDS_mgL",
    "y_pH_30m":        "Feed_pH",
    "y_Turbidity_30m": "Feed_Turbidity_NTU",
    "y_Demand_30m":    "Cooling_Water_Demand_Lh",
    "y_WQI_30m":       "Water_Quality_Index",
}

# ---------- 4. Prepare X, y ----------
def prepare(df):
    X = df[FEATURES].copy()
    X = X.fillna(X.median(numeric_only=True))
    y = df[TARGETS].copy()
    return X, y

X_tr, y_tr = prepare(train)
X_va, y_va = prepare(val)
X_te, y_te = prepare(test)

# ---------- 5. Metrics helper ----------
def metrics(y_true, y_pred):
    return {
        "MAE":  mean_absolute_error(y_true, y_pred),
        "RMSE": root_mean_squared_error(y_true, y_pred),
        "R2":   r2_score(y_true, y_pred),
    }

# ---------- 6. Train + evaluate per target ----------
results = []
best_models = {}

for tgt in TARGETS:
    print(f"\n{'='*78}\nTarget: {tgt}\n{'='*78}")
    y_tr_t, y_va_t, y_te_t = y_tr[tgt], y_va[tgt], y_te[tgt]

    # --- Persistence baseline ---
    p_col = PERSISTENCE[tgt]
    p_va = val[p_col].fillna(val[p_col].median())
    p_te = test[p_col].fillna(test[p_col].median())
    mv = metrics(y_va_t, p_va); mt = metrics(y_te_t, p_te)
    print(f"  {'Persistence':<22} val MAE={mv['MAE']:>12.4f}  R²={mv['R2']:>7.4f}   |   test MAE={mt['MAE']:>12.4f}  R²={mt['R2']:>7.4f}")
    results.append({"target": tgt, "model": "Persistence",
                    "val_MAE": mv["MAE"], "val_RMSE": mv["RMSE"], "val_R2": mv["R2"],
                    "test_MAE": mt["MAE"], "test_RMSE": mt["RMSE"], "test_R2": mt["R2"]})

    # --- Four ML models ---
    ml_models = {
        "LinearRegression":     LinearRegression(),
        "RandomForest":         RandomForestRegressor(n_estimators=100, random_state=42, n_jobs=-1),
        "GradientBoosting":     GradientBoostingRegressor(n_estimators=100, random_state=42),
        "HistGradientBoosting": HistGradientBoostingRegressor(
                                    max_iter=200, learning_rate=0.1, random_state=42
                                ),
    }

    best_val_mae = float("inf")
    best_name = None
    best_model = None

    for name, model in ml_models.items():
        model.fit(X_tr, y_tr_t)
        mv = metrics(y_va_t, model.predict(X_va))
        mt = metrics(y_te_t, model.predict(X_te))
        print(f"  {name:<22} val MAE={mv['MAE']:>12.4f}  R²={mv['R2']:>7.4f}   |   test MAE={mt['MAE']:>12.4f}  R²={mt['R2']:>7.4f}")
        results.append({"target": tgt, "model": name,
                        "val_MAE": mv["MAE"], "val_RMSE": mv["RMSE"], "val_R2": mv["R2"],
                        "test_MAE": mt["MAE"], "test_RMSE": mt["RMSE"], "test_R2": mt["R2"]})
        if mv["MAE"] < best_val_mae:
            best_val_mae = mv["MAE"]
            best_name = name
            best_model = model

    print(f"  → best on val: {best_name}  (val MAE={best_val_mae:.4f})")
    best_models[tgt] = (best_name, best_model)

# ---------- 7. Save results and best models ----------
results_df = pd.DataFrame(results)
results_df.to_csv(PROC / "model_comparison.csv", index=False)
print(f"\nSaved comparison table → {PROC / 'model_comparison.csv'}")

print("\nSaving best models...")
for tgt, (name, model) in best_models.items():
    path = MODELS / f"{tgt}__{name}.joblib"
    joblib.dump({"model": model, "features": FEATURES, "target": tgt}, path)
    print(f"  {tgt:20s} → {name:22s}  ({path.name})")

# ---------- 8. Final summary ----------
print("\n" + "="*78 + "\nBEST MODEL PER TARGET (selection based on val MAE)\n" + "="*78)
summary = results_df.loc[results_df.groupby("target")["val_MAE"].idxmin()]
print(summary[["target", "model", "val_MAE", "test_MAE", "test_R2"]].to_string(index=False))

# ---------- 9. Honest comparison vs persistence ----------
print("\n" + "="*78 + "\nML vs PERSISTENCE (test MAE improvement)\n" + "="*78)
persist_df = results_df[results_df.model == "Persistence"].set_index("target")["test_MAE"]
for tgt in TARGETS:
    best_row = summary[summary.target == tgt].iloc[0]
    p_mae = persist_df[tgt]
    ml_mae = best_row["test_MAE"]
    pct = (p_mae - ml_mae) / p_mae * 100
    arrow = "✅" if pct > 0 else "⚠️"
    print(f"  {tgt:20s} {best_row['model']:<22} {arrow} improvement: {pct:>+6.1f}%  (persist MAE={p_mae:.3f} → ML MAE={ml_mae:.3f})")

print("\nDone.")