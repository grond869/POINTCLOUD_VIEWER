import requests
import pandas as pd

ds = "corr_Job_20260303_0808_Track11_Scanner1_20"
params = {
    "dataset_id": ds,
    "lon1": 5.01046697,
    "lat1": 52.32721314,
    "lon2": 5.00639068,
    "lat2": 52.32862489,
    "corridor_width_m": 10,
    "clearance_half_width_m": 0.50,
    "clearance_height_m": 5.5,
    "min_obstacle_height_m": 2.0,
    "bins": 120
}

r = requests.get("http://localhost:8765/clearance", params=params)
r.raise_for_status()
data = r.json()

profile = pd.DataFrame(data["profile"])
v = profile[profile["violation_points"] > 0].copy()

print("STATUS:", data["status"])
print("LINE_M:", data["line_length_m"])
print("TOTAL_VIOLATIONS:", data["violation_count"])
print("MAX_BIN:", data.get("max_bin_violation_points"))
print("VIOLATION_BINS:", data.get("violation_bins"))
print()
print("TOP VIOLATION CLUSTERS:")
print(
    v.sort_values("violation_points", ascending=False)
     [["d","ground_z","max_z","points","violation_points"]]
     .head(15)
     .to_string(index=False)
)
