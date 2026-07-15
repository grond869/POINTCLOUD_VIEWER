import os
import pytest
import pandas as pd
import numpy as np
from pyproj import Transformer
from pathlib import Path
import json
import shutil

@pytest.fixture(scope="session", autouse=True)
def setup_test_data():
    test_data_dir = Path(__file__).resolve().parent / "data"
    catalog_dir = test_data_dir / "catalog"
    samples_dir = catalog_dir / "nearest_samples"
    
    samples_dir.mkdir(parents=True, exist_ok=True)
    
    epsg = 28992
    transformer = Transformer.from_crs(epsg, 4326, always_xy=True)
    
    # 100 points per meter
    x = np.arange(100000, 100101, 0.01)
    y = np.full_like(x, 400000)
    z = np.linspace(10, 20, len(x))
    
    lon, lat = transformer.transform(x, y)
    
    df = pd.DataFrame({
        f'x_{epsg}': x,
        f'y_{epsg}': y,
        'z': z,
        'lon': lon,
        'lat': lat
    })
    
    # Add violation points
    vx = np.full(50, 100050.0)
    vy = np.full(50, 400000.1)
    vz = np.full(50, 25.0) 
    vlon, vlat = transformer.transform(vx, vy)
    
    vdf = pd.DataFrame({
        f'x_{epsg}': vx,
        f'y_{epsg}': vy,
        'z': vz,
        'lon': vlon,
        'lat': vlat
    })
    
    df = pd.concat([df, vdf], ignore_index=True)
    
    sample_path = samples_dir / "test_nearest_sample_epsg28992.csv"
    df.to_csv(sample_path, index=False)

    manifest = {
        "datasets": [
            {
                "id": "test",
                "name": "Test Dataset",
                "status": "ready",
                "display": {
                    "bbox_wgs84": [float(lon.min()), float(lat.min()), float(lon.max()), float(lat.max())],
                    "z_range": [float(z.min()), float(z.max())],
                    "center_wgs84": [float(lon.mean()), float(lat.mean())],
                    "url": "test.copc.laz"
                }
            }
        ]
    }
    with open(catalog_dir / "manifest.json", "w") as f:
        json.dump(manifest, f)
    
    yield
    
    # Optional: cleanup
    # shutil.rmtree(test_data_dir)
