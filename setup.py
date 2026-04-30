"""
==========================================================
setup.py - Automated First-Time Project Setup
==========================================================

LIFECYCLE STAGE : Setup (ONE-TIME — run this once on a fresh machine)
CALLED BY       : The developer, manually via `python setup.py`
DEPENDS ON      : Python 3.8+, Docker Desktop (must be installed),
                  Internet connection (to download OSM data & Docker images)

DESCRIPTION:
    This is the master setup script that prepares everything you need
    to run the NTU Semantic Navigation system. Think of it as the
    "installer" — you run it once, and it sets up all the services
    and data the application needs.

    It does the following, in order:
      1. Checks that Python and Docker are installed and running
      2. Creates a Python virtual environment and installs packages
      3. Asks you for your OpenAI API key and saves it to a .env file
      4. Starts a MongoDB database inside a Docker container
      5. Downloads map data for Singapore, extracts the NTU campus area,
         and starts an OSRM pedestrian routing server in Docker
      6. Downloads all NTU campus points-of-interest (POIs) from
         OpenStreetMap and runs the data pipeline to import them
         into MongoDB (convert -> deduplicate -> import -> index -> categorize)
      7. Verifies that everything is working correctly

    After this script finishes successfully, you can run the app with:
        python run.py

INPUTS:
    - User input (OpenAI API key, optional MongoDB/OSRM URLs)
    - Internet: downloads OSM data from Geofabrik and Overpass API

OUTPUTS:
    - .venv/              — Python virtual environment with all dependencies
    - .env                — Environment config file with API keys and URLs
    - osrm-data/          — Processed OSRM routing files for NTU campus
    - data/               — Raw and processed POI data files
    - Docker containers   — "mongodb-fyp" (database) and "osrm-fyp" (routing)
    - MongoDB database    — "osm_db.pois" collection with indexed POI data

KEY FUNCTIONS:
    - check_prerequisites()       : Verifies Python 3.8+ and Docker are available
    - setup_venv()                : Creates virtual environment and installs pip packages
    - setup_env()                 : Prompts for OpenAI API key and writes .env config
    - start_docker_desktop()      : Launches Docker Desktop and waits for it to be ready
    - start_mongodb()             : Creates/starts MongoDB Docker container on port 27017
    - setup_osrm()                : Downloads Singapore OSM data, extracts NTU area,
                                    processes routing files, starts OSRM on port 5000
    - download_and_import_pois()  : Downloads NTU POIs and runs the full data pipeline
    - verify()                    : Tests that all components work end-to-end
    - main()                      : Orchestrates all the above steps in order
==========================================================
"""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

# ── Project directory paths ──
ROOT = Path(__file__).resolve().parent       # The root folder of this project
VENV_DIR = ROOT / ".venv"                    # Python virtual environment directory
ENV_FILE = ROOT / ".env"                     # Environment config file (API keys, URLs)
DATA_DIR = ROOT / "data"                     # Where raw and processed POI data is stored
OSRM_DIR = ROOT / "osrm-data"               # Where OSRM routing files are stored

# NTU campus bounding box (longitude_min, latitude_min, longitude_max, latitude_max)
# This defines the rectangular area of the NTU campus on the map
NTU_BBOX = "103.675,1.335,103.720,1.360"

# ── Platform-specific paths for virtual environment executables ──
IS_WINDOWS = sys.platform == "win32"
# On Windows, Python lives in .venv/Scripts/; on Mac/Linux, it's in .venv/bin/
PYTHON = str(VENV_DIR / ("Scripts" if IS_WINDOWS else "bin") / "python")
PIP = str(VENV_DIR / ("Scripts" if IS_WINDOWS else "bin") / "pip")


def run(cmd, **kwargs):
    """Run a shell command and return True if it succeeded, False otherwise."""
    print(f"  $ {cmd}")
    result = subprocess.run(cmd, shell=True, **kwargs)
    if result.returncode != 0:
        print(f"  [FAILED] exit code {result.returncode}")
        return False
    return True


def step(msg):
    """Print a formatted section header to visually separate setup stages."""
    print(f"\n{'='*60}")
    print(f"  {msg}")
    print(f"{'='*60}\n")


def find_docker_desktop():
    """Try to find the Docker Desktop executable."""
    if IS_WINDOWS:
        candidates = [
            os.path.expandvars(r"%ProgramFiles%\Docker\Docker\Docker Desktop.exe"),
            os.path.expandvars(r"%ProgramFiles(x86)%\Docker\Docker\Docker Desktop.exe"),
            os.path.expandvars(r"%LOCALAPPDATA%\Docker\Docker Desktop.exe"),
        ]
    elif sys.platform == "darwin":
        candidates = ["/Applications/Docker.app/Contents/MacOS/Docker"]
    else:
        candidates = ["/usr/bin/dockerd"]

    for path in candidates:
        if os.path.isfile(path):
            return path
    return None


