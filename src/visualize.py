"""
==========================================================
visualize.py - Interactive Map Generator (Folium)
==========================================================

LIFECYCLE STAGE : Runtime (called after a route is successfully calculated)
CALLED BY       : src/navigate.py (final step of the pipeline)
DEPENDS ON      : Folium library (pip install folium),
                  src/config.py (for ROUTES_DIR output path)

DESCRIPTION:
    This module creates interactive HTML maps showing the walking route
    between two points on the NTU campus. It uses the Folium library,
    which generates maps based on Leaflet.js (an open-source mapping library).

    Each generated map includes:
      - A base map layer (OpenStreetMap tiles showing the campus)
      - A "Start" marker pin at the starting location
      - A "Destination" marker pin at the end location
      - The walking route drawn as a blue line on the map
      - Layer controls to toggle the route on/off
      - A scale bar for distance reference

    The map is saved as a standalone HTML file that can be opened in any
    web browser — no server needed. You can zoom, pan, and click on
    markers to see tooltips.

INPUTS:
    - route_geometry: GeoJSON LineString of the walking path (from OSRM)
    - start: [longitude, latitude] of starting point
    - end: [longitude, latitude] of destination
    - filename: Name for the output HTML file

OUTPUTS:
    - An interactive HTML map file saved to output/routes/

KEY FUNCTIONS:
    - save_route_map() : Creates and saves the interactive HTML map
==========================================================
"""
from typing import Any, Dict

import folium

from .config import ROUTES_DIR


def save_route_map(route_geometry: Dict[str, Any], start, end, filename: str) -> str:
    """Create an interactive HTML map showing the walking route and save it to disk.
    Returns the file path of the saved map."""
    out_path = ROUTES_DIR / filename

    # Center the map between the start and end points
    # Note: Folium uses [latitude, longitude] order, but our data is [lon, lat]
    center = [(start[1] + end[1]) / 2.0, (start[0] + end[0]) / 2.0]
    m = folium.Map(location=center, zoom_start=16, control_scale=True)

    # Add marker pins for start and destination (converting [lon,lat] → [lat,lon])
    folium.Marker([start[1], start[0]], tooltip="Start").add_to(m)
    folium.Marker([end[1], end[0]], tooltip="Destination").add_to(m)

    # Overlay the walking route as a GeoJSON line on the map
    feature = {"type": "Feature", "geometry": route_geometry, "properties": {}}
    folium.GeoJson(feature, name="route").add_to(m)

    # Add layer control (allows toggling the route line on/off)
    folium.LayerControl().add_to(m)
    m.save(str(out_path))
    return str(out_path)
