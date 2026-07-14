import json
from pathlib import Path
import laspy

ROOT = Path(r"C:\Users\ahmet.kurt\Desktop\POINTCLOUD_VIEWER")
DISPLAY_DIR = ROOT / "data" / "catalog" / "pointclouds" / "display"
ANALYSIS_DIR = ROOT / "data" / "catalog" / "pointclouds" / "analysis"
QA_DIR = ROOT / "data" / "catalog" / "pointclouds" / "qa"
OUT = ROOT / "data" / "catalog" / "manifest.json"

OUT.parent.mkdir(parents=True, exist_ok=True)

datasets = []

def read_header(path: Path):
    with laspy.open(path) as reader:
        h = reader.header
        crs = h.parse_crs()
        epsg = crs.to_epsg() if crs else None
        return {
            "point_count": int(h.point_count),
            "epsg": epsg,
            "crs_name": crs.name if crs else None,
            "scale": [float(v) for v in h.scales],
            "offset": [float(v) for v in h.offsets],
            "mins": [float(v) for v in h.mins],
            "maxs": [float(v) for v in h.maxs],
        }

for display_path in sorted(DISPLAY_DIR.glob("*_DISPLAY_EPSG4326.copc.laz")):
    base = display_path.name.replace("_DISPLAY_EPSG4326.copc.laz", "")
    analysis_path = ANALYSIS_DIR / f"{base}_ANALYSIS_EPSG28992.copc.laz"
    bbox_path = QA_DIR / f"{display_path.stem}_bbox_wgs84.geojson"

    display_h = read_header(display_path)
    analysis_h = read_header(analysis_path) if analysis_path.exists() else None

    min_lon, min_lat, min_z = display_h["mins"]
    max_lon, max_lat, max_z = display_h["maxs"]

    item = {
        "id": base,
        "name": base,
        "type": "copc",
        "status": "ready" if analysis_h else "display_only",
        "display": {
            "epsg": display_h["epsg"],
            "crs_name": display_h["crs_name"],
            "url": f"http://127.0.0.1:8000/catalog/pointclouds/display/{display_path.name}",
            "bbox_wgs84": [min_lon, min_lat, max_lon, max_lat],
            "center_wgs84": [(min_lon + max_lon) / 2.0, (min_lat + max_lat) / 2.0],
            "z_range": [min_z, max_z],
        },
        "analysis": None,
        "qa": {
            "bbox_geojson_url": f"http://127.0.0.1:8000/catalog/pointclouds/qa/{bbox_path.name}" if bbox_path.exists() else None
        },
        "point_count": display_h["point_count"],
        "source": {
            "crs_missing_in_original": True,
            "assumed_source_epsg": 28992
        }
    }

    if analysis_h:
        aminx, aminy, aminz = analysis_h["mins"]
        amaxx, amaxy, amaxz = analysis_h["maxs"]

        item["analysis"] = {
            "epsg": analysis_h["epsg"],
            "crs_name": analysis_h["crs_name"],
            "url": f"http://127.0.0.1:8000/catalog/pointclouds/analysis/{analysis_path.name}",
            "bbox_engineering": [aminx, aminy, amaxx, amaxy],
            "z_range": [aminz, amaxz],
            "scale": analysis_h["scale"],
            "offset": analysis_h["offset"]
        }

    datasets.append(item)

manifest = {
    "version": 1,
    "project": "POINTCLOUD_VIEWER",
    "rules": {
        "frontend_loads": "display.url",
        "backend_analysis_uses": "analysis.url",
        "display_crs": "EPSG:4326",
        "raw_upload_policy": "disabled_for_large_or_crs_missing_las_laz"
    },
    "datasets": datasets
}

OUT.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

print("=" * 80)
print("CATALOG MANIFEST CREATED")
print("=" * 80)
print(f"MANIFEST : {OUT}")
print(f"DATASETS : {len(datasets)}")
for d in datasets:
    print(f"- {d['id']}")
    print(f"  display_epsg : {d['display']['epsg']}")
    print(f"  analysis_epsg: {d['analysis']['epsg'] if d['analysis'] else None}")
    print(f"  points       : {d['point_count']:,}")
    print(f"  bbox_url     : {d['qa']['bbox_geojson_url']}")
print("=" * 80)