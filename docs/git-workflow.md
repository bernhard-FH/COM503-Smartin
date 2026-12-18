# Git-Anleitung für unser Smartin-Team

**Unser Ablauf: Aufgabe auswählen → eigener Branch → Änderungen hochladen → Pull Request → Review → Merge.**

Ein **Branch** ist ein eigener Arbeitszweig. Ein **Commit** speichert einen Stand
lokal. Ein **Push** lädt diese Commits zu GitHub. Mit einem **Pull Request (PR)**
schlagen wir vor, die Änderungen in den gemeinsamen Stand `main` zu übernehmen.

1. **Einmalig: Projekt herunterladen.**

   Git installieren und in GitHub unser Repository öffnen. Unter **Code → HTTPS**
   die URL kopieren. Im Terminal `REPOSITORY-URL` durch diese URL ersetzen:

   ```bash
   git clone REPOSITORY-URL
   cd COM503-Smartin
   ```

   Falls Git beim ersten Commit danach fragt, den eigenen Namen und die eigene
   E-Mail-Adresse gemäß der Meldung konfigurieren. Den lokalen Projektstart erklärt
   die [README](../README.md).

2. **Für jede neue Aufgabe einen eigenen Branch erstellen.**

   Aufgabe im Team abstimmen und als GitHub Issue festhalten. Alle folgenden
   Befehle im Projektordner ausführen. Zuerst mit `git status` prüfen, ob noch
   ungespeicherte Änderungen vorhanden sind; diese vor einem Branchwechsel klären.
   Dann vom aktuellen `main` starten:

   ```bash
   git switch main
   git pull --ff-only
   git switch -c feat/verbindungskarten
   ```

   `feat/verbindungskarten` ist ein Beispiel. Für jede Aufgabe einen passenden,
   neuen Namen verwenden, etwa `feat/chat-eingabe` oder `fix/abfahrtszeit`.

3. **Entwickeln, prüfen und speichern.**

   Änderungen lokal ausprobieren. Frontend und HAFAS-Adapter jeweils mit
   `npm run build` prüfen; im Backend `uv run ruff check .` und `uv run pytest`.
   Diese Befehle im jeweiligen Anwendungsordner ausführen. Danach zurück im
   Projektordner die geänderten Dateien kontrollieren und gezielt speichern:

   ```bash
   git status
   git diff
   git add apps/frontend/src/App.tsx
   git diff --cached
   git commit -m "Verbindungskarten ergänzen"
   ```

   Dateipfad und Commit-Nachricht an die eigene Änderung anpassen. Weitere
   zugehörige Dateien ebenfalls mit `git add` auswählen. `git diff --cached`
   zeigt genau, was im nächsten Commit gespeichert wird.

4. **Änderungen zu GitHub hochladen.**

   Beim ersten Upload des Branches:

   ```bash
   git push -u origin feat/verbindungskarten
   ```

   Für weitere Commits auf demselben Branch genügt `git push`.

5. **Pull Request öffnen und prüfen lassen.**

   In GitHub **Compare & pull request** anklicken. Als Ziel **`main`** auswählen.
   Kurz beschreiben, was geändert und wie getestet wurde; das Issue verlinken.
   Einen Kollegen als Reviewer auswählen. Noch unfertige Arbeit als **Draft** markieren.

   Bei Rückmeldungen Änderungen auf demselben Branch committen und pushen;
   der PR aktualisiert sich automatisch. Falls GitHub einen veralteten Branch
   meldet, über **Update branch** aktualisieren. Bei Konflikten gemeinsam mit
   einem Kollegen lösen und anschließend erneut prüfen.

6. **Nach Freigabe zusammenführen.**

   Erst wenn ein Kollege zugestimmt hat, die automatischen Prüfungen erfolgreich
   und alle Rückfragen geklärt sind: **Squash and merge** auswählen.
   Anschließend den Branch über **Delete branch** in GitHub löschen.
   Für die nächste Aufgabe wieder bei Schritt 2 beginnen.

**Unsere Teamregeln:** Änderungen an `main` laufen über Pull Requests. Kleine
Aufgaben regelmäßig zusammenführen. API-Änderungen zwischen Frontend und Backend
vorher abstimmen. `.env`, Passwörter und API-Schlüssel bleiben lokal. Bei
Fehlermeldungen nachfragen; kein `push --force` oder `reset --hard` auf Verdacht.
