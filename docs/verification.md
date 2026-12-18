# Prüfung des Grundgerüsts – 18.12.2026

Erfolgreich geprüft:

- TypeScript-Prüfung und Produktionsbuild von Frontend und HAFAS-Adapter.
- Backend-Linting mit Ruff sowie zwei Tests: Start ohne externe Dienste inklusive
  OpenAPI-Vertrag und CORS-Preflight vom lokalen Frontend.
- Compose-Konfiguration und Bau aller drei Anwendungsimages.
- Gemeinsamer Compose-Start einschließlich optionaler PostgreSQL-Datenbank.
- HTTP-Zugriff auf Startseite, Health-Endpunkt, Swagger und OpenAPI über Nginx.
- Interner Health-Endpunkt des HAFAS-Adapters und HTTP 503 bei deaktiviertem HAFAS.
- Verbindung vom Backend zu PostgreSQL mit SELECT 1.

Der Teststack nutzte alternative Hostports 15173, 18080 und 15433.
Keine echten Verkehrs- oder Mistral-Abfragen, keine Cloud-Ressourcen angelegt.
Die CI-Konfiguration liegt vor; ein GitHub-Actions-Lauf wurde lokal nicht ausgeführt.
Anwendungsmigrationen, Browserinteraktion und Cloud-Deployment sind noch nicht geprüft.

Die Backend-Tests benötigen eine Umgebung, die die Thread-/Eventloop-Kommunikation
von Starlette TestClient erlaubt. In der eingeschränkten Sandbox blieb TestClient
hängen; außerhalb der Sandbox bestanden beide Tests. Die aktuelle Starlette-Version
meldet eine Deprecation-Warnung zur TestClient-Nutzung mit httpx.
