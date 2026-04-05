# NTU Navigation Pipeline
# LLM intent -> MongoDB (semantic + geo grounding) -> OSRM routing -> Folium map (route_*.html) for visualzation

import json, os, re, time, requests
from typing import Any, Dict, Optional, Tuple, List

from openai import OpenAI
from pymongo import MongoClient

# Configuration
MONGO_URI = os.getenv("MONGO_URI", "mongodb://127.0.0.1:27017")
MONGO_DB = os.getenv("MONGO_DB", "osm_db")
MONGO_COL = os.getenv("MONGO_COL", "pois")
OSRM_URL = os.getenv("OSRM_URL", "http://localhost:5000")

NAME_FIELD = "properties.name"
AMENITY_FIELD = "properties.amenity"

# Map human-friendly targets to actual amenity values in DB, categorization inspired by OSM tags.
AMENITY_ALIASES: Dict[str, List[str]] = {
    "food": {"restaurant", "cafe", "fast_food", "food_court"},
    "education": {"library", "university", "school"},
    "services": {"toilets", "drinking_water", "atm"},
    "transport": {"bus_stop", "parking", "bicycle_parking"},
    "facility": {"gym", "sports_hall" , "swimming_pool", "study_area", "bench"},
    "healthcare": {"hospital", "clinic", "health service", "doctor"},
}

# Utilities
def save_json(obj, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)


def normalize(s: str) -> str:
    return re.sub(r"[\s\-]+", " ", (s or "").strip().lower())

# user prompt place name 
ALIASES = {
    "ns": "North Spine",
    "north spine": "North Spine",
    "northspine": "North Spine",
    "lwn": "Lee Wee Nam Library",
    "lee wee nam": "Lee Wee Nam Library",
    "hall4": "Hall 4",
    "hall 4": "Hall 4",
    "hall14": "Hall 14",
    "hall 14": "Hall 14",
}


def canonicalize(name: str) -> str:
    key = normalize(name)
    return ALIASES.get(key, name)


def expand_amenity(a: str) -> List[str]:
    # Expand LLM output into a list of amenity values to query in MongoDB.
    a = (a or "").strip().lower()
    if not a:
        return []
    return AMENITY_ALIASES.get(a, [a])

# MongoDB POI Access
class MongoPOI:
    def __init__(self):
        self.client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
        self.client.admin.command("ping")
        self.col = self.client[MONGO_DB][MONGO_COL]

    def resolve_place(self, name: str) -> Optional[Dict[str, Any]]:
        """Resolve named place to representative coordinate (expects Point geometry)."""
        name = canonicalize(name)
        if not name:
            return None

        doc = self.col.find_one(
            {NAME_FIELD: {"$regex": f"^{re.escape(name)}$", "$options": "i"}},
            {"geometry": 1, "properties.name": 1},
        )

        if not doc:
            doc = self.col.find_one(
                {NAME_FIELD: {"$regex": re.escape(name), "$options": "i"}},
                {"geometry": 1, "properties.name": 1},
            )

        if not doc:
            return None

        geom = doc.get("geometry") or {}
        coords = geom.get("coordinates")
        if not coords:
            return None

        if geom.get("type") != "Point":
            return None

        lon, lat = coords[:2]
        return {
            "name": (doc.get("properties", {}) or {}).get("name", name),
            "coordinates": [lon, lat],  # [lon, lat] for osrm 
        }

    def find_nearest_amenity(
        self,
        amenity_values: List[str],
        center: Tuple[float, float],
        max_distance_m: int,
    ) -> Optional[Dict[str, Any]]:
        """2dsphere nearest search by amenity (supports alias expansion via $in)."""
        if not amenity_values:
            return None

        lon, lat = center

        doc = self.col.find_one(
            {
                AMENITY_FIELD: {"$in": amenity_values},
                "geometry": {
                    "$near": {
                        "$geometry": {"type": "Point", "coordinates": [lon, lat]},
                        "$maxDistance": int(max_distance_m),
                    }
                },
            },
            {"geometry.coordinates": 1, "properties.name": 1, AMENITY_FIELD: 1},
        )

        if not doc:
            return None

        props = doc.get("properties", {}) or {}
        return {
            "name": props.get("name", amenity_values[0]),
            "coordinates": doc["geometry"]["coordinates"][:2],
            "amenity": props.get("amenity"),
        }



# LLM Intent Parsing (Qwen Max)
def parse_intent(query: str) -> Dict[str, Any]:
    api_key = os.getenv("DASHSCOPE_API_KEY")
    if not api_key:
        raise RuntimeError("DASHSCOPE_API_KEY is not found")

    client = OpenAI(
        api_key=api_key,
        base_url="https://dashscope-intl.aliyuncs.com/compatible-mode/v1",
    )
    system_prompt = (
        "extract navigation intent on NTU campus.\n"
        "Return only in valid JSON.\n\n"
        "{\n"
        '  "action": "navigate",\n'
        '  "starting_point": "",\n'
        '  "destination": "",\n'
        '  "search_area": "",\n'
        '  "target": { "amenity": "" },\n'
        '  "constraints": { "max_distance_m": 2500 },\n'
        '  "confidence": "high|medium|low",\n'
        '  "notes": ""\n'
        "}\n\n"
        "Prompt Rules:\n"
        "- 'from X to Y' => destination=Y\n"
        "- 'nearest <thing> at <place>' => search_area=<place>, target.amenity=<thing>\n"
        "- target.amenity should be an OSM-like amenity value if possible (cafe, restaurant, toilets, parking, etc.)\n"
        "- If no search_area, leave it empty\n"
    )

    resp = client.chat.completions.create(
        model="qwen-max",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f'Query: "{query}"'},
        ],
        temperature=0,
    )

    content = resp.choices[0].message.content.strip()
    if content.startswith("```"):
        content = "\n".join(content.splitlines()[1:-1])

    data = json.loads(content)

    # Normalize key fields
    data["starting_point"] = canonicalize(data.get("starting_point", ""))
    data["destination"] = canonicalize(data.get("destination", ""))
    data["search_area"] = canonicalize(data.get("search_area", ""))

    tgt = data.get("target") or {}
    tgt["amenity"] = (tgt.get("amenity") or "").strip().lower()
    data["target"] = tgt

    cons = data.get("constraints") or {}
    try:
        cons["max_distance_m"] = int(cons.get("max_distance_m", 2500))
    except Exception:
        cons["max_distance_m"] = 2500
    data["constraints"] = cons

    return data

