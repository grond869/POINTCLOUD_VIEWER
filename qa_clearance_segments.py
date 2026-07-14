import requests
from pyproj import Transformer
import math

ds = "corr_Job_20260303_0808_Track11_Scanner1_20"

lon1, lat1 = 5.01046697, 52.32721314
lon2, lat2 = 5.00639068, 52.32862489

to_xy = Transformer.from_crs(4326, 28992, always_xy=True)
to_ll = Transformer.from_crs(28992, 4326, always_xy=True)

x1, y1 = to_xy.transform(lon1, lat1)
x2, y2 = to_xy.transform(lon2, lat2)

line_len = math.hypot(x2-x1, y2-y1)
dx, dy = (x2-x1)/line_len, (y2-y1)/line_len

def point_at(d):
    x = x1 + dx*d
    y = y1 + dy*d
    lon, lat = to_ll.transform(x, y)
    return lon, lat

segments = [
    ("clean_candidate_20_120m", 20, 120),
    ("before_cluster_130_200m", 130, 200),
    ("cluster_210_245m", 210, 245),
    ("cluster_260_290m", 260, 290),
    ("after_cluster_290_315m", 290, 315),
]

rows = []

for name, a, b in segments:
    la, ta = point_at(a)
    lb, tb = point_at(b)

    params = {
        "dataset_id": ds,
        "lon1": la,
        "lat1": ta,
        "lon2": lb,
        "lat2": tb,
        "corridor_width_m": 10,
        "clearance_half_width_m": 0.50,
        "clearance_height_m": 5.5,
        "min_obstacle_height_m": 2.0,
        "bins": 60
    }

    r = requests.get("http://localhost:8765/clearance", params=params)
    r.raise_for_status()
    data = r.json()

    rows.append({
        "segment": name,
        "from_m": a,
        "to_m": b,
        "status": data.get("status"),
        "line_m": data.get("line_length_m"),
        "violations": data.get("violation_count"),
        "max_bin": data.get("max_bin_violation_points"),
        "violation_bins": data.get("violation_bins"),
        "clusters": len(data.get("clusters", []))
    })

for row in rows:
    print(row)
