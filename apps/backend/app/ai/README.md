# KI-Anbindung

- `client.py`: `MistralClient` (httpx, 30 s Zeitlimit) für die Chat-Completions-API.
- `tools.py`: feste Werkzeuge `search_stops`, `get_departures`, `search_journeys`. Namen und
  Argumente werden vor der Ausführung validiert; sie rufen dieselben Services wie die
  HTTP-Routen auf. Mit freigegebenem Standort kommt `find_nearby_stops` hinzu; die Koordinaten
  setzt das Backend ein, das Modell sieht sie nicht. Fehler gehen als `{"error": ...}` an das Modell zurück.
- `orchestrator.py`: Schleife Modell ↔ Werkzeuge mit Limit (5 Runden, 8 Werkzeugaufrufe).
- `prompts/system.md`: Systemprompt; die aktuelle Wiener Zeit wird bei jeder Anfrage ergänzt.
- Endpunkt: `app/api/chat.py` (`POST /api/v1/chat`).

Die KI interpretiert Anfragen; Fahrzeiten kommen ausschließlich aus Providerdaten und werden
unverändert in der Antwort mitgeliefert. Start/Ziel bei Mehrdeutigkeit nachfragen.
API-Schlüssel nur im Backend verwenden. STT und TTS separat ergänzen.
Modellnamen über `MISTRAL_MODEL` konfigurieren (Function Calling erforderlich).
Tests verwenden Mocks und rufen Mistral nicht auf.
