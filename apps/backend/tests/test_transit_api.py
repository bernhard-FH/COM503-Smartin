import httpx
from fastapi.testclient import TestClient

from app.api.deps import get_departure_service, get_stop_search
from app.main import create_app
from app.services.departures import DepartureService
from app.services.stop_search import StopSearchService
from tests.test_departures import PAYLOAD

# TESTDATEN, keine Live-Auskunft.
CSV = (
    "DIVA;PlatformText;Municipality;MunicipalityID;Longitude;Latitude\r\n"
    "60201510;Währinger Straße-Volksoper;Wien;49000001;16.34;48.22\r\n"
)


class FakeProvider:
    def __init__(self, error=None):
        self.error = error

    async def get_monitor(self, rbl):
        return PAYLOAD

    async def get_monitor_by_diva(self, diva):
        if self.error:
            raise self.error
        return PAYLOAD


def make_client(tmp_path, provider):
    csv_path = tmp_path / "stops.csv"
    csv_path.write_text(CSV, encoding="utf-8")
    app = create_app()
    app.dependency_overrides[get_stop_search] = lambda: StopSearchService(csv_path)
    app.dependency_overrides[get_departure_service] = lambda: DepartureService(provider)
    return TestClient(app)


def test_stops_endpoint(tmp_path):
    client = make_client(tmp_path, FakeProvider())
    response = client.get("/api/v1/stops", params={"query": "volksoper"})
    assert response.status_code == 200
    assert response.json() == [
        {"provider": "wienerlinien", "provider_id": "60201510",
         "name": "Währinger Straße-Volksoper"}
    ]
    assert client.get("/api/v1/stops", params={"query": "v"}).status_code == 422


def test_departures_endpoint(tmp_path):
    client = make_client(tmp_path, FakeProvider())
    response = client.get("/api/v1/departures", params={"diva": "60201510"})
    assert response.status_code == 200
    body = response.json()
    assert [d["predicted"] is None for d in body] == [True, False]
    assert body[0]["source"] == "wienerlinien"


def test_departures_unknown_stop_and_invalid_diva(tmp_path):
    client = make_client(tmp_path, FakeProvider())
    assert client.get("/api/v1/departures", params={"diva": "1"}).status_code == 404
    assert client.get("/api/v1/departures", params={"diva": "abc"}).status_code == 422


def test_departures_provider_outage_is_502(tmp_path):
    client = make_client(tmp_path, FakeProvider(httpx.ConnectError("down")))
    response = client.get("/api/v1/departures", params={"diva": "60201510"})
    assert response.status_code == 502
    assert "Wiener Linien" in response.json()["detail"]


def test_nearby_stops_endpoint(tmp_path):
    client = make_client(tmp_path, FakeProvider())
    url = "/api/v1/stops/nearby"
    here = client.post(url, json={"latitude": 48.221, "longitude": 16.34, "accuracy": 20})
    assert here.status_code == 200
    (stop,) = here.json()
    assert stop["name"] == "Währinger Straße-Volksoper"
    assert stop["distance_m"] == 111
    # Außerhalb des Umkreises: leere Liste statt einer weit entfernten Haltestelle.
    assert client.post(url, json={"latitude": 47.07, "longitude": 15.44}).json() == []
    assert client.post(url, json={"latitude": 91, "longitude": 16.34}).status_code == 422
