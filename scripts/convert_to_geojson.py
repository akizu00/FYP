"""
==========================================================
convert_to_geojson.py - OSM Raw Data to GeoJSON Converter
==========================================================

LIFECYCLE STAGE : Setup (ONE-TIME — Step 1 of the data pipeline)
CALLED BY       : setup.py → download_and_import_pois()
DEPENDS ON      : Raw OSM JSON file downloaded from the Overpass API

DESCRIPTION:
    This script takes the raw JSON data downloaded from OpenStreetMap's
    Overpass API and converts it into GeoJSON format — a standard format
    for representing geographic features (points, lines, polygons).

    OpenStreetMap stores map data as three types of "elements":
      - Nodes:      Individual points (e.g., an ATM, a bus stop)
      - Ways:       Connected sequences of nodes forming lines or shapes
                    (e.g., a building outline, a road)
      - Relations:  Groups of ways that form complex shapes
                    (e.g., a building with a courtyard/hole in it)

    This script reads all these elements and reconstructs their actual
    geographic shapes (geometries). For example, a "way" in OSM is just
    a list of node IDs — this script looks up each node's coordinates
    and builds the actual polygon or line.

    The output GeoJSON file can be visualized in tools like geojson.io
    and is ready for the next pipeline step (convert_jsonl.py).

INPUTS:
    - data/osm_raw.json  (raw Overpass API response with OSM elements)

OUTPUTS:
    - data/osm.geojson   (standard GeoJSON FeatureCollection)

KEY FUNCTIONS:
    - build_node_index()    : Creates a lookup table of node ID → [lon, lat]
    - way_coords()          : Converts a way's node IDs into actual coordinates
    - way_to_feature()      : Converts an OSM way into a GeoJSON Feature
                              (Polygon if closed loop, LineString otherwise)
    - stitch_rings()        : Joins separate way segments into complete polygon
                              rings (needed for complex building outlines)
    - relation_to_feature() : Converts OSM relations (multipolygons/boundaries)
                              into GeoJSON MultiPolygon features
    - osm_to_geojson()      : Main conversion — processes all elements into
                              a GeoJSON FeatureCollection
    - main()                : Entry point — reads input, converts, saves output

Usage:
    python scripts/convert_to_geojson.py <input.json> <output.geojson>
    python scripts/convert_to_geojson.py   # defaults: data/osm_raw.json -> data/osm.geojson
==========================================================
"""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# Type alias: a coordinate is a (longitude, latitude) pair of floats
Coord = Tuple[float, float]

ROOT = Path(__file__).resolve().parent.parent  # Project root (one level up from scripts/)
DATA_DIR = ROOT / "data"                       # Where data files are stored


