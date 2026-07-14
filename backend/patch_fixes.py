path = r"C:\Users\MONSTER\Desktop\POINTCLOUD_VIEWER\frontend\src\RailwayLidarViewer.tsx"
with open(path, "r", encoding="utf-8") as f:
    tsx = f.read()

# Fix 1: Default dataset -> _26 (has nearest sample CSV)
tsx = tsx.replace(
    "Scanner2_27_DISPLAY_EPSG4326.copc.laz",
    "Scanner2_26_DISPLAY_EPSG4326.copc.laz"
)
tsx = tsx.replace(
    "Scanner2_27_DISPLAY_EPSG4326.copc_bbox_wgs84.geojson",
    "Scanner2_26_DISPLAY_EPSG4326.copc_bbox_wgs84.geojson"
)

# Fix 2: Markers always visible (z fallback to 0)
tsx = tsx.replace(
    'if(valid.length>0){\n      layers.push(new ScatterplotLayer({\n        id:"msr-pts",data:valid,\n        getPosition:(p:any)=>[p.lon,p.lat,p.z],',
    'if(msrPts.length>0){\n      layers.push(new ScatterplotLayer({\n        id:"msr-pts",data:msrPts,\n        getPosition:(p:any)=>[p.lon,p.lat,p.z??0],'
)

# Fix 3: PathLayer z fallback
tsx = tsx.replace(
    'data:[{path:valid.map((p:any)=>[p.lon,p.lat,p.z])}],',
    'data:[{path:msrPts.map((p:any)=>[p.lon,p.lat,p.z??0])}],'
)

# Fix 4: Polygon z fallback
tsx = tsx.replace(
    '[...valid.map((p:any)=>[p.lon,p.lat,p.z]),[valid[0].lon,valid[0].lat,valid[0].z]];',
    '[...valid.map((p:any)=>[p.lon,p.lat,p.z??0]),[valid[0].lon,valid[0].lat,valid[0].z??0]];'
)

# Fix 5: Auto-load catalog on map ready + auto-select dataset with nearest sample
old = 'setStatus("map-ready");setMsg("Map ready.");\n      try{lidar.unloadPointCloud();'
new = (
    'setStatus("map-ready");setMsg("Map ready.");\n'
    '      try{\n'
    '        const mr=await fetch(MANIFEST);const mj=await mr.json();const dss=mj.datasets??[];\n'
    '        setCatalog(dss);\n'
    '        const preferred=dss.find((d:any)=>d.id.includes("Scanner2_26"))||dss[0];\n'
    '        if(preferred){setSelDs(preferred.id);selDsRef.current=preferred.id;\n'
    '          setChecked([preferred.id]);\n'
    '          if(preferred?.qa?.bbox_geojson_url)setBboxUrl(preferred.qa.bbox_geojson_url);}\n'
    '        setMsg(`Catalog: ${dss.length} datasets | Active: ${preferred?.id??"-"}`);\n'
    '      }catch{}\n'
    '      try{lidar.unloadPointCloud();'
)
if old in tsx:
    tsx = tsx.replace(old, new)
    print("FIX5_CATALOG=OK")
else:
    print("FIX5_NOT_FOUND - check exact string")

with open(path, "w", encoding="utf-8") as f:
    f.write(tsx)

checks = {
    "URL_26": "Scanner2_26" in tsx,
    "MARKERS_FALLBACK": "p.z??0" in tsx,
    "DATA_MSRPTS": "data:msrPts" in tsx,
    "CATALOG_AUTO": "setCatalog(dss)" in tsx,
}
for k,v in checks.items():
    print(f"{k}={'OK' if v else 'FAIL'}")
