"""Convert GeoJSON to JSONL for MongoDB import.

Usage:
    python scripts/convert_jsonl.py <input.geojson> <output.jsonl>
    python scripts/convert_jsonl.py   # defaults: data/osm.geojson -> data/osm.jsonl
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
