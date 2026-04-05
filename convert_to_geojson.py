import json
from collections import defaultdict, Counter
from typing import Dict, List, Tuple, Any, Optional

Coord = Tuple[float, float]  # (lon, lat)

def load_json(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def save_json(obj: dict, path: str):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)

def is_ring(coords: List[Coord]) -> bool:
    return len(coords) >= 4 and coords[0] == coords[-1]

def close_ring(coords: List[Coord]) -> List[Coord]:
    if not coords:
        return coords
    if coords[0] != coords[-1]:
        return coords + [coords[0]]
    return coords

def drop_empty_properties(feature: dict):
    props = feature.get("properties")
    if not props:
        feature.pop("properties", None)

# --------------------------
# 1) Build node map
# --------------------------
def build_node_index(elements: List[dict]) -> Dict[int, Coord]:
    node_index = {}
    for el in elements:
        if el.get("type") == "node":
            nid = el.get("id")
            lon = el.get("lon")
            lat = el.get("lat")
            if nid is not None and lon is not None and lat is not None:
                node_index[int(nid)] = (float(lon), float(lat))
    return node_index

# --------------------------
# 2) Way -> geometry
# --------------------------
def way_coords(el: dict, node_index: Dict[int, Coord]) -> List[Coord]:
    """
    Supports:
      - out geom: el["geometry"] = [{"lat":..,"lon":..}, ...]
      - raw: el["nodes"] = [node_id,...] and resolve via node_index
    """
    if "geometry" in el and isinstance(el["geometry"], list) and el["geometry"]:
        coords = []
        for p in el["geometry"]:
            if "lon" in p and "lat" in p:
                coords.append((float(p["lon"]), float(p["lat"])))
        return coords

    coords = []
    for nid in el.get("nodes", []) or []:
        c = node_index.get(int(nid))
        if c is not None:
            coords.append(c)
    return coords

def way_to_feature(el: dict, node_index: Dict[int, Coord]) -> Optional[dict]:
    coords = way_coords(el, node_index)
    if len(coords) < 2:
        return None

    tags = dict(el.get("tags", {}) or {})
    wid = int(el.get("id"))

    # Determine polygon vs linestring: closed ring AND >= 4 points
    if len(coords) >= 4 and coords[0] == coords[-1]:
        geom = {"type": "Polygon", "coordinates": [coords]}
    else:
        geom = {"type": "LineString", "coordinates": coords}

    feature = {
        "type": "Feature",
        "id": wid,
        "geometry": geom,
        "properties": {
            **tags,
            "osm_type": "way",
            "osm_id": wid,
        },
    }
    drop_empty_properties(feature)
    return feature

# --------------------------
# 3) Relation multipolygon assembly
# --------------------------
def stitch_rings(way_coord_lists: List[List[Coord]]) -> List[List[Coord]]:
    """
    Given multiple coordinate lists (each a way), stitch them into closed rings.
    Very common for multipolygon relations: outer/inner rings are made of multiple ways.
    This is a greedy endpoint-stitcher (works well for clean OSM multipolygons).
    """
    # Normalize segments: keep as lists
    segments = [c[:] for c in way_coord_lists if len(c) >= 2]
    rings = []

    # Helper: map endpoints to segment indices
    def rebuild_endpoint_map(segs):
        m = defaultdict(list)
        for i, s in enumerate(segs):
            m[s[0]].append((i, "start"))
            m[s[-1]].append((i, "end"))
        return m

    while segments:
        # start with one segment
        ring = segments.pop(0)
        endpoint_map = rebuild_endpoint_map(segments)

        # try extend until closed or stuck
        while True:
            if len(ring) >= 4 and ring[0] == ring[-1]:
                rings.append(ring)
                break

            head = ring[0]
            tail = ring[-1]

            # candidates that touch tail
            cand = endpoint_map.get(tail, [])
            if not cand:
                # also try touching head (prepend)
                cand = endpoint_map.get(head, [])
                if not cand:
                    # stuck
                    break

                idx, pos = cand[0]
                seg = segments.pop(idx)

                # remove and rebuild map (index changed)
                endpoint_map = rebuild_endpoint_map(segments)

                if pos == "start":
                    # seg starts at head -> reverse seg then prepend
                    seg = seg[::-1]
                # seg ends at head -> ok to prepend directly
                ring = seg[:-1] + ring
                continue

            idx, pos = cand[0]
            seg = segments.pop(idx)
            endpoint_map = rebuild_endpoint_map(segments)

            if pos == "end":
                # seg ends at tail -> reverse to connect
                seg = seg[::-1]
            # now seg starts at tail
            ring = ring + seg[1:]
            continue

    # Ensure closure where possible
    rings = [close_ring(r) for r in rings if len(r) >= 4]
    # Keep only closed rings
    rings = [r for r in rings if is_ring(r)]
    return rings

