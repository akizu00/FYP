import json
import pathlib

in_path = "/home/ziyuf/fyp/test2_osmdata.full.geojson"          # input GeoJSON
out_path = "/home/ziyuf/fyp/test2_osmdata.full.jsonl"  # output JSONL

data = json.loads(pathlib.Path(in_path).read_text(encoding="utf-8"))
features = data.get("features", [])

with open(out_path, "w", encoding="utf-8") as f:
    for i, feat in enumerate(features):
        doc = {
            "_id": feat.get("id", i),
            "geometry": feat.get("geometry"),
            "properties": feat.get("properties", {})
        }
        f.write(json.dumps(doc, ensure_ascii=False) + "\n")

print(f"Converted {len(features)} features → {out_path}")
