import sys
from pathlib import Path

import laspy

def main():
    if len(sys.argv) < 2:
        print("USAGE: python inspect_laz_header.py <input.las/laz>")
        sys.exit(1)

    path = Path(sys.argv[1])
    if not path.exists():
        print(f"ERROR: file not found: {path}")
        sys.exit(1)

    print("=" * 80)
    print("LAS/LAZ HEADER INSPECTION")
    print("=" * 80)
    print(f"FILE              : {path}")
    print(f"SIZE_MB           : {path.stat().st_size / 1024 / 1024:.2f}")

    with laspy.open(path) as reader:
        header = reader.header

        print(f"VERSION           : {header.version}")
        print(f"POINT_FORMAT      : {header.point_format}")
        print(f"POINT_COUNT       : {header.point_count:,}")

        print(f"SCALE             : {header.scales}")
        print(f"OFFSET            : {header.offsets}")

        print(f"MIN_XYZ           : {header.mins}")
        print(f"MAX_XYZ           : {header.maxs}")

        try:
            crs = header.parse_crs()
        except Exception as e:
            crs = None
            print(f"CRS_PARSE_ERROR   : {e}")

        print("-" * 80)
        if crs is None:
            print("CRS               : MISSING")
            print("EPSG              : MISSING")
            print("ACTION            : assign EPSG:28992 during backend conversion if this is Amersfoort/RD New")
        else:
            print(f"CRS_NAME          : {crs.name}")
            epsg = crs.to_epsg()
            print(f"EPSG              : {epsg}")
            if epsg == 28992:
                print("CRS_STATUS        : OK - EPSG:28992 / Amersfoort RD New")
            else:
                print("CRS_STATUS        : CHECK - EPSG is not 28992")

    print("=" * 80)

if __name__ == "__main__":
    main()
