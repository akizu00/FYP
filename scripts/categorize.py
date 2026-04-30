"""
==========================================================
categorize.py - Tag POIs with Human-Readable Categories
==========================================================

LIFECYCLE STAGE : Setup (ONE-TIME — Step 6 / final step of the data pipeline)
CALLED BY       : setup.py → download_and_import_pois()
DEPENDS ON      : MongoDB server running with POI data imported and indexed

DESCRIPTION:
    This script adds human-readable category labels to POIs that have an
    "amenity" property. For example, a POI with amenity="restaurant" gets
    tagged with category="food", and a POI with amenity="library" gets
    category="education".

    This makes it easier for the application to group and search POIs by
    broad category rather than specific OSM amenity values. The mapping is:
      - food:       restaurant, cafe, fast_food, food_court
      - education:  library, university, school, college
      - services:   toilets, drinking_water, atm
      - transport:  bus_stop, parking, bicycle_parking
      - facility:   gym, sports_hall, swimming_pool, study_area, bench
      - healthcare: hospital, clinic, health service, doctors
      - other:      anything not in the above categories

    Each matching document gets three new fields added:
      - category:        The broad category name (e.g., "food")
      - subtype:         The specific amenity value (e.g., "restaurant")
      - category_source: Always "osm_amenity" (tracks where the tag came from)

INPUTS:
    - .env file  (MongoDB connection settings)
    - MongoDB collection with POIs that have "properties.amenity" field

OUTPUTS:
    - MongoDB documents updated with category, subtype, category_source fields

KEY FUNCTIONS:
    - categorize_amenity(amenity) : Maps an OSM amenity string to a category
    - main()                      : Iterates all amenity POIs and tags them

Usage:
    python scripts/categorize.py
==========================================================
"""

import os

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI", "mongodb://127.0.0.1:27017")
MONGO_DB = os.getenv("MONGO_DB", "osm_db")
MONGO_COL = os.getenv("MONGO_COL", "pois")

# Maps broad categories → sets of specific OSM amenity values that belong to them
# For example, "food" includes restaurant, cafe, fast_food, and food_court
AMENITY_MAP = {
    "food": {"restaurant", "cafe", "fast_food", "food_court"},
    "education": {"library", "university", "school", "college"},
    "services": {"toilets", "drinking_water", "atm"},
    "transport": {"bus_stop", "parking", "bicycle_parking"},
    "facility": {"gym", "sports_hall", "swimming_pool", "study_area", "bench"},
    "healthcare": {"hospital", "clinic", "health service", "doctors"},
}


def categorize_amenity(amenity: str) -> str:
    for category, values in AMENITY_MAP.items():
        if amenity in values:
            return category
    return "other"


def main():
    client = MongoClient(MONGO_URI)
    col = client[MONGO_DB][MONGO_COL]

    # Find all documents that have an "amenity" property and tag them
    updated = 0
    for doc in col.find({"properties.amenity": {"$exists": True}}):
        amenity = doc["properties"]["amenity"]
        category = categorize_amenity(amenity)

        # Add three new fields to each document:
        # - category: the broad group (e.g., "food")
        # - subtype: the specific amenity (e.g., "restaurant")
        # - category_source: tracks that this category came from OSM amenity data
        col.update_one(
            {"_id": doc["_id"]},
            {"$set": {
                "category": category,
                "subtype": amenity,
                "category_source": "osm_amenity",
            }},
        )
        updated += 1

    print(f"Categorized {updated} amenity POIs.")


if __name__ == "__main__":
    main()
