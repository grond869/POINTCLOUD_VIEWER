import json
import subprocess
from pathlib import Path
from datetime import datetime

ROOT = Path(r"C:\Users\ahmet.kurt\Desktop\POINTCLOUD_VIEWER")

PLAN = ROOT / "data" / "catalog" / "conversion_plan.json"
PIPE_DIR = ROOT / "backend" / "pdal_pipelines" / "batch"
LOG_DIR = ROOT / "backend" / "logs"

PIPE_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

plan = json.loads(PLAN.read_text(encoding="utf-8"))
items = [i for i in plan["items"] if i["status"] == "pending"]

print("=" * 100)
print("BATCH CONVERSION START")
print("=" * 100)
print(f"PENDING_COUNT: {len(items)}")
print(f"SOURCE_EPSG  : EPSG:{plan['source_epsg_assumed']}")
print(f"DISPLAY_EPSG : EPSG:{plan['display_epsg']}")
print("=" * 100)

results = []

for idx, item in enumerate(items, start=1):
    raw = Path(item["raw"])
    display_out = Path(item["display_out"])
    analysis_out = Path(item["analysis_out"])

    base = item["id"]

    display_out.parent.mkdir(parents=True, exist_ok=True)
    analysis_out.parent.mkdir(parents=True, exist_ok=True)

    pipe_analysis = PIPE_DIR / f"{base}_analysis_epsg28992.json"
    pipe_display = PIPE_DIR / f"{base}_display_epsg4326.json"

    analysis_pipeline = [
        {
            "type": "readers.las",
            "filename": str(raw).replace("\\", "/")
        },
        {
            "type": "writers.copc",
            "filename": str(analysis_out).replace("\\", "/"),
            "a_srs": "EPSG:28992",
            "scale_x": 0.001,
            "scale_y": 0.001,
            "scale_z": 0.001,
            "offset_x": 0,
            "offset_y": 0,
            "offset_z": 0,
            "software_id": "POINTCLOUD_VIEWER_ANALYSIS"
        }
    ]

    display_pipeline = [
        {
            "type": "readers.las",
            "filename": str(raw).replace("\\", "/")
        },
        {
            "type": "filters.reprojection",
            "in_srs": "EPSG:28992",
            "out_srs": "EPSG:4326"
        },
        {
            "type": "writers.copc",
            "filename": str(display_out).replace("\\", "/"),
            "a_srs": "EPSG:4326",
            "scale_x": 0.00000001,
            "scale_y": 0.00000001,
            "scale_z": 0.001,
            "offset_x": "auto",
            "offset_y": "auto",
            "offset_z": 0,
            "software_id": "POINTCLOUD_VIEWER_DISPLAY"
        }
    ]

    pipe_analysis.write_text(json.dumps(analysis_pipeline, indent=2), encoding="utf-8")
    pipe_display.write_text(json.dumps(display_pipeline, indent=2), encoding="utf-8")

    print(f"[{idx}/{len(items)}] {base}")
    print(f"  RAW      : {raw}")
    print(f"  ANALYSIS : {analysis_out}")
    print(f"  DISPLAY  : {display_out}")

    item_result = {
        "id": base,
        "raw": str(raw),
        "analysis_out": str(analysis_out),
        "display_out": str(display_out),
        "analysis_ok": False,
        "display_ok": False,
        "error": None,
        "started": datetime.now().isoformat()
    }

    try:
        print("  RUN ANALYSIS...")
        subprocess.run(["pdal", "pipeline", str(pipe_analysis), "--verbose", "3"], check=True)
        item_result["analysis_ok"] = analysis_out.exists()

        print("  RUN DISPLAY...")
        subprocess.run(["pdal", "pipeline", str(pipe_display), "--verbose", "3"], check=True)
        item_result["display_ok"] = display_out.exists()

        print(f"  OK analysis={item_result['analysis_ok']} display={item_result['display_ok']}")

    except Exception as e:
        item_result["error"] = str(e)
        print(f"  ERROR: {e}")

    item_result["finished"] = datetime.now().isoformat()
    results.append(item_result)

    log_path = LOG_DIR / "batch_conversion_progress.json"
    log_path.write_text(json.dumps(results, indent=2), encoding="utf-8")

    print("-" * 100)

print("=" * 100)
print("BATCH CONVERSION FINISHED")
print("=" * 100)
print(f"LOG: {LOG_DIR / 'batch_conversion_progress.json'}")
print("=" * 100)