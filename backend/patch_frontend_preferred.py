from pathlib import Path

p = Path(r"C:\Users\MONSTER\Desktop\POINTCLOUD_VIEWER\frontend\src\RailwayLidarViewer.tsx")

txt = p.read_text(encoding="utf-8")

old = '''const preferred=dss.find((d:any)=>d.id.includes("Scanner2_26"))||dss[0];
        if(preferred){setSelDs(preferred.id);selDsRef.current=preferred.id;
          setChecked([preferred.id]);
          if(preferred?.qa?.bbox_geojson_url)setBboxUrl(preferred.qa.bbox_geojson_url);}
        setMsg(`Catalog: ${dss.length} datasets | Active: ${preferred?.id??"-"}`);'''

new = '''const preferred =
          dss.find((d:any)=>d?.nearest_sample?.available===true)
          || dss[0];

        if(preferred){
          setSelDs(preferred.id);
          selDsRef.current=preferred.id;

          setChecked([preferred.id]);

          if(preferred?.qa?.bbox_geojson_url){
            setBboxUrl(preferred.qa.bbox_geojson_url);
          }
        }

        setMsg(
          `Catalog: ${dss.length} datasets | Active: ${preferred?.id??"-"}`
        );'''

if old not in txt:
    raise Exception("TARGET BLOCK NOT FOUND")

txt = txt.replace(old, new)

p.write_text(txt, encoding="utf-8")

print("FRONTEND_METADATA_FIX_OK")
