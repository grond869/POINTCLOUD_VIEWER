from pathlib import Path
import re

path = Path(r"C:\Users\ahmet.kurt\Desktop\POINTCLOUD_VIEWER\frontend\src\RailwayLidarViewer.tsx")
text = path.read_text(encoding="utf-8")

pattern = r'const updateDynamicPointSize = \(\) => \{[\s\S]*?lidarControl\.setPointSize\(size\);\s*\};\s*updateDynamicPointSize\(\);\s*map\.on\("zoom", updateDynamicPointSize\);'

replacement = '''const updateDynamicPointSize = () => {
        const zoom = map.getZoom();

        let size = 0.08;

        if (zoom < 8) size = 0.03;
        else if (zoom < 10) size = 0.06;
        else if (zoom < 12) size = 0.10;
        else if (zoom < 14) size = 0.18;
        else if (zoom < 16) size = 0.45;
        else if (zoom < 18) size = 0.90;
        else size = 1.50;

        lidarControl.setPointSize(size);
      };

      updateDynamicPointSize();
      map.on("zoom", updateDynamicPointSize);
      map.on("zoomend", updateDynamicPointSize);'''

new_text, count = re.subn(pattern, replacement, text)

path.write_text(new_text, encoding="utf-8")

print(f"DYNAMIC_POINT_SIZE_PATCHED={count}")