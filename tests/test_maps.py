import asyncio
import json

import shared.maps as maps


def test_parse_location_strips_and_validates():
    text, pos = maps.parse_location('<location>{"lat": -33.868812, "lon": 151.2093, "accuracy_m": 35.4}</location>\nnearest pizza?')
    assert text == "nearest pizza?"
    assert pos == {"lat": -33.86881, "lon": 151.2093, "accuracy_m": 35}


def test_parse_location_rejects_invalid():
    for bad in (
        '{"lat": 91, "lon": 0}',
        '{"lat": 0, "lon": 181}',
        '{"lat": "1", "lon": 2}',
        '{"lat": true, "lon": 2}',
        "not json",
    ):
        text, pos = maps.parse_location(f"<location>{bad}</location>hi")
        assert text == "hi" and pos is None


def test_format_place():
    place = maps.format_place(
        {
            "poi": {"name": "Pizzeria", "phone": "+61 2 0000", "categories": ["restaurant"]},
            "address": {"freeformAddress": "1 George St, Sydney"},
            "dist": 123.6,
            "position": {"lat": -33.86, "lon": 151.2},
        }
    )
    assert place["name"] == "Pizzeria" and place["distance_m"] == 124
    assert place["directions"].endswith("destination=-33.86%2C151.2")


def test_search_without_location(monkeypatch):
    maps._location.set(None)
    out = json.loads(asyncio.run(maps.search_places.func(query="restaurant")))
    assert "No location shared" in out["error"]


def test_search_uses_shared_location_and_clamps(monkeypatch):
    calls = []

    async def fake_get(path, params):
        calls.append((path, params))
        return {"results": [{"poi": {"name": "Cafe"}, "address": {"freeformAddress": "x"}, "dist": 50, "position": {"lat": 1, "lon": 2}}]}

    monkeypatch.setattr(maps, "_get", fake_get)
    maps._location.set({"lat": 10.0, "lon": 20.0})
    out = json.loads(asyncio.run(maps.search_places.func(query="cafe", radius_m=10**9, limit=99)))
    assert out["places"][0]["name"] == "Cafe"
    params = calls[0][1]
    assert (params["lat"], params["lon"], params["radius"], params["limit"]) == (10.0, 20.0, maps.MAX_RADIUS, maps.MAX_RESULTS)


def test_middleware_sets_position_and_hint():
    from types import SimpleNamespace

    content = SimpleNamespace(text='<location>{"lat": 1, "lon": 2}</location>\nrestaurants near me')
    context = SimpleNamespace(messages=[SimpleNamespace(role="user", contents=[content])])

    async def call_next():
        assert maps._location.get() == {"lat": 1.0, "lon": 2.0}

    maps._location.set(None)
    asyncio.run(maps.LocationMiddleware().process(context, call_next))
    assert content.text == f"{maps.LOCATION_HINT}\nrestaurants near me"
