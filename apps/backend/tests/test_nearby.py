import asyncio
import json
from datetime import UTC, datetime

import httpx
import pytest
from test_chat import (
    USER,
    FakeOrchestrator,
    FakeRunner,
    Recorder,
    ScriptedModel,
    make_client,
    tool_call,
)

from app.ai.orchestrator import ChatOrchestrator, ChatResult
from app.ai.tools import MAX_LINE_CANDIDATES, TransitTools
from app.domain.transit import Departure, Location, Stop
from app.providers.hafas import HafasProvider
from app.services.hafas_stops import HafasStopService
from app.services.stop_search import StopSearchService, distance_m

# TESTDATEN, keine Live-Auskunft. 0,001 Breitengrad entspricht rund 111 m.
NOW = datetime(2026, 12, 22, 12, 0, tzinfo=UTC)
HERE = Location(latitude=48.2, longitude=16.3, accuracy=20)
ROWS = ["DIVA;PlatformText;Municipality;MunicipalityID;Longitude;Latitude"] + [
    "3;Fern;Wien;1;16.3;48.206",
    "1;Nah;Wien;1;16.3;48.201",
    "2;Mittel;Wien;1;16.3;48.203",
    "4;Ausserhalb;Wien;1;16.3;48.3",
    "5;Ohne Koordinaten;Wien;1;;",
]


def departure(line):
    stop = Stop(provider="wienerlinien", provider_id="1", name="Test")
    return Departure(
        source="wienerlinien", fetched_at=NOW, stop=stop, line=line, towards="Ziel", planned=NOW
    )


class DeparturesByStop:
    """Fake: Linien je Haltestelle, zeichnet die geprüften Haltestellen auf."""

    def __init__(self, lines, error=None):
        self.lines, self.error, self.asked = lines, error, []

    async def get_departures_by_diva(self, diva):
        return await self.get_departures(diva)

    async def get_departures(self, stop, *_):
        self.asked.append(stop)
        if self.error:
            raise self.error
        return [departure(line) for line in self.lines.get(stop, [])]


class FakeNearbyProvider:
    def __init__(self):
        self.calls = []

    async def nearby_stops(self, latitude, longitude, distance, results):
        self.calls.append((latitude, longitude, distance, results))
        return [
            {"type": "stop", "id": "20", "name": "Weiter", "distance": 400},
            {"type": "stop", "id": "10", "name": "Näher", "distance": 90},
            {"type": "location", "id": "30", "name": "Adresse", "distance": 5},
            {"type": "stop", "id": "40", "name": "Ohne Entfernung"},
        ]


@pytest.fixture
def stops(tmp_path):
    path = tmp_path / "stops.csv"
    path.write_text("\n".join(ROWS), encoding="utf-8")
    return StopSearchService(path)


def make_tools(stops, wl=None, oebb=None, provider=None):
    return TransitTools(
        stops,
        wl or DeparturesByStop({}),
        HafasStopService(provider or FakeNearbyProvider()),
        oebb or DeparturesByStop({}),
        Recorder([]),
    )


def execute(tools, arguments, location=HERE):
    result = asyncio.run(tools.execute("find_nearby_stops", arguments, location))
    return json.loads(result.content)


def test_distance_matches_known_value():
    # Stephansplatz – Karlsplatz: rund 1 km Luftlinie
    assert 850 < distance_m(48.2085, 16.3721, 48.2000, 16.3695) < 1050


def test_nearby_is_sorted_and_limited_to_radius(stops):
    found = stops.nearby(HERE, radius_m=1500, limit=5)
    assert [s.name for s in found] == ["Nah", "Mittel", "Fern"]
    assert found[0].distance_m == 111
    assert [s.name for s in stops.nearby(HERE, 1500, 1)] == ["Nah"]


def test_missing_coordinates_do_not_break_name_search(stops):
    assert stops.search("Ohne Koordinaten")[0].provider_id == "5"


def test_tool_returns_nearest_stops_without_coordinates(stops):
    data = execute(make_tools(stops), {"source": "wienerlinien"})
    assert [s["provider_id"] for s in data["stops"]] == ["1", "2", "3"]
    assert "note" not in data
    assert "48.2" not in json.dumps(data) and "16.3" not in json.dumps(data)


def test_line_selects_nearest_stop_that_serves_it(stops):
    wl = DeparturesByStop({"1": ["40A"], "2": ["U6"], "3": ["U6"]})
    data = execute(make_tools(stops, wl=wl), {"source": "wienerlinien", "line": "u6"})
    assert [s["name"] for s in data["stops"]] == ["Mittel"]
    assert wl.asked == ["1", "2"]  # bricht beim ersten Treffer ab


