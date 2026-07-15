import os
import pytest
from fastapi.testclient import TestClient
from pathlib import Path
import sys

# Add backend to path so we can import nearest_api and config
sys.path.append(str(Path(__file__).resolve().parent.parent))

# Set environment variables for testing before importing app
os.environ["DATA_DIR"] = str(Path(__file__).resolve().parent / "data")
os.environ["APP_ROOT"] = str(Path(__file__).resolve().parent.parent.parent)

from nearest_api import app

client = TestClient(app)

def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert any(s["dataset_id"] == "test" for s in data["samples"])

def test_cross_section():
    # Points in EPSG:28992 are (100000, 400000) and (100100, 400000)
    # We need to convert these back to WGS84 for the API
    from pyproj import Transformer
    transformer = Transformer.from_crs(28992, 4326, always_xy=True)
    lon1, lat1 = transformer.transform(100000, 400000)
    lon2, lat2 = transformer.transform(100100, 400000)

    params = {
        "dataset_id": "test",
        "lon1": lon1, "lat1": lat1,
        "lon2": lon2, "lat2": lat2,
        "width_m": 2,
        "bins": 10
    }
    response = client.get("/cross_section", params=params)
    assert response.status_code == 200
    data = response.json()
    assert data["dataset_id"] == "test"
    assert "profile" in data
    assert len(data["profile"]) > 0
    # Line length should be around 100m
    assert abs(data["line_length_m"] - 100) < 0.1

def test_clearance_pass():
    from pyproj import Transformer
    transformer = Transformer.from_crs(28992, 4326, always_xy=True)
    # Use a part of the line without violations
    lon1, lat1 = transformer.transform(100000, 400000)
    lon2, lat2 = transformer.transform(100020, 400000)

    params = {
        "dataset_id": "test",
        "lon1": lon1, "lat1": lat1,
        "lon2": lon2, "lat2": lat2,
        "corridor_width_m": 5,
        "clearance_half_width_m": 2.0,
        "clearance_height_m": 5.5,
        "min_obstacle_height_m": 0.5,
        "bins": 10,
        "min_total_violation_points": 10
    }
    response = client.get("/clearance", params=params)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "PASS"
    assert data["violation_count"] == 0

def test_clearance_fail():
    from pyproj import Transformer
    transformer = Transformer.from_crs(28992, 4326, always_xy=True)
    # Use the part of the line with violations (at x=100050)
    lon1, lat1 = transformer.transform(100040, 400000)
    lon2, lat2 = transformer.transform(100060, 400000)

    params = {
        "dataset_id": "test",
        "lon1": lon1, "lat1": lat1,
        "lon2": lon2, "lat2": lat2,
        "corridor_width_m": 5,
        "clearance_half_width_m": 2.0,
        "clearance_height_m": 15.0, # High enough to include points at z=25 (25-15=10)
        "min_obstacle_height_m": 0.5,
        "bins": 10,
        "min_total_violation_points": 10,
        "min_bin_violation_points": 5,
        "min_violation_bins": 1
    }
    response = client.get("/clearance", params=params)
    assert response.status_code == 200
    data = response.json()
    # There are 50 points at x=100050 which is within (100040, 100060)
    # Ground z is around 15 there. Wait, z is np.linspace(10, 20, 101). 
    # At x=100050 (index 50), z is 15.
    # Our obstacle points are at z=14-15.
    # ground_percentile is 5.0. 
    # In the bin containing x=100050, we have the line point (z=15) and 50 obstacle points (z=14-15).
    # ground_z will be around 14.
    # Obstacle points at 14-15. relative height 0-1m.
    # If min_obstacle_height_m is 0.1, they should be caught.
    
    params["min_obstacle_height_m"] = 0.1
    response = client.get("/clearance", params=params)
    data = response.json()
    # print(data) # For debugging if it fails again
    assert data["violation_count"] >= 50
    assert data["status"] == "FAIL"
