import json
import sys
from pathlib import Path

import laspy
from pyproj import Transformer

def main():
    if len(sys.argv) < 2:
        print("USAGE: python make_copc_qa.py <input.copc.laz>")
        sys.exit(1)

    path = Path(sys.argv[1])
    if not path.exists():
        print(f"ERROR: file not found: {path}")
        sys.exit(1)

    out_dir = path.parent.parent / "qa"
    out_dir.mkdir(parents=True, exist_ok=True)

    with laspy.open(path) as reader:
        h = reader.header

        minx, miny, minz = map(float, h.mins)
        maxx, maxy, maxz = map(float, h.maxs)
        cx = (minx + maxx) / 2.0
        cy = (miny + maxy) / 2.0
        cz = (minz + maxz) / 2.0

        crs = h.parse_crs()
        epsg = crs.to_epsg() if crs else None

        transformer = Transformer.from_crs(epsg, 4326, always_xy=True)

        corners_rd = [
            [minx, miny],
            [maxx, miny],
            [maxx, maxy],
            [minx, maxy],
            [minx, miny],
        ]

        corners_wgs84 = []
        for x, y in corners_rd:
            lon, lat = transformer.transform(x, y)
            corners_wgs84.append([lon, lat])

        center_lon, center_lat = transformer.transform(cx, cy)

        report = {
            "file": str(path),
            "point_count": int(h.point_count),
            "version": str(h.version),
            "point_format": str(h.point_format.id),
            "scale": [float(v) for v in h.scales],
            "offset": [float(v) for v in h.offsets],
            "epsg": epsg,
            "crs_name": crs.name if crs else None,
            "bounds_epsg28992": {
                "minx": minx,
                "miny": miny,
                "minz": minz,
                "maxx": maxx,
                "maxy": maxy,
                "maxz": maxz,
                "width_m_x": maxx - minx,
                "height_m_y": maxy - miny,
                "z_range_m": maxz - minz,
                "center_x": cx,
                "center_y": cy,
                "center_z": cz
            },
            "center_wgs84": {
                "lon": center_lon,
                "lat": center_lat
            }
        }

        geojson = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {
                        "name": path.name,
                        "type": "copc_bbox",
                        "epsg": epsg,
                        "point_count": int(h.point_count),
                        "width_m_x": maxx - minx,
                        "height_m_y": maxy - miny
                    },
                    "geometry": {
                        "type": "Polygon",
                        "coordinates": [corners_wgs84]
                    }
                },
                {
                    "type": "Feature",
                    "properties": {
                        "name": path.name,
                        "type": "copc_center",
                        "epsg": epsg
                    },
                    "geometry": {
                        "type": "Point",
                        "coordinates": [center_lon, center_lat]
                    }
                }
            ]
        }

    report_path = out_dir / f"{path.stem}_qa_report.json"
    geojson_path = out_dir / f"{path.stem}_bbox_wgs84.geojson"

    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    geojson_path.write_text(json.dumps(geojson, indent=2), encoding="utf-8")

    print("=" * 80)
    print("COPC QA REPORT")
    print("=" * 80)
    print(f"INPUT          : {path}")
    print(f"EPSG           : {report['epsg']}")
    print(f"CRS            : {report['crs_name']}")
    print(f"POINT_COUNT    : {report['point_count']:,}")
    print(f"WIDTH_X_M      : {report['bounds_epsg28992']['width_m_x']:.3f}")
    print(f"HEIGHT_Y_M     : {report['bounds_epsg28992']['height_m_y']:.3f}")
    print(f"Z_RANGE_M      : {report['bounds_epsg28992']['z_range_m']:.3f}")
    print(f"CENTER_LON_LAT : {center_lon:.8f}, {center_lat:.8f}")
    print(f"REPORT_JSON    : {report_path}")
    print(f"BBOX_GEOJSON   : {geojson_path}")
    print("=" * 80)

if __name__ == "__main__":
    main()
