# Architektur

```mermaid
flowchart TD
  F[Frontend] -->|REST/JSON| B[FastAPI]
  B --> A[KI-Modul]
  A --> M[Mistral API - später]
  B --> W[Wiener Linien OGD - Haltestellen und Echtzeit-Abfahrten]
  B --> H[Node HAFAS-Adapter]
  H --> O[ÖBB HAFAS - explizit aktivieren]
  B -. optional .-> D[(PostgreSQL)]
```

Das Backend besitzt die Anwendungslogik. KI und HTTP-Routen verwenden dieselben
Services. Frontend und Modell erhalten keine direkten Datenbankzugriffe.
Das Frontend zeigt später strukturierte Verbindungskarten neben dem KI-Antworttext.
Haltestellen werden mit Provider-IDs geführt. Zeiten müssen Zeitzonen enthalten;
fehlende Prognosen bleiben null. Referenzzeitzone für Wiener Anfragen: Europe/Vienna.

Standort: Das Frontend sendet ihn nach Freigabe mit der Chat-Anfrage und für die Ortsanzeige. Das Backend sucht damit die
nächste passende Haltestelle; Mistral erhält nur Haltestellen und Entfernungen. Koordinaten werden
nicht gespeichert und gehen nur bei ÖBB-Fragen gerundet an ÖBB HAFAS.

Wiener Linien: Das Backend ruft die öffentliche Echtzeit-Schnittstelle (OGD, ohne Schlüssel)
direkt über `WienerLinienProvider` ab; ein Zwischenadapter ist nicht nötig. Die Haltestellensuche
liest eine lokale CSV-Liste (`apps/backend/data/`) und liefert die DIVA-Nummer, mit der die
Abfahrten aller Steige abgefragt werden. Fair-Use der Wiener Linien: Abrufe je Haltestelle
höchstens alle 15 Sekunden; das erzwingt der `DepartureService` mit einem prozesslokalen
Speicher. Das Frontend zeigt die Abfahrten bereits in einem Abfahrts-Board an.
Details: [code-dokumentation.md](code-dokumentation.md).

Lokal: Nginx/Vite leitet API-Anfragen an FastAPI weiter. FastAPI kommuniziert im
Compose-Netz mit `http://hafas-adapter:3001`. PostgreSQL ist optional und wird erst
beim Datenbankzugriff benötigt. Cloud-Run-Adressen unterscheiden sich davon.

Die Startprüfung fragt nur die lokale Backend-API ab. Noch keine Erfassung von
KI- oder Providerverfügbarkeit und keine vollständige Routenfunktion implementiert.
Der HAFAS-Adapter ist für Haltestellensuche (`GET /api/v1/oebb/stops`), Verbindungssuche
(`GET /api/v1/oebb/journeys`) und Abfahrten (`GET /api/v1/oebb/departures`) angebunden, alles
nur mit `HAFAS_ENABLED=true`. Daneben liefern die Wiener Linien Echtzeit-Abfahrten.
