from pathlib import Path
import re
from typing import Dict, Any

import math
import numpy as np
import pandas as pd
from fastapi import FastAPI, Query, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from scipy.spatial import cKDTree
from pyproj import Transformer

ROOT = Path(r"C:\Users\MONSTER\Desktop\POINTCLOUD_VIEWER")
SAMPLE_DIR = ROOT / "data" / "data" / "catalog" / "nearest_samples"
DATA_DIR   = ROOT / "data" / "data"

app = FastAPI(title="POINTCLOUD_VIEWER Dataset Nearest Point API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

cache: Dict[str, Dict[str, Any]] = {}

MIME_MAP = {
    ".laz":  "application/octet-stream",
    ".copc": "application/octet-stream",
    ".json": "application/json",
    ".csv":  "text/csv",
}

@app.api_route("/files/{file_path:path}", methods=["GET","HEAD"])
async def serve_file(file_path: str, request: Request):
    target = (DATA_DIR / file_path).resolve()
    try:
        target.relative_to(DATA_DIR.resolve())
    except ValueError:
        raise HTTPException(status_code=403, detail="Forbidden")
    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail=f"File not found: {file_path}")
    file_size = target.stat().st_size
    suffix = target.suffix.lower()
    media_type = MIME_MAP.get(suffix, "application/octet-stream")
    range_header = request.headers.get("range")
    if range_header:
        match = re.match(r"bytes=(\d+)-(\d*)", range_header)
        if not match:
            raise HTTPException(status_code=416, detail="Invalid Range header")
        start = int(match.group(1))
        end   = int(match.group(2)) if match.group(2) else file_size - 1
        if start > end or start >= file_size:
            raise HTTPException(status_code=416, detail="Range Not Satisfiable")
        end = min(end, file_size - 1)
        length = end - start + 1
        with open(target, "rb") as f:
            f.seek(start)
            data = f.read(length)
        return Response(
            content=data, status_code=206, media_type=media_type,
            headers={
                "Content-Range":  f"bytes {start}-{end}/{file_size}",
                "Accept-Ranges":  "bytes",
                "Content-Length": str(length),
            },
        )
    else:
        with open(target, "rb") as f:
            data = f.read()
        return Response(
            content=data, status_code=200, media_type=media_type,
            headers={"Accept-Ranges": "bytes", "Content-Length": str(file_size)},
        )

def list_sample_files():
    return sorted(SAMPLE_DIR.glob("*_nearest_sample_epsg*.csv"))

def parse_dataset_id_and_epsg(path: Path):
    name = path.name
    m = re.match(r"(.+)_nearest_sample_epsg(\d+)\.csv$", name)
    if not m:
        return None, None
    return m.group(1), int(m.group(2))

def find_sample_path(dataset_id: str) -> Path:
    for p in list_sample_files():
        did, _epsg = parse_dataset_id_and_epsg(p)
        if did == dataset_id:
            return p
    raise HTTPException(status_code=404, detail=f"nearest sample not found for dataset_id={dataset_id}")

def load_dataset_index(dataset_id: str):
    if dataset_id in cache:
        return cache[dataset_id]
    csv_path = find_sample_path(dataset_id)
    _did, epsg = parse_dataset_id_and_epsg(csv_path)
    df = pd.read_csv(csv_path)
    x_col = f"x_{epsg}"
    y_col = f"y_{epsg}"
    if x_col not in df.columns or y_col not in df.columns or "z" not in df.columns:
        raise HTTPException(status_code=500, detail=f"invalid nearest sample columns for {dataset_id}: {list(df.columns)}")
    xy = df[[x_col, y_col]].to_numpy(dtype=np.float64)
    tree = cKDTree(xy)
    transformer = Transformer.from_crs(4326, epsg, always_xy=True)
    item = {
        "dataset_id": dataset_id, "epsg": epsg, "csv": str(csv_path),
        "rows": int(len(df)), "df": df, "tree": tree,
        "transformer": transformer, "x_col": x_col, "y_col": y_col,
    }
    cache[dataset_id] = item
    return item

@app.get("/health")
def health():
    samples = []
    for p in list_sample_files():
        did, epsg = parse_dataset_id_and_epsg(p)
        samples.append({"dataset_id": did, "epsg": epsg, "path": str(p), "size_mb": round(p.stat().st_size / 1024 / 1024, 3)})
    return {"status": "ok", "sample_count": len(samples), "cached_count": len(cache), "samples": samples}

