from datetime import datetime
from typing import Annotated, NoReturn

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.deps import get_hafas_departure_service, get_hafas_stop_service, get_journey_service
from app.domain.transit import Departure, Journey, Stop
from app.services.hafas_departures import HafasDepartureService
from app.services.hafas_stops import HafasStopService
from app.services.journeys import JourneyService

router = APIRouter(prefix="/oebb", tags=["ÖBB (HAFAS)"])

ADAPTER_ERRORS = {
    502: {"description": "ÖBB-HAFAS nicht erreichbar"},
    503: {"description": "ÖBB-Anbindung ist nicht aktiviert (`HAFAS_ENABLED`)"},
}


def raise_adapter_error(error: httpx.HTTPError) -> NoReturn:
    """Bildet Adapter-/Providerfehler auf 503 (deaktiviert) und 502 (nicht erreichbar) ab."""
    if isinstance(error, httpx.HTTPStatusError) and error.response.status_code == 503:
        raise HTTPException(
            status_code=503, detail="Die ÖBB-Anbindung ist nicht aktiviert"
        ) from error
    raise HTTPException(
        status_code=502, detail="Die ÖBB-Auskunft ist momentan nicht erreichbar"
    ) from error


@router.get("/stops", response_model=list[Stop], responses=ADAPTER_ERRORS)
async def search_oebb_stops(
    query: Annotated[str, Query(min_length=2, max_length=120)],
    service: Annotated[HafasStopService, Depends(get_hafas_stop_service)],
) -> list[Stop]:
    """Haltestellen und Bahnhöfe über ÖBB-HAFAS suchen (max. 5 Treffer).

    `provider_id` ist die HAFAS-ID, nicht die DIVA-Nummer der Wiener Linien. Mehrere Treffer
    bedeuten: beim Nutzer nach der gemeinten Haltestelle fragen.
    """
    try:
        return await service.search(query)
    except httpx.HTTPError as error:
        raise_adapter_error(error)


@router.get(
    "/journeys",
    response_model=list[Journey],
    responses={
        422: {"description": "Ungültige Parameter, z. B. Start gleich Ziel"},
        **ADAPTER_ERRORS,
    },
)
async def search_oebb_journeys(
    origin: Annotated[
        str, Query(pattern=r"^\d{1,12}$", description="HAFAS-ID der Starthaltestelle")
    ],
    destination: Annotated[
        str, Query(pattern=r"^\d{1,12}$", description="HAFAS-ID der Zielhaltestelle")
    ],
    service: Annotated[JourneyService, Depends(get_journey_service)],
    departure: Annotated[
        datetime | None,
        Query(
            description=(
                "Abfahrt ab (ISO 8601). Ohne Zeitzone gilt Europe/Vienna; ohne Angabe: jetzt."
            )
        ),
    ] = None,
    results: Annotated[int, Query(ge=1, le=5)] = 3,
) -> list[Journey]:
    """Verbindungen zwischen zwei Haltestellen über ÖBB-HAFAS.

    Start und Ziel sind `provider_id`s aus `/oebb/stops`. Geplante und prognostizierte Zeiten
    sind getrennt; `predicted_*` ist null, wenn keine Echtzeitprognose vorliegt. Das bedeutet
    nicht, dass die Verbindung pünktlich ist. `fetched_at` nennt den Abrufzeitpunkt.
    """
    if origin == destination:
        raise HTTPException(status_code=422, detail="Start und Ziel müssen verschieden sein")
    try:
        return await service.search(origin, destination, departure, results)
    except httpx.HTTPError as error:
        raise_adapter_error(error)


@router.get("/departures", response_model=list[Departure], responses=ADAPTER_ERRORS)
async def get_oebb_departures(
    stop: Annotated[str, Query(pattern=r"^\d{1,12}$", description="HAFAS-ID der Haltestelle")],
    service: Annotated[HafasDepartureService, Depends(get_hafas_departure_service)],
    when: Annotated[
        datetime | None,
        Query(
            description=(
                "Abfahrten ab (ISO 8601). Ohne Zeitzone gilt Europe/Vienna; ohne Angabe: jetzt."
            )
        ),
    ] = None,
    duration: Annotated[int, Query(ge=1, le=240, description="Zeitfenster in Minuten")] = 60,
    results: Annotated[int, Query(ge=1, le=20)] = 10,
) -> list[Departure]:
    """Abfahrten an einer Haltestelle oder einem Bahnhof über ÖBB-HAFAS, nach Zeit sortiert.

    `stop` ist eine `provider_id` aus `/oebb/stops`. Bei Bahnhöfen enthält die Liste
    Abfahrten mehrerer Steige; `stop` je Abfahrt nennt die genaue Haltestelle. `predicted` ist
    null, wenn keine Echtzeitprognose vorliegt; das bedeutet nicht, dass die Abfahrt pünktlich
    ist. `cancelled` kennzeichnet ausgefallene Fahrten. `fetched_at` nennt den Abrufzeitpunkt.
    """
    try:
        return await service.get_departures(stop, when, duration, results)
    except httpx.HTTPError as error:
        raise_adapter_error(error)
