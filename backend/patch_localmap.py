from pathlib import Path

p = Path(r"C:\Users\MONSTER\Desktop\POINTCLOUD_VIEWER\backend\build_dataset_nearest_sample.py")

txt = p.read_text(encoding="utf-8")

txt = txt.replace(
    'local_path = ROOT / "data" / rel',
    'local_path = ROOT / "data" / "data" / rel'
)

p.write_text(txt, encoding="utf-8")

print("LOCALMAP_FIX_OK")
