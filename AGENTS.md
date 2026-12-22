# Hinweise für KI-Coding-Assistenten

Diese Regeln gelten für das gesamte Smartin-Repository. Lies vor Änderungen die
[README](README.md), den [Git-Workflow](docs/git-workflow.md) und die betroffenen
Dateien. Beachte zusätzliche `AGENTS.md` in Unterordnern für deren Bereich.

## Projekt und Ziel

Smartin ist ein COM503-Studienprototyp für KI-gestützte Fahrplanauskunft in Wien.
Nutzer können Verbindungen per Chat und per Spracheingabe im Browser erfragen.
Wir arbeiten mit zwei Frontend- und zwei Backend-Entwicklern in einem Monorepo.
Bevorzuge kleine, verständliche Änderungen, die sich gemeinsam lokal starten lassen.

Implementiert sind Abfahrten (Wiener Linien, ÖBB), Verbindungssuche (ÖBB), Chat mit
Mistral Function Calling, Spracheingabe und ein responsives Frontend. ÖBB-Abfragen und Chat
benötigen Konfiguration. Sprachausgabe und Anwendungstabellen sind noch nicht implementiert.
Prüfe den aktuellen Code, bevor du Funktionen als vorhanden beschreibst.

## Aufbau und Grenzen

| Bereich | Aufgabe |
| --- | --- |
| `apps/frontend/` | React, TypeScript, Vite; Chat und strukturierte Verbindungskarten |
| `apps/backend/app/api/` | FastAPI-Endpunkte unter `/api/v1` |
| `apps/backend/app/domain/` | Gemeinsame fachliche Datenmodelle |
| `apps/backend/app/services/` | Verbindungssuche, Normalisierung und Bewertung |
| `apps/backend/app/providers/` | HTTP-Clients zu Verkehrsquellen und HAFAS-Adapter |
| `apps/backend/app/ai/` | Mistral-Anbindung, Prompts und Function Calling |
| `apps/backend/app/persistence/` | SQLAlchemy-Modelle und DB-Verbindung |
| `apps/backend/migrations/` | Alembic-Migrationen für das Anwendungsschema |
| `apps/hafas-adapter/` | Node.js/Fastify-Service für `hafas-client` mit ÖBB-Profil |
| `infra/`, `docs/`, `evaluation/` | Betriebshinweise, Architektur und Evaluation |

- Das Frontend spricht mit FastAPI. Provider, KI und Datenbankzugriffe laufen
  serverseitig. Zugangsdaten gehören nicht ins Frontend.
- Die Anwendungslogik bleibt im Backend. HTTP-Routen und KI-Werkzeuge verwenden
  dieselben Services. Der Node.js-Adapter kapselt die JavaScript-Bibliothek.
- API-Änderungen zwischen Frontend und Backend abstimmen. Anfrage, Antwort und
  Fehlerfälle dokumentieren; betroffene Typen und Aufrufer gemeinsam aktualisieren.
  FastAPIs OpenAPI-Dokumentation muss die tatsächliche Schnittstelle beschreiben.
- Neue Services, Frameworks oder größere Abhängigkeiten nur bei konkretem Bedarf
  einführen. Bestehende Architekturentscheidungen stehen in `docs/decisions.md`.

## Arbeitsweise und Git

- Vor Beginn `git status` und den aktuellen Branch prüfen. Vorhandene Änderungen
  anderer Personen erhalten; nicht ungefragt verwerfen, überschreiben oder stashen.
- Pro Aufgabe einen kurzen Branch wie `feat/chat-eingabe` oder `fix/abfahrtszeit`
  verwenden. Änderungen an `main` werden über Pull Requests übernommen.
- Nur die angefragte Aufgabe umsetzen. Unabhängige Refactorings und Formatierungen
  vermeiden. Bei unklaren Anforderungen erst den betroffenen Code prüfen und nur
  bei wesentlichen offenen Entscheidungen nachfragen.
- Commits und Pushes nur auf ausdrücklichen Auftrag durchführen. PRs oder Merges
  ebenfalls nur im beauftragten Umfang ausführen. Nie Branch Protection umgehen.
- Ein Merge benötigt mindestens ein Review, erfolgreiche CI und geklärte
  Rückfragen. Keine Force-Pushes, History-Rewrites oder destruktiven Git-Befehle
  ohne ausdrückliche Freigabe.
- Am Ende kurz nennen: Änderungen, ausgeführte Prüfungen und offene Punkte.
  Nicht ausgeführte Prüfungen oder ungetestete Funktionen klar kennzeichnen.

## Entwicklung und Prüfungen

