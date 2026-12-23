import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.domain.transit import Departure, Journey, Location, NearbyStop, Stop
from app.services.departures import DepartureService
from app.services.hafas_departures import HafasDepartureService
from app.services.hafas_stops import HafasStopService
from app.services.journeys import JourneyService
from app.services.stop_search import StopSearchService
from app.services.vienna import VIENNA

MAX_DEPARTURES = 10
# Mit Linienfilter ruft ÖBB-HAFAS ein größeres Fenster ab (Maximum der Route: 20 Ergebnisse).
OEBB_FILTER_MINUTES = 120
OEBB_FILTER_RESULTS = 20

# Standortsuche: Luftlinie, danach ist eine Haltestelle nicht mehr sinnvoll "in der Nähe".
NEARBY_RADIUS_M = 1500
MAX_NEARBY_STOPS = 5
# Mit Linienfilter werden so viele nächstgelegene Haltestellen der Reihe nach geprüft.
MAX_LINE_CANDIDATES = 8
# Ab dieser Ungenauigkeit (z. B. Ortung ohne GPS am Desktop) soll das Modell nachfragen.
INACCURATE_M = 300

Source = Literal["wienerlinien", "oebb"]


class SearchStopsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=2, max_length=120)
    source: Source


class FindNearbyStopsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: Source
    line: str | None = Field(default=None, min_length=1, max_length=20)


class GetDeparturesArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    stop_id: str = Field(pattern=r"^\d{1,12}$")
    source: Source
    line: str | None = Field(default=None, min_length=1, max_length=20)


class SearchJourneysArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    origin_id: str = Field(pattern=r"^\d{1,12}$")
    destination_id: str = Field(pattern=r"^\d{1,12}$")
    departure: datetime | None = None


# Feste Liste erlaubter Werkzeuge. Alles andere wird vor der Ausführung abgelehnt.
TOOL_DEFINITIONS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "search_stops",
            "description": (
                "Sucht Haltestellen nach Namen (max. 5 Treffer). source=wienerlinien liefert "
                "DIVA-Nummern für Abfahrten der Wiener Linien, source=oebb liefert HAFAS-IDs "
                "für ÖBB-Abfahrten und Verbindungen. Bei mehreren Treffern beim Nutzer "
                "nachfragen."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Haltestellenname"},
                    "source": {"type": "string", "enum": ["wienerlinien", "oebb"]},
                },
                "required": ["query", "source"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_departures",
            "description": (
                "Aktuelle Abfahrten einer Haltestelle. stop_id und source müssen aus "
                "search_stops stammen (DIVA bei wienerlinien, HAFAS-ID bei oebb). Fragt der "
                "Nutzer nach einer bestimmten Linie, line setzen (z. B. U6, 40A, S1, REX); "
                "ohne line kommen alle Linien der Haltestelle."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "stop_id": {"type": "string"},
                    "source": {"type": "string", "enum": ["wienerlinien", "oebb"]},
                    "line": {
                        "type": "string",
                        "description": "Nur Abfahrten dieser Linie, z. B. U6 oder 40A",
                    },
                },
                "required": ["stop_id", "source"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_journeys",
            "description": (
                "Verbindungen zwischen zwei Haltestellen über ÖBB-HAFAS. origin_id und "
                "destination_id sind HAFAS-IDs aus search_stops mit source=oebb."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "origin_id": {"type": "string"},
                    "destination_id": {"type": "string"},
                    "departure": {
                        "type": "string",
                        "description": (
                            "Abfahrt ab, ISO 8601, ohne Zeitzone gilt Europe/Vienna. "
                            "Weglassen für jetzt."
                        ),
                    },
                },
                "required": ["origin_id", "destination_id"],
                "additionalProperties": False,
            },
        },
    },
]
# Nur im Angebot, wenn der Nutzer seinen Standort freigegeben hat. Die Koordinaten sind
# bewusst kein Argument: das Backend setzt sie ein, das Modell bekommt sie nicht.
NEARBY_TOOL_DEFINITION: dict = {
    "type": "function",
    "function": {
        "name": "find_nearby_stops",
        "description": (
            "Findet die nächstgelegenen Haltestellen zum freigegebenen Standort des Nutzers, "
            "nach Entfernung sortiert (distance_m = Luftlinie in Metern). source wie bei "
            "search_stops: wienerlinien für Abfahrten der Wiener Linien, oebb für "
            "Verbindungen und ÖBB-Abfahrten. Fragt der Nutzer nach einer bestimmten Linie, "
            "line setzen: dann kommt nur die nächste Haltestelle, an der diese Linie abfährt."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "source": {"type": "string", "enum": ["wienerlinien", "oebb"]},
                "line": {
                    "type": "string",
                    "description": "Nur die nächste Haltestelle dieser Linie, z. B. U6 oder 40A",
                },
            },
            "required": ["source"],
            "additionalProperties": False,
        },
    },
}
TOOL_NAMES = frozenset(
    tool["function"]["name"] for tool in [*TOOL_DEFINITIONS, NEARBY_TOOL_DEFINITION]
)


