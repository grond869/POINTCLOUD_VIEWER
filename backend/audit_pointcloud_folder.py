from pathlib import Path
import json
import laspy

IN_DIR = Path(r"C:\Users\ahmet.kurt\Desktop\POINTCLOUD_VIEWER\data\POINTCLOUD")
OUT_JSON = Path(r"C:\Users\ahmet.kurt\Desktop\POINTCLOUD_VIEWER\data\POINTCLOUD_AUDIT.json")

exts_pc = {".las", ".laz"}
exts_meta = {".xml", ".geojson", ".json"}

if not IN_DIR.exists():
    raise FileNotFoundError(f"Folder not found: {IN_DIR}")

records = []

print("=" * 100)
print("POINTCLOUD FOLDER READ-ONLY AUDIT")
print("=" * 100)
print(f"FOLDER: {IN_DIR}")
print("=" * 100)

files = sorted([p for p in IN_DIR.rglob("*") if p.is_file()])

print(f"TOTAL FILES: {len(files)}")
print("-" * 100)

for p in files:
    suffix = p.suffix.lower()
    rel = str(p.relative_to(IN_DIR))
    size_mb = p.stat().st_size / 1024 / 1024

    rec = {
        "relative_path": rel,
        "full_path": str(p),
        "extension": suffix,
        "size_mb": round(size_mb, 3),
        "type": "unknown"
    }

    if suffix in exts_pc:
        rec["type"] = "pointcloud"

        try:
            with laspy.open(p) as reader:
                h = reader.header
                crs = None
                epsg = None
                crs_name = None

                try:
                    crs = h.parse_crs()
                    if crs:
                        epsg = crs.to_epsg()
                        crs_name = crs.name
                except Exception as e:
                    rec["crs_parse_error"] = str(e)

                rec.update({
                    "las_version": str(h.version),
                    "point_format": str(h.point_format.id),
                    "point_count": int(h.point_count),
                    "scale": [float(v) for v in h.scales],
                    "offset": [float(v) for v in h.offsets],
                    "mins": [float(v) for v in h.mins],
                    "maxs": [float(v) for v in h.maxs],
                    "epsg": epsg,
                    "crs_name": crs_name,
                    "crs_missing": epsg is None
                })

                print(f"[PC] {rel}")
                print(f"     size_mb      : {size_mb:.2f}")
                print(f"     points       : {h.point_count:,}")
                print(f"     version/format: {h.version} / {h.point_format.id}")
                print(f"     scale        : {[float(v) for v in h.scales]}")
                print(f"     bbox         : min={h.mins} max={h.maxs}")
                print(f"     epsg         : {epsg}")
                print(f"     crs_name     : {crs_name}")
                print(f"     crs_missing  : {epsg is None}")
                print("-" * 100)

        except Exception as e:
            rec["error"] = str(e)
            print(f"[PC-ERROR] {rel}")
            print(f"     ERROR: {e}")
            print("-" * 100)

    elif suffix in exts_meta:
        rec["type"] = "metadata"
        print(f"[META] {rel} | {size_mb:.3f} MB")
        print("-" * 100)

    else:
        print(f"[OTHER] {rel} | {size_mb:.3f} MB")
        print("-" * 100)

    records.append(rec)

summary = {
    "folder": str(IN_DIR),
    "total_files": len(files),
    "pointcloud_files": sum(1 for r in records if r["type"] == "pointcloud"),
    "metadata_files": sum(1 for r in records if r["type"] == "metadata"),
    "crs_missing_count": sum(1 for r in records if r.get("crs_missing") is True),
    "records": records
}

OUT_JSON.write_text(json.dumps(summary, indent=2), encoding="utf-8")

print("=" * 100)
print("AUDIT SUMMARY")
print("=" * 100)
print(f"POINTCLOUD FILES : {summary['pointcloud_files']}")
print(f"METADATA FILES   : {summary['metadata_files']}")
print(f"CRS MISSING      : {summary['crs_missing_count']}")
print(f"AUDIT JSON       : {OUT_JSON}")
print("=" * 100)