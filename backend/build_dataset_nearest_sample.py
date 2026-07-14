import sys
import json
from pathlib import Path

import laspy
import numpy as np
from pyproj import Transformer

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "data" / "data" / "catalog" / "manifest.json"
OUT_DIR = ROOT / "data" / "data" / "catalog" / "nearest_samples"

OUT_DIR.mkdir(parents=True, exist_ok=True)

print(f"[ROOT] {ROOT}")
print(f"[MANIFEST] {MANIFEST}")
print(f"[MANIFEST_EXISTS] {MANIFEST.exists()}")
print(f"[OUT_DIR] {OUT_DIR}")

def url_to_local_path(url: str) -> Path:
    marker = "http://127.0.0.1:8765/files/"

    if not url.startswith(marker):
        raise ValueError(f"Unsupported URL: {url}")

    rel = url.replace(marker, "")
    local_path = ROOT / "data" / "data" / rel

    print(f"[URL] {url}")
    print(f"[LOCAL_PATH] {local_path}")
    print(f"[LOCAL_EXISTS] {local_path.exists()}")

    return local_path

def main():
    if len(sys.argv) < 2:
        print("USAGE: python build_dataset_nearest_sample.py <dataset_id>")
        sys.exit(1)

    dataset_id = sys.argv[1]

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8-sig"))
    datasets = manifest.get("datasets", [])

    dataset = next((d for d in datasets if d["id"] == dataset_id), None)
    if dataset is None:
        print(f"ERROR: dataset not found in manifest: {dataset_id}")
        sys.exit(1)

    analysis = dataset.get("analysis")
    if not analysis or not analysis.get("url"):
        print(f"ERROR: dataset has no analysis.url: {dataset_id}")
        sys.exit(1)

    analysis_epsg = int(analysis["epsg"])
    in_path = url_to_local_path(analysis["url"])

    if not in_path.exists():
        print(f"ERROR: analysis COPC not found: {in_path}")
        sys.exit(1)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_csv = OUT_DIR / f"{dataset_id}_nearest_sample_epsg{analysis_epsg}.csv"

    target_count = 1_000_000
    transformer = Transformer.from_crs(analysis_epsg, 4326, always_xy=True)

    print("=" * 100)
    print("BUILD DATASET NEAREST SAMPLE")
    print("=" * 100)
    print(f"DATASET_ID   : {dataset_id}")
    print(f"INPUT        : {in_path}")
    print(f"ANALYSIS_EPSG: {analysis_epsg}")
    print(f"OUTPUT       : {out_csv}")

    rows = []
    seen = 0
    kept = 0

    with laspy.open(in_path) as reader:
        total = reader.header.point_count
        step = max(1, total // target_count)

        print(f"TOTAL_POINTS : {total:,}")
        print(f"SAMPLE_STEP  : {step}")
        print(f"TARGET_COUNT : ~{target_count:,}")
        print("-" * 100)

        for points in reader.chunk_iterator(1_000_000):
            x = points.x
            y = points.y
            z = points.z

            idx = np.arange(seen, seen + len(x))
            mask = (idx % step) == 0

            sx = x[mask]
            sy = y[mask]
            sz = z[mask]

            lon, lat = transformer.transform(sx, sy)

            block = np.column_stack([lon, lat, sx, sy, sz])
            rows.append(block)

            seen += len(x)
            kept += len(block)

            print(f"READ {seen:,} / {total:,} | KEPT {kept:,}", flush=True)

    arr = np.vstack(rows)

    header = f"dataset_id,lon,lat,x_{analysis_epsg},y_{analysis_epsg},z"
    with out_csv.open("w", encoding="utf-8", newline="") as f:
        f.write(header + "\n")
        for row in arr:
            f.write(f"{dataset_id},{row[0]:.8f},{row[1]:.8f},{row[2]:.3f},{row[3]:.3f},{row[4]:.3f}\n")

    print("=" * 100)
    print("DONE")
    print(f"SAVED_ROWS: {len(arr):,}")
    print(f"CSV       : {out_csv}")
    print("=" * 100)

if __name__ == "__main__":
    main()