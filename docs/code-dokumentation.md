# Code-Dokumentation

Stand: 22.12.2026, einschließlich Wiener-Linien- und HAFAS-Anbindung, Chat, Spracheingabe
und responsivem Layout. Diese Seite beschreibt, was im Code
**tatsächlich vorhanden** ist. Geplantes ist als solches markiert. Ergänzend:
[README](../README.md), [Architektur](architecture.md),
[Entscheidungen](decisions.md), [Prüfung](verification.md).

## 1. Überblick

Smartin ist ein Monorepo aus drei Anwendungen und einer optionalen Datenbank:

| Komponente | Technik | Port | Erreichbar von |
| --- | --- | --- | --- |
| `apps/frontend` | React 19, TypeScript, Vite 7; Produktion: Nginx | 5173 (Host) → 8080 (Container) | Browser |
| `apps/backend` | Python 3.12, FastAPI, Pydantic, SQLAlchemy, Alembic | 8000 | Frontend-Proxy, Browser |
| `apps/hafas-adapter` | Node.js 22, Fastify 5, `hafas-client` (ÖBB-Profil) | 3001 | nur Backend (Compose-Netz) |
| PostgreSQL 17 | Compose-Profil `db` | 5432 | Backend (optional) |

Datenfluss (HAFAS nur mit `HAFAS_ENABLED=true`, KI nur mit Mistral-Konfiguration):

```text
Browser → Frontend (Nginx/Vite) → /api/v1 → FastAPI → WienerLinienProvider → Wiener Linien OGD
                                              ├→ HafasProvider → HAFAS-Adapter → ÖBB HAFAS (nur mit HAFAS_ENABLED=true)
                                              ├→ KI-Modul (ChatOrchestrator) → Mistral API, Werkzeuge → Services
                                              └→ (optional) PostgreSQL
```

## 2. Implementierungsstand

| Bereich | Status |
| --- | --- |
| Health-Endpunkt `GET /api/v1/health` | implementiert, getestet |
| Haltestellensuche `GET /api/v1/stops` (Wiener Linien, lokale CSV) | implementiert, getestet |
| Abfahrten `GET /api/v1/departures` (Wiener Linien Echtzeit, 15-s-Speicher) | implementiert, getestet |
| Frontend: Abfahrts-Board (Suche, Auswahl, Abfahrtsliste) | implementiert, im Browser geprüft |
| CORS, Konfiguration über Umgebungsvariablen | implementiert |
| Domainmodelle `Stop`, `Departure` | in Verwendung (Wiener Linien) |
| ÖBB-Verbindungssuche `GET /api/v1/oebb/journeys` (HAFAS-Adapter, `JourneyService`, `Leg`, `Journey`) | implementiert, getestet mit Mocks; `503` bei `HAFAS_ENABLED=false` |
| ÖBB-Haltestellensuche `GET /api/v1/oebb/stops` (HAFAS-Adapter, `HafasStopService`) | implementiert, getestet mit Mocks; `503` bei `HAFAS_ENABLED=false` |
| ÖBB-Abfahrten `GET /api/v1/oebb/departures` (HAFAS-Adapter, `HafasDepartureService`) | implementiert, getestet mit Mocks; `503` bei `HAFAS_ENABLED=false` |
| HAFAS-Adapter: `/health`, `/locations`, `/journeys`, `/departures` | implementiert (Echtabfragen nur mit `HAFAS_ENABLED=true`) |
| Frontend: Startseite mit Backend-Statusanzeige | implementiert |
| Datenbank-Verbindung (lazy), Alembic-Setup | vorbereitet, keine Tabellen/Migrationen |
| Chat `POST /api/v1/chat` (`MistralClient`, `TransitTools`, `ChatOrchestrator`) | implementiert, Tests mit Mocks, zusätzlich manuell mit `mistral-small-latest` und echten Providerdaten geprüft; `503` ohne Konfiguration |
| Frontend: Chatfenster (`Chat`) | implementiert, im Browser mit echtem Backend geprüft (Desktop und schmale Ansicht) |
| Frontend: Spracheingabe im Chat (Web Speech API des Browsers) | implementiert, manuell mit Mikrofon in Mozilla Firefox geprüft; keine automatisierten Tests, abhängig von Browser und Mikrofonberechtigung |
| Frontend: responsives Layout (ab 320 px Breite) | implementiert, in Edge mit simulierten Bildschirmgrößen und Testdaten geprüft; echte Geräte und Safari offen |
| Sprachausgabe | **nicht implementiert** |

## 3. Backend (`apps/backend`)

### 3.1 Modulstruktur

