import httpx

MISTRAL_URL = "https://api.mistral.ai/v1/chat/completions"
TIMEOUT_SECONDS = 30.0


class MistralNotConfiguredError(RuntimeError):
    """`MISTRAL_API_KEY` oder `MISTRAL_MODEL` ist nicht gesetzt."""


class MistralClient:
    """Schlanker Client für die Mistral-Chat-Completions-API (nur Backend, mit Zeitlimit).

    Der Schlüssel wird nie geloggt oder in Fehlermeldungen übernommen. Ein eigener
    `httpx.AsyncClient` (z. B. mit `MockTransport`) kann für Tests übergeben werden.
    """

    def __init__(
        self,
        api_key: str,
        model: str,
        http: httpx.AsyncClient | None = None,
        url: str = MISTRAL_URL,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._http = http
        self._url = url

    @property
    def configured(self) -> bool:
        return bool(self._api_key and self._model)

    async def chat(self, messages: list[dict], tools: list[dict]) -> dict:
        """Eine Chat-Runde. Gibt die Assistenten-Nachricht (`message`) zurück.

        Wirft `MistralNotConfiguredError` ohne Konfiguration und `httpx.HTTPError` bei
        Netzwerk-, Zeitlimit- oder HTTP-Fehlern.
        """
        if not self.configured:
            raise MistralNotConfiguredError("Mistral ist nicht konfiguriert")
        body = {
            "model": self._model,
            "messages": messages,
            "tools": tools,
            "tool_choice": "auto",
            "temperature": 0.2,
        }
        headers = {"Authorization": f"Bearer {self._api_key}"}
        if self._http is not None:
            response = await self._http.post(
                self._url, json=body, headers=headers, timeout=TIMEOUT_SECONDS
            )
        else:
            async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as http:
                response = await http.post(self._url, json=body, headers=headers)
        response.raise_for_status()
        try:
            return response.json()["choices"][0]["message"]
        except (KeyError, IndexError, ValueError) as error:
            raise httpx.DecodingError("Unerwartete Antwort von Mistral") from error
