# Lokale Datenbank

PostgreSQL ist im Compose-Profil `db` vorbereitet. Start im Repository-Root:

```sh
docker compose --profile db up --build
```

Daten bleiben im Volume `smartin_postgres_data`. `docker compose down` erhält sie.
Zugangsdaten aus `.env.example` gelten nur lokal. Schemaänderungen ausschließlich
über `apps/backend/migrations`, keine zweite Schemaquelle in Init-SQL pflegen.
Noch keine Anwendungstabellen oder Startabhängigkeit von PostgreSQL.
