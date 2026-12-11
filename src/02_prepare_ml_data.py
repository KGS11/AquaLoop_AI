"""
AquaLoop AI - Prepare ML datasets from the master CSV.
Run: python src/02_prepare_ml_data.py
Creates: data/processed/ml_{full,train,val,test}.csv
"""
import pandas as pd
import numpy as np
from pathlib import Path

RAW = Path("data/raw/01_hydrocortex_master_dataset.csv")
OUT = Path("data/processed")
OUT.mkdir(parents=True, exist_ok=True)

# ---------- 1. Load ----------
df = pd.read_csv(RAW)
print(f"Loaded {len(df):,} rows x {len(df.columns)} cols")
print("Columns:", df.columns.tolist())

# ---------- 2. Timestamp ----------
ts_col = next((c for c in ["Timestamp","timestamp","Datetime","datetime","Time","time"]
               if c in df.columns), None)
if ts_col is None:
    raise SystemExit("No timestamp column. Available: " + ", ".join(df.columns))
print(f"\nTimestamp column: {ts_col}")
df[ts_col] = pd.to_datetime(df[ts_col])
df = df.sort_values(ts_col).reset_index(drop=True)

gap = df[ts_col].diff().dt.total_seconds().dropna().median()
steps = int(round(30*60 / gap))
print(f"Median gap: {gap:.0f}s -> 30 min = {steps} steps")

# ---------- 3. Drop leaky + decision-output columns ----------
leak = [c for c in df.columns if c.startswith("Predicted_")]
decision = [c for c in ["Routing_Decision","Alert_Severity","AI_Decision_Reason"] if c in df.columns]
print(f"\nDropping leaky cols    : {leak}")
print(f"Dropping decision cols : {decision}")
df = df.drop(columns=leak + decision)

# ---------- 4. Build 30-min-ahead targets ----------
target_src = {
    "y_TDS_30m":       "Feed_TDS_mgL",
    "y_pH_30m":        "Feed_pH",
    "y_Turbidity_30m": "Feed_Turbidity_NTU",
    "y_Demand_30m":    "Cooling_Water_Demand_Lh",
    "y_WQI_30m":       "Water_Quality_Index",
}
built = {}
for tgt, src in target_src.items():
    if src in df.columns:
        df[tgt] = df[src].shift(-steps)
        built[tgt] = src
print(f"\nTargets built: {list(built.keys())}")

# ---------- 5. Lag features ----------
for src in ["Feed_TDS_mgL","Feed_pH","Feed_Turbidity_NTU","Cooling_Water_Demand_Lh"]:
    if src in df.columns:
        for lag in (1,2,3):
            df[f"{src}_lag{lag}"] = df[src].shift(lag)

# ---------- 6. Cyclic time features ----------
if "Hour" in df.columns:
    df["hour_sin"] = np.sin(2*np.pi*df["Hour"]/24)
    df["hour_cos"] = np.cos(2*np.pi*df["Hour"]/24)
if "DayOfWeek" in df.columns:
    df["dow_sin"] = np.sin(2*np.pi*df["DayOfWeek"]/7)
    df["dow_cos"] = np.cos(2*np.pi*df["DayOfWeek"]/7)

# ---------- 7. Drop rows with missing targets ----------
before = len(df)
df = df.dropna(subset=list(built.keys())).reset_index(drop=True)
print(f"Dropped {before - len(df)} rows with NaN targets")

# ---------- 8. Chronological split ----------
n = len(df)
train_end, val_end = int(n*0.70), int(n*0.85)
df["split"] = "test"
df.loc[:train_end-1, "split"] = "train"
df.loc[train_end:val_end-1, "split"] = "val"
print(f"\nSplit: train={df.split.eq('train').sum()}, "
      f"val={df.split.eq('val').sum()}, test={df.split.eq('test').sum()}")

# ---------- 9. Sanity check ----------
print("\nSanity — % of rows where current source == 30-min-ahead target")
print("(should be < 100% for all — if 100%, we have a shift bug)")
for tgt, src in built.items():
    if src in df.columns:
        pct = (df[src] == df[tgt]).mean()
        print(f"  {src:25s} vs {tgt:18s} = {pct:.1%}")

# ---------- 10. Save ----------
df.to_csv(OUT/"ml_full.csv", index=False)
df[df.split=="train"].to_csv(OUT/"ml_train.csv", index=False)
df[df.split=="val"].to_csv(OUT/"ml_val.csv", index=False)
df[df.split=="test"].to_csv(OUT/"ml_test.csv", index=False)
print(f"\nSaved 4 files to {OUT}/")
print("Total columns in ml_full.csv:", len(df.columns))