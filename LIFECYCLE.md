# NTU Semantic Navigation - System Lifecycle

This document explains how all the scripts in this project connect together,
which ones you run once during setup, and which ones run every time you use the app.

---

## Quick Summary

| Phase | When | Command | What happens |
|-------|------|---------|-------------|
| **Setup** | Once (on a fresh machine) | `python setup.py` | Installs everything, downloads data, starts services |
| **Runtime** | Every time you use the app | `python run.py` | Interactive navigation queries with maps |

---

## Lifecycle Diagram

```mermaid
flowchart TD
    subgraph PHASE1["PHASE 1: ONE-TIME SETUP (python setup.py)"]
        direction TB
        A1["1. check_prerequisites()
        Verify Python 3.8+ and Docker installed"]
        A2["2. setup_venv()
        Create virtual environment
        Install pip packages"]
        A3["3. setup_env()
        Prompt for OpenAI API key
        Create .env config file"]
        A4["4. start_mongodb()
        Start MongoDB Docker container
        (port 27017)"]
        A5["5. setup_osrm()
        Download Singapore OSM data
        Extract NTU campus area
        Process routing files
        Start OSRM Docker container
        (port 5000)"]
        A6["6. download_and_import_pois()
        Download NTU POIs from Overpass API
        Run data pipeline (see below)"]
        A7["7. verify()
        Test all components work"]

        A1 --> A2 --> A3 --> A4 --> A5 --> A6 --> A7
    end

    subgraph PIPELINE["DATA PIPELINE (runs inside step 6)"]
        direction TB
        P1["convert_to_geojson.py
        Raw OSM JSON -> GeoJSON
        (rebuild geometries from node IDs)"]
        P2["convert_jsonl.py
        GeoJSON -> JSONL
        (one JSON doc per line)"]
        P3["dedup_jsonl.py
        Remove duplicate entries
        (by _id field)"]
        P4["import_pois.py
        Bulk insert into MongoDB
        (batches of 5000)"]
        P5["init_db.py
        Create 2dsphere geospatial index
        (enables fast proximity queries)"]
        P6["categorize.py
        Tag POIs with categories
        (food, education, transport, etc.)"]

        P1 --> P2 --> P3 --> P4 --> P5 --> P6
    end

    subgraph PHASE2["PHASE 2: RUNTIME (python run.py)"]
        direction TB
        R0["User types a query
        e.g., 'bring me from hall 2
        to nearest canteen at ns'"]
        R1["intent.py -> parse_intent()
        Send query to GPT-4o
        Extract structured intent JSON
        (starting_point, destination, amenity)"]
        R2["navigate.py -> execute()
        Resolve place names to coordinates
        Find nearest matching amenity
        (uses db.py for MongoDB queries)"]
        R3["routing.py -> route_osrm()
        Calculate walking route via OSRM
        Returns distance, duration, path geometry"]
        R4["visualize.py -> save_route_map()
        Generate interactive HTML map
        with start/end markers and route line"]
        R5["Save outputs:
        output/results/result_{timestamp}.json
        output/routes/route_{timestamp}.html"]
        R6["Display results and loop back
        for next query"]

        R0 --> R1 --> R2 --> R3 --> R4 --> R5 --> R6
        R6 -.->|"User enters next query"| R0
    end

    PHASE1 --> PHASE2
    A6 --> PIPELINE

    style PHASE1 fill:#e8f4e8,stroke:#2d7d2d,stroke-width:2px
    style PIPELINE fill:#fff3e0,stroke:#e65100,stroke-width:2px
    style PHASE2 fill:#e3f2fd,stroke:#1565c0,stroke-width:2px
```

---

## File Classification Table

### One-Time Setup Scripts (run once via `python setup.py`)

