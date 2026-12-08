"""Location tools for the guide agent (Azure Maps Search, Entra auth, no keys).

The chat app prepends the user's position (with their consent) to the user message:

    <location>{"lat": -33.8688, "lon": 151.2093, "accuracy_m": 35}</location>

The middleware strips the block (coordinates never reach the model) and keeps the position in a request-scoped
context variable that the tools read. Coordinates are never logged or returned verbatim to the model.
Env: AZURE_MAPS_CLIENT_ID (platform output `mapsClientId`, the Maps account's unique client id).
"""

from __future__ import annotations

import asyncio
import contextvars
import json
import logging
import math
import os
import re
from typing import Annotated, Any
from urllib.parse import quote

import httpx
from agent_framework import AgentContext, AgentMiddleware, tool
from azure.identity import DefaultAzureCredential

MAPS = "https://atlas.microsoft.com"
SCOPE = "https://atlas.microsoft.com/.default"
MAX_RADIUS = 50_000
DEFAULT_RADIUS = 2_000
MAX_RESULTS = 10

logger = logging.getLogger(__name__)
# Replaces the stripped block so the model knows a position is available to the tools.
LOCATION_HINT = "[The user has shared their current location. Use search_places or where_am_i; do not ask for it.]"

_LOCATION_BLOCK = re.compile(r"<location>(.*?)</location>\s*", re.DOTALL)
_location: contextvars.ContextVar[dict[str, float] | None] = contextvars.ContextVar("guide_location", default=None)
_credential: DefaultAzureCredential | None = None


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        return None
    return float(value)


def parse_location(text: str) -> tuple[str, dict[str, float] | None]:
    """Return (text without location blocks, validated position or None)."""
    position: dict[str, float] | None = None
    for raw in _LOCATION_BLOCK.findall(text):
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if not isinstance(data, dict):
            continue
        lat, lon = _number(data.get("lat")), _number(data.get("lon"))
        if lat is None or lon is None or not -90 <= lat <= 90 or not -180 <= lon <= 180:
            continue
        position = {"lat": round(lat, 5), "lon": round(lon, 5)}
        accuracy = _number(data.get("accuracy_m"))
        if accuracy is not None and accuracy >= 0:
            position["accuracy_m"] = round(accuracy)
    return _LOCATION_BLOCK.sub("", text).strip(), position


class LocationMiddleware(AgentMiddleware):
    async def process(self, context: AgentContext, call_next) -> None:
        position: dict[str, float] | None = None
        for message in reversed(context.messages):
            if getattr(message, "role", None) != "user":
                continue
            for content in getattr(message, "contents", []) or []:
                text = getattr(content, "text", None)
                if text and "<location>" in text:
                    content.text, found = parse_location(text)
                    position = found or position
                    if found:
                        content.text = f"{LOCATION_HINT}\n{content.text}"
            break
        logger.info("guide location block %s", "found" if position else "missing")
        _location.set(position)
        await call_next()


def _token() -> str:
    global _credential
    if _credential is None:
        _credential = DefaultAzureCredential()
    return _credential.get_token(SCOPE).token


async def _get(path: str, params: dict[str, Any]) -> dict[str, Any]:
    token = await asyncio.to_thread(_token)
    headers = {"Authorization": f"Bearer {token}", "x-ms-client-id": os.environ["AZURE_MAPS_CLIENT_ID"]}
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.get(f"{MAPS}{path}", params={"api-version": "1.0", **params}, headers=headers)
        resp.raise_for_status()
        return resp.json()


def directions_url(lat: float, lon: float) -> str:
    return f"https://www.google.com/maps/dir/?api=1&destination={quote(f'{lat},{lon}')}"


def format_place(result: dict[str, Any]) -> dict[str, Any]:
    poi = result.get("poi") or {}
    pos = result.get("position") or {}
    place: dict[str, Any] = {
        "name": poi.get("name") or (result.get("address") or {}).get("freeformAddress", ""),
        "address": (result.get("address") or {}).get("freeformAddress", ""),
        "distance_m": round(result["dist"]) if isinstance(result.get("dist"), (int, float)) else None,
        "categories": (poi.get("categories") or [])[:3],
        "phone": poi.get("phone"),
        "website": poi.get("url"),
    }
    if "lat" in pos and "lon" in pos:
        place["directions"] = directions_url(pos["lat"], pos["lon"])
    return {k: v for k, v in place.items() if v not in (None, "", [])}


def _clamp(value: int, low: int, high: int) -> int:
    return max(low, min(high, int(value)))


async def _center(near_address: str) -> tuple[dict[str, float] | None, str | None]:
    if near_address.strip():
        data = await _get("/search/address/json", {"query": near_address.strip(), "limit": 1})
        results = data.get("results") or []
        if not results:
            return None, f"Could not find the address '{near_address.strip()}'."
        pos = results[0]["position"]
        return {"lat": pos["lat"], "lon": pos["lon"]}, None
    position = _location.get()
    if position is None:
        return None, "No location shared. Ask the user to share their location or give an address or suburb."
    return position, None


@tool
async def search_places(
    query: Annotated[str, "What to find, e.g. 'restaurant', 'italian restaurant', 'pharmacy', 'ATM'."],
    near_address: Annotated[str, "Address, suburb or landmark to search around. Leave empty to use the user's shared location."] = "",
    radius_m: Annotated[int, "Search radius in metres (100-50000)."] = DEFAULT_RADIUS,
    limit: Annotated[int, "Maximum number of places (1-10)."] = 5,
) -> str:
    """Find nearby places of a given type, nearest first, with distance, address, phone, website and a directions link."""
    try:
        center, error = await _center(near_address)
        if center is None:
            return json.dumps({"error": error})
        data = await _get(
            "/search/poi/json",
            {
                "query": query,
                "lat": center["lat"],
                "lon": center["lon"],
                "radius": _clamp(radius_m, 100, MAX_RADIUS),
                "limit": _clamp(limit, 1, MAX_RESULTS),
                "sortBy": "distance",
            },
        )
    except Exception as exc:
        return json.dumps({"error": f"Place search failed ({type(exc).__name__})."})
    places = [format_place(r) for r in data.get("results", [])]
    return json.dumps({"places": places} if places else {"places": [], "note": "No places found; try a larger radius."})


@tool
async def where_am_i() -> str:
    """Describe the user's current location (address, suburb, city) from their shared position."""
    position = _location.get()
    if position is None:
        return json.dumps({"error": "No location shared. Ask the user to share their location or give an address."})
    try:
        data = await _get("/search/address/reverse/json", {"query": f"{position['lat']},{position['lon']}"})
    except Exception as exc:
        return json.dumps({"error": f"Lookup failed ({type(exc).__name__})."})
    addresses = data.get("addresses") or []
    if not addresses:
        return json.dumps({"error": "No address found for the shared location."})
    address = addresses[0].get("address", {})
    result = {
        "address": address.get("freeformAddress"),
        "locality": address.get("municipality"),
        "country": address.get("country"),
    }
    if "accuracy_m" in position:
        result["accuracy_m"] = position["accuracy_m"]
    return json.dumps({k: v for k, v in result.items() if v})


MAPS_TOOLS = [search_places, where_am_i]
