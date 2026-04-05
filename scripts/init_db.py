"""Create MongoDB geospatial index.

Usage:
    python scripts/init_db.py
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
