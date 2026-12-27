from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.deps import get_departure_service, get_stop_search
from app.domain.transit import Departure, Location, NearbyStop, Stop
from app.services.departures import DepartureService
from app.services.stop_search import NEARBY_RADIUS_M, StopSearchService

router = APIRouter(tags=["Wiener Linien"])


@router.get("/stops", response_model=list[Stop])
def search_stops(
    query: Annotated[str, Query(min_length=2, max_length=120)],
    stops: Annotated[StopSearchService, Depends(get_stop_search)],
) -> list[Stop]:
    """Haltestellen suchen (max. 5 Treffer). `provider_id` ist die DIVA-Nummer.

    Mehrere Treffer bedeuten: beim Nutzer nach der gemeinten Haltestelle fragen.
    """
    return stops.search(query)


@router.post(
    "/stops/nearby",
    response_model=list[NearbyStop],
    responses={422: {"description": "Ungültige Koordinaten"}},
)
def nearby_stops(
    location: Location,
    stops: Annotated[StopSearchService, Depends(get_stop_search)],
) -> list[NearbyStop]:
    """Nächstgelegene Haltestellen der Wiener Linien (max. 5, bis 1500 m Luftlinie).

    Nach `distance_m` sortiert, leer außerhalb des Netzes. Wird lokal berechnet: der Standort
    geht an keinen externen Dienst und wird nicht gespeichert. POST statt GET, damit er nicht
    über die URL in Zugriffslogs landet.
    """
    return stops.nearby(location, NEARBY_RADIUS_M, limit=5)


@router.get(
    "/departures",
    response_model=list[Departure],
    responses={
        404: {"description": "Unbekannte DIVA-Nummer"},
        502: {"description": "Datenquelle (Wiener Linien) nicht erreichbar"},
    },
)
async def get_departures(
    diva: Annotated[str, Query(pattern=r"^\d{1,12}$", description="DIVA-Nummer der Haltestelle")],
    stops: Annotated[StopSearchService, Depends(get_stop_search)],
    service: Annotated[DepartureService, Depends(get_departure_service)],
) -> list[Departure]:
    """Abfahrten aller Steige einer Haltestelle, nach Zeit sortiert.

    Quelle: Wiener Linien Echtzeitdaten. `predicted` ist null, wenn keine Echtzeitprognose
    vorliegt; das bedeutet nicht, dass die Abfahrt pünktlich ist. Abrufe werden je Haltestelle
    höchstens alle 15 Sekunden an die Wiener Linien weitergegeben.
    """
    if stops.get(diva) is None:
        raise HTTPException(status_code=404, detail="Unbekannte Haltestelle")
    try:
        return await service.get_departures_by_diva(diva)
    except httpx.HTTPError as error:
        raise HTTPException(
            status_code=502, detail="Die Wiener Linien sind momentan nicht erreichbar"
        ) from error
