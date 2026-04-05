from typing import Any, Dict

import folium

from .config import ROUTES_DIR


def save_route_map(route_geometry: Dict[str, Any], start, end, filename: str) -> str:
    out_path = ROUTES_DIR / filename

    center = [(start[1] + end[1]) / 2.0, (start[0] + end[0]) / 2.0]
    m = folium.Map(location=center, zoom_start=16, control_scale=True)

    folium.Marker([start[1], start[0]], tooltip="Start").add_to(m)
    folium.Marker([end[1], end[0]], tooltip="Destination").add_to(m)

    feature = {"type": "Feature", "geometry": route_geometry, "properties": {}}
    folium.GeoJson(feature, name="route").add_to(m)

    folium.LayerControl().add_to(m)
    m.save(str(out_path))
    return str(out_path)
