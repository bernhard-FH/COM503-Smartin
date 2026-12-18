# Architektur

```mermaid
flowchart TD
  F[Frontend] -->|REST/JSON| B[FastAPI]
  B --> A[KI-Modul]
  A --> M[Mistral API - später]
  B --> W[Wiener Linien - später]
  B --> H[Node HAFAS-Adapter]
  H --> O[ÖBB HAFAS - explizit aktivieren]
  B -. optional .-> D[(PostgreSQL)]
```

Das Backend besitzt die Anwendungslogik. KI und HTTP-Routen verwenden dieselben
Services. Frontend und Modell erhalten keine direkten Datenbankzugriffe.
Das Frontend zeigt später strukturierte Verbindungskarten neben dem KI-Antworttext.
Haltestellen werden mit Provider-IDs geführt. Zeiten müssen Zeitzonen enthalten;
fehlende Prognosen bleiben null. Referenzzeitzone für Wiener Anfragen: Europe/Vienna.

Lokal: Nginx/Vite leitet API-Anfragen an FastAPI weiter. FastAPI kommuniziert im
Compose-Netz mit `http://hafas-adapter:3001`. PostgreSQL ist optional und wird erst
beim Datenbankzugriff benötigt. Cloud-Run-Adressen unterscheiden sich davon.

Die Startprüfung fragt nur die lokale Backend-API ab. Noch keine Erfassung von
KI- oder Providerverfügbarkeit und keine vollständige Routenfunktion implementiert.
