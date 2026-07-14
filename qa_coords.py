import pandas as pd
from pathlib import Path

ds = "corr_Job_20260303_0808_Track11_Scanner1_20"
base = Path("data/data/catalog/nearest_samples")
files = list(base.glob(f"{ds}*_nearest_sample_epsg28992.csv"))

if not files:
    raise SystemExit("CSV not found")

fp = files[0]
df = pd.read_csv(fp)

print("FILE:", fp)
print("ROWS:", len(df))
print("COLUMNS:", list(df.columns))

for idx in [int(len(df)*0.20), int(len(df)*0.80)]:
    row = df.iloc[idx]
    print({
        "idx": idx,
        "lon": float(row["lon"]),
        "lat": float(row["lat"]),
        "z": float(row["z"])
    })
