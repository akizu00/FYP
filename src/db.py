import re
from typing import Any, Dict, List, Optional, Tuple

from pymongo import MongoClient

from .config import (
    AMENITY_ALIASES, AMENITY_FIELD, MONGO_COL, MONGO_DB, MONGO_URI,
    NAME_FIELD, PLACE_ALIASES,
)


def normalize(s: str) -> str:
    return re.sub(r"[\s\-]+", " ", (s or "").strip().lower())


def canonicalize(name: str) -> str:
    return PLACE_ALIASES.get(normalize(name), name)


def expand_amenity(raw: str) -> List[str]:
    raw = (raw or "").strip().lower()
    if not raw:
        return []
    return AMENITY_ALIASES.get(raw, [raw])


class MongoPOI:
    def __init__(self):
        self.client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
        self.client.admin.command("ping")
        self.col = self.client[MONGO_DB][MONGO_COL]

    def resolve_place(self, name: str) -> Optional[Dict[str, Any]]:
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
        if not coords or geom.get("type") != "Point":
            return None

        lon, lat = coords[:2]
        return {
            "name": (doc.get("properties", {}) or {}).get("name", name),
            "coordinates": [lon, lat],
        }

    def find_nearest_amenity(
        self,
        amenity_values: List[str],
        center: Tuple[float, float],
        max_distance_m: int,
    ) -> Optional[Dict[str, Any]]:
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
