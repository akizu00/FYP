"""
==========================================================
navigate.py - Main Pipeline Orchestrator and CLI
==========================================================

LIFECYCLE STAGE : Runtime (the core of the application)
CALLED BY       : run.py → main()
DEPENDS ON      : All other src/ modules:
                  - src/intent.py  (natural language parsing via GPT-4o)
                  - src/db.py      (MongoDB place resolution and POI search)
                  - src/routing.py (OSRM walking route calculation)
                  - src/visualize.py (interactive map generation)
                  - src/config.py  (output directory paths)

DESCRIPTION:
    This is the main orchestration module that ties everything together.
    It provides:

    1. execute() — The core pipeline function that takes a parsed intent
       and "grounds" it to real coordinates by:
         a) Resolving the starting point name to coordinates
         b) Either finding the nearest matching amenity (e.g., "nearest
            canteen") or resolving a direct destination name
         c) Using progressive distance fallback (tries 2500m, then 4000m,
            then 8000m) if the amenity isn't found nearby

    2. main() — The interactive CLI (Command Line Interface) loop that:
         a) Connects to MongoDB
         b) Prompts the user for navigation queries
         c) Runs the full pipeline: parse → ground → route → visualize
         d) Saves results as JSON and HTML files
         e) Repeats until the user types 'q' to quit

    The pipeline flow for each query:
        User Query → GPT-4o (intent.py) → MongoDB (db.py) → OSRM (routing.py)
        → Folium (visualize.py) → JSON + HTML output files

INPUTS:
    - User's natural language navigation queries (via interactive prompt)

OUTPUTS:
    - Console output: parsed intent, grounding result, route info
    - output/results/result_{timestamp}.json  — full pipeline data
    - output/routes/route_{timestamp}.html    — interactive map

KEY FUNCTIONS:
    - execute(intent, db) : Resolves intent to actual coordinates
    - main()              : Interactive CLI loop running the full pipeline
==========================================================
"""
import json
import time
from typing import Any, Dict

from .config import RESULTS_DIR
from .db import MongoPOI, expand_amenity
from .intent import parse_intent
from .routing import route_osrm
from .visualize import save_route_map


def save_json(obj, path):
    """Helper to write a Python dictionary as a pretty-printed JSON file."""
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)


def execute(intent: Dict[str, Any], db: MongoPOI) -> Dict[str, Any]:
    """Ground a parsed navigation intent to actual geographic coordinates.

    This function takes the structured intent from GPT-4o and resolves it
    against the MongoDB database to find real coordinates. It handles two
    types of queries:
      1. Amenity search: "nearest canteen at North Spine" — finds closest
         matching POI using geospatial queries
      2. Direct destination: "from Hall 2 to Lee Wee Nam Library" — looks
         up both places by name
    """
    # Step 1: Resolve the starting point to coordinates
    start = db.resolve_place(intent.get("starting_point", ""))
    if not start:
        return {"status": "error", "reason": "Invalid starting_point"}

    # Step 2a: If the user asked for an amenity (e.g., "nearest canteen")
    amenity_raw = (intent.get("target") or {}).get("amenity", "")
    if amenity_raw:
        # Expand category to specific OSM values (e.g., "food" → ["restaurant", "cafe", ...])
        amenity_values = expand_amenity(amenity_raw)

        # Determine the search center: either the specified search_area or the starting point
        center_doc = None
        if intent.get("search_area"):
            center_doc = db.resolve_place(intent["search_area"])
        if not center_doc:
            center_doc = start  # Fall back to searching around the starting point

        # Progressive distance fallback: try increasingly larger search radii
        # This ensures we find something even if nothing is very close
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

    # Step 2b: If the user specified a direct destination (e.g., "to Library")
    dest_name = intent.get("destination", "")
    if dest_name:
        end = db.resolve_place(dest_name)
        if not end:
            return {"status": "error", "reason": "Invalid destination"}
        return {"status": "ok", "start": start, "destination": end}

    return {"status": "error", "reason": "No destination or target specified"}


def main():
    """Interactive CLI loop for the NTU Semantic Navigation system.
    Connects to MongoDB, then repeatedly prompts the user for queries
    and runs the full pipeline: parse → ground → route → visualize."""
    print("=== NTU Semantic Navigation ===")
    print("Examples:")
    print("  bring me from hall 2 to nearest canteen at ns")
    print("Type 'q' to quit.\n")

    db = MongoPOI()  # Connect to MongoDB (will error if MongoDB isn't running)

    while True:
        q = input("> ").strip()
        if q.lower() in {"q", "quit", "exit"}:
            break
        if not q:
            continue

        try:
            # ── Stage 1: Parse intent using GPT-4o ──
            intent = parse_intent(q)
            print("\nIntent:")
            print(json.dumps(intent, indent=2, ensure_ascii=False))

            # ── Stage 2: Ground intent to real coordinates via MongoDB ──
            result = execute(intent, db)
            print("\nGrounding:")
            print(json.dumps(result, indent=2, ensure_ascii=False))

            if result.get("status") != "ok":
                print()
                continue

            start_xy = result["start"]["coordinates"]
            end_xy = result["destination"]["coordinates"]

            # ── Stage 3: Calculate walking route via OSRM ──
            route = route_osrm(start_xy, end_xy)

            if route.get("status") != "ok":
                print(f"\nRoute error: {route.get('reason', 'Unknown error')}")
                print()
                continue

            print(f"\nDistance: {route['distance_m']:.1f} m | Duration: {route['duration_s']/60:.1f} min")

            # ── Stage 4: Save results and generate map ──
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
