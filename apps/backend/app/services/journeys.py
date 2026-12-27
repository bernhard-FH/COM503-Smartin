from datetime import UTC, datetime
from typing import Protocol

from app.domain.transit import Journey, Leg, Stop
from app.services.transfers import assess_transfers
from app.services.vienna import as_aware

SOURCE = "oebb-hafas"


class JourneyProvider(Protocol):
    async def search_journeys(
        self, origin: str, destination: str, departure: str | None, results: int
    ) -> dict: ...


class JourneyService:
    """Verbindungssuche über den ÖBB-HAFAS-Adapter.

    Start und Ziel sind HAFAS-Haltestellen-IDs (siehe `HafasStopService`). Das Sprachmodell
    erfindet keine Fahrplandaten: alle Zeiten, Linien und Steige stammen aus der Antwort.
    """

    def __init__(self, provider: JourneyProvider) -> None:
        self._provider = provider

    async def search(
        self,
        origin: str,
        destination: str,
        departure: datetime | None = None,
        results: int = 3,
    ) -> list[Journey]:
        """Naive Zeitangaben werden als `Europe/Vienna` interpretiert."""
        if departure is not None:
            departure = as_aware(departure)
        payload = await self._provider.search_journeys(
            origin, destination, departure.isoformat() if departure else None, results
        )
        return parse_journeys(payload, datetime.now(UTC))


def parse_journeys(payload: dict, fetched_at: datetime) -> list[Journey]:
    """Wandelt die Adapter-Antwort in `Journey` um.

    Verbindungen mit einem nicht abbildbaren Fahrtabschnitt (fehlende Haltestellen-ID, Name
    oder Zeit) werden ausgelassen, statt Angaben zu erfinden.
    """
    journeys: list[Journey] = []
    for raw in payload.get("journeys", []):
        legs: list[Leg] = []
        for raw_leg in raw.get("legs", []):
            leg = _parse_leg(raw_leg)
            if leg is not None:
                legs.append(leg)
            elif not raw_leg.get("walking"):
                legs = []  # Fahrt nicht abbildbar: ganze Verbindung verwerfen
                break
            # Fußwege ohne Haltestellen (z. B. zu einer Adresse) entfallen.
        if legs:
            journeys.append(
                Journey(
                    source=SOURCE,
                    fetched_at=fetched_at,
                    legs=legs,
                    transfers=assess_transfers(legs),
                )
            )
    return journeys


def _parse_leg(raw: dict) -> Leg | None:
    origin, destination = _stop(raw.get("origin")), _stop(raw.get("destination"))
    planned_dep, planned_arr = raw.get("plannedDeparture"), raw.get("plannedArrival")
    if not (origin and destination and planned_dep and planned_arr):
        return None
    line = raw.get("line") or {}
    return Leg(
        origin=origin,
        destination=destination,
        line=line.get("name"),
        towards=raw.get("direction"),
        planned_departure=planned_dep,
        predicted_departure=_predicted(raw, "Departure", "departure"),
        planned_arrival=planned_arr,
        predicted_arrival=_predicted(raw, "Arrival", "arrival"),
        departure_platform=raw.get("departurePlatform") or raw.get("plannedDeparturePlatform"),
        arrival_platform=raw.get("arrivalPlatform") or raw.get("plannedArrivalPlatform"),
        walking=bool(raw.get("walking")),
        cancelled=bool(raw.get("cancelled")),
    )


def _predicted(raw: dict, suffix: str, key: str) -> str | None:
    """Prognosezeit nur bei echter Prognose; fehlende Echtzeitdaten bedeuten nicht pünktlich.

    `calculated` (aus dem Plan errechnet) zählt nicht als Echtzeit.
    """
    if raw.get(f"prognosed{suffix}"):
        return raw[f"prognosed{suffix}"]
    if raw.get(f"{key}PrognosisType") == "prognosed":
        return raw.get(key)
    return None


def _stop(node: dict | None) -> Stop | None:
    if not node:
        return None
    stop_id = node.get("id") or (node.get("station") or {}).get("id")
    name = node.get("name")
    if not stop_id or not name:
        return None
    return Stop(provider=SOURCE, provider_id=str(stop_id), name=name)