```text
app/
  main.py          App-Factory create_app(), globale Instanz `app`
  config.py        Settings (pydantic-settings), get_settings() (gecacht)
  api/health.py    Router mit GET /health
  api/transit.py   Router mit GET /stops und GET /departures
  api/oebb.py      Router mit GET /oebb/stops, /oebb/journeys, /oebb/departures (ÖBB-HAFAS)
  api/chat.py      Router mit POST /chat
  api/deps.py      gemeinsame Service-Instanzen (lru_cache)
  domain/transit.py  Pydantic-Modelle Stop, Departure, Leg, Journey
  providers/hafas.py HafasProvider (httpx-Client zum Node-Adapter)
  providers/wienerlinien.py WienerLinienProvider (Echtzeit-Monitor, Rohdaten)
  persistence/database.py  SQLAlchemy Base, get_engine()
  services/stop_search.py  StopSearchService (Haltestellen-CSV)
  services/hafas_stops.py  HafasStopService, parse_locations() (HAFAS-Orte → Stop)
  services/journeys.py     JourneyService, parse_journeys() (Adapter-Antwort → Journey)
  services/hafas_departures.py  HafasDepartureService, parse_departures()
  services/vienna.py       as_aware(): Zeiten ohne Zone gelten als Europe/Vienna
  services/departures.py   DepartureService (15-s-Speicher), parse_monitor()
  ai/client.py     MistralClient (Chat-Completions-API)
  ai/tools.py      TransitTools: feste Werkzeuge mit Validierung
  ai/orchestrator.py  ChatOrchestrator (Schleife Modell ↔ Werkzeuge)
  ai/prompts/system.md  Systemprompt
data/              Wiener-Linien-OGD: haltestellen.csv, version.csv
migrations/        Alembic (env.py, script.py.mako, versions/ leer)
tests/             test_bootstrap, test_departures, test_stop_search, test_transit_api,
                   test_hafas_stops, test_hafas_journeys, test_hafas_departures, test_chat
```

### 3.2 Konfiguration – `app/config.py`

`Settings` liest Umgebungsvariablen und `.env` (Suchpfade `../../.env` und `.env`;
unbekannte Variablen werden ignoriert).

| Variable | Standard | Zweck |
| --- | --- | --- |
| `DATABASE_URL` | `postgresql+psycopg://smartin:smartin_local_only@localhost:5432/smartin` | DB-Verbindung |
| `HAFAS_ADAPTER_URL` | `http://localhost:3001` | Adresse des Node-Adapters |
| `WIENERLINIEN_BASE_URL` | `https://www.wienerlinien.at/ogd_realtime` | Echtzeit-OGD der Wiener Linien (öffentlich, kein Schlüssel) |
| `WIENERLINIEN_STOPS_CSV` | `apps/backend/data/wienerlinien-ogd-haltestellen.csv` | Pfad zur Haltestellenliste |
| `MISTRAL_API_KEY` | leer (`SecretStr`) | Schlüssel für `POST /api/v1/chat` (nur Backend) |
| `MISTRAL_MODEL` | leer | Modellname mit Function Calling, im Mistral-Konto verfügbar |
| `CORS_ORIGINS` | `["http://localhost:5173","http://127.0.0.1:5173"]` | JSON-Liste erlaubter Origins |

`get_settings()` ist mit `lru_cache` versehen; Änderungen an der Umgebung wirken
daher erst nach Neustart (in Tests ggf. `get_settings.cache_clear()`).

### 3.3 Anwendung – `app/main.py`

`create_app()` erzeugt `FastAPI(title="Smartin API", version="0.1.0")`, aktiviert
`CORSMiddleware` (Methoden `GET`, `POST`; Header `Content-Type`) und bindet den
Router unter dem Präfix `/api/v1` ein. Start: `uvicorn app.main:app`.
Automatische Doku: `/docs` (Swagger), `/openapi.json`.

### 3.4 HTTP-API

