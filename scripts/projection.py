"""Project GeoJSON from EPSG:4326 (WGS84) to EPSG:3414 (SVY21 Singapore).

Usage:
    python scripts/projection.py <input.geojson> <output.geojson>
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

    to_3414 = Transformer.from_crs("EPSG:4326", "EPSG:3414", always_xy=True)

    projected = {"type": "FeatureCollection", "features": []}

    for feat in data["features"]:
        geom = shape(feat["geometry"])
        projected_geom = shapely_transform(to_3414.transform, geom)
        new_feat = dict(feat)
        new_feat["geometry"] = mapping(projected_geom)
        projected["features"].append(new_feat)

    with open(out_path, "w") as f:
        json.dump(projected, f, indent=2)

    print(f"Projected {len(projected['features'])} features -> {out_path}")


if __name__ == "__main__":
    main()