| File | Pipeline Step | What It Does |
|------|:---:|-------------|
| `setup.py` | orchestrator | Master setup script - runs all the steps below in order |
| `scripts/convert_to_geojson.py` | 1 | Converts raw OpenStreetMap JSON into GeoJSON format (standard geographic data format) |
| `scripts/convert_jsonl.py` | 2 | Converts GeoJSON into JSONL (one JSON document per line) for MongoDB bulk import |
| `scripts/dedup_jsonl.py` | 3 | Removes duplicate entries by checking `_id` field |
| `scripts/import_pois.py` | 4 | Loads all POI documents into the MongoDB database |
| `scripts/init_db.py` | 5 | Creates a geospatial index so MongoDB can efficiently find "nearest" locations |
| `scripts/categorize.py` | 6 | Tags each amenity POI with a human-readable category (food, education, etc.) |
| `scripts/projection.py` | (optional) | Utility to convert coordinates to Singapore's local system - NOT in main pipeline |

### Runtime Scripts (used every session via `python run.py`)

| File | Pipeline Stage | What It Does |
|------|:---:|-------------|
| `run.py` | entry point | Starts the interactive CLI application |
| `src/config.py` | configuration | Loads settings from `.env` and defines alias mappings for places and amenities |
| `src/intent.py` | Stage 1 | Sends user's natural language query to GPT-4o, returns structured intent |
| `src/db.py` | Stage 2 | Queries MongoDB to resolve place names to coordinates and find nearest amenities |
| `src/navigate.py` | Stage 2-3 | Orchestrates the full pipeline: parse -> ground -> route -> visualize |
| `src/routing.py` | Stage 3 | Calls the OSRM server to calculate the walking route between two points |
| `src/visualize.py` | Stage 4 | Generates an interactive HTML map with the route drawn on it |

---

## Key Concepts Explained

### What is a POI?
**POI** stands for **Point of Interest** — any notable location on the map like a building, restaurant, bus stop, library, or ATM.

### What is GeoJSON?
**GeoJSON** is a standard format for encoding geographic data (points, lines, polygons) in JSON. It's widely used in mapping applications.

### What is JSONL?
**JSONL** (JSON Lines) is a format where each line of the file is a separate, complete JSON object. It's useful for bulk data import because each line can be processed independently.

### What is OSM?
**OSM** stands for **OpenStreetMap** — a free, community-driven map of the world (like Google Maps but open source). This project downloads campus data from OSM.

### What is OSRM?
**OSRM** stands for **Open Source Routing Machine** — a fast routing engine that calculates shortest paths along real roads/paths. We use it with the "foot" profile for pedestrian-only routing.

### What is MongoDB?
**MongoDB** is a NoSQL database that stores data as JSON-like documents. It has built-in support for geospatial queries (finding things near a location) via its `2dsphere` index.

### What is a 2dsphere Index?
A special database index that enables geographic queries like "find the nearest restaurant to this point." Without it, the database would have to check every single document (very slow).

### What is the Overpass API?
The **Overpass API** is a query service for OpenStreetMap data. It lets you download specific map data (e.g., "all buildings and amenities within the NTU campus area").

---

## Architecture Overview

```
                        User Query (natural language)
                               |
                               v
                    +---------------------+
                    |   intent.py         |
                    |   (GPT-4o LLM)      |  <-- OpenAI API (cloud)
                    +---------------------+
                               |
                         Structured Intent (JSON)
                               |
                               v
                    +---------------------+
                    |   navigate.py       |
                    |   (orchestrator)    |
                    +---------------------+
                          |           |
              +-----------+           +-----------+
              v                                   v
    +------------------+                +------------------+
    |     db.py        |                |   routing.py     |
    |  (MongoDB POI    |                |  (OSRM walking   |
    |   queries)       |                |   routes)        |
    +------------------+                +------------------+
           |                                     |
           v                                     v
    +------------------+                +------------------+
    |   MongoDB        |                |   OSRM Server    |
    |   (Docker)       |                |   (Docker)       |
    |   port 27017     |                |   port 5000      |
    +------------------+                +------------------+
                          |           |
                          v           v
                    +---------------------+
                    |   visualize.py      |
                    |   (Folium HTML map) |
                    +---------------------+
                               |
                               v
                    +---------------------+
                    |   Output Files      |
                    |   - route_*.html    |
                    |   - result_*.json   |
                    +---------------------+
```
