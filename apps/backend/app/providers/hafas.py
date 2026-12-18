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