| Methode | Pfad | Antwort | Fehler |
| --- | --- | --- | --- |
| GET | `/api/v1/health` | `200 {"status":"ok","service":"smartin-backend"}` | – |
| GET | `/api/v1/stops?query=…` | `200` Liste von `Stop` (max. 5) | `422` bei `query` unter 2 oder über 120 Zeichen |
| GET | `/api/v1/oebb/stops?query=…` | `200` Liste von `Stop` (`provider="oebb-hafas"`, max. 5) | `422` bei `query` unter 2 oder über 120 Zeichen, `502` ÖBB-Auskunft nicht erreichbar, `503` HAFAS nicht aktiviert |
| GET | `/api/v1/oebb/journeys?origin=…&destination=…[&departure=…][&results=…]` | `200` Liste von `Journey` (max. 5, `provider="oebb-hafas"`) | `422` ungültige ID/Zeit/`results` oder Start gleich Ziel, `502`, `503` wie oben |
| GET | `/api/v1/oebb/departures?stop=…[&when=…][&duration=…][&results=…]` | `200` Liste von `Departure` (`oebb-hafas`), nach Zeit sortiert | `422` ungültige ID/Zeit/Grenzen, `502`, `503` wie oben |
| POST | `/api/v1/chat` | `200 {reply, journeys, departures}` | `422` ungültiger Verlauf (leer, über 20 Nachrichten, über 2000 Zeichen, letzte Nachricht nicht vom Nutzer), `502` KI/Antwort unbrauchbar, `503` Mistral nicht konfiguriert, `504` Zeitüberschreitung |
| GET | `/api/v1/departures?diva=…` | `200` Liste von `Departure`, nach Zeit sortiert | `404` unbekannte DIVA, `422` ungültiges Format, `502` Wiener Linien nicht erreichbar |

`/chat`: Anfrage `{"messages": [{"role": "user"|"assistant", "content": "…"}]}`; der Client
sendet den Verlauf mit, der Server speichert nichts. Das Modell ruft nur die festen Werkzeuge
`search_stops`, `get_departures` und `search_journeys` auf (Argumente werden validiert,
höchstens 5 Runden und 8 Werkzeugaufrufe). `journeys`/`departures` enthalten die
unveränderten Providerdaten (`source`, `fetched_at`), `reply` ist nur der erklärende Text.
Fällt eine Datenquelle aus, erhält das Modell einen Fehler und muss das benennen.
`get_departures` hat einen optionalen Filter `line` (z. B. `U6`, `40A`, `S1`, Kategorie `REX`):
Groß-/Kleinschreibung und Leerzeichen zählen nicht, `S1` trifft nicht `S15`. Mit Filter ruft
ÖBB-HAFAS 20 Abfahrten in 120 Minuten ab, damit die Linie vorkommt; ohne Treffer enthält die
Werkzeugantwort einen Hinweis und es erscheinen keine Karten im Chat.

`/oebb/stops`: `provider_id` ist die **HAFAS-ID** (z. B. `1290401` = Wien Hbf (U)), nicht die
DIVA-Nummer. Es werden nur Haltestellen/Bahnhöfe geliefert (keine Adressen/POIs). Quellen werden
nicht über gleiche Namen zusammengeführt.

`/oebb/journeys`: `origin`/`destination` sind HAFAS-IDs aus `/oebb/stops`. `departure` ohne
Zeitzone gilt als `Europe/Vienna`. `predicted_*` ist nur bei echter Echtzeitprognose gesetzt
(`null` heißt nicht pünktlich), Steige sind die aktuellen. Nicht abbildbare Verbindungen werden
ausgelassen.

`/oebb/departures`: `stop` ist eine HAFAS-ID. Bei Bahnhöfen enthält die Liste Abfahrten mehrerer
Haltestellen/Steige; `stop` je Abfahrt nennt die genaue Haltestelle. `cancelled` kennzeichnet
ausgefallene Fahrten, `platform` ist der aktuelle Steig. Es gibt keinen Zwischenspeicher.

`/stops`: `provider_id` ist die **DIVA-Nummer** der Haltestelle. Mehrere Treffer bedeuten,
dass beim Nutzer nachgefragt werden muss. Beispiel: `/api/v1/stops?query=volksoper` →
`[{"provider":"wienerlinien","provider_id":"60201510","name":"Währinger Straße-Volksoper"}]`.

`/departures`: liefert die Abfahrten aller Steige der Haltestelle. Nur DIVA-Nummern aus der
Haltestellenliste sind erlaubt (kein Durchreichen beliebiger Abfragen). `predicted` ist `null`,
wenn keine Echtzeitprognose vorliegt – das bedeutet nicht „pünktlich“. Jede Abfahrt enthält
`source` und `fetched_at`.

Der Endpunkt prüft **nur den Prozess**: keine Datenbank, kein Provider, keine KI.
Er ist daher kein Nachweis für funktionierende Auskunft.

### 3.5 Domainmodelle – `app/domain/transit.py`

- `Stop`: `provider`, `provider_id`, `name`. Haltestellen werden über Provider-ID
  geführt, nicht über den Namen.
- `Leg` (Teilstrecke): `origin`, `destination`, optional `line`;
  `planned_departure`/`planned_arrival` (Pflicht) sowie
  `predicted_departure`/`predicted_arrival` (optional, `None` = keine Prognose);
  `departure_platform`/`arrival_platform` (optional), `walking` (Fußweg, Standard `False`),
  `cancelled` (Standard `False`). Alle Zeiten sind `AwareDatetime`, also zeitzonenpflichtig.
