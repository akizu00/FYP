"""
==========================================================
intent.py - Natural Language Intent Parser (GPT-4o)
==========================================================

LIFECYCLE STAGE : Runtime (called for every user query)
CALLED BY       : src/navigate.py → parse_intent()
DEPENDS ON      : OpenAI API (GPT-4o model), OPENAI_API_KEY in .env,
                  src/db.py (for canonicalize function)

DESCRIPTION:
    This module is the "brain" that understands what the user is asking for.
    It takes a natural language query like "bring me from hall 2 to nearest
    canteen at north spine" and extracts structured data from it using
    OpenAI's GPT-4o language model.

    The extracted intent is a JSON object containing:
      - starting_point: Where the user wants to start (e.g., "Hall 2")
      - destination: Where they want to go (if specified directly)
      - search_area: The area to search for amenities (e.g., "North Spine")
      - target.amenity: What type of place to find (e.g., "restaurant")
      - constraints.max_distance_m: Maximum search radius in meters
      - confidence: How confident the model is in its interpretation
      - notes: Any additional context or caveats

    After GPT-4o extracts the raw intent, this module normalizes the
    place names (converting aliases) and cleans up the amenity values.

INPUTS:
    - A natural language query string from the user

OUTPUTS:
    - A structured dictionary with parsed navigation intent

KEY FUNCTIONS:
    - parse_intent(query) : Sends query to GPT-4o, returns structured intent dict
==========================================================
"""
import json
import os
from typing import Any, Dict

from openai import OpenAI

from .db import canonicalize

# ── System prompt sent to GPT-4o ──
# This tells the AI model exactly what JSON format to return and how to
# interpret different types of navigation queries
SYSTEM_PROMPT = (
    "extract navigation intent on NTU campus.\n"
    "Return only in valid JSON.\n\n"
    "{\n"
    '  "action": "navigate",\n'
    '  "starting_point": "",\n'
    '  "destination": "",\n'
    '  "search_area": "",\n'
    '  "target": { "amenity": "" },\n'
    '  "constraints": { "max_distance_m": 2500 },\n'
    '  "confidence": "high|medium|low",\n'
    '  "notes": ""\n'
    "}\n\n"
    "Prompt Rules:\n"
    "- 'from X to Y' => destination=Y\n"
    "- 'nearest <thing> at <place>' => search_area=<place>, target.amenity=<thing>\n"
    "- target.amenity should be an OSM-like amenity value if possible "
    "(cafe, restaurant, toilets, parking, etc.)\n"
    "- If no search_area, leave it empty\n"
)


def parse_intent(query: str) -> Dict[str, Any]:
    """Send the user's natural language query to GPT-4o and extract a structured
    navigation intent. Returns a dictionary with starting_point, destination,
    search_area, target amenity, constraints, and confidence level."""
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not set in .env")

    # Call GPT-4o with temperature=0 for deterministic (consistent) responses
    client = OpenAI(api_key=api_key)
    resp = client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f'Query: "{query}"'},
        ],
        temperature=0,  # No randomness — same query gives same result
    )

    # Extract the JSON response from GPT-4o
    content = resp.choices[0].message.content.strip()
    # Sometimes GPT wraps the JSON in markdown code blocks — strip those
    if content.startswith("```"):
        content = "\n".join(content.splitlines()[1:-1])

    data = json.loads(content)

    # ── Post-processing: normalize place names using our alias mappings ──
    # This converts abbreviations like "ns" → "North Spine"
    data["starting_point"] = canonicalize(data.get("starting_point", ""))
    data["destination"] = canonicalize(data.get("destination", ""))
    data["search_area"] = canonicalize(data.get("search_area", ""))

    # Normalize amenity value to lowercase
    tgt = data.get("target") or {}
    tgt["amenity"] = (tgt.get("amenity") or "").strip().lower()
    data["target"] = tgt

    # Ensure max_distance_m is a valid integer (default: 2500 meters)
    cons = data.get("constraints") or {}
    try:
        cons["max_distance_m"] = int(cons.get("max_distance_m", 2500))
    except Exception:
        cons["max_distance_m"] = 2500
    data["constraints"] = cons

    return data
