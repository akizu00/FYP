import json, sys

inp = sys.argv[1]
out = sys.argv[2]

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
