from typing import Protocol

from app.domain.transit import Stop

SOURCE = "oebb-hafas"
STOP_TYPES = {"stop", "station"}


class LocationProvider(Protocol):
    async def search_stops(self, query: str) -> list[dict]: ...


class HafasStopService:
    """Haltestellensuche über den ÖBB-HAFAS-Adapter.

    `provider_id` ist die HAFAS-ID der Haltestelle (z. B. `1290401` für Wien Hbf). Sie ist
    nicht mit der DIVA-Nummer der Wiener Linien identisch; Quellen werden nicht über
    gleiche Namen zusammengeführt.
    """

    def __init__(self, provider: LocationProvider) -> None:
        self._provider = provider

    async def search(self, query: str) -> list[Stop]:
        return parse_locations(await self._provider.search_stops(query))


def parse_locations(locations: list[dict]) -> list[Stop]:
    """Wandelt HAFAS-Orte in Haltestellen um; Einträge ohne ID oder Namen entfallen."""
    result: list[Stop] = []
    seen: set[str] = set()
    for location in locations:
        stop_id, name = location.get("id"), location.get("name")
        if location.get("type") not in STOP_TYPES or not stop_id or not name:
            continue
        if stop_id in seen:
            continue
        seen.add(stop_id)
        result.append(Stop(provider=SOURCE, provider_id=str(stop_id), name=name))
    return result
