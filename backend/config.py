import os
from pathlib import Path

# Base directory of the repository
# Default to the parent directory of this file's parent (assuming it's in backend/)
DEFAULT_ROOT = Path(__file__).resolve().parent.parent
ROOT = Path(os.environ.get("APP_ROOT", DEFAULT_ROOT)).resolve()

# Data directory
# Default to ROOT / "data" / "data" based on nearest_api.py
DATA_DIR = Path(os.environ.get("DATA_DIR", ROOT / "data" / "data")).resolve()

# Catalog specific paths
CATALOG_DIR = DATA_DIR / "catalog"
SAMPLE_DIR = CATALOG_DIR / "nearest_samples"
MANIFEST_PATH = CATALOG_DIR / "manifest.json"

# For audit_pointcloud_folder.py
IN_DIR = Path(os.environ.get("IN_DIR", ROOT / "data" / "POINTCLOUD")).resolve()
OUT_JSON = Path(os.environ.get("OUT_JSON", ROOT / "data" / "POINTCLOUD_AUDIT.json")).resolve()

def print_config():
    print(f"APP_ROOT: {ROOT}")
    print(f"DATA_DIR: {DATA_DIR}")
    print(f"SAMPLE_DIR: {SAMPLE_DIR}")
    print(f"MANIFEST_PATH: {MANIFEST_PATH}")
    print(f"IN_DIR: {IN_DIR}")
    print(f"OUT_JSON: {OUT_JSON}")

if __name__ == "__main__":
    print_config()
