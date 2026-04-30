"""
==========================================================
dedup_jsonl.py - Remove Duplicate POI Entries
==========================================================

LIFECYCLE STAGE : Setup (ONE-TIME — Step 3 of the data pipeline)
CALLED BY       : setup.py → download_and_import_pois()
DEPENDS ON      : data/osm.jsonl (output from convert_jsonl.py)

DESCRIPTION:
    This script removes duplicate entries from the JSONL file by checking
    the "_id" field of each document. Duplicates can appear because the
    same OSM element might be referenced multiple times in the raw data
    (e.g., a node that is part of multiple ways).

    It reads the JSONL file line by line, keeps track of which _id values
    it has already seen, and only writes unique entries to the output.
    It also skips malformed lines (lines that aren't valid JSON or are
    missing an _id field).

    At the end, it prints statistics showing how many entries were kept,
    how many duplicates were removed, and how many bad lines were skipped.

INPUTS:
    - data/osm.jsonl          (JSONL with potential duplicate entries)

OUTPUTS:
    - data/osm_deduped.jsonl  (JSONL with only unique entries)

KEY FUNCTIONS:
    - main() : Reads JSONL, tracks seen IDs, writes deduplicated output

Usage:
    python scripts/dedup_jsonl.py <input.jsonl> <output.jsonl>
    python scripts/dedup_jsonl.py   # defaults: data/osm.jsonl -> data/osm_deduped.jsonl
==========================================================
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"


def main():
    if len(sys.argv) >= 3:
        inp, out = sys.argv[1], sys.argv[2]
    else:
        DATA_DIR.mkdir(exist_ok=True)
        inp = str(DATA_DIR / "osm.jsonl")
        out = str(DATA_DIR / "osm_deduped.jsonl")

    seen = set()               # Set of _id values we've already written
    total = kept = dups = bad = 0  # Counters for final statistics

    with open(inp, "r", encoding="utf-8") as f_in, open(out, "w", encoding="utf-8") as f_out:
        for line in f_in:
            line = line.strip()
            if not line:
                continue
            total += 1
            try:
                obj = json.loads(line)
            except Exception:
                bad += 1  # Malformed JSON line
                continue

            _id = obj.get("_id")
            if _id is None:
                bad += 1  # Missing _id field
                continue

            if _id in seen:
                dups += 1  # Already seen this ID — skip duplicate
                continue

            seen.add(_id)  # Mark this ID as seen
            f_out.write(json.dumps(obj, ensure_ascii=False) + "\n")
            kept += 1

    print(f"total={total} kept={kept} dups_removed={dups} bad={bad}")


if __name__ == "__main__":
    main()
