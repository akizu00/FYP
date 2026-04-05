import json
import os
from typing import Any, Dict

from openai import OpenAI

from .db import canonicalize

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
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not set in .env")

    client = OpenAI(api_key=api_key)
    resp = client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f'Query: "{query}"'},
        ],
        temperature=0,
    )

    content = resp.choices[0].message.content.strip()
    if content.startswith("```"):
        content = "\n".join(content.splitlines()[1:-1])

    data = json.loads(content)

    data["starting_point"] = canonicalize(data.get("starting_point", ""))
    data["destination"] = canonicalize(data.get("destination", ""))
    data["search_area"] = canonicalize(data.get("search_area", ""))

    tgt = data.get("target") or {}
    tgt["amenity"] = (tgt.get("amenity") or "").strip().lower()
    data["target"] = tgt

    cons = data.get("constraints") or {}
    try:
        cons["max_distance_m"] = int(cons.get("max_distance_m", 2500))
    except Exception:
        cons["max_distance_m"] = 2500
    data["constraints"] = cons

    return data
