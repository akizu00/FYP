"""Remove duplicate JSONL entries by _id field.

Usage:
    python scripts/dedup_jsonl.py <input.jsonl> <output.jsonl>
    python scripts/dedup_jsonl.py   # defaults: data/osm.jsonl -> data/osm_deduped.jsonl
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

    seen = set()
    total = kept = dups = bad = 0

    with open(inp, "r", encoding="utf-8") as f_in, open(out, "w", encoding="utf-8") as f_out:
        for line in f_in:
            line = line.strip()
            if not line:
                continue
            total += 1
            try:
                obj = json.loads(line)
            except Exception:
                bad += 1
                continue

            _id = obj.get("_id")
            if _id is None:
                bad += 1
                continue

            if _id in seen:
                dups += 1
                continue

            seen.add(_id)
            f_out.write(json.dumps(obj, ensure_ascii=False) + "\n")
            kept += 1

    print(f"total={total} kept={kept} dups_removed={dups} bad={bad}")


if __name__ == "__main__":
    main()
