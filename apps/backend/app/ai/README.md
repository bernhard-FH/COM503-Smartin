# KI-Anbindung

Vorgesehene Module: `client.py` für Mistral, `tools.py` für erlaubte Werkzeuge und
`orchestrator.py` für validierte, begrenzte Tool-Aufrufe. Noch keine KI-Aufrufe.

Die KI interpretiert Anfragen; Fahrzeiten kommen ausschließlich aus Providerdaten.
Start/Ziel bei Mehrdeutigkeit nachfragen. API-Schlüssel nur im Backend verwenden.
STT und TTS separat ergänzen. Modellnamen über MISTRAL_MODEL konfigurieren.
