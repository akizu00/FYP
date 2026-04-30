"""
==========================================================
projection.py - Coordinate System Reprojection Utility
==========================================================

LIFECYCLE STAGE : Setup (OPTIONAL UTILITY — not part of the main pipeline)
CALLED BY       : Not called by any other script; run manually if needed
DEPENDS ON      : data/osm.geojson (or any GeoJSON file in WGS84)

DESCRIPTION:
    This is an optional utility script that converts geographic coordinates
    from one coordinate system to another:
      - FROM: EPSG:4326 (WGS84) — the standard GPS coordinate system used
              worldwide, with longitude/latitude in degrees
      - TO:   EPSG:3414 (SVY21) — Singapore's local coordinate system that
              uses meters instead of degrees, more accurate for local
              distance calculations within Singapore

    This script is NOT part of the main data pipeline and is NOT called
    by setup.py. It exists as a utility for cases where you need
    Singapore-local coordinates (e.g., for precise distance measurements
    or integration with Singapore government datasets that use SVY21).

    The main application does NOT use this script — it works with WGS84
    coordinates directly and relies on MongoDB's 2dsphere index for
    distance calculations.

INPUTS:
    - A GeoJSON file in WGS84 (EPSG:4326) coordinates

OUTPUTS:
    - A GeoJSON file in SVY21 (EPSG:3414) coordinates

KEY FUNCTIONS:
    - main() : Reads GeoJSON, reprojects all geometries, saves output

Usage:
    python scripts/projection.py <input.geojson> <output.geojson>
    python scripts/projection.py   # defaults: data/osm.geojson -> data/osm_3414.geojson
==========================================================
"""

import json
import sys
from pathlib import Path

from pyproj import Transformer
from shapely.geometry import mapping, shape
from shapely.ops import transform as shapely_transform

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"


def main():
    if len(sys.argv) >= 3:
        in_path, out_path = sys.argv[1], sys.argv[2]
    else:
        in_path = str(DATA_DIR / "osm.geojson")
        out_path = str(DATA_DIR / "osm_3414.geojson")

    with open(in_path) as f:
        data = json.load(f)

    # Create a coordinate transformer: WGS84 (degrees) → SVY21 (meters)
    # always_xy=True ensures (longitude, latitude) order, matching GeoJSON convention
    to_3414 = Transformer.from_crs("EPSG:4326", "EPSG:3414", always_xy=True)

    projected = {"type": "FeatureCollection", "features": []}

    # Transform each feature's geometry from WGS84 to SVY21 coordinates
    for feat in data["features"]:
        geom = shape(feat["geometry"])            # Convert GeoJSON dict → Shapely geometry object
        projected_geom = shapely_transform(to_3414.transform, geom)  # Apply coordinate transform
        new_feat = dict(feat)
        new_feat["geometry"] = mapping(projected_geom)  # Convert back to GeoJSON dict
        projected["features"].append(new_feat)

    with open(out_path, "w") as f:
        json.dump(projected, f, indent=2)

    print(f"Projected {len(projected['features'])} features -> {out_path}")


if __name__ == "__main__":
    main()