Voraussetzungen: Node.js 22 ab 22.12, Python 3.12 und uv 0.14.0.
Jede Anwendung besitzt eigene Abhängigkeiten und eine eigene Lockdatei.

| Arbeitsordner | Installation | Prüfung | Entwicklungsserver |
| --- | --- | --- | --- |
| `apps/frontend/` | `npm ci` | `npm run build` | `npm run dev` |
| `apps/hafas-adapter/` | `npm ci` | `npm run build` | `npm run dev` |
| `apps/backend/` | `uv sync --frozen` | `uv run ruff check .` und `uv run pytest` | `uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000` |

- Bei Abhängigkeitsänderungen die passende `package-lock.json` oder `uv.lock`
  mit dem Paketmanager aktualisieren. Lockdateien nicht von Hand bearbeiten.
- Im Repository-Root startet `docker compose up --build` die Anwendungen.
  `docker compose --profile db up --build` startet zusätzlich PostgreSQL.
  Eine vorhandene `.env` erhalten; eine neue bei Bedarf aus `.env.example` anlegen.
- Standardadressen: Frontend `http://localhost:5173`, Backend-Dokumentation
  `http://localhost:8000/docs`, Health-Endpunkt `/api/v1/health`.
- Bei Compose-/Docker-Änderungen `docker compose config --quiet` und die
  betroffenen Container-Builds prüfen. Bei Änderungen über mehrere Anwendungen
  zusätzlich den betroffenen Ablauf im gemeinsamen Stack testen.
- Tests passend zur Änderung ausführen. Für neue fachliche Logik und Fehlerfälle
  gezielte Tests ergänzen. CI benötigt keine echten Verkehrs- oder KI-Abfragen.
  Ein erfolgreicher Healthcheck bestätigt nur den laufenden Prozess.

## Verkehrs- und KI-Daten

- Fahrzeiten, Linien, Bahnsteige und Verspätungen aus Providerdaten übernehmen.
  Keine Fahrplandaten durch das Sprachmodell erfinden lassen.
- Haltestellen über Provider-IDs führen. Quellen nicht allein über gleiche Namen
  zusammenführen. Geplante und prognostizierte Zeiten getrennt erhalten.
- Zeitstempel mit Zeitzone verwenden; Wiener Anfragen in `Europe/Vienna`
  interpretieren. Fehlende Echtzeitdaten bedeuten nicht automatisch Pünktlichkeit.
- Mehrdeutige oder unvollständige Nutzeranfragen durch Rückfragen klären.
  Provider-Ausfälle mit verständlichen Fehlern behandeln; HTTP-Aufrufe begrenzen
  und mit Zeitlimits versehen. Datenquelle und Aktualität kenntlich machen.
- KI-Toolnamen und Argumente vor Ausführung validieren. Nur fest definierte
  Funktionen erlauben und die Anzahl der Tool-Aufrufe begrenzen.
- Testdaten als solche kennzeichnen; für automatisierte Tests Fixtures oder Mocks
  verwenden. Keine echten Provideraufrufe beim Start oder Healthcheck auslösen.

## Datenbank, Secrets und externe Aktionen

- Schemaänderungen ausschließlich über Alembic in `apps/backend/migrations/`.
  Migrationen vor Anwendung prüfen und zwischen Backend-Entwicklern abstimmen.
  Bestehende Migrationen, die bereits geteilt oder angewendet wurden, nicht umschreiben.
- Keine Datenbankdateien oder lokalen Volumes versionieren. Datenbank-Resets,
  Löschungen und `docker compose down -v` benötigen eine ausdrückliche Freigabe.
- API-Schlüssel, Passwörter und persönliche Daten weder committen noch in Logs,
  Prompts oder Antworten ausgeben. `.env.example` enthält nur Beispielwerte;
  neue Variablen dort dokumentieren. `VITE_*`-Werte sind öffentlich.
- HAFAS ist standardmäßig deaktiviert. Aktivierung und echte Abfragen nur im
  beauftragten Umfang mit geklärtem Zugang und passendem `HAFAS_USER_AGENT`.
- Ein vorhandener API-Schlüssel ist keine Zustimmung zu kostenpflichtigen Tests.
  Kostenpflichtige Aufrufe, Cloud-Provisionierung, Deployments und Änderungen an
  GitHub-Zugriffen oder Repository-Sichtbarkeit benötigen einen ausdrücklichen Auftrag.

Bei Änderungen an Setup, Schnittstellen oder Verhalten die betroffene Dokumentation
mitpflegen. KI-generierten Code vor Übernahme genauso sorgfältig prüfen wie eigenen.
