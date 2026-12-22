from datetime import UTC, datetime
from typing import Protocol

from app.domain.transit import Departure, Stop
from app.services.vienna import as_aware

SOURCE = "oebb-hafas"


class DepartureProvider(Protocol):
    async def get_departures(
        self, stop: str, when: str | None, duration: int, results: int
    ) -> dict: ...


class HafasDepartureService:
    """Abfahrtstafel einer Haltestelle über den ÖBB-HAFAS-Adapter.

    `stop` ist eine HAFAS-ID (siehe `HafasStopService`). Bei Bahnhöfen kommen Abfahrten
    mehrerer Steige/Haltestellen zurück; `Departure.stop` nennt je Abfahrt die genaue
    Haltestelle. Antworten werden nicht zwischengespeichert.
    """

    def __init__(self, provider: DepartureProvider) -> None:
        self._provider = provider

    async def get_departures(
        self, stop: str, when: datetime | None = None, duration: int = 60, results: int = 10
    ) -> list[Departure]:
        """Naive Zeitangaben werden als `Europe/Vienna` interpretiert."""
        when_iso = as_aware(when).isoformat() if when else None
        payload = await self._provider.get_departures(stop, when_iso, duration, results)
        return parse_departures(payload, datetime.now(UTC))


def parse_departures(payload: dict, fetched_at: datetime) -> list[Departure]:
    """Wandelt die Adapter-Antwort in `Departure` um.

    Einträge ohne Haltestelle, Linie, Richtung oder geplante Zeit werden ausgelassen, statt
    Angaben zu erfinden. `predicted` ist nur bei echter Prognose gesetzt.
    """
    result: list[Departure] = []
    for raw in payload.get("departures", []):
        node = raw.get("stop") or {}
        stop_id, name = node.get("id") or (node.get("station") or {}).get("id"), node.get("name")
        line = (raw.get("line") or {}).get("name")
        towards = raw.get("direction") or (raw.get("destination") or {}).get("name")
        planned = raw.get("plannedWhen")
        if not (stop_id and name and line and towards and planned):
            continue
        result.append(
            Departure(
                source=SOURCE,
                fetched_at=fetched_at,
                stop=Stop(provider=SOURCE, provider_id=str(stop_id), name=name),
                line=line,
                towards=towards,
                platform=raw.get("platform") or raw.get("plannedPlatform"),
                planned=planned,
                predicted=_predicted(raw),
                cancelled=bool(raw.get("cancelled")),
            )
        )
    return sorted(result, key=lambda d: d.predicted or d.planned)


def _predicted(raw: dict) -> str | None:
    """Prognose nur bei echter Echtzeit; `when` allein ist bei fehlender Prognose der Plan.

    `calculated` (aus dem Plan errechnet) zählt nicht als Echtzeit.
    """
    if raw.get("prognosedWhen"):
        return raw["prognosedWhen"]
    if raw.get("prognosisType") == "prognosed":
        return raw.get("when")
    return None
