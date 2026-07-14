from pathlib import Path
import re

tsx_path = Path(r"C:\Users\ahmet.kurt\Desktop\POINTCLOUD_VIEWER\frontend\src\RailwayLidarViewer.tsx")
css_path = Path(r"C:\Users\ahmet.kurt\Desktop\POINTCLOUD_VIEWER\frontend\src\style.css")

tsx = tsx_path.read_text(encoding="utf-8")
css = css_path.read_text(encoding="utf-8")

old_pattern = r'<section className="panel">\s*<h2>Measurement</h2>[\s\S]*?</section>'

new_panel = r'''
<section className="panel compact-panel">
          <h2>Measurement</h2>

          <div className="tool-button-grid">
            <button onClick={() => setMeasureMode(true)}>Measure ON</button>
            <button onClick={() => setMeasureMode(false)}>OFF</button>
            <button onClick={clearMeasurement}>Clear</button>
          </div>

          <div className="tool-button-grid">
            <button onClick={() => setMeasureBackendEnabled(true)}>Z API ON</button>
            <button onClick={() => setMeasureBackendEnabled(false)}>Z API OFF</button>
            <button onClick={() => setMeasureResult("No measurement.")}>Reset</button>
          </div>

          <div className="compact-status">
            <div><strong>Mode:</strong> {measureMode ? "ON" : "OFF"} | <strong>Pts:</strong> {measurePoints.length}/2 | <strong>Z:</strong> {measureBackendEnabled ? "ON" : "OFF"}</div>
            <div>{measureResult}</div>
          </div>
        </section>

        <section className="panel compact-panel">
          <h2>Railway Analysis Tools</h2>

          <div className="tool-button-grid">
            <button title="Detect vertical clearance against selected railway reference.">Clearance</button>
            <button title="Filter points inside rail corridor buffer.">Corridor</button>
            <button title="Draw cross-section line and extract profile.">Cross Section</button>
          </div>

          <div className="tool-button-grid">
            <button title="Zoom to loaded point cloud from list above.">Zoom PC</button>
            <button title="Export measurements and analysis results to JSON.">Export JSON</button>
            <button title="Reset active railway analysis layers.">Reset Tools</button>
          </div>

          <div className="compact-status">
            Next implementation order: Corridor Buffer -> Cross Section -> Clearance -> Export JSON.
          </div>
        </section>'''

tsx, count = re.subn(old_pattern, new_panel, tsx, count=1)

if count != 1:
    print(f"ERROR: Measurement panel replace count={count}")
else:
    print("MEASUREMENT_PANEL_COMPACTED=1")

if "compact-panel" not in css:
    css += r'''

.compact-panel {
  padding: 12px;
}

.tool-button-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
  margin-top: 8px;
}

.compact-status {
  margin-top: 10px;
  padding: 9px;
  border-radius: 8px;
  font-size: 12px;
  line-height: 1.45;
  border: 1px solid #334155;
  background: #020617;
  color: #e5e7eb;
}
'''

tsx_path.write_text(tsx, encoding="utf-8")
css_path.write_text(css, encoding="utf-8")