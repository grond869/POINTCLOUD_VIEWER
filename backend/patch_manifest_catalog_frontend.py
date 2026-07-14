from pathlib import Path
import re

path = Path(r"C:\Users\ahmet.kurt\Desktop\POINTCLOUD_VIEWER\frontend\src\RailwayLidarViewer.tsx")
text = path.read_text(encoding="utf-8")

# Default dataset artık catalog manifestteki hazır dataset olacak
text = text.replace(
    'http://127.0.0.1:8000/copc/adj_3D_Job_20251219_0826_Track02_Scanner1_8_EPSG4326_DISPLAY.copc.laz',
    'http://127.0.0.1:8000/catalog/pointclouds/display/corr_Job_20260303_0808_Track11_Scanner2_27_DISPLAY_EPSG4326.copc.laz'
)

text = text.replace(
    'http://127.0.0.1:8000/qa/adj_3D_Job_20251219_0826_Track02_Scanner1_8_EPSG4326_DISPLAY.copc_bbox_wgs84.geojson',
    'http://127.0.0.1:8000/catalog/pointclouds/qa/corr_Job_20260303_0808_Track11_Scanner2_27_DISPLAY_EPSG4326.copc_bbox_wgs84.geojson'
)

# Manifest URL sabiti ekle
if 'const MANIFEST_URL =' not in text:
    text = text.replace(
        'const DEFAULT_BBOX_URL =\n  "http://127.0.0.1:8000/catalog/pointclouds/qa/corr_Job_20260303_0808_Track11_Scanner2_27_DISPLAY_EPSG4326.copc_bbox_wgs84.geojson";',
        'const DEFAULT_BBOX_URL =\n  "http://127.0.0.1:8000/catalog/pointclouds/qa/corr_Job_20260303_0808_Track11_Scanner2_27_DISPLAY_EPSG4326.copc_bbox_wgs84.geojson";\n\nconst MANIFEST_URL = "http://127.0.0.1:8000/catalog/manifest.json";'
    )

# selectedFiles state yerine catalog state
text = re.sub(
    r'\s*const \[selectedFiles, setSelectedFiles\] = useState<File\[\]>\(\[\]\);',
    '\n  const [catalogDatasets, setCatalogDatasets] = useState<any[]>([]);\n  const [selectedDatasetId, setSelectedDatasetId] = useState<string>("");',
    text
)

# loadLocalPointCloud fonksiyonunu manifest fonksiyonlarıyla değiştir
pattern_func = r'\s*const loadLocalPointCloud = async \(\) => \{[\s\S]*?\n  \};\n\n  const loadBboxLayer = async \(\) => \{'

replacement_func = r'''
  const loadCatalog = async () => {
    try {
      const response = await fetch(MANIFEST_URL);
      if (!response.ok) throw new Error(`HTTP ${response.status}`);

      const manifest = await response.json();
      const datasets = manifest.datasets ?? [];

      setCatalogDatasets(datasets);

      if (datasets.length > 0 && !selectedDatasetId) {
        setSelectedDatasetId(datasets[0].id);
        if (datasets[0]?.qa?.bbox_geojson_url) {
          setBboxUrl(datasets[0].qa.bbox_geojson_url);
        }
      }

      setStatus("loaded");
      setMessage(`Catalog loaded: ${datasets.length} dataset(s).`);
    } catch (error) {
      console.error(error);
      setStatus("error");
      setMessage("Catalog load failed. Check /catalog/manifest.json and data server.");
    }
  };

  const loadDataset = async (dataset: any) => {
    const lidarControl = lidarControlRef.current;

    if (!lidarControl) {
      setStatus("error");
      setMessage("LiDAR engine is not ready.");
      return;
    }

    if (!dataset?.display?.url) {
      setStatus("error");
      setMessage("Dataset has no display.url.");
      return;
    }

    try {
      setStatus("loading");
      setMessage(`Loading dataset: ${dataset.id}`);

      lidarControl.unloadPointCloud();
      await lidarControl.loadPointCloud(dataset.display.url, { loadingMode: "full" });
      lidarControl.flyToPointCloud();

      if (dataset?.qa?.bbox_geojson_url) {
        setBboxUrl(dataset.qa.bbox_geojson_url);
      }

      refreshLoadedPointClouds();

      setStatus("loaded");
      setMessage(`Dataset loaded: ${dataset.id}`);
    } catch (error) {
      console.error(error);
      setStatus("error");
      setMessage("Dataset load failed. Check COPC URL, Range support, CRS/display conversion.");
    }
  };

  const loadSelectedDataset = async () => {
    const dataset = catalogDatasets.find((d: any) => d.id === selectedDatasetId);

    if (!dataset) {
      setStatus("error");
      setMessage("No catalog dataset selected.");
      return;
    }

    await loadDataset(dataset);
  };

  const loadBboxLayer = async () => {'''