- `Journey`: `source`, `fetched_at` (Aktualität), `legs` (mindestens eine).

- `Departure`: `source`, `fetched_at`, `stop`, `line`, `towards`, optional `platform`,
  `planned` (Pflicht) und `predicted` (optional, `None` = keine Prognose), `cancelled`
  (Standard `False`).

Geplante und prognostizierte Zeiten sind bewusst getrennt; `None` bei Prognosen darf
nicht als Pünktlichkeit gedeutet werden.

### 3.6 Provider – `app/providers/hafas.py`

`HafasProvider(base_url)` entfernt einen abschließenden `/` und bietet
`async search_stops(query) -> list[dict]`: `GET {base_url}/locations?query=…`,
Timeout 10 s, `raise_for_status()`, Rückgabe von `response.json()["locations"]`.
`async search_journeys(origin, destination, departure, results) -> dict`:
`GET {base_url}/journeys?from=…&to=…[&departure=…]&results=…`, Timeout 20 s, Rückgabe der
Rohantwort (`journeys`, `realtimeDataUpdatedAt`); `async get_departures(stop, when, duration,
results) -> dict`: `GET {base_url}/departures?stop=…` (ebenso Timeout 20 s, Rohantwort).
Die Rohdaten werden **nicht** normalisiert (Aufgabe der Services). HTTP-Fehler und
Timeouts werden nicht abgefangen; die Routen unter `/oebb` bilden sie auf 503 (Adapter meldet
HAFAS deaktiviert) und 502 (sonst) ab.

### 3.6a Wiener Linien

**Datenquelle:** OGD „Wiener Linien Echtzeitdaten via Datendrehscheibe Wien“ (data.gv.at).
Fair-Use-Regeln der Wiener Linien: möglichst nur benötigte Haltepunkte abfragen, Abfrageintervall
nicht unter 15 Sekunden, sonst droht eine IP-Sperre.

- `providers/wienerlinien.py` – `WienerLinienProvider`: `get_monitor(rbl)` (ein Steig) und
  `get_monitor_by_diva(diva)` (alle Steige einer Haltestelle) rufen `GET {base}/monitor` auf
  (Timeout 10 s, Rohdaten). Fehler werden nicht abgefangen.
- `services/departures.py` – `parse_monitor()` wandelt die Antwort in `Departure` um
  (sortiert nach prognostizierter, sonst geplanter Zeit). `DepartureService` ruft den Provider je
  RBL/DIVA höchstens alle 15 s ab (Untergrenze fest; kleinere Werte werden angehoben), fasst
  gleichzeitige Anfragen zusammen und speichert Fehler nicht. Der Speicher liegt im Prozess:
  mehrere Worker hätten je einen eigenen.
- `services/stop_search.py` – `StopSearchService` lädt `haltestellen.csv` beim ersten Gebrauch
  (UTF-8, `;`). Suche ohne Beachtung von Groß-/Kleinschreibung, Umlauten, ß und Satzzeichen; Rang:
  exakt, Präfix, Wortanfänge, enthalten. `get(diva)` prüft, ob eine DIVA bekannt ist.
- Zuordnung: Suchtext → Haltestelle (DIVA) → Monitor mit `diva=…`. Die RBL-Nummer eines Steigs
  steht als `StopID` in `haltepunkte.csv` (nicht in `steige.csv`); sie wird derzeit nicht benötigt.
- `api/deps.py` hält je eine gemeinsame Instanz der Services, damit der Speicher für alle
  Anfragen gilt.
- `data/`: `wienerlinien-ogd-haltestellen.csv` (Stand siehe `wienerlinien-ogd-version.csv`,
  zuletzt 20.12.2026; Quelle und Lizenz siehe `apps/backend/data/README.md`). Das Dockerfile kopiert `data/` ins Image. Die Daten sind nicht automatisch
  aktuell; der Stand wird noch nicht in der API ausgegeben.

### 3.7 Persistenz und Migrationen

- `database.py`: `Base` (DeclarativeBase) und `get_engine()`, das die Engine erst bei
  Aufruf erzeugt (`pool_pre_ping=True`). Start und Health funktionieren ohne DB.
- `migrations/env.py`: nutzt `Base.metadata` und die URL aus den Settings (Online- und
  Offline-Modus). Neue ORM-Modelle müssen dort importiert werden, damit Autogenerate
  sie sieht. `versions/` enthält nur `.gitkeep`. Migrationen laufen nicht automatisch beim Start.

