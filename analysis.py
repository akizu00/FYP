from lxml import etree
from collections import Counter, defaultdict
import json

def analyze_osm(osm_path, out_json=None):
    node_count = 0
    tagged_node_count = 0

    # Category counters
    ways_by_type = Counter()
    relations_by_type = Counter()

    # Keep some examples (up to N per category)
    sample_tagged_nodes = []
    sample_untagged_nodes = []
    sample_ways = defaultdict(list)
    sample_relations = defaultdict(list)

    # Streaming parse
    context = etree.iterparse(osm_path, events=("end",), tag=("node","way","relation"))
    for _, elem in context:
        if elem.tag == "node":
            node_count += 1
            tags = {t.get("k"): t.get("v") for t in elem.iter("tag")}
            if tags:
                tagged_node_count += 1
                if len(sample_tagged_nodes) < 5:
                    sample_tagged_nodes.append({"id": elem.get("id"), "tags": tags})
            else:
                if len(sample_untagged_nodes) < 5:
                    sample_untagged_nodes.append({"id": elem.get("id")})

        elif elem.tag == "way":
            tags = {t.get("k"): t.get("v") for t in elem.iter("tag")}
            # classify ways
            if "highway" in tags:
                ways_by_type["highway:" + tags["highway"]] += 1
                if len(sample_ways["highway:" + tags["highway"]]) < 3:
                    sample_ways["highway:" + tags["highway"]].append({"id": elem.get("id"), "tags": tags})
            elif "building" in tags:
                ways_by_type["building:" + tags["building"]] += 1
                if len(sample_ways["building:" + tags["building"]]) < 3:
                    sample_ways["building:" + tags["building"]].append({"id": elem.get("id"), "tags": tags})
            elif "landuse" in tags:
                ways_by_type["landuse:" + tags["landuse"]] += 1
                if len(sample_ways["landuse:" + tags["landuse"]]) < 3:
                    sample_ways["landuse:" + tags["landuse"]].append({"id": elem.get("id"), "tags": tags})
            elif "railway" in tags:
                ways_by_type["railway:" + tags["railway"]] += 1
                if len(sample_ways["railway:" + tags["railway"]]) < 3:
                    sample_ways["railway:" + tags["railway"]].append({"id": elem.get("id"), "tags": tags})
            elif "waterway" in tags:
                ways_by_type["waterway:" + tags["waterway"]] += 1
                if len(sample_ways["waterway:" + tags["waterway"]]) < 3:
                    sample_ways["waterway:" + tags["waterway"]].append({"id": elem.get("id"), "tags": tags})
            else:
                ways_by_type["other"] += 1
                if len(sample_ways["other"]) < 3:
                    sample_ways["other"].append({"id": elem.get("id"), "tags": tags})

        elif elem.tag == "relation":
            tags = {t.get("k"): t.get("v") for t in elem.iter("tag")}
            if "type" in tags:
                relations_by_type[tags["type"]] += 1
                if len(sample_relations[tags["type"]]) < 3:
                    sample_relations[tags["type"]].append({"id": elem.get("id"), "tags": tags})
            else:
                relations_by_type["unknown"] += 1
                if len(sample_relations["unknown"]) < 3:
                    sample_relations["unknown"].append({"id": elem.get("id"), "tags": tags})

        # free memory
        elem.clear()
        while elem.getprevious() is not None:
            del elem.getparent()[0]
    del context

    plain_nodes = node_count - tagged_node_count

    report = {
        "nodes": {
            "total": node_count,
            "tagged": tagged_node_count,
            "untagged": plain_nodes,
            "sample_tagged": sample_tagged_nodes,
            "sample_untagged": sample_untagged_nodes
        },
        "ways": {
            "categories": dict(ways_by_type),
            "sample": dict(sample_ways)
        },
        "relations": {
            "categories": dict(relations_by_type),
            "sample": dict(sample_relations)
        }
    }

    # Print summary
    print("==== OSM Detailed Analysis ====")
    print(f"Nodes: {node_count:,} (tagged: {tagged_node_count:,}, untagged: {plain_nodes:,})")
    print("\nWays by type (top 10):")
    for k,v in list(ways_by_type.most_common(10)):
        print(f"  {k:25s} {v:,}")
    print("\nRelations by type:")
    for k,v in relations_by_type.items():
        print(f"  {k:15s} {v:,}")

    if out_json:
        with open(out_json, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        print(f"\nFull details written to {out_json}")

if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--osm", required=True, help="Path to .osm XML file")
    ap.add_argument("--out_json", help="Optional JSON output path")
    args = ap.parse_args()

    analyze_osm(args.osm, out_json=args.out_json)