@dataclass
class ToolResult:
    """`content` geht als Werkzeugantwort an das Modell, der Rest an den Aufrufer."""

    content: str
    stops: list[Stop] = field(default_factory=list)
    departures: list[Departure] = field(default_factory=list)
    journeys: list[Journey] = field(default_factory=list)


def line_matches(line: str, wanted: str) -> bool:
    """Linienname ohne Beachtung von Groß-/Kleinschreibung und Leerzeichen.

    `U6` trifft `U6`, `S1` trifft `S 1`, und die Kategorie `RJ` trifft `RJ 131`.
    """
    wanted = "".join(wanted.split()).casefold()
    squashed = "".join(line.split()).casefold()
    category = line.split()[0].casefold() if line.split() else ""
    return wanted in (squashed, category)


def _json(data: object) -> str:
    return json.dumps(data, ensure_ascii=False)


def _error(message: str) -> ToolResult:
    return ToolResult(_json({"error": message}))


def _to_vienna(value: object) -> object:
    """Alle Zeitstempel in Wiener Zeit, sonst liest das Modell UTC-Werte als Ortszeit."""
    if isinstance(value, datetime):
        return value.astimezone(VIENNA).isoformat()
    if isinstance(value, dict):
        return {key: _to_vienna(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_to_vienna(item) for item in value]
    return value


def _dump(items: list[BaseModel]) -> list[dict]:
    return [_to_vienna(item.model_dump()) for item in items]


class TransitTools:
    """Führt die erlaubten Werkzeuge über dieselben Services aus wie die HTTP-Routen.

    Fehler (ungültige Argumente, Provider-Ausfälle) gehen als `{"error": ...}` an das Modell
    zurück, damit es dem Nutzer verständlich antwortet, statt Daten zu erfinden.
    """

    def __init__(
        self,
        wl_stops: StopSearchService,
        wl_departures: DepartureService,
        oebb_stops: HafasStopService,
        oebb_departures: HafasDepartureService,
        journeys: JourneyService,
    ) -> None:
        self._wl_stops = wl_stops
        self._wl_departures = wl_departures
        self._oebb_stops = oebb_stops
        self._oebb_departures = oebb_departures
        self._journeys = journeys

    async def execute(
        self, name: str, raw_arguments: str | dict | None, location: Location | None = None
    ) -> ToolResult:
        if name not in TOOL_NAMES:
            return _error(f"Unbekanntes Werkzeug: {name}")
        arguments = raw_arguments
        if isinstance(arguments, str):
            try:
                arguments = json.loads(arguments or "{}")
            except ValueError:
                return _error("Die Argumente sind kein gültiges JSON-Objekt")
        if arguments is None:
            arguments = {}
        if not isinstance(arguments, dict):
            return _error("Die Argumente sind kein gültiges JSON-Objekt")
        try:
            if name == "search_stops":
                return await self._search_stops(SearchStopsArgs.model_validate(arguments))
            if name == "find_nearby_stops":
                if location is None:
                    return _error("Der Nutzer hat keinen Standort freigegeben")
                return await self._find_nearby_stops(
                    FindNearbyStopsArgs.model_validate(arguments), location
                )
            if name == "get_departures":
                return await self._get_departures(GetDeparturesArgs.model_validate(arguments))
            return await self._search_journeys(SearchJourneysArgs.model_validate(arguments))
        except ValidationError as error:
            fields = ", ".join(".".join(str(p) for p in e["loc"]) or "?" for e in error.errors())
            return _error(f"Ungültige Argumente: {fields}")
        except httpx.HTTPError:
            return _error("Die Datenquelle ist momentan nicht erreichbar")

    async def _search_stops(self, args: SearchStopsArgs) -> ToolResult:
        if args.source == "wienerlinien":
            stops = self._wl_stops.search(args.query)
        else:
            stops = await self._oebb_stops.search(args.query)
        return ToolResult(_json({"stops": _dump(stops)}), stops=stops)

    async def _find_nearby_stops(
        self, args: FindNearbyStopsArgs, location: Location
    ) -> ToolResult:
        limit = MAX_LINE_CANDIDATES if args.line else MAX_NEARBY_STOPS
        stops: list[NearbyStop]
        if args.source == "wienerlinien":
            stops = self._wl_stops.nearby(location, NEARBY_RADIUS_M, limit)
        else:
            stops = await self._oebb_stops.nearby(location, NEARBY_RADIUS_M, limit)
        notes: list[str] = []
        if not stops:
            notes.append(f"Keine Haltestelle dieser Quelle im Umkreis von {NEARBY_RADIUS_M} m.")
        elif args.line:
            checked = len(stops)
            stops = await self._first_stop_with_line(stops, args.source, args.line)
            if not stops:
                notes.append(
                    f"Keine aktuellen Abfahrten der Linie {args.line} an den {checked} "
                    "nächstgelegenen Haltestellen. Das heißt nicht, dass die Linie nicht fährt."
                )
        if location.accuracy is not None and location.accuracy > INACCURATE_M:
            notes.append(
                f"Der Standort ist nur auf etwa {round(location.accuracy)} m genau. "
                "Beim Nutzer nachfragen, ob die Haltestelle passt."
            )
        data: dict = {"stops": _dump(stops)}
        if notes:
            data["note"] = " ".join(notes)
        return ToolResult(_json(data), stops=list(stops))

    async def _first_stop_with_line(
        self, stops: list[NearbyStop], source: Source, line: str
    ) -> list[NearbyStop]:
        """Nächste Haltestelle mit Abfahrten der Linie.

        Die Haltestellenliste enthält keine Linien, daher zählen die aktuellen Abfahrten.
        Nacheinander statt parallel, um die Quellen nicht unnötig zu belasten.
        """
        for stop in stops:
            if source == "wienerlinien":
                departures = await self._wl_departures.get_departures_by_diva(stop.provider_id)
            else:
                departures = await self._oebb_departures.get_departures(
                    stop.provider_id, None, OEBB_FILTER_MINUTES, OEBB_FILTER_RESULTS
                )
            if any(line_matches(departure.line, line) for departure in departures):
                return [stop]
        return []

    async def _get_departures(self, args: GetDeparturesArgs) -> ToolResult:
        if args.source == "wienerlinien":
            if self._wl_stops.get(args.stop_id) is None:
                return _error("Unbekannte Haltestelle (DIVA-Nummer)")
            departures = await self._wl_departures.get_departures_by_diva(args.stop_id)
        else:
            if args.line:  # mehr Abfahrten abrufen, damit die gesuchte Linie vorkommt
                departures = await self._oebb_departures.get_departures(
                    args.stop_id, None, OEBB_FILTER_MINUTES, OEBB_FILTER_RESULTS
                )
            else:
                departures = await self._oebb_departures.get_departures(args.stop_id)
        if args.line:
            departures = [d for d in departures if line_matches(d.line, args.line)]
        departures = departures[:MAX_DEPARTURES]
        data: dict = {"departures": _dump(departures)}
        if args.line and not departures:
            data["note"] = (
                f"Keine Abfahrten der Linie {args.line} in den abgerufenen Abfahrten dieser "
                "Haltestelle. Das heißt nicht, dass die Linie nicht fährt."
            )
        return ToolResult(_json(data), departures=departures)

    async def _search_journeys(self, args: SearchJourneysArgs) -> ToolResult:
        if args.origin_id == args.destination_id:
            return _error("Start und Ziel müssen verschieden sein")
        journeys = await self._journeys.search(args.origin_id, args.destination_id, args.departure)
        return ToolResult(_json({"journeys": _dump(journeys)}), journeys=journeys)
