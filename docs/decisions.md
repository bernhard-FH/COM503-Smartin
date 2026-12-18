# Architekturentscheidungen

1. **Monorepo mit getrennten Builds.** Python und TypeScript behalten eigene
   Werkzeuge und Lockdateien. Ein Root-Buildsystem ist aktuell nicht erforderlich.
2. **FastAPI mit Modulen.** KI und Routing bleiben zunächst Teil des Backends.
3. **Node.js-Adapter.** hafas-client wird in seiner nativen Laufzeit verwendet.
   Ausgehende Provider-Aufrufe müssen explizit aktiviert werden.
4. **Optionale Persistenz.** PostgreSQL benötigt das Compose-Profil `db`.
   Migrationen sind die einzige Quelle für das Anwendungsschema.
5. **Keine Cloud-Provisionierung.** Zunächst reproduzierbarer lokaler Betrieb.
   Dockerfiles sind vorbereitet; Cloud-Deployment und dessen Kosten folgen separat.
6. **Kleine technische Ausgangsbasis.** Kein Training, Vektorspeicher,
   Hintergrund-Worker oder Benutzerlogin ohne konkreten Anwendungsbedarf.
