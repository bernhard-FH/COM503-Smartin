# Smartin – KI-Routenplaner für Wien

Monorepo für den COM503-Prototyp: Webfrontend, FastAPI-Backend, Node.js-HAFAS-Adapter
und optionale PostgreSQL-Datenbank. Lokal sind keine Cloud-Konten oder API-Schlüssel
zum Starten nötig.

Neu im Team? Die [kurze Git-Anleitung](docs/git-workflow.md) erklärt unseren
gemeinsamen Ablauf vom ersten Download bis zum Pull Request.
Für die Arbeit mit KI-Coding-Assistenten gelten die [Projekthinweise in AGENTS.md](AGENTS.md).

## Aktueller Stand

- React/TypeScript-Frontend mit Chat; unter „Weitere Einstellungen“ (aufklappbar) stehen
  Backend-Status, direkte Abfahrts- und Verbindungsabfragen und die API-Dokumentation.
- FastAPI mit Health-Endpunkt, OpenAPI und konfigurierbarem CORS.
- Wiener Linien: Haltestellensuche (`GET /api/v1/stops`) und Echtzeit-Abfahrten
  (`GET /api/v1/departures`) mit Abfahrts-Board im Frontend.
- ÖBB-HAFAS: Haltestellensuche (`GET /api/v1/oebb/stops`), Verbindungssuche
  (`GET /api/v1/oebb/journeys`) und Abfahrten (`GET /api/v1/oebb/departures`), nur mit
  `HAFAS_ENABLED=true` und gesetztem `HAFAS_USER_AGENT`; sonst `503`. Das Frontend bietet dazu
  Formulare für Verbindungen und Abfahrten.
- Interner HAFAS-Adapter mit Health-Endpunkt, Haltestellen-, Verbindungs- und Abfahrtssuche.
  Externer Zugriff ist standardmäßig deaktiviert.
- PostgreSQL über ein optionales Compose-Profil; Alembic für spätere Migrationen.
- Domainmodelle, KI-Systemprompt, Evaluationsfälle und CI als Ausgangspunkt.

- Chat-Endpunkt `POST /api/v1/chat` mit Mistral Function Calling und Chatfenster im
  Frontend (Antworttext plus Verbindungs- und Abfahrtskarten aus den Providerdaten).
- Spracheingabe im Chat, unter „Weitere Einstellungen“ wählbar: Browser (Standard) oder Voxtral
  von Mistral (`POST /api/v1/transcriptions`, kann Kosten verursachen). Browser: abhängig von
  Mikrofonberechtigung. Der erkannte Text kann vor dem Senden bearbeitet werden. Der Browser
  kann Audio an seinen Spracherkennungsdienst übertragen; das Smartin-Backend erhält den Text.
  Voxtral: Die Aufnahme geht über das Backend an Mistral und wird von Smartin nicht gespeichert.
- Standort (GPS) im Chat, nur nach Freigabe im Browser: Smartin findet die nächste passende
  Haltestelle, z. B. für „Wann fährt die nächste U6 in meiner Nähe?“. Die KI erhält Haltestellen
  und Entfernungen, nicht die Koordinaten. Benötigt HTTPS oder `localhost`.

**Noch nicht implementiert:** Anwendungstabellen.
Der Health-Endpunkt bestätigt ausschließlich, dass der Backend-Prozess läuft.

## Schnellstart mit Docker

Voraussetzung: Docker Engine oder Docker Desktop mit Docker Compose v2.
Im Repository-Root:

```sh
cp .env.example .env
docker compose up --build
```

- Frontend: http://localhost:5173
- Backend: http://localhost:8000/api/v1/health
- API-Dokumentation: http://localhost:8000/docs
- Über den Frontend-Proxy: http://localhost:5173/api/v1/health

Der erste Build lädt Images und Abhängigkeiten herunter. Der HAFAS-Adapter ist
nur im Compose-Netz erreichbar. Die Startseite zeigt den Chat; ob das
Backend erreichbar ist, steht unter „Weitere Einstellungen“ (grüner oder roter Punkt).

Mit Datenbank:

```sh
docker compose --profile db up --build
```

PostgreSQL ist dann lokal auf Port 5432 erreichbar. Anmeldedaten stehen in `.env`.
Daten liegen im benannten Volume und bleiben bei `docker compose down` erhalten.
Die lokalen Beispielzugänge nicht für öffentlich erreichbare Deployments verwenden.

Stoppen:

```sh
docker compose down
```

## Aufbau

```text
apps/frontend/             React, TypeScript, Vite; Produktionsbuild mit Nginx
apps/backend/app/api/      Öffentliche HTTP-Endpunkte
apps/backend/app/domain/   Anbieterunabhängige Datenmodelle
apps/backend/app/services/ Anwendungslogik und spätere Normalisierung
apps/backend/app/providers/HTTP-Clients zu externen Diensten
apps/backend/app/ai/       KI-Orchestrierung und Prompts
apps/backend/app/persistence/ DB-Verbindung und spätere ORM-Modelle
apps/backend/migrations/   Alle Anwendungsschema-Migrationen
apps/hafas-adapter/        Node.js-Grenze zu hafas-client
infra/                    Hinweise zu DB und Cloud-Deployment
evaluation/               Testanfragen, Fixtures und Messergebnisse
docs/                     Architektur und Entscheidungen
.github/workflows/        CI ohne Deployment oder externe API-Abfragen
```