### 3.8 KI (`app/ai`)

- `client.py` – `MistralClient`: ruft die Chat-Completions-API auf (Timeout 30 s, Temperatur 0,2).
  Ohne `MISTRAL_API_KEY` oder `MISTRAL_MODEL` wirft er `MistralNotConfiguredError` (→ `503`).
- `tools.py` – `TransitTools`: führt `search_stops`, `get_departures` und `search_journeys` über
  dieselben Services wie die HTTP-Routen aus. Unbekannte Namen und ungültige Argumente werden
  abgelehnt; Fehler gehen als `{"error": …}` an das Modell zurück.
- `orchestrator.py` – `ChatOrchestrator`: Schleife zwischen Modell und Werkzeugen, höchstens
  5 Runden und 8 Werkzeugaufrufe, sonst `ChatLimitError` (→ `502`). Sammelt Verbindungen und
  Abfahrten unverändert für die Antwort und ergänzt den Prompt um die aktuelle Wiener Zeit.
- `prompts/system.md`: Smartin-Rolle (nur Werkzeugergebnisse nutzen, nichts erfinden, bei
  fehlendem Start/Ziel nachfragen, fehlende Echtzeitdaten und Quellenausfälle benennen).

### 3.9 Tests und Qualität

Weitere Tests (alle ohne echte Abfragen, mit gekennzeichneten Testdaten):
`test_departures.py` (Parsing, getrennte Plan-/Prognosezeit, 15-s-Speicher, keine Fehler im
Speicher), `test_stop_search.py` (Normalisierung, Rang, Mehrdeutigkeit),
`test_transit_api.py` (`/stops`, `/departures`, 404/422/502), `test_hafas_stops.py` und
`test_hafas_journeys.py`, `test_hafas_departures.py` (Parsing, Prognose nur bei echter Echtzeit, Wiener Zeitzone, 422/502/503).

`tests/test_bootstrap.py`:
1. `test_api_boots_without_external_services` – Health liefert 200 mit erwartetem JSON,
   `/openapi.json` enthält `/api/v1/health`.
2. `test_frontend_cors_preflight` – OPTIONS von `http://localhost:5173` erhält
   `access-control-allow-origin`.

Ruff: Zeilenlänge 100, Regeln `E`, `F`, `I`. Pytest: `testpaths=tests`, `pythonpath=.`.
Hinweis aus [verification.md](verification.md): `TestClient` kann in eingeschränkten
Sandboxes hängen.

## 4. HAFAS-Adapter (`apps/hafas-adapter`)

Kapselt die JavaScript-Bibliothek `hafas-client` mit dem ÖBB-Profil.

- `src/client.ts` – `createHafasClient()`: erzwingt `HAFAS_USER_AGENT` (leer → Fehler),
  erzeugt den Client mit ÖBB-Profil.
- `src/server.ts` – Fastify-Server auf `0.0.0.0:${PORT:-3001}`:
  - HAFAS wird nur erzeugt, wenn `HAFAS_ENABLED === 'true'`; sonst bleibt der Client `null`.
  - `GET /health` → `{status:"ok", service:"hafas-adapter"}`.
  - `GET /locations?query=…` (`query`: String, 2–120 Zeichen, keine weiteren Parameter;
    Schema-Validierung) → `{locations: [...]}` (max. 5 Treffer).
    HAFAS deaktiviert → **503**; Providerfehler → **502** (Fehler wird geloggt).
    Es werden nur Haltestellen/Bahnhöfe geliefert (keine Adressen/POIs).
  - `GET /journeys?from=…&to=…[&departure=…][&results=…]` (`from`/`to`: numerische HAFAS-IDs;
    `departure`: ISO-8601 mit Offset, Standard jetzt; `results`: 1–5, Standard 3) →
    `{journeys: [...], realtimeDataUpdatedAt}` (Rohdaten von `hafas-client`, ohne Stopovers,
    Hinweise und Tickets). Ungültige Parameter → **400**, HAFAS deaktiviert → **503**,
    Providerfehler (auch unbekannte ID oder Start gleich Ziel) → **502**.
  - `GET /departures?stop=…[&when=…][&duration=…][&results=…]` (`stop`: numerische HAFAS-ID;
    `when`: ISO-8601 mit Offset, Standard jetzt; `duration`: 1–240 Minuten, Standard 60;
    `results`: 1–20, Standard 10) → `{departures: [...], realtimeDataUpdatedAt}`. Bei
    Bahnhöfen kommen Abfahrten mehrerer Haltestellen/Steige zurück. Fehler wie bei `/journeys`.
  - Sauberes Beenden bei `SIGINT`/`SIGTERM`.
