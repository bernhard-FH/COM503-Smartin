from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Protocol

from app.ai.tools import NEARBY_TOOL_DEFINITION, TOOL_DEFINITIONS, ToolResult
from app.domain.transit import Departure, Journey, Location
from app.services.vienna import VIENNA

SYSTEM_PROMPT_PATH = Path(__file__).resolve().parent / "prompts" / "system.md"
# Begrenzung gegen Endlosschleifen und unnötige Kosten.
MAX_ROUNDS = 5
MAX_TOOL_CALLS = 8
LOCATION_SHARED = (
    "Der Nutzer hat seinen Standort freigegeben. Fehlt der Start oder die Haltestelle oder "
    'fragt er nach etwas "in der Nähe", verwende find_nearby_stops statt nachzufragen. '
    "Nennt er selbst einen Start, gilt dieser. Nimm die nächstgelegene Haltestelle, die zur "
    "Frage passt, und nenne ihren Namen und die ungefähre Entfernung (Luftlinie)."
)
LOCATION_MISSING = (
    "Der Standort des Nutzers ist nicht bekannt. Fragt er nach etwas in seiner Nähe, bitte ihn, "
    "den Standort über den Standort-Knopf im Chat freizugeben oder eine Haltestelle zu nennen."
)


class ChatModel(Protocol):
    async def chat(self, messages: list[dict], tools: list[dict]) -> dict: ...


class ToolRunner(Protocol):
    async def execute(
        self, name: str, raw_arguments: str | dict | None, location: Location | None = None
    ) -> ToolResult: ...


class ChatLimitError(RuntimeError):
    """Das Modell hat das Limit an Runden oder Werkzeugaufrufen überschritten."""


@dataclass
class ChatResult:
    reply: str
    journeys: list[Journey] = field(default_factory=list)
    departures: list[Departure] = field(default_factory=list)


def build_system_prompt(now: datetime, location_shared: bool = False) -> str:
    """Systemprompt plus Wiener Zeit und Standortfreigabe (nie die Koordinaten selbst)."""
    base = SYSTEM_PROMPT_PATH.read_text(encoding="utf-8").strip()
    time = now.astimezone(VIENNA).isoformat(timespec="minutes")
    location = LOCATION_SHARED if location_shared else LOCATION_MISSING
    return f"{base}\nAktuelle Zeit in Wien: {time}.\n{location}"


def _text(content: object) -> str:
    """Mistral liefert `content` als Text oder als Liste von Textteilen."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(part.get("text", "") for part in content if isinstance(part, dict))
    return ""


class ChatOrchestrator:
    """Schleife zwischen Sprachmodell und den fest definierten Werkzeugen."""

    def __init__(self, model: ChatModel, tools: ToolRunner) -> None:
        self._model = model
        self._tools = tools

    async def run(
        self, history: list[dict], now: datetime, location: Location | None = None
    ) -> ChatResult:
        """`history` enthält nur `user`/`assistant`-Nachrichten mit Text.

        `location` geht nur an die Werkzeuge, nicht an das Sprachmodell.
        """
        shared = location is not None
        tools = [*TOOL_DEFINITIONS, NEARBY_TOOL_DEFINITION] if shared else TOOL_DEFINITIONS
        messages = [{"role": "system", "content": build_system_prompt(now, shared)}, *history]
        result = ChatResult(reply="")
        tool_calls_used = 0
        for _ in range(MAX_ROUNDS):
            message = await self._model.chat(messages, tools)
            calls = message.get("tool_calls") or []
            if not calls:
                reply = _text(message.get("content")).strip()
                if not reply:
                    raise ChatLimitError("Das Modell hat keine Antwort geliefert")
                result.reply = reply
                return result
            tool_calls_used += len(calls)
            if tool_calls_used > MAX_TOOL_CALLS:
                raise ChatLimitError("Zu viele Werkzeugaufrufe")
            messages.append(
                {
                    "role": "assistant",
                    "content": _text(message.get("content")),
                    "tool_calls": calls,
                }
            )
            for call in calls:
                function = call.get("function") or {}
                name = str(function.get("name", ""))
                outcome = await self._tools.execute(name, function.get("arguments"), location)
                result.departures.extend(outcome.departures)
                result.journeys.extend(outcome.journeys)
                messages.append(
                    {
                        "role": "tool",
                        "name": name,
                        "tool_call_id": call.get("id", ""),
                        "content": outcome.content,
                    }
                )
        raise ChatLimitError("Zu viele Runden ohne Antwort")
