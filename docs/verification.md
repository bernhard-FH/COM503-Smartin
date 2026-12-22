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

# Prüfung des responsiven Layouts – 22.12.2026

Automatisierter Browserlauf in Microsoft Edge gegen den Vite-Entwicklungsserver. Alle
API-Antworten waren gekennzeichnete Testdaten, auch mit sehr langen Haltestellennamen.

| Ansicht | Größen (px) |
| --- | --- |
| Smartphone Hochformat | 320×568, 360×800, 390×844, 430×932 |
| Smartphone Querformat | 568×320, 844×390 |
| Tablet | 768×1024 |
| Desktop | 1280×800 |

Erfolgreich geprüft:

- Kein seitliches Scrollen und keine abgeschnittenen Inhalte in allen acht Größen. Vorher war die
  Seite im Hochformat mit langen Namen rund 467 px breit.
- Tippflächen auf Smartphones und Tablet mindestens 44 px hoch.
- Chat, Abfahrten und Verbindungssuche bedienbar, keine JavaScript-Fehler.
- Desktop-Ansicht im Vergleich vorher/nachher ohne sichtbare Layoutänderung.
- TypeScript-Prüfung und Produktionsbuild des Frontends.

Nicht geprüft: echte Smartphones, Safari/iOS, Bildschirmtastatur und echtes Backend. Das Testskript
ist nicht Teil des Repositorys.

# Prüfung der Spracheingabe – 22.12.2026

Erfolgreich geprüft:

- Spracheingabe mit echtem Mikrofon in Mozilla Firefox (manueller Test).
- Umwandlung von Zahlwörtern in Ziffern anhand von Beispielen.

Nicht dokumentiert geprüft: andere Browser, Smartphones und die einzelnen Fehlermeldungen.