def test_line_without_match_gives_note(stops):
    data = execute(make_tools(stops), {"source": "wienerlinien", "line": "U6"})
    assert data["stops"] == []
    assert "U6" in data["note"]


def test_line_checks_are_limited(tmp_path):
    path = tmp_path / "many.csv"
    rows = [f"{i};Stop {i};Wien;1;16.3;48.2{i:03d}" for i in range(1, 15)]
    path.write_text("\n".join([ROWS[0], *rows]), encoding="utf-8")
    wl = DeparturesByStop({})
    execute(make_tools(StopSearchService(path), wl=wl), {"source": "wienerlinien", "line": "U6"})
    assert len(wl.asked) == MAX_LINE_CANDIDATES


def test_oebb_nearby_rounds_coordinates_and_sorts(stops):
    provider = FakeNearbyProvider()
    precise = Location(latitude=48.2012345, longitude=16.3098765)
    data = execute(make_tools(stops, provider=provider), {"source": "oebb"}, precise)
    assert provider.calls == [(48.2012, 16.3099, 1500, 5)]
    assert [(s["provider_id"], s["distance_m"]) for s in data["stops"]] == [("10", 90), ("20", 400)]


def test_oebb_line_uses_oebb_departures(stops):
    oebb = DeparturesByStop({"20": ["S 45"]})
    data = execute(make_tools(stops, oebb=oebb), {"source": "oebb", "line": "S45"})
    assert [s["name"] for s in data["stops"]] == ["Weiter"]
    assert oebb.asked == ["10", "20"]


def test_outside_radius_gives_note(stops):
    graz = Location(latitude=47.07, longitude=15.44)
    data = execute(make_tools(stops), {"source": "wienerlinien"}, graz)
    assert data["stops"] == []
    assert "Umkreis" in data["note"]


def test_inaccurate_location_gives_note(stops):
    rough = HERE.model_copy(update={"accuracy": 2500})
    data = execute(make_tools(stops), {"source": "wienerlinien"}, rough)
    assert "2500 m" in data["note"]


def test_errors_are_reported_to_model(stops):
    tools = make_tools(stops)
    assert "keinen Standort" in execute(tools, {"source": "wienerlinien"}, None)["error"]
    assert "Ungültige" in execute(tools, {"source": "oebb", "latitude": 1})["error"]
    down = make_tools(stops, wl=DeparturesByStop({}, httpx.ConnectError("down")))
    data = execute(down, {"source": "wienerlinien", "line": "U6"})
    assert "nicht erreichbar" in data["error"]


def test_orchestrator_keeps_coordinates_from_model():
    location = Location(latitude=48.212345, longitude=16.354321)
    call = {
        "role": "assistant",
        "content": "",
        "tool_calls": [tool_call("find_nearby_stops", {"source": "wienerlinien"})],
    }
    model = ScriptedModel(call, {"role": "assistant", "content": "Fertig"})
    runner = FakeRunner()
    asyncio.run(ChatOrchestrator(model, runner).run(USER, NOW, location))
    assert runner.location == location
    assert "find_nearby_stops" in model.tool_names
    assert "Standort freigegeben" in model.calls[0][0]["content"]
    assert "48.21" not in json.dumps(model.calls) and "16.35" not in json.dumps(model.calls)


def test_tool_is_not_offered_without_location():
    model = ScriptedModel({"role": "assistant", "content": "Wo bist du?"})
    asyncio.run(ChatOrchestrator(model, FakeRunner()).run(USER, NOW))
    assert "find_nearby_stops" not in model.tool_names


def test_endpoint_passes_optional_location():
    orchestrator = FakeOrchestrator(ChatResult("Fertig"))
    client = make_client(orchestrator)
    body = {"messages": USER, "location": {"latitude": 48.2, "longitude": 16.3, "accuracy": 20}}
    assert client.post("/api/v1/chat", json=body).status_code == 200
    assert orchestrator.location == HERE
    assert client.post("/api/v1/chat", json={"messages": USER}).status_code == 200
    assert orchestrator.location is None
    body["location"]["latitude"] = 91
    assert client.post("/api/v1/chat", json=body).status_code == 422


def test_provider_sends_location_in_body_not_url(monkeypatch):
    seen = {}

    def handler(request):
        seen["url"], seen["body"] = str(request.url), json.loads(request.content)
        return httpx.Response(200, json={"locations": []})

    original = httpx.AsyncClient
    monkeypatch.setattr(
        httpx, "AsyncClient", lambda **_: original(transport=httpx.MockTransport(handler))
    )
    asyncio.run(HafasProvider("http://adapter").nearby_stops(48.2, 16.3, 1500, 5))
    assert seen["url"] == "http://adapter/nearby"
    assert seen["body"] == {"latitude": 48.2, "longitude": 16.3, "distance": 1500, "results": 5}
