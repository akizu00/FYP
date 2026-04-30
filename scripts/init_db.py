"""
==========================================================
init_db.py - Create Geospatial Database Index
==========================================================

LIFECYCLE STAGE : Setup (ONE-TIME — Step 5 of the data pipeline)
CALLED BY       : setup.py → download_and_import_pois()
DEPENDS ON      : MongoDB server running with POI data already imported
                  (import_pois.py must have run first)

DESCRIPTION:
    This script creates a "2dsphere" index on the "geometry" field of the
    MongoDB POI collection. Without this index, geographic queries like
    "find the nearest restaurant to this location" would be extremely slow
    because MongoDB would have to scan every single document.

    A 2dsphere index is a special type of index designed for geographic
    data on a sphere (the Earth). It enables MongoDB's geospatial query
    operators like $near (find closest), $geoWithin (find within area),
    and $geoIntersects (find overlapping shapes).

    This only needs to run once after importing the data. If the index
    already exists, MongoDB will simply skip creating it again.

INPUTS:
    - .env file  (MongoDB connection settings)

OUTPUTS:
    - A "2dsphere" index on the "geometry" field in the "pois" collection

KEY FUNCTIONS:
    - main() : Connects to MongoDB, creates the 2dsphere index, prints stats

Usage:
    python scripts/init_db.py
==========================================================
"""

import os

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI", "mongodb://127.0.0.1:27017")
MONGO_DB = os.getenv("MONGO_DB", "osm_db")
MONGO_COL = os.getenv("MONGO_COL", "pois")


def main():
    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    client.admin.command("ping")
    print(f"Connected to MongoDB at {MONGO_URI}")

    col = client[MONGO_DB][MONGO_COL]

    idx_name = col.create_index([("geometry", "2dsphere")])
    print(f"Ensured 2dsphere index: {idx_name}")

    count = col.estimated_document_count()
    print(f"Collection {MONGO_DB}.{MONGO_COL} has {count} documents")


if __name__ == "__main__":
    main()
