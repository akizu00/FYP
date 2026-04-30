"""
==========================================================
convert_jsonl.py - GeoJSON to JSONL Format Converter
==========================================================

LIFECYCLE STAGE : Setup (ONE-TIME — Step 2 of the data pipeline)
CALLED BY       : setup.py → download_and_import_pois()
DEPENDS ON      : data/osm.geojson (output from convert_to_geojson.py)

DESCRIPTION:
    This script converts a GeoJSON file into JSONL (JSON Lines) format,
    where each line is a standalone JSON document representing one
    geographic feature (a building, a bus stop, etc.).

    Why JSONL? MongoDB's bulk import works best when each document is
    on its own line. Each line becomes one document in the database with:
      - _id:        A unique identifier (from the OSM feature ID)
      - geometry:   The geographic shape (point, polygon, etc.)
      - properties: Metadata like name, amenity type, building type, etc.

    This is a simple format conversion step — no data is added or removed,
    just restructured for efficient database import.

INPUTS:
    - data/osm.geojson  (GeoJSON FeatureCollection from previous step)

OUTPUTS:
    - data/osm.jsonl    (one JSON document per line, ready for MongoDB)

KEY FUNCTIONS:
    - main() : Reads GeoJSON, writes each feature as a JSONL line

Usage:
    python scripts/convert_jsonl.py <input.geojson> <output.jsonl>
    python scripts/convert_jsonl.py   # defaults: data/osm.geojson -> data/osm.jsonl
==========================================================
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"


def main():
    if len(sys.argv) >= 3:
        in_path, out_path = sys.argv[1], sys.argv[2]
    else:
        DATA_DIR.mkdir(exist_ok=True)
        in_path = str(DATA_DIR / "osm.geojson")
        out_path = str(DATA_DIR / "osm.jsonl")

    data = json.loads(Path(in_path).read_text(encoding="utf-8"))
    features = data.get("features", [])

    with open(out_path, "w", encoding="utf-8") as f:
        for i, feat in enumerate(features):
            doc = {
                "_id": feat.get("id", i),
                "geometry": feat.get("geometry"),
                "properties": feat.get("properties", {}),
            }
            f.write(json.dumps(doc, ensure_ascii=False) + "\n")

    print(f"Converted {len(features)} features -> {out_path}")


if __name__ == "__main__":
    main()