def relation_to_feature(el: dict, ways_by_id: Dict[int, dict], node_index: Dict[int, Coord]) -> Optional[dict]:
    """
    Handle multipolygon relations (type=multipolygon or boundary multipolygon).
    Builds Polygon or MultiPolygon.
    """
    tags = dict(el.get("tags", {}) or {})
    rid = int(el.get("id"))

    rel_type = tags.get("type", "")
    if rel_type not in ("multipolygon", "boundary"):
        # You can extend for route relations etc later
        return None

    members = el.get("members", []) or []
    outer_way_coords = []
    inner_way_coords = []

    for m in members:
        if m.get("type") != "way":
            continue
        wid = m.get("ref")
        if wid is None:
            continue
        wid = int(wid)
        way_el = ways_by_id.get(wid)
        if not way_el:
            continue

        coords = way_coords(way_el, node_index)
        if len(coords) < 2:
            continue

        role = (m.get("role") or "").strip().lower()
        if role == "inner":
            inner_way_coords.append(coords)
        else:
            # treat "", "outer" as outer by default
            outer_way_coords.append(coords)

    outer_rings = stitch_rings(outer_way_coords)
    inner_rings = stitch_rings(inner_way_coords)

    if not outer_rings:
        return None

    # Simplified assignment of inner rings to first polygon.
    # For NTU buildings, typically one outer with zero/one inner — works well.
    # More complex cases need point-in-polygon containment checks.
    polygons = []
    if len(outer_rings) == 1:
        poly = [outer_rings[0]]
        if inner_rings:
            poly.extend(inner_rings)
        polygons.append(poly)
    else:
        # MultiPolygon: each outer is its own polygon; we ignore inner assignment for now
        for r in outer_rings:
            polygons.append([r])

    geom = None
    if len(polygons) == 1:
        geom = {"type": "Polygon", "coordinates": polygons[0]}
    else:
        geom = {"type": "MultiPolygon", "coordinates": polygons}

    feature = {
        "type": "Feature",
        "id": rid,
        "geometry": geom,
        "properties": {
            **tags,
            "osm_type": "relation",
            "osm_id": rid,
        },
    }
    drop_empty_properties(feature)
    return feature

# --------------------------
# Main conversion
# --------------------------
def osm_to_geojson(osm_data: dict) -> dict:
    """
    Expects Overpass OSM JSON:
      { "elements": [ ... ] }
    """
    elements = osm_data.get("elements", [])
    if not isinstance(elements, list):
        raise ValueError("Input is not Overpass OSM JSON: missing 'elements' list.")

    type_counts = Counter(e.get("type") for e in elements)
    print("[debug] element types:", dict(type_counts))

    node_index = build_node_index(elements)

    ways_by_id = {}
    relations = []
    nodes = []
    ways = []

    for el in elements:
        t = el.get("type")
        if t == "node":
            nodes.append(el)
        elif t == "way":
            ways_by_id[int(el["id"])] = el
            ways.append(el)
        elif t == "relation":
            relations.append(el)

    fc = {"type": "FeatureCollection", "features": []}

    # nodes as points
    for el in nodes:
        nid = el.get("id")
        lon, lat = el.get("lon"), el.get("lat")
        if nid is None or lon is None or lat is None:
            continue
        tags = dict(el.get("tags", {}) or {})
        feat = {
            "type": "Feature",
            "id": int(nid),
            "geometry": {"type": "Point", "coordinates": [float(lon), float(lat)]},
            "properties": {**tags, "osm_type": "node", "osm_id": int(nid)},
        }
        drop_empty_properties(feat)
        fc["features"].append(feat)

    # ways
    for el in ways:
        feat = way_to_feature(el, node_index)
        if feat:
            fc["features"].append(feat)

    # relations (multipolygon/boundary)
    for el in relations:
        feat = relation_to_feature(el, ways_by_id, node_index)
        if feat:
            fc["features"].append(feat)

    return fc

def main():
    inp = "test2_osmdata.json"
    outp = "test2_osmdata.full.geojson"

    osm = load_json(inp)
    gj = osm_to_geojson(osm)

    # Simple summary
    gtypes = Counter(f["geometry"]["type"] for f in gj["features"] if f.get("geometry"))
    print("[summary] GeoJSON geometry types:", dict(gtypes))
    print("[summary] Total features:", len(gj["features"]))

    save_json(gj, outp)
    print("Saved:", outp)

if __name__ == "__main__":
    main()
