import httpx


class HafasProvider:
    """Internal adapter client. Provider payload normalization belongs in services."""

    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")

    async def search_stops(self, query: str) -> list[dict]:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(f"{self.base_url}/locations", params={"query": query})
            response.raise_for_status()
            return response.json()["locations"]

    async def nearby_stops(
        self, latitude: float, longitude: float, distance: int, results: int
    ) -> list[dict]:
        """POST statt GET, damit der Standort nicht über URLs in Zugriffslogs landet."""
        body = {
            "latitude": latitude,
            "longitude": longitude,
            "distance": distance,
            "results": results,
        }
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(f"{self.base_url}/nearby", json=body)
            response.raise_for_status()
            return response.json()["locations"]

    async def search_journeys(
        self, origin: str, destination: str, departure: str | None, results: int
    ) -> dict:
        """Rohantwort des Adapters. `departure` ist ISO-8601 mit Zeitzonen-Offset."""
        params: dict[str, str | int] = {"from": origin, "to": destination, "results": results}
        if departure:
            params["departure"] = departure
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.get(f"{self.base_url}/journeys", params=params)
            response.raise_for_status()
            return response.json()

    async def get_departures(
        self, stop: str, when: str | None, duration: int, results: int
    ) -> dict:
        """Rohantwort des Adapters. `when` ist ISO-8601 mit Zeitzonen-Offset."""
        params: dict[str, str | int] = {"stop": stop, "duration": duration, "results": results}
        if when:
            params["when"] = when
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.get(f"{self.base_url}/departures", params=params)
            response.raise_for_status()
            return response.json()
