from pathlib import Path
import re

path = Path(r"C:\Users\ahmet.kurt\Desktop\POINTCLOUD_VIEWER\frontend\src\RailwayLidarViewer.tsx")
text = path.read_text(encoding="utf-8")

pattern = r'\s*<section className="panel">\s*<h2>Railway MVP Modules</h2>[\s\S]*?</section>\s*(?=</aside>)'
new_text, count = re.subn(pattern, "\n", text)

path.write_text(new_text, encoding="utf-8")

print(f"REMOVED_MODULE_PANELS={count}")