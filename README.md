# NTU Semantic Navigation

A natural language campus navigation system for Nanyang Technological University (NTU). Type a query like *"bring me from hall 2 to nearest canteen at north spine"* and get a walking route with an interactive map.

## How It Works

```
User query (natural language)
  -> OpenAI GPT-4o (parse intent to structured JSON)
  -> MongoDB (resolve places + find nearest amenities via geospatial queries)
  -> OSRM (calculate walking route, foot paths only)
  -> Folium (generate interactive HTML map)
```

## Project Structure

```
.
├── run.py                  # Entry point
├── setup.py                # Automated setup script
├── requirements.txt        # Python dependencies
├── .env.example            # Environment variable template
│
├── src/                    # Application code
│   ├── config.py           # Configuration and constants
│   ├── db.py               # MongoDB POI access layer
│   ├── intent.py           # LLM intent parsing (OpenAI)
│   ├── routing.py          # OSRM walking route client
│   ├── visualize.py        # Folium map generation
│   └── navigate.py         # Pipeline orchestration and CLI
│
├── scripts/                # One-time data pipeline scripts
│   ├── convert_to_geojson.py
│   ├── convert_jsonl.py
│   ├── dedup_jsonl.py
│   ├── import_pois.py
│   ├── init_db.py
│   ├── categorize.py
│   └── projection.py
│
└── output/                 # Generated at runtime (gitignored)
    ├── routes/             # Interactive HTML route maps
    └── results/            # JSON result files
```

## Prerequisites

- **Python 3.8+**
- **Docker Desktop** (for MongoDB and OSRM)
- **OpenAI API key** ([get one here](https://platform.openai.com/api-keys))

## Quick Start (Automated)

The setup script handles everything automatically:

```bash
python setup.py
```

The script will:
1. Create a Python virtual environment
2. Install all dependencies
3. Prompt you for your OpenAI API key
4. Start MongoDB via Docker
5. Download and process NTU campus map data
6. Set up the OSRM walking route server via Docker
7. Import POI data and create geospatial indexes
8. Verify the installation

Once setup is complete:

```bash
# Activate the virtual environment
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

# Run the application
python run.py
```

## Manual Setup

If you prefer to set things up step by step:

### 1. Clone and install dependencies

```bash
git clone https://github.com/akizu00/FYP.git
cd FYP
python -m venv .venv

# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
```

Edit `.env` and set your OpenAI API key:

```
OPENAI_API_KEY=sk-proj-your-key-here
MONGO_URI=mongodb://127.0.0.1:27017
MONGO_DB=osm_db
MONGO_COL=pois
OSRM_URL=http://localhost:5000
```

### 3. Start MongoDB

```bash
docker run -d --name mongodb-fyp -p 27017:27017 -v mongodb-fyp-data:/data/db mongo:7
```

### 4. Set up OSRM (walking routes)

Download Singapore map data and process it for foot routing:

```bash
mkdir osrm-data && cd osrm-data

# Download map data
curl -L -o singapore-latest.osm.pbf \
  https://download.geofabrik.de/asia/malaysia-singapore-brunei-latest.osm.pbf

# Extract NTU campus area
docker run --rm -v "$(pwd):/data" wiktorn/overpass-api \
  osmium extract -b 103.675,1.335,103.720,1.360 \
  /data/singapore-latest.osm.pbf -o /data/ntu-campus.osm.pbf --overwrite

# Build routing graph (foot profile)
docker run --rm -t -v "$(pwd):/data" ghcr.io/project-osrm/osrm-backend \
  osrm-extract -p /opt/foot.lua /data/ntu-campus.osm.pbf

docker run --rm -t -v "$(pwd):/data" ghcr.io/project-osrm/osrm-backend \
  osrm-partition /data/ntu-campus.osrm

docker run --rm -t -v "$(pwd):/data" ghcr.io/project-osrm/osrm-backend \
  osrm-customize /data/ntu-campus.osrm

cd ..

# Start routing server
docker run -d --name osrm-fyp -p 5000:5000 -v "$(pwd)/osrm-data:/data" \
  ghcr.io/project-osrm/osrm-backend osrm-routed --algorithm mld /data/ntu-campus.osrm
```

### 5. Import POI data

```bash
# Download NTU campus data from OpenStreetMap
python scripts/convert_to_geojson.py data/osm_raw.json data/osm.geojson
python scripts/convert_jsonl.py data/osm.geojson data/osm.jsonl
python scripts/dedup_jsonl.py data/osm.jsonl data/osm_deduped.jsonl
python scripts/import_pois.py data/osm_deduped.jsonl
python scripts/init_db.py
python scripts/categorize.py
```

### 6. Run

```bash
python run.py
```

## Usage

```
=== NTU Semantic Navigation ===
Examples:
  bring me from hall 2 to nearest canteen at ns
Type 'q' to quit.

> bring me from hall 2 to nearest restaurant at north spine
```

The system will:
1. Parse your query using GPT-4o
2. Resolve place names to coordinates
3. Calculate a walking route
4. Save an interactive map to `output/routes/`
5. Save the full result JSON to `output/results/`

### Example queries

- `from North Spine to Lee Wee Nam Library`
- `bring me from hall 2 to nearest canteen at ns`
- `find nearest toilet from hall 14`

### Supported place aliases

| Alias | Resolves to |
|-------|-------------|
| `ns`, `northspine` | North Spine |
| `lwn` | Lee Wee Nam Library |
| `hall4`, `hall 4` | Hall 4 |
| `hall14`, `hall 14` | Hall 14 |

### Supported amenity categories

| Category | Amenities |
|----------|-----------|
| Food | restaurant, cafe, fast_food, food_court |
| Education | library, university, school |
| Services | toilets, drinking_water, atm |
| Transport | bus_stop, parking, bicycle_parking |
| Facility | gym, sports_hall, swimming_pool, study_area, bench |
| Healthcare | hospital, clinic, doctor |

## After a Reboot

Docker containers stop when the machine restarts. Start them again with:

```bash
docker start mongodb-fyp osrm-fyp
```

Then run the app as usual:

```bash
.venv\Scripts\activate   # or: source .venv/bin/activate
python run.py
```

## Known Limitations

- **Indoor routing**: Walking routes follow outdoor footpaths. The system cannot route through building interiors (e.g. through North Spine corridor) due to disconnected indoor path data in OpenStreetMap.
- **Polygon places**: Some buildings (e.g. North Spine, Halls) are stored as Polygon geometries in OSM and may not resolve as navigation targets. Point-type POIs (e.g. "North Spine Food Court") work reliably.
- **NTU campus only**: The routing server only has NTU campus map data. Locations outside the campus boundary cannot be routed to.

## Tech Stack

- **Python 3.8+** with virtual environment
- **OpenAI GPT-4o** for natural language intent parsing
- **MongoDB 7** with 2dsphere geospatial indexing
- **OSRM** (Open Source Routing Machine) with `foot.lua` pedestrian profile
- **Folium** for interactive map visualization
- **OpenStreetMap** as the source for campus POI and routing data
