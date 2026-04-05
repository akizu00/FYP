import json
from shapely.geometry import shape, mapping
from shapely.ops import transform as shapely_transform
from pyproj import Transformer

# Load original overpass output (lat/lon)
with open("osmdata.geojson") as f:
    data = json.load(f)

# Prepare projection transformer: 4326 → 3414
to_3414 = Transformer.from_crs("EPSG:4326", "EPSG:3414", always_xy=True)

# Prepare container for projected features
projected = {
    "type": "FeatureCollection",
    "features": []
}

# Convert each geometry
for feat in data["features"]:
    geom = shape(feat["geometry"])
    projected_geom = shapely_transform(to_3414.transform, geom)

    new_feat = dict(feat)
    new_feat["geometry"] = mapping(projected_geom)
    projected["features"].append(new_feat)

# Save projected GeoJSON
with open("overpass_ntu_3414.geojson", "w") as f:
    json.dump(projected, f, indent=4)

print("Generated projected file: overpass_ntu_3414.geojson")
