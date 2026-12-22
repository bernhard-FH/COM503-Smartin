import httpx


class WienerLinienProvider:
    """Client für den Echtzeit-Monitor der Wiener Linien (OGD). Liefert Rohdaten."""

    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")

    async def get_monitor(self, rbl: int) -> dict:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(f"{self.base_url}/monitor", params={"rbl": rbl})
            response.raise_for_status()
            return response.json()

    async def get_monitor_by_diva(self, diva: str) -> dict:
        """Alle Steige einer Haltestelle (DIVA-Nummer) in einer Abfrage."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(f"{self.base_url}/monitor", params={"diva": diva})
            response.raise_for_status()
            return response.json()
