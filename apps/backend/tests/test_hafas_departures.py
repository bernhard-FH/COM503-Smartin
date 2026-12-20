import asyncio
from datetime import UTC, datetime

import httpx
from fastapi.testclient import TestClient

from app.api.deps import get_hafas_departure_service
from app.main import create_app
from app.services.hafas_departures import HafasDepartureService, parse_departures

# TESTDATEN: gekürzt nach der Antwortform des ÖBB-Profils von hafas-client, keine Live-Auskunft.
TRAM = {"type": "stop", "id": "904008", "name": "Wien Hbf (Tiefgeschoß Straßenbahn)"}
UBAHN = {"type": "stop", "id": "904005", "name": "Wien Hbf (U1)"}
FETCHED = datetime(2026, 12, 20, 15, 50, tzinfo=UTC)

DELAYED = {
    "stop": TRAM,
    "when": "2026-12-20T16:52:00+01:00",
    "plannedWhen": "2026-12-20T16:51:00+01:00",
    "delay": 60,
    "prognosisType": "prognosed",
    "platform": "H",
    "plannedPlatform": "G",
    "direction": "Burggasse-Stadthalle",
    "line": {"name": "Tram 18"},
}
NO_REALTIME = {
    "stop": UBAHN,
    "when": "2026-12-20T16:52:00+01:00",  # bei fehlender Prognose nur der Plan
    "plannedWhen": "2026-12-20T16:52:00+01:00",
    "delay": None,
    "prognosisType": None,
    "plannedPlatform": "2",
    "direction": "Oberlaa",
    "line": {"name": "U1"},
}
CALCULATED = {
    **NO_REALTIME,
    "when": "2026-12-20T16:53:00+01:00",
    "plannedWhen": "2026-12-20T16:53:00+01:00",
    "prognosisType": "calculated",
}
CANCELLED = {
    **NO_REALTIME,
    "plannedWhen": "2026-12-20T16:55:00+01:00",
    "cancelled": True,
}
PAYLOAD = {
    "departures": [CANCELLED, DELAYED, CALCULATED, NO_REALTIME],
    "realtimeDataUpdatedAt": 1797781930,
}


class FakeProvider:
    def __init__(self, payload=None, error=None):
        self.payload = PAYLOAD if payload is None else payload
        self.error = error
        self.calls: list[tuple] = []

    async def get_departures(self, stop, when, duration, results):
        self.calls.append((stop, when, duration, results))
        if self.error:
            raise self.error
        return self.payload


def make_client(provider):
    app = create_app()
    app.dependency_overrides[get_hafas_departure_service] = lambda: HafasDepartureService(provider)
    return TestClient(app)


def status_error(code: int) -> httpx.HTTPStatusError:
    request = httpx.Request("GET", "http://hafas-adapter:3001/departures")
    return httpx.HTTPStatusError(
        "error", request=request, response=httpx.Response(code, request=request)
    )


def test_parse_keeps_planned_and_predicted_separate_and_sorts():
    departures = parse_departures(PAYLOAD, FETCHED)
    assert [d.line for d in departures] == ["Tram 18", "U1", "U1", "U1"]
    first = departures[0]
    assert first.source == "oebb-hafas"
    assert first.fetched_at == FETCHED
    assert first.stop.provider_id == "904008"
    assert first.planned.isoformat() == "2026-12-20T16:51:00+01:00"
    assert first.predicted.isoformat() == "2026-12-20T16:52:00+01:00"
    assert first.platform == "H"  # aktueller Steig, nicht der geplante
    assert first.towards == "Burggasse-Stadthalle"


def test_missing_or_calculated_prognosis_is_not_treated_as_on_time():
    by_planned = {d.planned.isoformat(): d for d in parse_departures(PAYLOAD, FETCHED)}
    assert by_planned["2026-12-20T16:52:00+01:00"].predicted is None
    assert by_planned["2026-12-20T16:53:00+01:00"].predicted is None  # nur "calculated"
    assert by_planned["2026-12-20T16:52:00+01:00"].platform == "2"  # Fallback geplanter Steig


def test_cancelled_departure_is_flagged():
    departures = parse_departures(PAYLOAD, FETCHED)
    assert [d.cancelled for d in departures] == [False, False, False, True]


def test_prognosed_field_is_used_when_present():
    raw = {**NO_REALTIME, "prognosedWhen": "2026-12-20T16:58:00+01:00"}
    (departure,) = parse_departures({"departures": [raw]}, FETCHED)
    assert departure.predicted.isoformat() == "2026-12-20T16:58:00+01:00"


def test_incomplete_entries_are_skipped_not_invented():
    broken = [
        {**DELAYED, "stop": {"type": "stop", "name": "Ohne ID"}},
        {**DELAYED, "line": None},
        {**DELAYED, "direction": None, "destination": None},
        {**DELAYED, "plannedWhen": None},
    ]
    assert parse_departures({"departures": broken}, FETCHED) == []


def test_towards_falls_back_to_destination_name():
    raw = {**DELAYED, "direction": None, "destination": {"name": "Simmering Bf"}}
    (departure,) = parse_departures({"departures": [raw]}, FETCHED)
    assert departure.towards == "Simmering Bf"


def test_service_interprets_naive_time_as_vienna_time():
    provider = FakeProvider()
    service = HafasDepartureService(provider)
    asyncio.run(service.get_departures("904008", datetime(2026, 12, 20, 14, 0)))
    asyncio.run(service.get_departures("904008", datetime(2026, 7, 1, 14, 0)))
    asyncio.run(service.get_departures("904008"))
    assert provider.calls[0][1] == "2026-12-20T14:00:00+01:00"
    assert provider.calls[1][1] == "2026-07-01T14:00:00+02:00"
    assert provider.calls[2][1] is None


def test_endpoint_returns_departures():
    provider = FakeProvider()
    response = make_client(provider).get(
        "/api/v1/oebb/departures", params={"stop": "8101590", "duration": 30, "results": 4}
    )
    assert response.status_code == 200
    assert len(response.json()) == 4
    assert provider.calls == [("8101590", None, 30, 4)]


def test_endpoint_empty_result_is_empty_list():
    response = make_client(FakeProvider(payload={"departures": []})).get(
        "/api/v1/oebb/departures", params={"stop": "1"}
    )
    assert response.status_code == 200
    assert response.json() == []


def test_endpoint_validates_parameters():
    client = make_client(FakeProvider())
    url = "/api/v1/oebb/departures"
    assert client.get(url).status_code == 422
    assert client.get(url, params={"stop": "abc"}).status_code == 422
    assert client.get(url, params={"stop": "1", "results": 21}).status_code == 422
    assert client.get(url, params={"stop": "1", "duration": 0}).status_code == 422
    assert client.get(url, params={"stop": "1", "duration": 241}).status_code == 422
    assert client.get(url, params={"stop": "1", "when": "x"}).status_code == 422


def test_disabled_adapter_maps_to_503():
    client = make_client(FakeProvider(error=status_error(503)))
    assert client.get("/api/v1/oebb/departures", params={"stop": "1"}).status_code == 503


def test_provider_failure_maps_to_502():
    for error in (status_error(502), httpx.ConnectError("down")):
        client = make_client(FakeProvider(error=error))
        assert client.get("/api/v1/oebb/departures", params={"stop": "1"}).status_code == 502


def test_openapi_describes_oebb_departures():
    assert "/api/v1/oebb/departures" in create_app().openapi()["paths"]