def load_json(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(obj: dict, path: str):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def is_ring(coords: List[Coord]) -> bool:
    """Check if coordinates form a closed ring (polygon boundary).
    A valid ring needs at least 4 points and the first point must equal the last."""
    return len(coords) >= 4 and coords[0] == coords[-1]


def close_ring(coords: List[Coord]) -> List[Coord]:
    """Ensure a coordinate list forms a closed ring by appending the first point
    to the end if it's not already there. Required for valid GeoJSON polygons."""
    if not coords:
        return coords
    if coords[0] != coords[-1]:
        return coords + [coords[0]]
    return coords


def drop_empty_properties(feature: dict):
    """Remove the 'properties' key from a feature if it's empty or None."""
    props = feature.get("properties")
    if not props:
        feature.pop("properties", None)


def build_node_index(elements: List[dict]) -> Dict[int, Coord]:
    """Build a lookup dictionary mapping node IDs to their (lon, lat) coordinates.
    This is needed because OSM ways only store node IDs, not coordinates —
    we use this index to look up the actual position of each node."""
    node_index = {}
    for el in elements:
        if el.get("type") == "node":
            nid = el.get("id")
            lon = el.get("lon")
            lat = el.get("lat")
            if nid is not None and lon is not None and lat is not None:
                node_index[int(nid)] = (float(lon), float(lat))
    return node_index


def way_coords(el: dict, node_index: Dict[int, Coord]) -> List[Coord]:
    """Get the list of (lon, lat) coordinates for an OSM way element.
    Some Overpass responses include inline geometry; otherwise, we look up
    each node ID in our node_index to get its coordinates."""
    # Case 1: Overpass returned inline geometry (coordinates embedded directly)
    if "geometry" in el and isinstance(el["geometry"], list) and el["geometry"]:
        coords = []
        for p in el["geometry"]:
            if "lon" in p and "lat" in p:
                coords.append((float(p["lon"]), float(p["lat"])))
        return coords

    # Case 2: Standard format — way has a list of node IDs, look up each one
    coords = []
    for nid in el.get("nodes", []) or []:
        c = node_index.get(int(nid))
        if c is not None:
            coords.append(c)
    return coords


def way_to_feature(el: dict, node_index: Dict[int, Coord]) -> Optional[dict]:
    """Convert an OSM way element to a GeoJSON Feature.
    If the way forms a closed loop (first point == last point), it becomes a Polygon.
    Otherwise, it becomes a LineString (a line/path)."""
    coords = way_coords(el, node_index)
    if len(coords) < 2:  # Need at least 2 points to form any geometry
        return None

    tags = dict(el.get("tags", {}) or {})  # OSM metadata (name, amenity, etc.)
    wid = int(el.get("id"))

    # Closed loop with 4+ points = Polygon (e.g., building outline)
    # Open sequence = LineString (e.g., road, path)
    if len(coords) >= 4 and coords[0] == coords[-1]:
        geom = {"type": "Polygon", "coordinates": [coords]}
    else:
        geom = {"type": "LineString", "coordinates": coords}

    feature = {
        "type": "Feature",
        "id": wid,
        "geometry": geom,
        "properties": {**tags, "osm_type": "way", "osm_id": wid},
    }
    drop_empty_properties(feature)
    return feature


def stitch_rings(way_coord_lists: List[List[Coord]]) -> List[List[Coord]]:
    """Join separate way segments into complete closed rings (polygons).
    In OSM, a large building outline might be split across multiple ways.
    This function connects them end-to-end by matching endpoints until
    they form closed loops. Think of it like connecting puzzle pieces."""
    segments = [c[:] for c in way_coord_lists if len(c) >= 2]
    rings = []

    def rebuild_endpoint_map(segs):
        m = defaultdict(list)
        for i, s in enumerate(segs):
            m[s[0]].append((i, "start"))
            m[s[-1]].append((i, "end"))
        return m

    while segments:
        ring = segments.pop(0)
        endpoint_map = rebuild_endpoint_map(segments)

        while True:
            if len(ring) >= 4 and ring[0] == ring[-1]:
                rings.append(ring)
                break

            head = ring[0]
            tail = ring[-1]

            cand = endpoint_map.get(tail, [])
            if not cand:
                cand = endpoint_map.get(head, [])
                if not cand:
                    break

                idx, pos = cand[0]
                seg = segments.pop(idx)
                endpoint_map = rebuild_endpoint_map(segments)

                if pos == "start":
                    seg = seg[::-1]
                ring = seg[:-1] + ring
                continue

            idx, pos = cand[0]
            seg = segments.pop(idx)
            endpoint_map = rebuild_endpoint_map(segments)

            if pos == "end":
                seg = seg[::-1]
            ring = ring + seg[1:]
            continue

    rings = [close_ring(r) for r in rings if len(r) >= 4]
    rings = [r for r in rings if is_ring(r)]
    return rings


def relation_to_feature(
    el: dict, ways_by_id: Dict[int, dict], node_index: Dict[int, Coord]
) -> Optional[dict]:
    """Convert an OSM relation into a GeoJSON Feature (MultiPolygon or Polygon).
    Relations group multiple ways together to form complex shapes like:
      - A building with a courtyard (outer ring = building, inner ring = courtyard)
      - A campus boundary made up of many connected road segments
    Only "multipolygon" and "boundary" relation types are supported."""
    tags = dict(el.get("tags", {}) or {})
    rid = int(el.get("id"))

    # Only process multipolygon/boundary relations (skip route, restriction, etc.)
    rel_type = tags.get("type", "")
    if rel_type not in ("multipolygon", "boundary"):
        return None

    members = el.get("members", []) or []
    outer_way_coords = []  # Outer boundaries (the main shape)
    inner_way_coords = []  # Inner boundaries (holes/cutouts in the shape)

    # Collect coordinate lists from each member way, separated by role
    for m in members:
        if m.get("type") != "way":
            continue
        wid = m.get("ref")
        if wid is None:
            continue
        way_el = ways_by_id.get(int(wid))
        if not way_el:
            continue

        coords = way_coords(way_el, node_index)
        if len(coords) < 2:
            continue

        role = (m.get("role") or "").strip().lower()
        if role == "inner":
            inner_way_coords.append(coords)  # This way forms a hole
        else:
            outer_way_coords.append(coords)  # This way forms the outer boundary

    # Stitch separate way segments into complete closed rings
    outer_rings = stitch_rings(outer_way_coords)
    inner_rings = stitch_rings(inner_way_coords)

    if not outer_rings:
        return None

    polygons = []
    if len(outer_rings) == 1:
        poly = [outer_rings[0]]
        if inner_rings:
            poly.extend(inner_rings)
        polygons.append(poly)
    else:
        for r in outer_rings:
            polygons.append([r])

    if len(polygons) == 1:
        geom = {"type": "Polygon", "coordinates": polygons[0]}
    else:
        geom = {"type": "MultiPolygon", "coordinates": polygons}

    feature = {
        "type": "Feature",
        "id": rid,
        "geometry": geom,
        "properties": {**tags, "osm_type": "relation", "osm_id": rid},
    }
    drop_empty_properties(feature)
    return feature


def osm_to_geojson(osm_data: dict) -> dict:
    """Main conversion function: takes raw Overpass OSM data and produces
    a GeoJSON FeatureCollection with all nodes, ways, and relations
    converted to proper GeoJSON Features with Point/Polygon/MultiPolygon geometry."""
    elements = osm_data.get("elements", [])
    if not isinstance(elements, list):
        raise ValueError("Input is not Overpass OSM JSON: missing 'elements' list.")

    type_counts = Counter(e.get("type") for e in elements)
    print(f"[info] element types: {dict(type_counts)}")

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

    for el in ways:
        feat = way_to_feature(el, node_index)
        if feat:
            fc["features"].append(feat)

    for el in relations:
        feat = relation_to_feature(el, ways_by_id, node_index)
        if feat:
            fc["features"].append(feat)

    return fc


def main():
    if len(sys.argv) >= 3:
        inp, outp = sys.argv[1], sys.argv[2]
    else:
        DATA_DIR.mkdir(exist_ok=True)
        inp = str(DATA_DIR / "osm_raw.json")
        outp = str(DATA_DIR / "osm.geojson")

    osm = load_json(inp)
    gj = osm_to_geojson(osm)

    gtypes = Counter(f["geometry"]["type"] for f in gj["features"] if f.get("geometry"))
    print(f"[info] GeoJSON geometry types: {dict(gtypes)}")
    print(f"[info] Total features: {len(gj['features'])}")

    save_json(gj, outp)
    print(f"Saved: {outp}")


if __name__ == "__main__":
    main()
