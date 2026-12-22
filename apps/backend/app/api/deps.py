from functools import lru_cache

from app.config import get_settings
from app.providers.hafas import HafasProvider
from app.providers.wienerlinien import WienerLinienProvider
from app.services.departures import DepartureService
from app.services.hafas_departures import HafasDepartureService
from app.services.hafas_stops import HafasStopService
from app.services.journeys import JourneyService
from app.services.stop_search import StopSearchService


@lru_cache
def get_stop_search() -> StopSearchService:
    return StopSearchService(get_settings().wienerlinien_stops_csv)


@lru_cache
def get_departure_service() -> DepartureService:
    # Eine gemeinsame Instanz, damit der 15-Sekunden-Speicher für alle Anfragen gilt.
    return DepartureService(WienerLinienProvider(get_settings().wienerlinien_base_url))


@lru_cache
def get_hafas_stop_service() -> HafasStopService:
    return HafasStopService(HafasProvider(get_settings().hafas_adapter_url))


@lru_cache
def get_journey_service() -> JourneyService:
    return JourneyService(HafasProvider(get_settings().hafas_adapter_url))


@lru_cache
def get_hafas_departure_service() -> HafasDepartureService:
    return HafasDepartureService(HafasProvider(get_settings().hafas_adapter_url))