# OSRM Routing
def route_osrm(start, end):
    slon, slat = start
    elon, elat = end

    url = f"{OSRM_URL}/route/v1/foot/{slon},{slat};{elon},{elat}"
    r = requests.get(url, params={"overview": "full", "geometries": "geojson"}, timeout=15)
    r.raise_for_status()

    js = r.json()
    if not js.get("routes"):
        raise RuntimeError(f"OSRM returned no routes: {js}")

    route = js["routes"][0]
    return {
        "geometry": route["geometry"],  # GeoJSON LineString
        "distance_m": route["distance"],
        "duration_s": route["duration"],
    }

# Visualization using Folium
def save_folium(route_geometry: Dict[str, Any], start, end, out_html: str):
    """
    route_geometry: GeoJSON LineString dict from OSRM, e.g. {"type":"LineString","coordinates":[...]}
    start/end: [lon, lat]
    """
    try:
        import folium
    except ImportError:
        print("Folium not installed. Install with: pip install folium")
        return

    center = [(start[1] + end[1]) / 2.0, (start[0] + end[0]) / 2.0]
    m = folium.Map(location=center, zoom_start=16, control_scale=True)

    folium.Marker([start[1], start[0]], tooltip="Start").add_to(m)
    folium.Marker([end[1], end[0]], tooltip="Destination").add_to(m)

    feature = {"type": "Feature", "geometry": route_geometry, "properties": {}}
    folium.GeoJson(feature, name="route").add_to(m)

    folium.LayerControl().add_to(m)
    m.save(out_html)
    print(f"Saved map to {out_html}")

def execute(intent: Dict[str, Any], db: MongoPOI):
    start = db.resolve_place(intent.get("starting_point", ""))
    if not start:
        return {"status": "error", "reason": "Invalid starting_point"}

    # CASE 1: nearest amenity
    amenity_raw = (intent.get("target") or {}).get("amenity", "")
    if amenity_raw:
        amenity_values = expand_amenity(amenity_raw)

        # choose search center: search_area -> fallback to start
        center_doc = None
        if intent.get("search_area"):
            center_doc = db.resolve_place(intent["search_area"])
        if not center_doc:
            center_doc = start

        base_d = int((intent.get("constraints") or {}).get("max_distance_m", 2500))
        for d in [base_d, 4000, 8000]:
            found = db.find_nearest_amenity(amenity_values, tuple(center_doc["coordinates"]), d)
            if found:
                return {
                    "status": "ok",
                    "start": start,
                    "destination": found,
                    "used_search_center": center_doc["name"],
                    "used_max_distance_m": d,
                    "expanded_amenity": amenity_values,
                }

        return {"status": "error", "reason": f"No matching POI found for {amenity_values}"}

    # CASE 2: explicit destination
    dest_name = intent.get("destination", "")
    if dest_name:
        end = db.resolve_place(dest_name)
        if not end:
            return {"status": "error", "reason": "Invalid destination"}
        return {"status": "ok", "start": start, "destination": end}

    return {"status": "error", "reason": "No destination or target specified"}



# Main
def main():
    print("=== NTU Semantic Navigation ===")
    print("Examples:")
    print("  bring me from hall 2 to nearest canteen at ns")
    print("Type 'q' to quit.\n")

    db = MongoPOI()

    while True:
        q = input("> ").strip()
        if q.lower() in {"q", "quit", "exit"}:
            break
        if not q:
            continue

        try:
            intent = parse_intent(q)
            print("\nIntent:")
            print(json.dumps(intent, indent=2, ensure_ascii=False))

            result = execute(intent, db)
            print("\nGrounding:")
            print(json.dumps(result, indent=2, ensure_ascii=False))

            if result.get("status") != "ok":
                print()
                continue

            start_xy = result["start"]["coordinates"]
            end_xy = result["destination"]["coordinates"]

            route = route_osrm(start_xy, end_xy)
            print(f"\n✓ Distance: {route['distance_m']:.1f} m | Duration: {route['duration_s']/60:.1f} min")

            out = {"intent": intent, "grounding": result, "route": route}
            save_json(out, "try_result.json")
            print("✓ Saved try_result.json")

            out_html = f"route_{int(time.time())}.html"
            save_folium(route["geometry"], start_xy, end_xy, out_html=out_html)

            print()

        except Exception as e:
            print(f"Error: {e}\n")


if __name__ == "__main__":
    main()
