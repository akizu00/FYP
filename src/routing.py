"""
==========================================================
routing.py - OSRM Pedestrian Route Calculator
==========================================================

LIFECYCLE STAGE : Runtime (called for every successful navigation query)
CALLED BY       : src/navigate.py (after resolving start and destination)
DEPENDS ON      : OSRM Docker container running on port 5000,
                  src/config.py (for OSRM_URL setting)

DESCRIPTION:
    This module calls the OSRM (Open Source Routing Machine) server to
    calculate a walking route between two points on the NTU campus.

    OSRM is a routing engine that finds the shortest/fastest path along
    real walkable paths (sidewalks, footpaths, pedestrian crossings).
    It runs locally in a Docker container with pre-processed NTU campus
    map data and uses the "foot" profile (pedestrian routing only —
    it won't route you along highways or through buildings).

    The route is returned as a GeoJSON LineString geometry (a series of
    coordinates tracing the walking path), along with the total distance
    in meters and estimated walking duration in seconds.

INPUTS:
    - start: [longitude, latitude] of the starting point
    - end:   [longitude, latitude] of the destination

OUTPUTS:
    - Dictionary with status, route geometry, distance, and duration
    - Or error info if no walking route exists

KEY FUNCTIONS:
    - route_osrm(start, end) : Calls OSRM API and returns route details
==========================================================
"""
from typing import Any, Dict

import requests

from .config import OSRM_URL


def route_osrm(start, end) -> Dict[str, Any]:
    """Calculate a pedestrian walking route between two coordinate pairs.
    Calls the local OSRM server and returns the route geometry (for map display),
    distance in meters, and estimated walking duration in seconds."""
    slon, slat = start
    elon, elat = end

    # OSRM API format: /route/v1/{profile}/{lon1},{lat1};{lon2},{lat2}
    # "foot" profile = pedestrian routing, "full" overview = complete route geometry
    url = f"{OSRM_URL}/route/v1/foot/{slon},{slat};{elon},{elat}"
    r = requests.get(url, params={"overview": "full", "geometries": "geojson"}, timeout=15)
    r.raise_for_status()

    js = r.json()

    # Handle routing errors with user-friendly messages
    if js.get("code") != "Ok" or not js.get("routes"):
        code = js.get("code", "Unknown")
        msg = js.get("message", "")
        if code == "NoRoute":
            return {"status": "no_route", "reason": "No walking path found within NTU campus between these locations."}
        if code == "NoSegment":
            return {"status": "no_route", "reason": "One or both locations are not near any walkable path on NTU campus."}
        return {"status": "no_route", "reason": f"OSRM error ({code}): {msg}"}

    # Extract the first (best) route from the response
    route = js["routes"][0]
    return {
        "status": "ok",
        "geometry": route["geometry"],       # GeoJSON LineString of the walking path
        "distance_m": route["distance"],     # Total distance in meters
        "duration_s": route["duration"],     # Estimated walking time in seconds
    }
