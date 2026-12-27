from typing import Annotated

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from app.ai.client import MistralNotConfiguredError
from app.ai.transcription import TranscriptionClient
from app.api.deps import get_transcription_client

# Das Frontend sendet höchstens 60 s WAV (16 kHz, mono, 16 Bit), also rund 1,9 MB.
MAX_AUDIO_BYTES = 2_500_000

router = APIRouter(tags=["Chat"])


class TranscriptionResponse(BaseModel):
    text: str


async def _read_limited(request: Request) -> bytes:
    audio = bytearray()
    async for chunk in request.stream():
        audio += chunk
        if len(audio) > MAX_AUDIO_BYTES:
            raise HTTPException(status_code=413, detail="Die Aufnahme ist zu lang")
    return bytes(audio)


@router.post(
    "/transcriptions",
    response_model=TranscriptionResponse,
    responses={
        413: {"description": "Aufnahme zu groß (über 2,5 MB)"},
        422: {"description": "Keine gültige WAV-Datei"},
        502: {"description": "Spracherkennung lieferte keine brauchbare Antwort"},
        503: {
            "description": "Mistral ist nicht konfiguriert "
            "(`MISTRAL_TRANSCRIPTION_API_KEY` oder `MISTRAL_API_KEY`)"
        },
        504: {"description": "Zeitüberschreitung bei der Spracherkennung"},
    },
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"audio/wav": {"schema": {"type": "string", "format": "binary"}}},
        }
    },
)
async def transcribe(
    request: Request,
    client: Annotated[TranscriptionClient, Depends(get_transcription_client)],
) -> TranscriptionResponse:
    """Wandelt eine kurze deutsche Sprachaufnahme mit Voxtral (Mistral) in Text um.

    Der Body ist die WAV-Datei selbst. Jeder Aufruf kann Kosten verursachen. `text` ist leer,
    wenn keine Sprache erkannt wurde. Die Aufnahme wird nicht gespeichert.
    """
    audio = await _read_limited(request)
    if audio[:4] != b"RIFF" or audio[8:12] != b"WAVE":
        raise HTTPException(status_code=422, detail="Die Aufnahme ist keine gültige WAV-Datei")
    try:
        return TranscriptionResponse(text=await client.transcribe(audio))
    except MistralNotConfiguredError as error:
        raise HTTPException(
            status_code=503, detail="Voxtral ist nicht konfiguriert (Mistral-Schlüssel fehlt)"
        ) from error
    except httpx.TimeoutException as error:
        raise HTTPException(
            status_code=504, detail="Die Spracherkennung hat zu lange gebraucht"
        ) from error
    except httpx.HTTPError as error:
        raise HTTPException(
            status_code=502, detail="Die Spracherkennung mit Voxtral ist fehlgeschlagen"
        ) from error
