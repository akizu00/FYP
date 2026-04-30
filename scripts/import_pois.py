"""
==========================================================
import_pois.py - Load POI Data into MongoDB
==========================================================

LIFECYCLE STAGE : Setup (ONE-TIME — Step 4 of the data pipeline)
CALLED BY       : setup.py → download_and_import_pois()
DEPENDS ON      : data/osm_deduped.jsonl (output from dedup_jsonl.py),
                  MongoDB server running (started by setup.py)

DESCRIPTION:
    This script reads the deduplicated JSONL file and bulk-inserts all
    the POI (Point of Interest) documents into a MongoDB collection.

    IMPORTANT: This script DROPS (deletes) the existing collection first,
    so it's a full replacement, not an update. This is intentional for
    setup — you get a clean import every time.

    Documents are inserted in batches of 5,000 for efficiency rather than
    one at a time. Each document contains the POI's geographic shape
    (geometry), its name, amenity type, and other metadata (properties).

    The MongoDB connection details (URI, database name, collection name)
    are read from the .env file.

INPUTS:
    - data/osm_deduped.jsonl  (deduplicated JSONL from previous step)
    - .env file               (MongoDB connection settings)

OUTPUTS:
    - MongoDB collection "osm_db.pois" populated with all POI documents

KEY FUNCTIONS:
    - main() : Connects to MongoDB, drops collection, bulk-inserts documents

Usage:
    python scripts/import_pois.py <file.jsonl>
    python scripts/import_pois.py   # defaults: data/osm_deduped.jsonl
==========================================================
"""

import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"

MONGO_URI = os.getenv("MONGO_URI", "mongodb://127.0.0.1:27017")
MONGO_DB = os.getenv("MONGO_DB", "osm_db")
MONGO_COL = os.getenv("MONGO_COL", "pois")


def main():
    if len(sys.argv) >= 2:
        jsonl_path = sys.argv[1]
    else:
        jsonl_path = str(DATA_DIR / "osm_deduped.jsonl")

    client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
    col = client[MONGO_DB][MONGO_COL]
    col.drop()  # WARNING: Deletes all existing data in the collection for a clean import

    # Read JSONL and insert documents in batches of 5000 for efficiency
    # (inserting one-by-one would be much slower due to network overhead)
    batch = []
    count = 0
    with open(jsonl_path, "r", encoding="utf-8") as f:
        for line in f:
            doc = json.loads(line)
            batch.append(doc)
            if len(batch) >= 5000:
                col.insert_many(batch)
                count += len(batch)
                batch = []
        if batch:  # Insert any remaining documents that didn't fill a full batch
            col.insert_many(batch)
            count += len(batch)

    print(f"Imported {count} documents into {MONGO_DB}.{MONGO_COL}")


if __name__ == "__main__":
    main()
