import json
import time
from typing import Any, Dict

from .config import RESULTS_DIR
from .db import MongoPOI, expand_amenity
from .intent import parse_intent
from .routing import route_osrm
from .visualize import save_route_map


def save_json(obj, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)


def execute(intent: Dict[str, Any], db: MongoPOI) -> Dict[str, Any]:
    start = db.resolve_place(intent.get("starting_point", ""))
    if not start:
        return {"status": "error", "reason": "Invalid starting_point"}

    amenity_raw = (intent.get("target") or {}).get("amenity", "")
    if amenity_raw:
        amenity_values = expand_amenity(amenity_raw)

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

    dest_name = intent.get("destination", "")
    if dest_name:
        end = db.resolve_place(dest_name)
        if not end:
            return {"status": "error", "reason": "Invalid destination"}
        return {"status": "ok", "start": start, "destination": end}

    return {"status": "error", "reason": "No destination or target specified"}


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

            if route.get("status") != "ok":
                print(f"\nRoute error: {route.get('reason', 'Unknown error')}")
                print()
                continue

            print(f"\nDistance: {route['distance_m']:.1f} m | Duration: {route['duration_s']/60:.1f} min")

            ts = int(time.time())
            out = {"intent": intent, "grounding": result, "route": route}
            result_path = RESULTS_DIR / f"result_{ts}.json"
            save_json(out, str(result_path))
            print(f"Saved result: {result_path}")

            map_path = save_route_map(route["geometry"], start_xy, end_xy, f"route_{ts}.html")
            print(f"Saved map:    {map_path}")

            print()

        except Exception as e:
            print(f"Error: {e}\n")


if __name__ == "__main__":
    main()
