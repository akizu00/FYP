import json
import pathlib

in_path = "/home/ziyuf/fyp/test2_osmdata.full.geojson"
out_path = "/home/ziyuf/fyp/(new)test2_osmdata.full.jsonl"

data = json.loads(pathlib.Path(in_path).read_text(encoding="utf-8"))
features = data.get("features", [])

def extract_osm_key(feat, fallback_idx):
    """
    Returns (_id, osm_type, osm_id)
    """
    # Case 1: GeoJSON id already namespaced: "node/123"
    fid = feat.get("id")
    if isinstance(fid, str) and "/" in fid:
        osm_type, osm_id = fid.split("/", 1)
        return fid, osm_type, int(osm_id)

    # Case 2: Look inside properties
    props = feat.get("properties", {})
    osm_type = (
        props.get("osm_type")
        or props.get("@type")
        or props.get("type")
        or "unknown"
    )

    osm_id = (
        props.get("osm_id")
        or props.get("@id")
        or fid
        or fallback_idx
    )

    return f"{osm_type}/{osm_id}", osm_type, osm_id


with open(out_path, "w", encoding="utf-8") as f:
    for i, feat in enumerate(features):
        _id, osm_type, osm_id = extract_osm_key(feat, i)

        doc = {
            "_id": _id,
            "osm_type": osm_type,
            "osm_id": osm_id,
            "geometry": feat.get("geometry"),
            "properties": feat.get("properties", {})
        }

        f.write(json.dumps(doc, ensure_ascii=False) + "\n")

print(f"Converted {len(features)} features → {out_path}")