- Fehlt der User-Agent bei aktiviertem HAFAS, bricht der Start ab.
- Skripte: `dev` (tsx watch), `build` (tsc), `start` (`node dist/server.js`).

## 5. Frontend (`apps/frontend`)

```text
src/main.tsx                 React-Einstieg (StrictMode)
src/App.tsx                  Startseite mit Statusbereich und Link auf /api-docs/
src/components/BackendStatus.tsx   Erreichbarkeitsanzeige
src/components/DepartureBoard.tsx  Haltestellensuche und Abfahrtsliste
src/components/StopPicker.tsx      ÖBB-Haltestellensuche mit Auswahl bei Mehrdeutigkeit
src/components/JourneySearch.tsx   ÖBB-Verbindungen (Von/Nach/Zeit)
src/components/OebbDepartures.tsx  ÖBB-Abfahrtstafel
src/components/Chat.tsx            Chatfenster (Verlauf, Text- und Spracheingabe, Karten)
src/components/ChatText.tsx        sichere Darstellung der Modellantwort (Absätze, Listen, Fettdruck)
src/style.css                Gestaltung und responsive Regeln (Media Queries)
src/format.ts                Zeitformate (Europe/Vienna), Fehlertext-Helfer
src/api/client.ts            getHealth, searchStops, getDepartures, searchOebbStops,
                             getOebbJourneys, getOebbDepartures, postChat
src/types/api.ts             HealthResponse, Stop, Departure, Leg, Journey, ChatMessage,
                             ChatResponse
```

- `DepartureBoard`: Suchfeld (mind. 2 Zeichen) → bei einem Treffer direkt Abfahrten, bei mehreren
  Auswahlliste („welche Haltestelle meinst du?“). Zeigt die nächsten 15 Abfahrten (Linie, Richtung,
  Steig, Uhrzeit in `Europe/Vienna`), „(geplant hh:mm)“ bei Abweichung, „keine Echtzeit“ ohne
  Prognose, darunter Quelle und Stand mit „Aktualisieren“. Kein automatisches Nachladen
  (Fair-Use der Wiener Linien). Backend-Fehlertexte (`detail`) werden angezeigt.
- `StopPicker`: Suche über `/oebb/stops` (Enter oder „Suchen“); bei einem Treffer wird direkt
  gewählt, bei mehreren muss der Nutzer wählen. Eine neue Suche bricht die vorherige ab.
- `JourneySearch`: Start und Ziel über `StopPicker`, optional Abfahrtszeit (`datetime-local`,
  gilt als Wiener Zeit, leer = jetzt). Zeigt je Verbindung Datum, Zeiten, Dauer (geplant), Umstiege
  und alle Abschnitte mit Steig, „(geplant hh:mm)“ bei Abweichung, „keine Echtzeit“ ohne Prognose
  und „Fahrt entfällt“. Start gleich Ziel wird vor dem Abruf abgefangen.
- `OebbDepartures`: Haltestelle wählen → nächste 15 Abfahrten, „entfällt“ bei Ausfall, bei
  Bahnhöfen die genaue Haltestelle je Abfahrt, Quelle/Stand und „Aktualisieren“ (kein
  automatisches Nachladen).
- `Chat`: Eingabe (max. 2000 Zeichen, Enter sendet) und Verlauf. Der Verlauf liegt nur im
  Browser und wird bei jeder Anfrage mitgeschickt (letzte 20 Nachrichten). Die Antwort erscheint
  als Text (`ChatText`, nie als HTML) mit darunter `JourneyCard` bzw. den ersten 5 Abfahrten aus
  den Providerdaten sowie Quelle und Stand. Fehler (`detail` des Backends, z. B. `503` ohne
  Mistral-Konfiguration) erscheinen als Fehlermeldung im Verlauf. „Neuer Chat“ bricht eine
  laufende Anfrage ab und leert den Verlauf. Beispielfragen erscheinen bei leerem Verlauf.
  Nginx erlaubt für `/api/v1/chat` 150 s Antwortzeit.
