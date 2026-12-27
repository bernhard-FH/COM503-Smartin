import asyncio
from datetime import UTC, datetime

import httpx
from fastapi.testclient import TestClient

from app.api.deps import get_journey_service
from app.main import create_app
from app.services.journeys import JourneyService, parse_journeys

# TESTDATEN: gekürzt nach der Antwortform des ÖBB-Profils von hafas-client, keine Live-Auskunft.
WIEN = {"type": "stop", "id": "8101590", "name": "Wien Hbf (Bahnsteige 1-2)"}
MEIDLING = {"type": "stop", "id": "8100514", "name": "Wien Meidling"}
NEUSTADT = {"type": "stop", "id": "8100516", "name": "Wr.Neustadt Hbf"}
ADDRESS = {"type": "location", "name": "Hauptstraße 1"}  # ohne Haltestellen-ID

LEG_REALTIME = {
    "origin": WIEN,
    "destination": MEIDLING,
    "plannedDeparture": "2026-12-20T13:55:00+01:00",
    "departure": "2026-12-20T13:57:00+01:00",
    "departureDelay": 120,
    "departurePrognosisType": "prognosed",
    "plannedArrival": "2026-12-20T14:05:00+01:00",
    "arrival": "2026-12-20T14:05:00+01:00",
    "arrivalPrognosisType": "calculated",
    "plannedDeparturePlatform": "2",
    "departurePlatform": "3",
    "plannedArrivalPlatform": "6B-D",
    "line": {"name": "REX 1 (Zug-Nr. 22339)"},
    "direction": "Payerbach-Reichenau",
}
LEG_NO_REALTIME = {
    "origin": MEIDLING,
    "destination": NEUSTADT,
    "plannedDeparture": "2026-12-20T14:10:00+01:00",
    "departure": "2026-12-20T14:10:00+01:00",
    "plannedArrival": "2026-12-20T14:40:00+01:00",
    "arrival": "2026-12-20T14:40:00+01:00",
    "line": {"name": "S1"},
}
LEG_WALKING_NO_STOP = {
    "walking": True,
    "origin": ADDRESS,
    "destination": WIEN,
    "plannedDeparture": "2026-12-20T13:45:00+01:00",
    "plannedArrival": "2026-12-20T13:55:00+01:00",
}
PAYLOAD = {
    "journeys": [{"type": "journey", "legs": [LEG_WALKING_NO_STOP, LEG_REALTIME, LEG_NO_REALTIME]}],
    "realtimeDataUpdatedAt": 1797770888,
}
FETCHED = datetime(2026, 12, 20, 12, 50, tzinfo=UTC)


class FakeProvider:
    def __init__(self, payload=None, error=None):
        self.payload = PAYLOAD if payload is None else payload
        self.error = error
        self.calls: list[tuple] = []

    async def search_journeys(self, origin, destination, departure, results):
        self.calls.append((origin, destination, departure, results))
        if self.error:
            raise self.error
        return self.payload


def make_client(provider):
    app = create_app()
    app.dependency_overrides[get_journey_service] = lambda: JourneyService(provider)
    return TestClient(app)


def status_error(code: int) -> httpx.HTTPStatusError:
    request = httpx.Request("GET", "http://hafas-adapter:3001/journeys")
    return httpx.HTTPStatusError(
        "error", request=request, response=httpx.Response(code, request=request)
    )


def test_parse_maps_legs_and_keeps_planned_and_predicted_separate():
    (journey,) = parse_journeys(PAYLOAD, FETCHED)
    assert journey.source == "oebb-hafas"
    assert journey.fetched_at == FETCHED
    # Fußweg von einer Adresse ohne Haltestellen-ID entfällt.
    assert [leg.line for leg in journey.legs] == ["REX 1 (Zug-Nr. 22339)", "S1"]
    assert [leg.towards for leg in journey.legs] == ["Payerbach-Reichenau", None]
    first = journey.legs[0]
    assert first.origin.provider_id == "8101590"
    assert first.planned_departure.isoformat() == "2026-12-20T13:55:00+01:00"
    assert first.predicted_departure.isoformat() == "2026-12-20T13:57:00+01:00"
    assert first.departure_platform == "3"  # aktueller Steig, nicht der geplante "2"
    assert first.arrival_platform == "6B-D"


