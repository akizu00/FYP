"""Tag MongoDB POIs with amenity categories.

Usage:
    python scripts/categorize.py
"""

import os

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI", "mongodb://127.0.0.1:27017")
MONGO_DB = os.getenv("MONGO_DB", "osm_db")
MONGO_COL = os.getenv("MONGO_COL", "pois")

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

    updated = 0
    for doc in col.find({"properties.amenity": {"$exists": True}}):
        amenity = doc["properties"]["amenity"]
        category = categorize_amenity(amenity)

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
