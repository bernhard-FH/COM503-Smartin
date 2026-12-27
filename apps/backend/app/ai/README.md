# KI-Anbindung

- `client.py`: `MistralClient` (httpx, 30 s Zeitlimit) für die Chat-Completions-API.
- `transcription.py`: `TranscriptionClient` für die Spracheingabe mit Voxtral (30 s Zeitlimit).
- `tools.py`: feste Werkzeuge `search_stops`, `get_departures`, `search_journeys`. Namen und
  Argumente werden vor der Ausführung validiert; sie rufen dieselben Services wie die
  HTTP-Routen auf. Mit freigegebenem Standort kommt `find_nearby_stops` hinzu; die Koordinaten
  setzt das Backend ein, das Modell sieht sie nicht. Fehler gehen als `{"error": ...}` an das Modell zurück.
  `search_journeys` liefert dem Modell zusätzlich `transfer_count` (Anzahl der Umstiege) und `steps` (je
  Abschnitt ein fertiger Text), damit die Antwort alle Umstiege kurz und richtig nennt. Den vollen Ablauf zeigt die Karte.
  Ob sich ein Umstieg ausgeht, berechnet `services/transfers.py`, nicht das Modell.
- `orchestrator.py`: Schleife Modell ↔ Werkzeuge mit Limit (5 Runden, 8 Werkzeugaufrufe).
- `prompts/system.md`: Systemprompt; die aktuelle Wiener Zeit wird bei jeder Anfrage ergänzt.
- Endpunkt: `app/api/chat.py` (`POST /api/v1/chat`).

Die KI interpretiert Anfragen; Fahrzeiten kommen ausschließlich aus Providerdaten und werden
unverändert in der Antwort mitgeliefert. Start/Ziel bei Mehrdeutigkeit nachfragen.
API-Schlüssel nur im Backend verwenden. STT und TTS separat ergänzen.
Modellnamen über `MISTRAL_MODEL` konfigurieren (Function Calling erforderlich).
Tests verwenden Mocks und rufen Mistral nicht auf.