Jede Anwendung hat eigene Abhängigkeiten und eine eigene Lockdatei. npm-Projekte
mit `npm ci`, das Backend mit `uv sync --frozen` installieren.

## Entwicklung ohne Docker

Voraussetzungen: Node.js 22 (mindestens 22.12), Python 3.12 und uv 0.14.0.
`.env` im Repository-Root wird vom Python-Backend geladen. Der lokal gestartete
Node.js-Adapter benötigt bei Aktivierung HAFAS-Variablen separat in seiner Umgebung.
In jeweils eigenen Terminals, beginnend im Repository-Root:

```sh
cd apps/backend
uv sync --frozen
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

```sh
cd apps/frontend
npm ci
npm run dev
```

```sh
cd apps/hafas-adapter
npm ci
npm run dev
```

Vite leitet `/api/v1` an localhost:8000 weiter. Der Adapter lauscht auf Port 3001.
Für ein getrennt gehostetes Frontend kann `VITE_API_BASE_URL` beim Build gesetzt
werden. Dort niemals geheime Schlüssel hinterlegen.

## Datenbankmigrationen

Es existieren noch keine Anwendungstabellen. Modelle unter `app/persistence/`
anlegen und in `migrations/env.py` importieren. Dann mit gestarteter Datenbank:

```sh
cd apps/backend
uv run alembic revision --autogenerate -m "create application tables"
uv run alembic upgrade head
```

Alternativ nach dem Erstellen der Migrationen die Images neu bauen und innerhalb
von Compose `docker compose exec backend alembic upgrade head` ausführen.
Migrationen werden bewusst nicht bei jedem Backend-Start automatisch ausgeführt.

## Externe Dienste aktivieren

- **ÖBB HAFAS:** erst Zugang und Nutzbarkeit prüfen, dann `HAFAS_ENABLED=true` und
  einen echten Projektlink oder Kontakt als `HAFAS_USER_AGENT` in `.env` setzen.
  Anschließend `docker compose up -d hafas-adapter`. Das Backend ruft
  den Adapter dann über `/api/v1/oebb/stops?query=Wien%20Hbf` und
  `/api/v1/oebb/journeys?origin=<id>&destination=<id>` und
  `/api/v1/oebb/departures?stop=<id>` ab (echte Providerdaten, IDs aus
  der Haltestellensuche). Der Adapter selbst ist nicht öffentlich erreichbar.
- **Mistral:** `MISTRAL_API_KEY` und ein im Konto verfügbares `MISTRAL_MODEL`
  serverseitig konfigurieren (Modell mit Function-Calling-Unterstützung). Erst ein
  Aufruf von `POST /api/v1/chat` ruft Mistral auf, nicht der Start oder der Healthcheck;
  ohne Konfiguration antwortet der Endpunkt mit `503`. API-Nutzung kann Kosten
  verursachen, Tests verwenden nur Mocks.
- **Wiener Linien:** öffentliche OGD-Schnittstelle ohne Schlüssel, bereits angebunden
  (`WIENERLINIEN_BASE_URL`). Haltestellenliste unter `apps/backend/data/`. Fair Use:
  Abfragen je Haltestelle höchstens alle 15 Sekunden (im Backend umgesetzt). Datenherkunft
  wird bei den Abfahrten angezeigt. Details: [docs/code-dokumentation.md](docs/code-dokumentation.md).

## Datenquellen und Lizenzen

- **Wiener Linien (Haltestellenliste und Echtzeit-Abfahrten):** Open Government Data der Wiener
  Linien über die Datendrehscheibe der Stadt Wien, Lizenz CC BY.
  Namensnennung: „Datenquelle: Stadt Wien – data.wien.gv.at; Wiener Linien“.
  Details und Stand der Haltestellenliste: [apps/backend/data/README.md](apps/backend/data/README.md).
  Lizenzversion und genauer Wortlaut sind noch auf der Datensatzseite bei data.gv.at zu bestätigen.
- **ÖBB (HAFAS):** Abfragen laufen über die Bibliothek `hafas-client` mit dem ÖBB-Profil, einer
  inoffiziellen Schnittstelle. Nutzungsbedingungen und Lizenz der Daten sind noch nicht geprüft;
  vor einer öffentlichen Nutzung klären. `HAFAS_USER_AGENT` identifiziert das Projekt.
- Die Datenherkunft wird im Frontend bei den Abfahrten und Verbindungen sowie im Seitenfuß angezeigt.

## Prüfen

```sh
cd apps/backend
uv run ruff check .
uv run pytest
```

In beiden Node-Anwendungen jeweils `npm run build` ausführen.
Im Repository-Root prüft `docker compose config --quiet` die Compose-Datei.
CI führt diese Prüfungen ebenfalls durch und baut alle drei Containerimages.

## Nächste Schritte

1. Echte Verkehrsquellen mit einigen Beispielanfragen prüfen.
2. Verbindungen normalisieren und strukturiert über das Backend ausgeben.
3. Chat verbessern (z. B. Abfahrten nach Linie filtern, Prompt und Evaluationsfälle schärfen).
4. Evaluation und bei Bedarf Persistenz ergänzen.

Noch keine Cloud-Ressourcen angelegt. Deployment-Hinweise und Kostenentscheidungen
stehen in `infra/cloud-run/README.md`.

Code-Überblick: [docs/code-dokumentation.md](docs/code-dokumentation.md).
Lokale Prüfergebnisse: [docs/verification.md](docs/verification.md).
