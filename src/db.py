"""
==========================================================
db.py - MongoDB POI Database Access Layer
==========================================================

LIFECYCLE STAGE : Runtime (used every time a query is processed)
CALLED BY       : src/navigate.py (to resolve places and find amenities)
DEPENDS ON      : MongoDB server running with POI data imported,
                  src/config.py (for connection settings and alias maps)

DESCRIPTION:
    This module provides the database access layer for looking up Points
    of Interest (POIs) in the MongoDB database. It has two main jobs:

    1. Resolve place names: Given a name like "Hall 2" or "North Spine",
       find its geographic coordinates in the database. It handles
       abbreviations (e.g., "ns" → "North Spine") and fuzzy matching
       (case-insensitive, partial matches).

    2. Find nearest amenity: Given a location and an amenity type
       (e.g., "restaurant"), find the closest matching POI using
       MongoDB's geospatial $near query. This is what powers queries
       like "nearest canteen at North Spine".

    Helper functions also handle normalizing user input (removing extra
    spaces, converting to lowercase) and expanding amenity categories
    (e.g., "food" → ["restaurant", "cafe", "fast_food", "food_court"]).

INPUTS:
    - Place names and amenity types from parsed user queries
    - MongoDB connection (via config settings)

OUTPUTS:
    - Coordinate pairs [longitude, latitude] for resolved places
    - Nearest matching POI details (name, coordinates, amenity type)

KEY FUNCTIONS:
    - normalize(s)              : Lowercase and strip whitespace/hyphens
    - canonicalize(name)        : Convert alias to official place name
    - expand_amenity(raw)       : Convert category to list of OSM values
    - MongoPOI.resolve_place()  : Look up a place name → coordinates
    - MongoPOI.find_nearest_amenity() : Find closest POI of a given type
==========================================================
"""
import re
from typing import Any, Dict, List, Optional, Tuple

from pymongo import MongoClient

from .config import (
    AMENITY_ALIASES, AMENITY_FIELD, MONGO_COL, MONGO_DB, MONGO_URI,
    NAME_FIELD, PLACE_ALIASES,
)


def normalize(s: str) -> str:
    """Normalize a string: lowercase, collapse whitespace/hyphens to single space.
    Example: "North-Spine" → "north spine", "  Hall  2 " → "hall 2" """
    return re.sub(r"[\s\-]+", " ", (s or "").strip().lower())


def canonicalize(name: str) -> str:
    """Convert a place name alias to its canonical/official name.
    Example: "ns" → "North Spine", "lwn" → "Lee Wee Nam Library"
    If no alias is found, returns the original name unchanged."""
    return PLACE_ALIASES.get(normalize(name), name)


def expand_amenity(raw: str) -> List[str]:
    """Expand an amenity category into a list of specific OSM amenity values.
    Example: "food" → ["restaurant", "cafe", "fast_food", "food_court"]
    If the input isn't a known category, returns it as a single-item list."""
    raw = (raw or "").strip().lower()
    if not raw:
        return []
    return AMENITY_ALIASES.get(raw, [raw])


class MongoPOI:
    """Database access class for querying Points of Interest in MongoDB.
    Creates a connection on initialization and provides methods for
    place name resolution and nearest-amenity geospatial queries."""

    def __init__(self):
        # Connect to MongoDB and verify the connection works
        self.client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
        self.client.admin.command("ping")  # Throws an error if MongoDB is unreachable
        self.col = self.client[MONGO_DB][MONGO_COL]

    def resolve_place(self, name: str) -> Optional[Dict[str, Any]]:
        """Look up a place by name and return its coordinates.
        Uses a two-step search strategy:
          1. Exact match (case-insensitive): "Hall 2" matches "Hall 2"
          2. Partial match (case-insensitive): "Hall" matches "Hall 2"
        Only returns POIs with Point geometry (not polygons/lines)."""
        name = canonicalize(name)  # Convert aliases like "ns" → "North Spine"
        if not name:
            return None

        # Step 1: Try exact match first (more precise)
        doc = self.col.find_one(
            {NAME_FIELD: {"$regex": f"^{re.escape(name)}$", "$options": "i"}},
            {"geometry": 1, "properties.name": 1},
        )
        if not doc:
            # Step 2: Fall back to partial/substring match
            doc = self.col.find_one(
                {NAME_FIELD: {"$regex": re.escape(name), "$options": "i"}},
                {"geometry": 1, "properties.name": 1},
            )
        if not doc:
            return None

        # Only return Point geometries (we need a single coordinate pair)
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
        """Find the nearest POI matching any of the given amenity types,
        within max_distance_m meters of the center point.
        Uses MongoDB's $near geospatial operator (requires 2dsphere index).
        Returns the closest match, or None if nothing is found within range."""
        if not amenity_values:
            return None

        lon, lat = center
        # MongoDB $near query: finds documents with geometry closest to the
        # given point, filtered by amenity type and max distance in meters
        doc = self.col.find_one(
            {
                AMENITY_FIELD: {"$in": amenity_values},  # Match any of these amenity types
                "geometry": {
                    "$near": {
                        "$geometry": {"type": "Point", "coordinates": [lon, lat]},
                        "$maxDistance": int(max_distance_m),  # Search radius in meters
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
