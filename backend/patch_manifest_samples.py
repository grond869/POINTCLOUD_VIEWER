import json
from pathlib import Path

manifest_path = Path(r"C:\Users\MONSTER\Desktop\POINTCLOUD_VIEWER\data\data\catalog\manifest.json")
nearest_dir = Path(r"C:\Users\MONSTER\Desktop\POINTCLOUD_VIEWER\data\data\catalog\nearest_samples")

manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))

count_yes = 0
count_no = 0

for ds in manifest.get("datasets", []):

    dsid = ds["id"]

    sample_name = f"{dsid}_nearest_sample_epsg28992.csv"
    sample_path = nearest_dir / sample_name

    has_sample = sample_path.exists()

    ds["nearest_sample"] = {
        "available": has_sample,
        "url": (
            f"http://127.0.0.1:8765/files/catalog/nearest_samples/{sample_name}"
            if has_sample else None
        )
    }

    if has_sample:
        count_yes += 1
    else:
        count_no += 1

manifest_path.write_text(
    json.dumps(manifest, indent=2),
    encoding="utf-8"
)

print(f"UPDATED_OK")
print(f"WITH_SAMPLE={count_yes}")
print(f"WITHOUT_SAMPLE={count_no}")
