import httpx
from fastapi.testclient import TestClient

from app.api.deps import get_hafas_stop_service
from app.main import create_app
from app.services.hafas_stops import HafasStopService, parse_locations

# TESTDATEN: gekürzt nach der Antwortform von hafas-client (ÖBB-Profil), keine Live-Auskunft.
LOCATIONS = [
    {"type": "stop", "id": "1290401", "name": "Wien Hbf (U)", "isMeta": True},
    {"type": "station", "id": "8100516", "name": "Wr.Neustadt Hbf"},
    {"type": "stop", "id": "1290401", "name": "Wien Hbf (U)"},  # Duplikat
    {"type": "location", "id": "99", "name": "Adresse 1"},  # keine Haltestelle
    {"type": "stop", "name": "Ohne ID"},
    {"type": "stop", "id": "5", "name": ""},
]


class FakeProvider:
    def __init__(self, locations=None, error=None):
        self.locations = LOCATIONS if locations is None else locations
        self.error = error
        self.queries: list[str] = []

    async def search_stops(self, query):
        self.queries.append(query)
        if self.error:
            raise self.error
        return self.locations


def make_client(provider):
    app = create_app()
    app.dependency_overrides[get_hafas_stop_service] = lambda: HafasStopService(provider)
    return TestClient(app)


def status_error(code: int) -> httpx.HTTPStatusError:
    request = httpx.Request("GET", "http://hafas-adapter:3001/locations")
    return httpx.HTTPStatusError(
        "error", request=request, response=httpx.Response(code, request=request)
    )


def test_parse_keeps_only_valid_unique_stops_with_provider_ids():
    stops = parse_locations(LOCATIONS)
    assert [(s.provider, s.provider_id, s.name) for s in stops] == [
        ("oebb-hafas", "1290401", "Wien Hbf (U)"),
        ("oebb-hafas", "8100516", "Wr.Neustadt Hbf"),
    ]


def test_endpoint_returns_normalized_stops():
    provider = FakeProvider()
    response = make_client(provider).get("/api/v1/oebb/stops", params={"query": "Wien Hbf"})
    assert response.status_code == 200
    assert [s["provider_id"] for s in response.json()] == ["1290401", "8100516"]
    assert provider.queries == ["Wien Hbf"]


def test_endpoint_empty_result_is_empty_list():
    response = make_client(FakeProvider(locations=[])).get(
        "/api/v1/oebb/stops", params={"query": "xyzxyz"}
    )
    assert response.status_code == 200
    assert response.json() == []


def test_endpoint_validates_query_length():
    client = make_client(FakeProvider())
    assert client.get("/api/v1/oebb/stops", params={"query": "a"}).status_code == 422
    assert client.get("/api/v1/oebb/stops").status_code == 422


def test_disabled_adapter_maps_to_503():
    client = make_client(FakeProvider(error=status_error(503)))
    response = client.get("/api/v1/oebb/stops", params={"query": "Wien"})
    assert response.status_code == 503


def test_provider_failure_maps_to_502():
    for error in (status_error(502), httpx.ConnectError("down")):
        client = make_client(FakeProvider(error=error))
        response = client.get("/api/v1/oebb/stops", params={"query": "Wien"})
        assert response.status_code == 502


def test_openapi_describes_oebb_stops():
    schema = create_app().openapi()
    assert "/api/v1/oebb/stops" in schema["paths"]
