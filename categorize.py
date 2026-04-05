from pymongo import MongoClient

MONGO_URI = "mongodb://127.0.0.1:27017"
DB_NAME = "osm_db"
COLLECTION = "pois"

client = MongoClient(MONGO_URI)
db = client[DB_NAME]
pois = db[COLLECTION]

AMENITY_MAP = {
    "food": {"restaurant", "cafe", "fast_food", "food_court"},
    "education": {"library", "university", "school", "college"},
    "services": {"toilets", "drinking_water", "atm", },
    "transport": {"bus_stop", "parking", "bicycle_parking"},
    "facility": {"gym", "sports_hall" , "swimming_pool", "study_area", "bench"},
    "healthcare": {"hospital", "clinic", "health service", "doctors"},
    "other": {}
}

def categorize_amenity(amenity):
    for category, values in AMENITY_MAP.items():
        if amenity in values:
            return category
    return "other"

updated = 0

for doc in pois.find({"properties.amenity": {"$exists": True}}):
    amenity = doc["properties"]["amenity"]
    category = categorize_amenity(amenity)

    pois.update_one(
        {"_id": doc["_id"]},
        {"$set": {
            "category": category,
            "subtype": amenity,
            "category_source": "osm_amenity"
        }}
    )
    updated += 1

print(f"Categorized {updated} amenity POIs.")
