from pathlib import Path

p = Path(r"C:\Users\MONSTER\Desktop\POINTCLOUD_VIEWER\backend\build_dataset_nearest_sample.py")

txt = p.read_text(encoding="utf-8")

old = '''def url_to_local_path(url: str) -> Path:
    marker = "http://127.0.0.1:8000/"
    if not url.startswith(marker):
        raise ValueError(f"Unsupported URL: {url}")
    rel = url.replace(marker, "")
    return ROOT / "data" / rel'''

new = '''def url_to_local_path(url: str) -> Path:
    marker = "http://127.0.0.1:8765/files/"

    if not url.startswith(marker):
        raise ValueError(f"Unsupported URL: {url}")

    rel = url.replace(marker, "")
    local_path = ROOT / "data" / rel

    print(f"[URL] {url}")
    print(f"[LOCAL_PATH] {local_path}")
    print(f"[LOCAL_EXISTS] {local_path.exists()}")

    return local_path'''

if old not in txt:
    raise Exception("OLD FUNCTION NOT FOUND")

txt = txt.replace(old, new)

p.write_text(txt, encoding="utf-8")

print("URL_PATCH_OK")
