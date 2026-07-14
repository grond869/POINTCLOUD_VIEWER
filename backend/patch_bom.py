from pathlib import Path

p = Path(r"C:\Users\MONSTER\Desktop\POINTCLOUD_VIEWER\backend\build_dataset_nearest_sample.py")

txt = p.read_text(encoding="utf-8")

txt = txt.replace(
    'MANIFEST.read_text(encoding="utf-8")',
    'MANIFEST.read_text(encoding="utf-8-sig")'
)

p.write_text(txt, encoding="utf-8")

print("UTF8SIG_PATCH_OK")
