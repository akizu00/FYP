"""Import JSONL POI data into MongoDB.

Usage:
    python scripts/import_pois.py <file.jsonl>
    python scripts/import_pois.py   # defaults: data/osm_deduped.jsonl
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
    col.drop()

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
        if batch:
            col.insert_many(batch)
            count += len(batch)

    print(f"Imported {count} documents into {MONGO_DB}.{MONGO_COL}")


if __name__ == "__main__":
    main()