def start_docker_desktop():
    """Attempt to launch Docker Desktop and wait for it to be ready."""
    exe = find_docker_desktop()
    if not exe:
        return False

    print(f"  Launching Docker Desktop...")
    if IS_WINDOWS:
        subprocess.Popen([exe], creationflags=subprocess.DETACHED_PROCESS)
    elif sys.platform == "darwin":
        subprocess.Popen(["open", "-a", "Docker"])
    else:
        subprocess.Popen([exe], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    print("  Waiting for Docker to be ready (this may take up to 60 seconds)...", end="", flush=True)
    for _ in range(60):
        time.sleep(2)
        check = subprocess.run("docker info", shell=True, capture_output=True)
        if check.returncode == 0:
            print(" ready.")
            return True
        print(".", end="", flush=True)

    print("\n  [ERROR] Docker Desktop did not start in time.")
    return False


def check_prerequisites():
    step("Checking prerequisites")

    # Python
    print(f"  Python: {sys.version.split()[0]}")

    # Docker - check if installed
    docker_check = subprocess.run("docker --version", shell=True, capture_output=True)
    if docker_check.returncode != 0:
        print("  [ERROR] Docker is not installed.")
        if IS_WINDOWS:
            print("  Download Docker Desktop from: https://docs.docker.com/desktop/install/windows-install/")
        elif sys.platform == "darwin":
            print("  Download Docker Desktop from: https://docs.docker.com/desktop/install/mac-install/")
        else:
            print("  Install Docker: https://docs.docker.com/engine/install/")
        print("  Install Docker, restart your machine, then run this script again.")
        sys.exit(1)

    # Docker - check if running
    result = subprocess.run("docker info", shell=True, capture_output=True)
    if result.returncode != 0:
        print("  Docker is installed but not running.")
        if start_docker_desktop():
            print("  Docker: running")
        else:
            print("  [ERROR] Could not start Docker Desktop automatically.")
            print("  Please start Docker Desktop manually and run this script again.")
            sys.exit(1)
    else:
        print("  Docker: running")


def setup_venv():
    step("Setting up virtual environment")

    if VENV_DIR.exists():
        print("  Virtual environment already exists, skipping creation.")
    else:
        if not run(f'"{sys.executable}" -m venv "{VENV_DIR}"'):
            print("  [ERROR] Failed to create virtual environment.")
            sys.exit(1)

    print("  Installing dependencies...")
    if not run(f'"{PIP}" install -r "{ROOT / "requirements.txt"}"'):
        print("  [ERROR] Failed to install dependencies.")
        sys.exit(1)
    print("  Dependencies installed.")


def setup_env():
    step("Configuring environment")

    if ENV_FILE.exists():
        print(f"  .env file already exists at {ENV_FILE}")
        response = input("  Overwrite? (y/N): ").strip().lower()
        if response != "y":
            print("  Keeping existing .env file.")
            return

    print()
    print("  You need an OpenAI API key to use this application.")
    print("  Get one at: https://platform.openai.com/api-keys")
    print()
    api_key = input("  Enter your OpenAI API key: ").strip()

    if not api_key:
        print("  [WARNING] No API key entered. You can set it later in .env")
        api_key = "your-openai-api-key"

    mongo_uri = input("  MongoDB URI [mongodb://127.0.0.1:27017]: ").strip()
    if not mongo_uri:
        mongo_uri = "mongodb://127.0.0.1:27017"

    osrm_url = input("  OSRM URL [http://localhost:5000]: ").strip()
    if not osrm_url:
        osrm_url = "http://localhost:5000"

    env_content = (
        f"OPENAI_API_KEY={api_key}\n"
        f"MONGO_URI={mongo_uri}\n"
        f"MONGO_DB=osm_db\n"
        f"MONGO_COL=pois\n"
        f"OSRM_URL={osrm_url}\n"
    )

    ENV_FILE.write_text(env_content, encoding="utf-8")
    print(f"\n  Saved .env to {ENV_FILE}")


def start_mongodb():
    step("Starting MongoDB (Docker)")

    result = subprocess.run(
        'docker ps --filter "name=mongodb-fyp" --format "{{.Names}}"',
        shell=True, capture_output=True, text=True,
    )
    if "mongodb-fyp" in result.stdout:
        print("  MongoDB container already running.")
        return

    # Check if stopped container exists
    result = subprocess.run(
        'docker ps -a --filter "name=mongodb-fyp" --format "{{.Names}}"',
        shell=True, capture_output=True, text=True,
    )
    if "mongodb-fyp" in result.stdout:
        print("  Starting existing MongoDB container...")
        run("docker start mongodb-fyp")
    else:
        print("  Creating and starting MongoDB container...")
        run("docker run -d --name mongodb-fyp -p 27017:27017 -v mongodb-fyp-data:/data/db mongo:7")

    # Wait for MongoDB to be ready
    print("  Waiting for MongoDB to be ready...", end="", flush=True)
    for _ in range(30):
        check = subprocess.run(
            f'"{PYTHON}" -c "from pymongo import MongoClient; MongoClient(\'mongodb://127.0.0.1:27017\', serverSelectionTimeoutMS=2000).admin.command(\'ping\')"',
            shell=True, capture_output=True,
        )
        if check.returncode == 0:
            print(" ready.")
            return
        time.sleep(1)
        print(".", end="", flush=True)

    print("\n  [ERROR] MongoDB did not become ready in time.")
    sys.exit(1)


def setup_osrm():
    step("Setting up OSRM routing server (Docker)")

    OSRM_DIR.mkdir(exist_ok=True)
    pbf_file = OSRM_DIR / "ntu-campus.osm.pbf"
    osrm_file = OSRM_DIR / "ntu-campus.osrm"

    # Download and extract NTU data if not already done
    if not osrm_file.exists():
        if not pbf_file.exists():
            full_pbf = OSRM_DIR / "singapore-latest.osm.pbf"

            if not full_pbf.exists():
                print("  Downloading Singapore OSM data (this may take a few minutes)...")
                run(f'curl -L -o "{full_pbf}" https://download.geofabrik.de/asia/malaysia-singapore-brunei-latest.osm.pbf')

            print("  Extracting NTU campus area...")
            bbox = NTU_BBOX.split(",")
            run(
                f'docker run --rm -v "{OSRM_DIR}:/data" wiktorn/overpass-api '
                f'osmium extract -b {NTU_BBOX} /data/singapore-latest.osm.pbf '
                f'-o /data/ntu-campus.osm.pbf --overwrite',
                env={**os.environ, "MSYS_NO_PATHCONV": "1"},
            )

        print("  Processing OSRM data (extract, partition, customize)...")
        env = {**os.environ, "MSYS_NO_PATHCONV": "1"}
        run(
            f'docker run --rm -t -v "{OSRM_DIR}:/data" '
            f'ghcr.io/project-osrm/osrm-backend osrm-extract -p /opt/foot.lua /data/ntu-campus.osm.pbf',
            env=env,
        )
        run(
            f'docker run --rm -t -v "{OSRM_DIR}:/data" '
            f'ghcr.io/project-osrm/osrm-backend osrm-partition /data/ntu-campus.osrm',
            env=env,
        )
        run(
            f'docker run --rm -t -v "{OSRM_DIR}:/data" '
            f'ghcr.io/project-osrm/osrm-backend osrm-customize /data/ntu-campus.osrm',
            env=env,
        )
    else:
        print("  OSRM data already processed.")

    # Start OSRM container
    result = subprocess.run(
        'docker ps --filter "name=osrm-fyp" --format "{{.Names}}"',
        shell=True, capture_output=True, text=True,
    )
    if "osrm-fyp" in result.stdout:
        print("  OSRM container already running.")
        return

    result = subprocess.run(
        'docker ps -a --filter "name=osrm-fyp" --format "{{.Names}}"',
        shell=True, capture_output=True, text=True,
    )
    if "osrm-fyp" in result.stdout:
        print("  Starting existing OSRM container...")
        run("docker start osrm-fyp")
    else:
        print("  Creating and starting OSRM container...")
        run(
            f'docker run -d --name osrm-fyp -p 5000:5000 -v "{OSRM_DIR}:/data" '
            f'ghcr.io/project-osrm/osrm-backend osrm-routed --algorithm mld /data/ntu-campus.osrm',
            env={**os.environ, "MSYS_NO_PATHCONV": "1"},
        )

    time.sleep(2)
    print("  OSRM server started on port 5000.")


def download_and_import_pois():
    step("Downloading and importing NTU POI data")

    DATA_DIR.mkdir(exist_ok=True)
    raw_file = DATA_DIR / "osm_raw.json"
    geojson_file = DATA_DIR / "osm.geojson"
    jsonl_file = DATA_DIR / "osm.jsonl"
    deduped_file = DATA_DIR / "osm_deduped.jsonl"

    # Check if DB already has data
    check = subprocess.run(
        f'"{PYTHON}" -c "from pymongo import MongoClient; c=MongoClient(\'mongodb://127.0.0.1:27017\'); print(c.osm_db.pois.estimated_document_count())"',
        shell=True, capture_output=True, text=True,
    )
    if check.returncode == 0:
        count = check.stdout.strip()
        if count.isdigit() and int(count) > 0:
            print(f"  Database already has {count} documents.")
            response = input("  Re-import data? (y/N): ").strip().lower()
            if response != "y":
                print("  Skipping data import.")
                return

    # Download POI data from Overpass API (OpenStreetMap's query service)
    # The query asks for ALL nodes, ways, and relations within the NTU bounding box
    if not raw_file.exists():
        print("  Downloading NTU campus data from Overpass API...")
        bbox = NTU_BBOX.split(",")
        run(
            f'"{PYTHON}" -c "'
            f"import requests, json; "
            f"query = '[out:json][timeout:60];("
            f"node({bbox[1]},{bbox[0]},{bbox[3]},{bbox[2]});"
            f"way({bbox[1]},{bbox[0]},{bbox[3]},{bbox[2]});"
            f"relation({bbox[1]},{bbox[0]},{bbox[3]},{bbox[2]});"
            f");out body;>;out skel qt;'; "
            f"r = requests.post('https://overpass-api.de/api/interpreter', data={{'data': query}}, timeout=120); "
            f"r.raise_for_status(); "
            f"d = r.json(); "
            f'open(r\'{raw_file}\', \'w\', encoding=\'utf-8\').write(json.dumps(d, ensure_ascii=False)); '
            f"print(f'Downloaded {{len(d.get(\"elements\", []))}} elements')"
            f'"'
        )
    else:
        print("  Raw OSM data already downloaded.")

    # Run the 6-step data pipeline: each script transforms the data further
    # Raw OSM JSON → GeoJSON → JSONL → Deduplicated JSONL → MongoDB → Indexed → Categorized
    print("  Converting OSM -> GeoJSON...")
    run(f'"{PYTHON}" scripts/convert_to_geojson.py "{raw_file}" "{geojson_file}"')

    print("  Converting GeoJSON -> JSONL...")
    run(f'"{PYTHON}" scripts/convert_jsonl.py "{geojson_file}" "{jsonl_file}"')

    print("  Deduplicating JSONL...")
    run(f'"{PYTHON}" scripts/dedup_jsonl.py "{jsonl_file}" "{deduped_file}"')

    print("  Importing into MongoDB...")
    run(f'"{PYTHON}" scripts/import_pois.py "{deduped_file}"')

    print("  Creating geospatial index...")
    run(f'"{PYTHON}" scripts/init_db.py')

    print("  Categorizing amenities...")
    run(f'"{PYTHON}" scripts/categorize.py')

    print("  Data pipeline complete.")


def verify():
    step("Verifying installation")

    print("  Checking module imports...", end=" ")
    result = subprocess.run(
        f'"{PYTHON}" -c "from src.navigate import main; print(\'OK\')"',
        shell=True, capture_output=True, text=True,
    )
    if "OK" in result.stdout:
        print("OK")
    else:
        print("FAILED")
        print(f"  {result.stderr}")
        return False

    print("  Checking MongoDB connection...", end=" ")
    result = subprocess.run(
        f'"{PYTHON}" -c "from src.db import MongoPOI; db=MongoPOI(); print(db.col.estimated_document_count())"',
        shell=True, capture_output=True, text=True,
    )
    if result.returncode == 0:
        print(f"OK ({result.stdout.strip()} documents)")
    else:
        print("FAILED")
        return False

    print("  Checking OSRM server...", end=" ")
    result = subprocess.run(
        f'"{PYTHON}" -c "import requests; r=requests.get(\'http://localhost:5000/route/v1/foot/103.68,1.34;103.68,1.35\', timeout=5); print(r.json().get(\'code\', \'FAIL\'))"',
        shell=True, capture_output=True, text=True,
    )
    if "Ok" in result.stdout:
        print("OK")
    else:
        print("FAILED")
        return False

    return True


def main():
    print()
    print("  NTU Semantic Navigation - Setup")
    print("  ================================")
    print()

    check_prerequisites()
    setup_venv()
    setup_env()
    start_mongodb()
    setup_osrm()
    download_and_import_pois()

    if verify():
        step("Setup complete!")
        venv_activate = ".venv\\Scripts\\activate" if IS_WINDOWS else "source .venv/bin/activate"
        print(f"  To run the application:")
        print()
        print(f"    {venv_activate}")
        print(f"    python run.py")
        print()
        print(f"  To restart services after a reboot:")
        print()
        print(f"    docker start mongodb-fyp osrm-fyp")
        print()
    else:
        step("Setup completed with errors")
        print("  Some checks failed. Review the output above for details.")


if __name__ == "__main__":
    main()
