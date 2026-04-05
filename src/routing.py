from typing import Any, Dict

import requests

from .config import OSRM_URL


def route_osrm(start, end) -> Dict[str, Any]:
    slon, slat = start
    elon, elat = end

    url = f"{OSRM_URL}/route/v1/foot/{slon},{slat};{elon},{elat}"
    r = requests.get(url, params={"overview": "full", "geometries": "geojson"}, timeout=15)
    r.raise_for_status()

    js = r.json()

    if js.get("code") != "Ok" or not js.get("routes"):
        code = js.get("code", "Unknown")
        msg = js.get("message", "")
        if code == "NoRoute":
            return {"status": "no_route", "reason": "No walking path found within NTU campus between these locations."}
        if code == "NoSegment":
            return {"status": "no_route", "reason": "One or both locations are not near any walkable path on NTU campus."}
        return {"status": "no_route", "reason": f"OSRM error ({code}): {msg}"}

    route = js["routes"][0]
    return {
        "status": "ok",
        "geometry": route["geometry"],
        "distance_m": route["distance"],
        "duration_s": route["duration"],
    }
