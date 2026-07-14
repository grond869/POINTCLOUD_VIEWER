from pathlib import Path

p = Path(r"C:\Users\MONSTER\Desktop\POINTCLOUD_VIEWER\frontend\src\RailwayLidarViewer.tsx")

txt = p.read_text(encoding="utf-8")

txt = txt.replace(
    'const DEFAULT_COPC = `${BACKEND}/files/catalog/pointclouds/display/corr_Job_20260303_0808_Track11_Scanner2_26_DISPLAY_EPSG4326.copc.laz`;',
    'const DEFAULT_COPC = "";'
)

txt = txt.replace(
    'const DEFAULT_BBOX = `${BACKEND}/files/catalog/pointclouds/qa/corr_Job_20260303_0808_Track11_Scanner2_26_DISPLAY_EPSG4326.copc_bbox_wgs84.geojson`;',
    'const DEFAULT_BBOX = "";'
)

txt = txt.replace(
    'try{lidar.unloadPointCloud();await lidar.loadPointCloud(DEFAULT_COPC,{loadingMode:"full"});lidar.flyToPointCloud();}',
    '''try{
        if(preferred?.display?.url){
          lidar.unloadPointCloud();

          await lidar.loadPointCloud(
            preferred.display.url,
            {loadingMode:"full"}
          );

          lidar.flyToPointCloud();
        }
      }'''
)

p.write_text(txt, encoding="utf-8")

print("HARDCODED_STARTUP_REMOVED_OK")
