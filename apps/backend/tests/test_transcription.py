import asyncio

import httpx
import pytest
from fastapi.testclient import TestClient

from app.ai.client import MistralNotConfiguredError
from app.ai.transcription import TranscriptionClient
from app.api import deps
from app.api.deps import get_transcription_client
from app.api.transcription import MAX_AUDIO_BYTES
from app.config import Settings
from app.main import create_app

# TESTDATEN: nur ein WAV-Kopf, keine echte Aufnahme und kein Aufruf bei Mistral.
WAV = b"RIFF\x00\x00\x00\x00WAVEfmt "
URL = "/api/v1/transcriptions"


class FakeClient:
    def __init__(self, text="", error=None):
        self.text, self.error, self.received = text, error, []

    async def transcribe(self, wav):
        self.received.append(wav)
        if self.error:
            raise self.error
        return self.text


def post(fake, body):
    app = create_app()
    app.dependency_overrides[get_transcription_client] = lambda: fake
    return TestClient(app).post(URL, content=body, headers={"Content-Type": "audio/wav"})


def transcribe(handler, key="geheim", model="test-modell"):
    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            return await TranscriptionClient(key, model, http).transcribe(WAV)

    return asyncio.run(go())


def test_client_sends_wav_model_and_language():
    seen = {}

    def handler(request):
        seen["url"], seen["auth"] = str(request.url), request.headers["authorization"]
        seen["body"] = request.read()
        return httpx.Response(200, json={"text": " Wann fährt die U6? "})

    assert transcribe(handler) == "Wann fährt die U6?"
    assert seen["url"] == "https://api.mistral.ai/v1/audio/transcriptions"
    assert seen["auth"] == "Bearer geheim"
    for part in (b'name="model"\r\n\r\ntest-modell', b'name="language"\r\n\r\nde', WAV):
        assert part in seen["body"]


def test_client_errors():
    with pytest.raises(MistralNotConfiguredError):
        transcribe(lambda request: httpx.Response(200), key="")
    with pytest.raises(httpx.HTTPStatusError):
        transcribe(lambda request: httpx.Response(401))
    with pytest.raises(httpx.DecodingError):
        transcribe(lambda request: httpx.Response(200, json={}))


def test_endpoint_returns_text():
    fake = FakeClient("Nach Ottakring")
    response = post(fake, WAV)
    assert (response.status_code, response.json()) == (200, {"text": "Nach Ottakring"})
    assert fake.received == [WAV]


def test_endpoint_rejects_invalid_audio_without_calling_mistral():
    fake = FakeClient()
    assert post(fake, b"").status_code == 422
    assert post(fake, b"kein audio").status_code == 422
    assert post(fake, WAV + bytes(MAX_AUDIO_BYTES)).status_code == 413
    assert fake.received == []


@pytest.mark.parametrize(
    ("error", "status"),
    [
        (MistralNotConfiguredError("x"), 503),
        (httpx.ReadTimeout("x"), 504),
        (httpx.ConnectError("x"), 502),
    ],
)
def test_endpoint_maps_errors(error, status):
    assert post(FakeClient(error=error), WAV).status_code == status


def test_openapi_describes_wav_body():
    operation = create_app().openapi()["paths"][URL]["post"]
    assert "audio/wav" in operation["requestBody"]["content"]


@pytest.mark.parametrize(("own_key", "used"), [("voxtral", "voxtral"), ("", "chat")])
def test_own_key_is_preferred_over_chat_key(monkeypatch, own_key, used):
    settings = Settings(
        _env_file=None, mistral_api_key="chat", mistral_transcription_api_key=own_key
    )
    monkeypatch.setattr(deps, "get_settings", lambda: settings)
    client = get_transcription_client.__wrapped__()  # ohne lru_cache
    assert client._api_key == used
