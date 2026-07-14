import re, math

path = r"C:\Users\MONSTER\Desktop\POINTCLOUD_VIEWER\backend\nearest_api.py"
with open(path, "r", encoding="utf-8") as f:
    content = f.read()

if "import math" not in content:
    content = content.replace("import numpy as np", "import math\nimport numpy as np")

endpoint = '''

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
'''

if "/cross_section" not in content:
    content += endpoint
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    print("CROSS_SECTION_ADDED=OK")
else:
    print("CROSS_SECTION_ALREADY_EXISTS")
