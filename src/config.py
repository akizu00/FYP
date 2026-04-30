"""
==========================================================
config.py - Application Configuration and Constants
==========================================================

LIFECYCLE STAGE : Runtime (loaded every time the app starts)
CALLED BY       : Imported by src/db.py, src/routing.py, src/visualize.py,
                  src/navigate.py
DEPENDS ON      : .env file (for API keys and service URLs)

DESCRIPTION:
    This file is the central configuration hub for the application.
    It loads settings from the .env file (like database URLs and API keys)
    and defines constant mappings used throughout the app:

    1. Directory paths — where to save output files (maps and results)
    2. MongoDB settings — how to connect to the POI database
    3. OSRM settings — where the routing server is running
    4. Amenity aliases — maps user-friendly terms (like "food") to specific
       OSM amenity values (like "restaurant", "cafe", "fast_food")
    5. Place aliases — maps shorthand names (like "ns") to official names
       (like "North Spine") so users can type abbreviations

    When you want to add new place nicknames or amenity categories,
    this is the file to edit.

INPUTS:
    - .env file (environment variables)

OUTPUTS:
    - Configuration constants available for import by other modules
    - Creates output/routes/ and output/results/ directories if missing
==========================================================
"""
import os
from pathlib import Path
from typing import Dict, List

from dotenv import load_dotenv

# Load environment variables from .env file into os.environ
load_dotenv()

# ── Directory Paths ──
ROOT_DIR = Path(__file__).resolve().parent.parent  # Project root (one level up from src/)
OUTPUT_DIR = ROOT_DIR / "output"                   # Base output directory
ROUTES_DIR = OUTPUT_DIR / "routes"                 # Where HTML map files are saved
RESULTS_DIR = OUTPUT_DIR / "results"               # Where JSON result files are saved

# Create output directories if they don't exist yet
ROUTES_DIR.mkdir(parents=True, exist_ok=True)
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

# ── MongoDB Connection Settings ──
# These are read from .env, with sensible defaults for local development
MONGO_URI = os.getenv("MONGO_URI", "mongodb://127.0.0.1:27017")
MONGO_DB = os.getenv("MONGO_DB", "osm_db")     # Database name
MONGO_COL = os.getenv("MONGO_COL", "pois")     # Collection name (pois = Points of Interest)

# ── OSRM Routing Server URL ──
OSRM_URL = os.getenv("OSRM_URL", "http://localhost:5000")

# ── MongoDB Field Paths ──
# These are dot-notation paths used in MongoDB queries to access nested fields
NAME_FIELD = "properties.name"       # Where the POI name is stored in each document
AMENITY_FIELD = "properties.amenity" # Where the amenity type is stored

# ── Amenity Aliases ──
# Maps human-friendly category names to lists of specific OSM amenity values.
# When a user says "nearest food", the system searches for all of:
# restaurant, cafe, fast_food, and food_court
AMENITY_ALIASES: Dict[str, List[str]] = {
    "food": ["restaurant", "cafe", "fast_food", "food_court"],
    "education": ["library", "university", "school"],
    "services": ["toilets", "drinking_water", "atm"],
    "transport": ["bus_stop", "parking", "bicycle_parking"],
    "facility": ["gym", "sports_hall", "swimming_pool", "study_area", "bench"],
    "healthcare": ["hospital", "clinic", "health service", "doctor"],
}

# ── Place Name Aliases ──
# Maps common abbreviations and informal names to official place names.
# This lets users type "ns" instead of "North Spine", for example.
# Keys should be lowercase; values are the canonical names used in database lookups.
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
