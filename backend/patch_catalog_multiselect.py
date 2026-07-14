from pathlib import Path
import re

tsx_path = Path(r"C:\Users\ahmet.kurt\Desktop\POINTCLOUD_VIEWER\frontend\src\RailwayLidarViewer.tsx")
css_path = Path(r"C:\Users\ahmet.kurt\Desktop\POINTCLOUD_VIEWER\frontend\src\style.css")

text = tsx_path.read_text(encoding="utf-8")
css = css_path.read_text(encoding="utf-8")

# 1) state ekle
text = text.replace(
    'const [selectedDatasetId, setSelectedDatasetId] = useState<string>("");',
    'const [selectedDatasetId, setSelectedDatasetId] = useState<string>("");\n  const [checkedDatasetIds, setCheckedDatasetIds] = useState<string[]>([]);'
)

# 2) catalog load sonrası ilk dataset checkbox seçili gelsin
text = text.replace(
    'setSelectedDatasetId(datasets[0].id);',
    'setSelectedDatasetId(datasets[0].id);\n        setCheckedDatasetIds([datasets[0].id]);'
)

# 3) loadSelectedDataset fonksiyonundan sonra multi fonksiyonları ekle
insert_after = r'''const loadSelectedDataset = async () => {
    const dataset = catalogDatasets.find((d: any) => d.id === selectedDatasetId);

    if (!dataset) {
      setStatus("error");
      setMessage("No catalog dataset selected.");
      return;
    }

    await loadDataset(dataset);
  };'''

replacement = insert_after + r'''

  const toggleDatasetChecked = (datasetId: string) => {
    setCheckedDatasetIds((prev) =>
      prev.includes(datasetId)
        ? prev.filter((id) => id !== datasetId)
        : [...prev, datasetId]
    );
  };

  const checkAllDatasets = () => {
    setCheckedDatasetIds(catalogDatasets.map((d: any) => d.id));
  };

  const clearCheckedDatasets = () => {
    setCheckedDatasetIds([]);
  };

  const loadCheckedDatasets = async () => {
    const lidarControl = lidarControlRef.current;

    if (!lidarControl) {
      setStatus("error");
      setMessage("LiDAR engine is not ready.");
      return;
    }

    const datasets = catalogDatasets.filter((d: any) => checkedDatasetIds.includes(d.id));

    if (datasets.length === 0) {
      setStatus("error");
      setMessage("No dataset checked.");
      return;
    }

    try {
      setStatus("loading");
      setMessage(`Loading checked datasets: ${datasets.length}`);

      lidarControl.unloadPointCloud();

      const loaded: string[] = [];
      const failed: string[] = [];

      for (const dataset of datasets) {
        try {
          await lidarControl.loadPointCloud(dataset.display.url, { loadingMode: "dynamic" });
          loaded.push(dataset.id);
        } catch (error) {
          console.error(`Dataset load failed: ${dataset.id}`, error);
          failed.push(dataset.id);
        }
      }

      lidarControl.flyToPointCloud();
      refreshLoadedPointClouds();

      setStatus(failed.length > 0 ? "error" : "loaded");
      setMessage(`Loaded checked: ${loaded.length} | Failed: ${failed.length}`);
    } catch (error) {
      console.error(error);
      setStatus("error");
      setMessage("Checked dataset loading failed.");
    }
  };'''

if insert_after not in text:
    print("ERROR: loadSelectedDataset block not found")
else:
    text = text.replace(insert_after, replacement)
    print("MULTI_LOAD_FUNCTIONS_ADDED=1")

# 4) Dataset Catalog UI bloğunu checkbox yapısına çevir
pattern = r'<details open className="tool-section">\s*<summary>Dataset Catalog</summary>[\s\S]*?</details>'

new_ui = r'''<details open className="tool-section">
              <summary>Dataset Catalog</summary>

              <div className="tool-row">
                <button onClick={loadCatalog}>Refresh</button>
                <button onClick={loadCheckedDatasets}>Load Checked</button>
                <button onClick={() => zoomToPointCloud()}>Zoom</button>
              </div>

              <div className="tool-row">
                <button onClick={checkAllDatasets}>Check All</button>
                <button onClick={clearCheckedDatasets}>Clear Checks</button>
                <button onClick={refreshLoadedPointClouds}>Loaded</button>
              </div>

              <div className="catalog-count">
                Catalog: {catalogDatasets.length} | Checked: {checkedDatasetIds.length}
              </div>

              <div className="checkbox-catalog">
                {catalogDatasets.length === 0 ? (
                  <div className="mini-note">Click Refresh to read manifest.</div>
                ) : (
                  catalogDatasets.map((dataset: any) => (
                    <label className="dataset-check-row" key={dataset.id}>
                      <input
                        type="checkbox"
                        checked={checkedDatasetIds.includes(dataset.id)}
                        onChange={() => toggleDatasetChecked(dataset.id)}
                      />
                      <span className="dataset-check-text">
                        <strong>{dataset.name ?? dataset.id}</strong>
                        <small>
                          {dataset.point_count ? Number(dataset.point_count).toLocaleString() : "unknown"} pts |
                          EPSG {dataset.display?.epsg ?? "?"}/{dataset.analysis?.epsg ?? "?"}
                        </small>
                      </span>
                    </label>
                  ))
                )}
              </div>
            </details>'''

text, count_ui = re.subn(pattern, new_ui, text, count=1)
print(f"CATALOG_UI_PATCHED={count_ui}")

# 5) CSS ekle
if ".checkbox-catalog" not in css:
    css += r'''

.catalog-count {
  margin-top: 8px;
  font-size: 12px;
  color: #cbd5e1;
}

.checkbox-catalog {
  display: grid;
  gap: 6px;
  margin-top: 8px;
  max-height: 240px;
  overflow-y: auto;
  padding-right: 3px;
}

.dataset-check-row {
  display: grid;
  grid-template-columns: 22px 1fr;
  gap: 6px;
  align-items: start;
  padding: 7px;
  border: 1px solid #334155;
  border-radius: 8px;
  background: #020617;
}

.dataset-check-row input {
  margin-top: 3px;
}

.dataset-check-text {
  display: grid;
  gap: 3px;
  font-size: 11px;
  word-break: break-all;
}

.dataset-check-text small {
  color: #94a3b8;
  font-size: 10px;
}
'''

tsx_path.write_text(text, encoding="utf-8")
css_path.write_text(css, encoding="utf-8")