def test_missing_or_calculated_prognosis_is_not_treated_as_on_time():
    (journey,) = parse_journeys(PAYLOAD, FETCHED)
    assert journey.legs[0].predicted_arrival is None  # nur "calculated"
    assert journey.legs[1].predicted_departure is None  # keine Echtzeitdaten
    assert journey.legs[1].predicted_arrival is None


def test_prognosed_field_is_used_when_present():
    leg = {**LEG_NO_REALTIME, "prognosedDeparture": "2026-12-20T14:12:00+01:00"}
    (journey,) = parse_journeys({"journeys": [{"legs": [leg]}]}, FETCHED)
    assert journey.legs[0].predicted_departure.isoformat() == "2026-12-20T14:12:00+01:00"


def test_journey_with_unmappable_ride_is_dropped():
    broken = {**LEG_REALTIME, "destination": ADDRESS}
    payload = {"journeys": [{"legs": [broken]}, {"legs": [LEG_NO_REALTIME]}]}
    journeys = parse_journeys(payload, FETCHED)
    assert len(journeys) == 1
    assert journeys[0].legs[0].line == "S1"


def test_service_interprets_naive_departure_as_vienna_time():
    provider = FakeProvider()
    service = JourneyService(provider)

    asyncio.run(service.search("8101590", "8100516", datetime(2026, 12, 20, 14, 0)))
    asyncio.run(service.search("8101590", "8100516", datetime(2026, 7, 1, 14, 0)))
    asyncio.run(service.search("8101590", "8100516", datetime(2026, 7, 1, 14, 0, tzinfo=UTC)))
    assert provider.calls[0][2] == "2026-12-20T14:00:00+01:00"  # Winterzeit
    assert provider.calls[1][2] == "2026-07-01T14:00:00+02:00"  # Sommerzeit
    assert provider.calls[2][2] == "2026-07-01T14:00:00+00:00"  # explizite Zone bleibt


def test_endpoint_returns_journeys():
    provider = FakeProvider()
    response = make_client(provider).get(
        "/api/v1/oebb/journeys",
        params={"origin": "1290401", "destination": "8100516", "results": 2},
    )
    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["legs"][0]["predicted_departure"] is not None
    assert body[0]["legs"][1]["predicted_departure"] is None
    assert provider.calls == [("1290401", "8100516", None, 2)]


def test_endpoint_empty_result_is_empty_list():
    response = make_client(FakeProvider(payload={"journeys": []})).get(
        "/api/v1/oebb/journeys", params={"origin": "1", "destination": "2"}
    )
    assert response.status_code == 200
    assert response.json() == []


def test_endpoint_validates_parameters():
    client = make_client(FakeProvider())
    url = "/api/v1/oebb/journeys"
    assert client.get(url, params={"origin": "1", "destination": "1"}).status_code == 422
    assert client.get(url, params={"origin": "abc", "destination": "2"}).status_code == 422
    assert client.get(url, params={"origin": "1"}).status_code == 422
    assert (
        client.get(url, params={"origin": "1", "destination": "2", "results": 6}).status_code
        == 422
    )
    assert (
        client.get(url, params={"origin": "1", "destination": "2", "departure": "x"}).status_code
        == 422
    )


def test_disabled_adapter_maps_to_503():
    client = make_client(FakeProvider(error=status_error(503)))
    response = client.get("/api/v1/oebb/journeys", params={"origin": "1", "destination": "2"})
    assert response.status_code == 503


def test_provider_failure_maps_to_502():
    for error in (status_error(502), httpx.ConnectError("down")):
        client = make_client(FakeProvider(error=error))
        response = client.get("/api/v1/oebb/journeys", params={"origin": "1", "destination": "2"})
        assert response.status_code == 502


def test_openapi_describes_oebb_journeys():
    assert "/api/v1/oebb/journeys" in create_app().openapi()["paths"]
