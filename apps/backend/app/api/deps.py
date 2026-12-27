from functools import lru_cache

from app.ai.client import MistralClient
from app.ai.orchestrator import ChatOrchestrator
from app.ai.tools import TransitTools
from app.ai.transcription import TranscriptionClient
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


@lru_cache
def get_chat_orchestrator() -> ChatOrchestrator:
    settings = get_settings()
    client = MistralClient(settings.mistral_api_key.get_secret_value(), settings.mistral_model)
    tools = TransitTools(
        get_stop_search(),
        get_departure_service(),
        get_hafas_stop_service(),
        get_hafas_departure_service(),
        get_journey_service(),
    )
    return ChatOrchestrator(client, tools)


@lru_cache
def get_transcription_client() -> TranscriptionClient:
    settings = get_settings()
    key = (
        settings.mistral_transcription_api_key.get_secret_value()
        or settings.mistral_api_key.get_secret_value()
    )
    return TranscriptionClient(key, settings.mistral_transcription_model)
