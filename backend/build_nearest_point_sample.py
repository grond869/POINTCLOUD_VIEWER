import sys
from pathlib import Path

import laspy
import numpy as np
from pyproj import Transformer

def main():
    if len(sys.argv) < 3:
        print("USAGE: python build_nearest_point_sample.py <input.copc.laz> <output.csv>")
        sys.exit(1)

    in_path = Path(sys.argv[1])
    out_path = Path(sys.argv[2])
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if not in_path.exists():
        print(f"ERROR: input not found: {in_path}")
        sys.exit(1)

    transformer = Transformer.from_crs(28992, 4326, always_xy=True)

    print("=" * 80)
    print("BUILD NEAREST POINT SAMPLE")
    print("=" * 80)
    print(f"INPUT : {in_path}")
    print(f"OUTPUT: {out_path}")

    target_count = 500_000

    with laspy.open(in_path) as reader:
        total = reader.header.point_count
        step = max(1, total // target_count)

        print(f"TOTAL_POINTS : {total:,}")
        print(f"SAMPLE_STEP  : {step}")
        print(f"TARGET_COUNT : ~{target_count:,}")

        rows = []
        seen = 0
        kept = 0

        for points in reader.chunk_iterator(1_000_000):
            x = points.x
            y = points.y
            z = points.z

            idx = np.arange(seen, seen + len(x))
            mask = (idx % step) == 0

            sx = x[mask]
            sy = y[mask]
            sz = z[mask]

            lon, lat = transformer.transform(sx, sy)

            block = np.column_stack([lon, lat, sx, sy, sz])
            rows.append(block)

            seen += len(x)
            kept += len(block)

            print(f"READ {seen:,} / {total:,} | KEPT {kept:,}", flush=True)

    arr = np.vstack(rows)

    header = "lon,lat,x_28992,y_28992,z"
    np.savetxt(out_path, arr, delimiter=",", header=header, comments="", fmt="%.8f,%.8f,%.3f,%.3f,%.3f")

    print("=" * 80)
    print("DONE")
    print(f"SAVED_ROWS: {len(arr):,}")
    print(f"CSV       : {out_path}")
    print("=" * 80)

if __name__ == "__main__":
    main()