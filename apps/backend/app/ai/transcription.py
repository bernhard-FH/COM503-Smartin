import httpx

from app.ai.client import MistralNotConfiguredError

TRANSCRIPTION_URL = "https://api.mistral.ai/v1/audio/transcriptions"
TIMEOUT_SECONDS = 30.0


class TranscriptionClient:
    """Transkribiert kurze WAV-Aufnahmen mit Voxtral (Mistral).

    Audio und Text werden weder gespeichert noch geloggt. Ein eigener `httpx.AsyncClient`
    kann für Tests übergeben werden.
    """

    def __init__(self, api_key: str, model: str, http: httpx.AsyncClient | None = None) -> None:
        self._api_key = api_key
        self._model = model
        self._http = http

    async def transcribe(self, wav: bytes) -> str:
        """Erkannter Text, leer ohne erkannte Sprache.

        Wirft `MistralNotConfiguredError` ohne Konfiguration und `httpx.HTTPError` bei
        Netzwerk-, Zeitlimit- oder HTTP-Fehlern.
        """
        if not (self._api_key and self._model):
            raise MistralNotConfiguredError("Mistral ist nicht konfiguriert")
        if self._http is not None:
            return await self._post(self._http, wav)
        async with httpx.AsyncClient() as http:
            return await self._post(http, wav)

    async def _post(self, http: httpx.AsyncClient, wav: bytes) -> str:
        response = await http.post(
            TRANSCRIPTION_URL,
            headers={"Authorization": f"Bearer {self._api_key}"},
            data={"model": self._model, "language": "de"},
            files={"file": ("aufnahme.wav", wav, "audio/wav")},
            timeout=TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        try:
            return str(response.json()["text"] or "").strip()
        except (KeyError, TypeError, ValueError) as error:
            raise httpx.DecodingError("Unerwartete Antwort von Mistral") from error
