from pathlib import Path

path = Path(r"C:\Users\MONSTER\Desktop\POINTCLOUD_VIEWER\backend\build_dataset_nearest_sample.py")

txt = path.read_text(encoding="utf-8")

old = '''ROOT = Path(r"C:\\Users\\ahmet.kurt\\Desktop\\POINTCLOUD_VIEWER")
MANIFEST = ROOT / "data" / "catalog" / "manifest.json"
OUT_DIR = ROOT / "data" / "catalog" / "nearest_samples"'''

new = '''ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "data" / "data" / "catalog" / "manifest.json"
OUT_DIR = ROOT / "data" / "data" / "catalog" / "nearest_samples"

OUT_DIR.mkdir(parents=True, exist_ok=True)

print(f"[ROOT] {ROOT}")
print(f"[MANIFEST] {MANIFEST}")
print(f"[MANIFEST_EXISTS] {MANIFEST.exists()}")
print(f"[OUT_DIR] {OUT_DIR}")'''

if old not in txt:
    raise Exception("TARGET BLOCK NOT FOUND")

txt = txt.replace(old, new)

path.write_text(txt, encoding="utf-8")

print("PATCH_OK")
