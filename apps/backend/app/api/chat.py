from datetime import UTC, datetime
from typing import Annotated, Literal

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.ai.client import MistralNotConfiguredError
from app.ai.orchestrator import ChatLimitError, ChatOrchestrator
from app.api.deps import get_chat_orchestrator
from app.domain.transit import Departure, Journey, Location

router = APIRouter(tags=["Chat"])


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=2000)


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(
        min_length=1,
        max_length=20,
        description="Gesprächsverlauf; die letzte Nachricht ist vom Nutzer",
    )
    location: Location | None = Field(
        default=None,
        description="Optional: freigegebener Standort, um passende Haltestellen zu finden",
    )


class ChatResponse(BaseModel):
    reply: str
    journeys: list[Journey] = []
    departures: list[Departure] = []


@router.post(
    "/chat",
    response_model=ChatResponse,
    responses={
        422: {"description": "Ungültige Anfrage, z. B. letzte Nachricht nicht vom Nutzer"},
        502: {"description": "KI oder Datenquelle lieferte keine brauchbare Antwort"},
        503: {"description": "KI ist nicht konfiguriert (`MISTRAL_API_KEY`, `MISTRAL_MODEL`)"},
        504: {"description": "Zeitüberschreitung bei der KI"},
    },
)
async def chat(
    request: ChatRequest,
    orchestrator: Annotated[ChatOrchestrator, Depends(get_chat_orchestrator)],
) -> ChatResponse:
    """Beantwortet eine Fahrplanfrage per Chat.

    Das Sprachmodell versteht die Frage und ruft feste Werkzeuge auf. Zeiten, Linien und
    Steige in `journeys` und `departures` stammen unverändert aus den Providerdaten
    (`source`, `fetched_at`); `reply` ist nur der erklärende Text. Bei unklaren Angaben
    fragt `reply` nach. Der Verlauf wird nicht gespeichert, der Client sendet ihn mit.

    Mit `location` kann das Modell die nächstgelegene passende Haltestelle ermitteln lassen.
    Es erhält nur Haltestellen und Entfernungen, nicht die Koordinaten.
    """
    if request.messages[-1].role != "user":
        raise HTTPException(status_code=422, detail="Die letzte Nachricht muss vom Nutzer sein")
    history = [message.model_dump() for message in request.messages]
    try:
        result = await orchestrator.run(history, datetime.now(UTC), request.location)
    except MistralNotConfiguredError as error:
        raise HTTPException(status_code=503, detail="Die KI ist nicht konfiguriert") from error
    except httpx.TimeoutException as error:
        raise HTTPException(status_code=504, detail="Die KI hat zu lange gebraucht") from error
    except (httpx.HTTPError, ChatLimitError) as error:
        raise HTTPException(
            status_code=502, detail="Die KI hat keine brauchbare Antwort geliefert"
        ) from error
    return ChatResponse(reply=result.reply, journeys=result.journeys, departures=result.departures)
