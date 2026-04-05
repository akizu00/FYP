import os
from pathlib import Path
from typing import Dict, List

from dotenv import load_dotenv

load_dotenv()

# Paths
ROOT_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = ROOT_DIR / "output"
ROUTES_DIR = OUTPUT_DIR / "routes"
RESULTS_DIR = OUTPUT_DIR / "results"

ROUTES_DIR.mkdir(parents=True, exist_ok=True)
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

# MongoDB
MONGO_URI = os.getenv("MONGO_URI", "mongodb://127.0.0.1:27017")
MONGO_DB = os.getenv("MONGO_DB", "osm_db")
MONGO_COL = os.getenv("MONGO_COL", "pois")

# OSRM
OSRM_URL = os.getenv("OSRM_URL", "http://localhost:5000")

# Field paths in MongoDB documents
NAME_FIELD = "properties.name"
AMENITY_FIELD = "properties.amenity"

# Map human-friendly targets to actual OSM amenity values
AMENITY_ALIASES: Dict[str, List[str]] = {
    "food": ["restaurant", "cafe", "fast_food", "food_court"],
    "education": ["library", "university", "school"],
    "services": ["toilets", "drinking_water", "atm"],
    "transport": ["bus_stop", "parking", "bicycle_parking"],
    "facility": ["gym", "sports_hall", "swimming_pool", "study_area", "bench"],
    "healthcare": ["hospital", "clinic", "health service", "doctor"],
}

# Place-name aliases for NTU campus
PLACE_ALIASES = {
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
