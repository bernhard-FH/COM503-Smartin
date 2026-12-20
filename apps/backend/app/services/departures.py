import asyncio
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Protocol

from app.domain.transit import Departure, Stop

SOURCE = "wienerlinien"
# Fair-Use der Wiener Linien: Abfrageintervall nicht unter 15 Sekunden.
MIN_REFRESH_SECONDS = 15.0


class MonitorProvider(Protocol):
    async def get_monitor(self, rbl: int) -> dict: ...

    async def get_monitor_by_diva(self, diva: str) -> dict: ...


class DepartureService:
    """Liefert Abfahrten und ruft den Provider höchstens alle 15 s je RBL/DIVA ab."""

    def __init__(
        self,
        provider: MonitorProvider,
        ttl_seconds: float = MIN_REFRESH_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._provider = provider
        # Niedrigere Werte würden die Fair-Use-Regel verletzen.
        self._ttl = max(ttl_seconds, MIN_REFRESH_SECONDS)
        self._clock = clock
        self._cache: dict[tuple[str, str], tuple[float, datetime, dict]] = {}
        self._locks: dict[tuple[str, str], asyncio.Lock] = {}

    async def get_departures(self, rbl: int) -> list[Departure]:
        """Abfahrten eines einzelnen Steigs (RBL-Nummer)."""
        return await self._get(("rbl", str(rbl)), lambda: self._provider.get_monitor(rbl))

    async def get_departures_by_diva(self, diva: str) -> list[Departure]:
        """Abfahrten aller Steige einer Haltestelle (DIVA-Nummer)."""
        return await self._get(
            ("diva", diva), lambda: self._provider.get_monitor_by_diva(diva)
        )

    async def _get(
        self, key: tuple[str, str], fetch: Callable[[], Awaitable[dict]]
    ) -> list[Departure]:
        # Gleichzeitige Anfragen desselben Schlüssels teilen sich einen Providerabruf.
        async with self._locks.setdefault(key, asyncio.Lock()):
            cached = self._cache.get(key)
            if cached is None or self._clock() - cached[0] >= self._ttl:
                payload = await fetch()
                cached = (self._clock(), datetime.now(UTC), payload)
                self._cache[key] = cached  # Fehler werden nicht zwischengespeichert
        return parse_monitor(cached[2], cached[1])


def parse_monitor(payload: dict, fetched_at: datetime) -> list[Departure]:
    """Wandelt eine Monitor-Antwort in Abfahrten um.

    Fehlendes `timeReal` bleibt None und gilt nicht als pünktlich.
    """
    result: list[Departure] = []
    for monitor in payload.get("data", {}).get("monitors", []):
        props = monitor["locationStop"]["properties"]
        stop = Stop(
            provider=SOURCE,
            provider_id=str(props["attributes"]["rbl"]),
            name=props["title"],
        )
        for line in monitor.get("lines", []):
            for dep in line.get("departures", {}).get("departure", []):
                times = dep["departureTime"]
                result.append(
                    Departure(
                        source=SOURCE,
                        fetched_at=fetched_at,
                        stop=stop,
                        line=line["name"],
                        towards=line["towards"],
                        platform=line.get("platform"),
                        planned=times["timePlanned"],
                        predicted=times.get("timeReal"),
                    )
                )
    return sorted(result, key=lambda d: d.predicted or d.planned)
