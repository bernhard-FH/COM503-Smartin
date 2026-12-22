from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Protocol

from app.ai.tools import TOOL_DEFINITIONS, ToolResult
from app.domain.transit import Departure, Journey
from app.services.vienna import VIENNA

SYSTEM_PROMPT_PATH = Path(__file__).resolve().parent / "prompts" / "system.md"
# Begrenzung gegen Endlosschleifen und unnötige Kosten.
MAX_ROUNDS = 5
MAX_TOOL_CALLS = 8


class ChatModel(Protocol):
    async def chat(self, messages: list[dict], tools: list[dict]) -> dict: ...


class ToolRunner(Protocol):
    async def execute(self, name: str, raw_arguments: str | dict | None) -> ToolResult: ...


class ChatLimitError(RuntimeError):
    """Das Modell hat das Limit an Runden oder Werkzeugaufrufen überschritten."""


@dataclass
class ChatResult:
    reply: str
    journeys: list[Journey] = field(default_factory=list)
    departures: list[Departure] = field(default_factory=list)


def build_system_prompt(now: datetime) -> str:
    """Systemprompt plus aktuelle Wiener Zeit, damit "jetzt" und "morgen" auflösbar sind."""
    base = SYSTEM_PROMPT_PATH.read_text(encoding="utf-8").strip()
    return f"{base}\nAktuelle Zeit in Wien: {now.astimezone(VIENNA).isoformat(timespec='minutes')}."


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

    async def run(self, history: list[dict], now: datetime) -> ChatResult:
        """`history` enthält nur `user`/`assistant`-Nachrichten mit Text."""
        messages = [{"role": "system", "content": build_system_prompt(now)}, *history]
        result = ChatResult(reply="")
        tool_calls_used = 0
        for _ in range(MAX_ROUNDS):
            message = await self._model.chat(messages, TOOL_DEFINITIONS)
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
                outcome = await self._tools.execute(name, function.get("arguments"))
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