@app.get("/nearest")
def nearest(dataset_id: str = Query(...), lon: float = Query(...), lat: float = Query(...)):
    idxdata = load_dataset_index(dataset_id)
    x, y = idxdata["transformer"].transform(lon, lat)
    dist, idx = idxdata["tree"].query([x, y], k=1)
    row = idxdata["df"].iloc[int(idx)]
    return {
        "dataset_id": dataset_id, "analysis_epsg": idxdata["epsg"],
        "query": {"lon": lon, "lat": lat, "x": float(x), "y": float(y)},
        "nearest": {
            "lon": float(row["lon"]), "lat": float(row["lat"]),
            "x": float(row[idxdata["x_col"]]), "y": float(row[idxdata["y_col"]]),
            "z": float(row["z"]), "distance_xy_m": float(dist),
        },
        "sample": {"rows": idxdata["rows"], "csv": idxdata["csv"]}
    }

MANIFEST_PATH = ROOT / "data" / "data" / "catalog" / "manifest.json"

@app.get("/geojson/datasets")
def geojson_datasets():
    import json
    with open(MANIFEST_PATH, encoding="utf-8") as f:
        manifest = json.load(f)
    features = []
    for ds in manifest.get("datasets", []):
        bbox = ds.get("display", {}).get("bbox_wgs84")
        if not bbox or len(bbox) < 4:
            continue
        minx, miny, maxx, maxy = bbox
        features.append({
            "type": "Feature",
            "geometry": {
                "type": "Polygon",
                "coordinates": [[
                    [float(minx), float(miny)], [float(maxx), miny],
                    [float(maxx), float(maxy)], [float(minx), float(maxy)],
                    [float(minx), float(miny)]
                ]]
            },
            "properties": {
                "id":       ds.get("id"),
                "name":     ds.get("name"),
                "status":   ds.get("status"),
                "z_min":    ds.get("display", {}).get("z_range", [None])[0],
                "z_max":    ds.get("display", {}).get("z_range", [None, None])[1],
                "center":   ds.get("display", {}).get("center_wgs84"),
                "copc_url": ds.get("display", {}).get("url"),
            }
        })
    return {"type": "FeatureCollection", "features": features}



@app.get("/cross_section")
def cross_section(
    dataset_id: str = Query(...),
    lon1: float = Query(...), lat1: float = Query(...),
    lon2: float = Query(...), lat2: float = Query(...),
    width_m: float = Query(default=10.0),
    bins: int = Query(default=120)
):
    idxdata = load_dataset_index(dataset_id)
    x1, y1 = idxdata["transformer"].transform(lon1, lat1)
    x2, y2 = idxdata["transformer"].transform(lon2, lat2)
    line_len = math.sqrt((x2-x1)**2 + (y2-y1)**2)
    if line_len < 1:
        raise HTTPException(status_code=400, detail="Line too short")
    dx, dy = (x2-x1)/line_len, (y2-y1)/line_len
    nx, ny = -dy, dx
    df = idxdata["df"]
    px = df[idxdata["x_col"]].values - x1
    py = df[idxdata["y_col"]].values - y1
    along = px*dx + py*dy
    perp  = np.abs(px*nx + py*ny)
    mask  = (along >= 0) & (along <= line_len) & (perp <= width_m/2)
    if mask.sum() == 0:
        raise HTTPException(status_code=404, detail="No points found along section")
    sel_along = along[mask]
    sel_z     = df["z"].values[mask]
    bin_edges   = np.linspace(0, line_len, bins+1)
    bin_centers = (bin_edges[:-1] + bin_edges[1:]) / 2
    profile = []
    for i in range(bins):
        in_bin = (sel_along >= bin_edges[i]) & (sel_along < bin_edges[i+1])
        if in_bin.sum() > 0:
            profile.append({"d": round(float(bin_centers[i]),3), "z": round(float(sel_z[in_bin].mean()),3)})
    return {"dataset_id": dataset_id, "line_length_m": round(line_len,3),
            "points_used": int(mask.sum()), "profile": profile}

