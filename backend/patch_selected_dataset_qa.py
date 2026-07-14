from pathlib import Path
import re

path = Path(r"C:\Users\ahmet.kurt\Desktop\POINTCLOUD_VIEWER\frontend\src\RailwayLidarViewer.tsx")
text = path.read_text(encoding="utf-8")

# 1) checkbox seçilince aktif dataset + bbox URL de değişsin
old_toggle = '''const toggleDatasetChecked = (datasetId: string) => {
    setCheckedDatasetIds((prev) =>
      prev.includes(datasetId)
        ? prev.filter((id) => id !== datasetId)
        : [...prev, datasetId]
    );
  };'''

new_toggle = '''const toggleDatasetChecked = (datasetId: string) => {
    const dataset = catalogDatasets.find((d: any) => d.id === datasetId);

    setSelectedDatasetId(datasetId);

    if (dataset?.qa?.bbox_geojson_url) {
      setBboxUrl(dataset.qa.bbox_geojson_url);
    }

    setCheckedDatasetIds((prev) =>
      prev.includes(datasetId)
        ? prev.filter((id) => id !== datasetId)
        : [...prev, datasetId]
    );
  };'''

if old_toggle not in text:
    print("ERROR: toggleDatasetChecked block not found")
else:
    text = text.replace(old_toggle, new_toggle)
    print("TOGGLE_PATCHED=1")

# 2) Load Checked sırasında ilk seçili dataset aktif QA olsun
old_block = '''if (datasets.length === 0) {
      setStatus("error");
      setMessage("No dataset checked.");
      return;
    }

    try {'''

new_block = '''if (datasets.length === 0) {
      setStatus("error");
      setMessage("No dataset checked.");
      return;
    }

    setSelectedDatasetId(datasets[0].id);
    if (datasets[0]?.qa?.bbox_geojson_url) {
      setBboxUrl(datasets[0].qa.bbox_geojson_url);
    }

    try {'''

if old_block not in text:
    print("ERROR: loadCheckedDatasets insert block not found")
else:
    text = text.replace(old_block, new_block)
    print("LOAD_CHECKED_QA_PATCHED=1")

# 3) return öncesi activeDataset değişkeni ekle
if "const activeDataset = catalogDatasets.find" not in text:
    text = text.replace(
        "  return (\n",
        "  const activeDataset = catalogDatasets.find((d: any) => d.id === selectedDatasetId);\n\n  return (\n"
    )
    print("ACTIVE_DATASET_ADDED=1")
else:
    print("ACTIVE_DATASET_ALREADY_EXISTS=1")

# 4) Dataset / CRS QA panelini seçili dataset bilgisiyle değiştir
pattern = r'<details className="tool-section">\s*<summary>Dataset / CRS QA</summary>[\s\S]*?</details>'

new_qa = r'''<details className="tool-section">
              <summary>Dataset / CRS QA</summary>

              <div className="mini-note">
                <strong>Active dataset:</strong><br />
                {activeDataset?.name ?? activeDataset?.id ?? "none"}
                <br /><br />
                <strong>Points:</strong> {activeDataset?.point_count ? Number(activeDataset.point_count).toLocaleString() : "unknown"}
                <br />
                <strong>Display EPSG:</strong> {activeDataset?.display?.epsg ?? "unknown"}
                <br />
                <strong>Analysis EPSG:</strong> {activeDataset?.analysis?.epsg ?? "unknown"}
              </div>

              <textarea value={bboxUrl} onChange={(e) => setBboxUrl(e.target.value)} spellCheck={false} rows={3} />
              <button className="full-width-button" onClick={loadBboxLayer}>Load Active BBOX</button>
            </details>'''

text, count = re.subn(pattern, new_qa, text, count=1)
print(f"QA_UI_PATCHED={count}")

path.write_text(text, encoding="utf-8")