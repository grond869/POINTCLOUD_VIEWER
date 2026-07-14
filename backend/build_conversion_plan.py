import json
from pathlib import Path

ROOT = Path(r"C:\Users\ahmet.kurt\Desktop\POINTCLOUD_VIEWER")

RAW_DIR = ROOT / "data" / "POINTCLOUD"
DISPLAY_DIR = ROOT / "data" / "catalog" / "pointclouds" / "display"
ANALYSIS_DIR = ROOT / "data" / "catalog" / "pointclouds" / "analysis"
OUT_JSON = ROOT / "data" / "catalog" / "conversion_plan.json"
OUT_TXT = ROOT / "data" / "catalog" / "conversion_plan.txt"

SOURCE_EPSG = 28992
DISPLAY_EPSG = 4326

raw_files = sorted(RAW_DIR.glob("*.laz"))

items = []

for raw in raw_files:
    base = raw.stem

    display_out = DISPLAY_DIR / f"{base}_DISPLAY_EPSG4326.copc.laz"
    analysis_out = ANALYSIS_DIR / f"{base}_ANALYSIS_EPSG28992.copc.laz"

    converted_display = display_out.exists()
    converted_analysis = analysis_out.exists()

    status = "ready" if converted_display and converted_analysis else "pending"

    items.append({
        "id": base,
        "raw": str(raw),
        "raw_size_mb": round(raw.stat().st_size / 1024 / 1024, 3),
        "source_epsg_assumed": SOURCE_EPSG,
        "display_epsg": DISPLAY_EPSG,
        "analysis_epsg": SOURCE_EPSG,
        "display_out": str(display_out),
        "analysis_out": str(analysis_out),
        "converted_display": converted_display,
        "converted_analysis": converted_analysis,
        "status": status
    })

summary = {
    "raw_count": len(items),
    "ready_count": sum(1 for i in items if i["status"] == "ready"),
    "pending_count": sum(1 for i in items if i["status"] == "pending"),
    "source_epsg_assumed": SOURCE_EPSG,
    "display_epsg": DISPLAY_EPSG,
    "items": items
}

OUT_JSON.write_text(json.dumps(summary, indent=2), encoding="utf-8")

lines = []
lines.append("=" * 100)
lines.append("POINTCLOUD CONVERSION PLAN")
lines.append("=" * 100)
lines.append(f"RAW_COUNT          : {summary['raw_count']}")
lines.append(f"READY_COUNT        : {summary['ready_count']}")
lines.append(f"PENDING_COUNT      : {summary['pending_count']}")
lines.append(f"SOURCE_EPSG_ASSUMED: EPSG:{SOURCE_EPSG}")
lines.append(f"DISPLAY_EPSG       : EPSG:{DISPLAY_EPSG}")
lines.append("=" * 100)

for item in items:
    lines.append(f"[{item['status'].upper()}] {item['id']}")
    lines.append(f"  raw_mb          : {item['raw_size_mb']}")
    lines.append(f"  display_exists  : {item['converted_display']}")
    lines.append(f"  analysis_exists : {item['converted_analysis']}")
    lines.append(f"  display_out     : {item['display_out']}")
    lines.append(f"  analysis_out    : {item['analysis_out']}")
    lines.append("-" * 100)

OUT_TXT.write_text("\n".join(lines), encoding="utf-8")

print("\n".join(lines))
print(f"JSON_PLAN: {OUT_JSON}")
print(f"TXT_PLAN : {OUT_TXT}")