@app.get("/clearance")
def clearance(
    dataset_id: str = Query(...),
    lon1: float = Query(...), lat1: float = Query(...),
    lon2: float = Query(...), lat2: float = Query(...),
    corridor_width_m: float = Query(default=10.0),
    clearance_half_width_m: float = Query(default=2.5),
    clearance_height_m: float = Query(default=5.5),
    ground_percentile: float = Query(default=5.0),
    min_obstacle_height_m: float = Query(default=0.5),
    bins: int = Query(default=120),
    min_line_length_m: float = Query(default=10.0),
    min_bin_violation_points: int = Query(default=20),
    min_total_violation_points: int = Query(default=100),
    min_violation_bins: int = Query(default=1)
):
    idxdata = load_dataset_index(dataset_id)

    x1, y1 = idxdata["transformer"].transform(lon1, lat1)
    x2, y2 = idxdata["transformer"].transform(lon2, lat2)

    line_len = math.sqrt((x2-x1)**2 + (y2-y1)**2)
    if line_len < 1:
        raise HTTPException(status_code=400, detail="Line too short")

    dx, dy = (x2-x1)/line_len, (y2-y1)/line_len
    nx, ny = -dy, dx

    df = idxdata["df"]
    xs = df[idxdata["x_col"]].values
    ys = df[idxdata["y_col"]].values
    zs = df["z"].values
    lons = df["lon"].values
    lats = df["lat"].values

    px = xs - x1
    py = ys - y1

    along = px*dx + py*dy
    signed_perp = px*nx + py*ny
    abs_perp = np.abs(signed_perp)

    corridor_mask = (
        (along >= 0) &
        (along <= line_len) &
        (abs_perp <= corridor_width_m / 2)
    )

    if corridor_mask.sum() == 0:
        raise HTTPException(status_code=404, detail="No points found in corridor")

    bin_edges = np.linspace(0, line_len, bins + 1)
    profile = []
    violations = []
    clusters = []

    for i in range(bins):
        in_bin = (
            corridor_mask &
            (along >= bin_edges[i]) &
            (along < bin_edges[i+1])
        )

        if in_bin.sum() == 0:
            continue

        bz = zs[in_bin]
        ground_z = float(np.percentile(bz, ground_percentile))

        envelope = (
            in_bin &
            (abs_perp <= clearance_half_width_m) &
            ((zs - ground_z) >= min_obstacle_height_m) &
            ((zs - ground_z) <= clearance_height_m)
        )

        v_count = int(envelope.sum())

        if v_count > 0:
            v_idx = np.where(envelope)[0]

            clusters.append({
                "d": round(float((bin_edges[i] + bin_edges[i+1]) / 2), 3),
                "violation_points": v_count,
                "mean_offset_m": round(float(np.mean(signed_perp[v_idx])), 3),
                "mean_z": round(float(np.mean(zs[v_idx])), 3),
                "max_z": round(float(np.max(zs[v_idx])), 3),
                "mean_relative_height_m": round(float(np.mean(zs[v_idx] - ground_z)), 3),
                "lon": float(np.mean(lons[v_idx])),
                "lat": float(np.mean(lats[v_idx]))
            })

            for idx in v_idx[:20]:
                violations.append({
                    "d": round(float(along[idx]), 3),
                    "offset_m": round(float(signed_perp[idx]), 3),
                    "z": round(float(zs[idx]), 3),
                    "relative_height_m": round(float(zs[idx] - ground_z), 3),
                    "lon": float(df.iloc[int(idx)]["lon"]),
                    "lat": float(df.iloc[int(idx)]["lat"])
                })

        profile.append({
            "d": round(float((bin_edges[i] + bin_edges[i+1]) / 2), 3),
            "ground_z": round(ground_z, 3),
            "max_z": round(float(np.max(bz)), 3),
            "points": int(in_bin.sum()),
            "violation_points": v_count
        })

    total_violations = int(sum(p["violation_points"] for p in profile))
    max_bin_violations = int(max([p["violation_points"] for p in profile], default=0))
    violation_bins = int(sum(1 for p in profile if p["violation_points"] >= min_bin_violation_points))

    if total_violations == 0:
        status = "PASS"
    elif total_violations >= min_total_violation_points and violation_bins >= min_violation_bins:
        status = "FAIL"
    else:
        status = "REVIEW"

    return {
        "dataset_id": dataset_id,
        "line_length_m": round(line_len, 3),
        "corridor_width_m": corridor_width_m,
        "clearance_half_width_m": clearance_half_width_m,
        "clearance_height_m": clearance_height_m,
        "min_bin_violation_points": min_bin_violation_points,
        "min_total_violation_points": min_total_violation_points,
        "min_violation_bins": min_violation_bins,
        "points_used": int(corridor_mask.sum()),
        "violation_count": total_violations,
        "max_bin_violation_points": max_bin_violations,
        "violation_bins": violation_bins,
        "status": status,
        "profile": profile,
        "violations": violations[:200],
        "clusters": sorted(clusters, key=lambda c: c["violation_points"], reverse=True)[:100]
    }