- Spracheingabe (in `Chat`): siehe [5.1](#51-spracheingabe).
- Layout auf kleinen Bildschirmen: siehe [5.2](#52-responsives-layout).
- Geprüft nur mit einem Mock-Backend (Testdaten) im Browser: Auswahl bei mehreren Treffern,
  automatische Auswahl bei einem Treffer, Verbindungen mit Prognose/ohne Prognose/ausfallend,
  Abfahrten. Nicht geprüft: echtes Backend, Fehleranzeige. Mobilansicht: siehe 5.2.

- `api/client.ts`: Basis-URL aus `VITE_API_BASE_URL` (Standard `/api/v1`, abschließender
  `/` wird entfernt). `getHealth` wirft bei Nicht-2xx oder unerwarteter Antwortform
  (`status === 'ok'` und `service === 'smartin-backend'` werden geprüft).
- `BackendStatus`: ruft beim Mounten `getHealth` auf, Timeout 5 s (Abbruch per
  `AbortController`), zeigt „Backend wird geprüft …“ / „Backend erreichbar“ /
  „Backend momentan nicht erreichbar“ / „Backend antwortet nicht rechtzeitig“;
  räumt beim Unmount auf.
- Dev-Proxy (`vite.config.ts`): `/api/v1`, `/openapi.json` und `/api-docs/` (→ `/docs`)
  an `127.0.0.1:8000`.
- Produktion (`nginx.conf`, Port 8080): `/api/` und `/openapi.json` → `backend:8000`,
  `/api-docs/` → Backend-`/docs`, sonst SPA-Fallback auf `index.html`.
- `VITE_*`-Variablen sind öffentlich – keine Geheimnisse.
- Build: `npm run build` = `tsc --noEmit` + `vite build`. Es gibt noch keine Frontend-Tests; das Chatfenster wurde manuell im Browser gegen das echte
  Backend geprüft.

### 5.1 Spracheingabe

Die Spracherkennung läuft über die Web Speech API des Browsers (`SpeechRecognition` bzw.
`webkitSpeechRecognition`), nicht über das Backend. Es gibt dafür weder einen eigenen Endpunkt
noch Umgebungsvariablen oder zusätzliche Abhängigkeiten.

Ablauf:

1. Klick auf das Mikrofon startet die Aufnahme (Sprache `de-AT`, eine Äußerung, keine
   Zwischenergebnisse). Ein weiterer Klick beendet sie.
2. Der erkannte Text wird an den vorhandenen Text im Eingabefeld angehängt (insgesamt höchstens
   2000 Zeichen). Er wird **nicht automatisch gesendet** und kann vorher bearbeitet werden.
3. „Senden“ schickt nur den Text an `POST /api/v1/chat`, wie bei getippten Fragen.

- **Zahlwörter:** `normalizeGermanNumberWords()` wandelt ausgeschriebene Zahlen bis 9999 in
  Ziffern um, z. B. „Linie einundzwanzig“ → „Linie 21“. Zahlen als Teil eines Namens
  („Siebenhirten“) bleiben unverändert.
- **Abbruch:** Senden, „Neuer Chat“ und das Verlassen der Komponente brechen eine laufende
  Aufnahme ab. Während auf eine Antwort gewartet wird, ist das Mikrofon deaktiviert.
- **Fehler:** Eigene Meldungen gibt es für verweigerten Zugriff, keine erkannte Sprache, fehlendes
  Mikrofon und nicht erreichbaren Erkennungsdienst. Tippen bleibt immer möglich.
- **Ohne Browserunterstützung** ist der Knopf deaktiviert und ein Hinweis erscheint.
- **Voraussetzungen:** Mikrofonberechtigung und ein sicherer Kontext, also HTTPS oder `localhost`.
- **Datenschutz:** Je nach Browser wird Audio an dessen Spracherkennungsdienst übertragen. Das
  Smartin-Backend erhält kein Audio.

### 5.2 Responsives Layout

Alle Regeln stehen in `src/style.css`; die Komponenten sind für alle Bildschirmgrößen gleich.

| Media Query | Wirkung |
| --- | --- |
| `pointer: coarse` oder bis 600 px Breite | Knöpfe, Eingabefelder und der Link zur API-Dokumentation mindestens 44 px hoch |
| bis 500 px Höhe | kleinere Abstände (Smartphones im Querformat) |
| bis 600 px Breite | kompakte Überschrift und Abstände; „geplant“/„keine Echtzeit“ unter der Uhrzeit; Datum und Suchknopf untereinander |
| bis 480 px Breite | Chat-Eingabefeld über die volle Breite, Mikrofon und „Senden“ darunter |
| bis 440 px Breite | Abfahrten im Chat: Uhrzeit unter dem Fahrtziel |
| bis 340 px Breite | alle Abfahrtslisten: Uhrzeit unter dem Fahrtziel |

Ohne Media Query gilt: Lange Wörter und Links brechen um (`overflow-wrap: anywhere`), Textspalten
verwenden `minmax(0, 1fr)` und Eingabefelder `min-width: 0`. Das verhindert seitliches Scrollen und
sollte bei neuen Listen und Formularen beibehalten werden. Prüfergebnisse:
[verification.md](verification.md).

## 6. Betrieb

### 6.1 Docker Compose (`compose.yaml`)

| Service | Besonderheiten |
| --- | --- |
| `frontend` | Port nur an `127.0.0.1`; startet nach gesundem Backend |
| `backend` | Healthcheck auf `/api/v1/health`; `HAFAS_ADAPTER_URL=http://hafas-adapter:3001`; läuft als `appuser` |
| `hafas-adapter` | nur `expose` (nicht auf dem Host); `HAFAS_ENABLED` Standard `false` |
| `db` | Profil `db`; `postgres:17-alpine`, Volume `postgres_data` |

Das Backend hängt nicht von der DB ab. Befehle: `docker compose up --build`,
`docker compose --profile db up --build`, `docker compose down` (ohne `-v`, sonst
gehen DB-Daten verloren).

### 6.2 CI (`.github/workflows/ci.yml`)

Bei Push und Pull Request: Backend (`uv sync --frozen`, `ruff check`, `pytest`),
Node-Matrix `frontend`/`hafas-adapter` (`npm ci`, `npm run build`), Container
(`docker compose config --quiet`, `docker compose build`). Keine echten Provider-/KI-Aufrufe,
kein Deployment.

### 6.3 Evaluation und Infrastruktur

- `evaluation/cases.json`: vier Testfälle (`route-now`, `missing-origin`,
  `ambiguous-stop`, `provider-outage`) mit erwartetem Verhalten; noch kein Runner.
- `evaluation/fixtures/` und `results/`: nur Hinweise (Fixtures als Testdaten kennzeichnen).
- `infra/cloud-run`, `infra/postgres`: Hinweise; keine Cloud-Ressourcen angelegt.
  Ziel: Firebase Hosting + Cloud Run mit HAFAS-Adapter als Sidecar.

## 7. Auffälligkeiten und offene Punkte

Beim Durchsehen aufgefallen (keine Änderungen vorgenommen):

1. Die Verbindungssuche nutzt nur HAFAS (ÖBB); eine Verbindung über Wiener Linien gibt es nicht.
   Haltestellen-IDs der Quellen (DIVA bzw. HAFAS-ID) werden nicht zusammengeführt.
2. Der Adapter unterscheidet nicht zwischen Provider- und Eingabefehlern (z. B. unbekannte
   Haltestellen-ID): beides wird zu 502.
3. `CORS_ORIGINS` muss als JSON-Liste angegeben werden.
4. Der Adapter akzeptiert Anfragen von jedem im Netz erreichbaren Client
   (`0.0.0.0`, keine Authentifizierung); Schutz besteht nur dadurch, dass Compose den
   Port nicht veröffentlicht.
5. Nginx leitet `/api/` ohne explizite Zeitlimits weiter; das Backend-Healthcheck nutzt `localhost`.
6. Backend-Tests decken Bootstrap, Wiener-Linien- und HAFAS-Pfad (mit Mocks) ab; für den
   HAFAS-Adapter selbst und das Frontend existieren keine Tests.
7. Die Doku in `README.md` (Port 5173 für Frontend) bezieht sich auf den Host-Port;
   im Container lauscht Nginx auf 8080.
8. Der 15-s-Speicher ist prozesslokal. Der Datenstand der CSV wird nicht in der API angezeigt.
9. Die Haltestellenliste im Repository ist ein Momentstand und veraltet; es gibt keinen
   automatischen Aktualisierungsweg.

## 8. Erweiterungsleitfaden

- **Neuer Endpunkt:** Router in `app/api/`, in `main.py` einbinden, Antwortmodell
  per Pydantic, Fehlerfälle dokumentieren, Typen in `apps/frontend/src/types/api.ts`
  und Aufrufer in `src/api/client.ts` nachziehen.
- **Neue Fachlogik:** in `app/services/` (ohne FastAPI-Abhängigkeit), Provider-Rohdaten
  dort in `domain`-Modelle normalisieren; Provider-IDs und Echtzeitstatus erhalten.
- **KI-Werkzeuge:** dieselben Services wie die HTTP-Routen nutzen; Toolnamen/Argumente
  validieren, Anzahl der Aufrufe begrenzen.
- **Tabellen:** ORM-Modell in `app/persistence/`, in `migrations/env.py` importieren,
  Migration mit Alembic erzeugen und mit dem Team abstimmen.
- **Neue Daten-/Providerquelle:** Rohdaten im Provider, Normalisierung in einem Service (wie
  `services/departures.py`), gemeinsame Instanz in `api/deps.py`, Fair-Use-Grenzen im Service
  durchsetzen.
- **Neue Variable:** in `config.py`, `.env.example` und `compose.yaml` ergänzen.