text, count_func = re.subn(pattern_func, replacement_func, text)

# Point Clouds UI bloğunu Manifest Catalog bloğuyla değiştir
pattern_ui = r'<details open className="tool-section">\s*<summary>Point Clouds</summary>[\s\S]*?</details>'

replacement_ui = r'''<details open className="tool-section">
              <summary>Dataset Catalog</summary>

              <div className="tool-row">
                <button onClick={loadCatalog}>Refresh Catalog</button>
                <button onClick={loadSelectedDataset}>Load Dataset</button>
                <button onClick={() => zoomToPointCloud()}>Zoom</button>
              </div>

              <select
                className="catalog-select"
                value={selectedDatasetId}
                onChange={(event) => setSelectedDatasetId(event.target.value)}
              >
                <option value="">Select dataset</option>
                {catalogDatasets.map((dataset: any) => (
                  <option value={dataset.id} key={dataset.id}>
                    {dataset.name ?? dataset.id}
                  </option>
                ))}
              </select>

              <div className="tool-row">
                <button onClick={() => showPointCloudMetadata()}>Info</button>
                <button onClick={refreshLoadedPointClouds}>Refresh Loaded</button>
              </div>

              <div className="mini-list">
                {catalogDatasets.length === 0 ? (
                  <div className="mini-note">No catalog loaded. Click Refresh Catalog.</div>
                ) : (
                  catalogDatasets.map((dataset: any) => (
                    <div className="mini-item" key={dataset.id}>
                      <div className="mini-title">{dataset.name ?? dataset.id}</div>
                      <div className="mini-note">
                        Points: {dataset.point_count ? Number(dataset.point_count).toLocaleString() : "unknown"}
                        <br />
                        Display EPSG: {dataset.display?.epsg ?? "unknown"}
                        <br />
                        Analysis EPSG: {dataset.analysis?.epsg ?? "none"}
                      </div>
                      <div className="mini-actions">
                        <button onClick={() => loadDataset(dataset)}>Load</button>
                        <button onClick={() => {
                          setSelectedDatasetId(dataset.id);
                          if (dataset?.qa?.bbox_geojson_url) setBboxUrl(dataset.qa.bbox_geojson_url);
                          zoomToPointCloud();
                        }}>Zoom</button>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </details>'''

text, count_ui = re.subn(pattern_ui, replacement_ui, text, count=1)

# CSS select ekle
css_path = Path(r"C:\Users\ahmet.kurt\Desktop\POINTCLOUD_VIEWER\frontend\src\style.css")
css = css_path.read_text(encoding="utf-8")

if ".catalog-select" not in css:
    css += r'''

.catalog-select {
  width: 100%;
  margin-top: 8px;
  background: #020617;
  color: #e5e7eb;
  border: 1px solid #334155;
  border-radius: 8px;
  padding: 8px;
  font-size: 12px;
}
'''

path.write_text(text, encoding="utf-8")
css_path.write_text(css, encoding="utf-8")

print(f"FUNCTION_PATCHED={count_func}")
print(f"UI_PATCHED={count_ui}")