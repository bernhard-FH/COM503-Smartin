# Späteres Deployment

Noch keine Cloud-Ressourcen, Deployment-Pipeline oder produktionsfertigen Manifeste.

Ziel: Frontend-Build auf Firebase Hosting; FastAPI auf Cloud Run mit dem
HAFAS-Adapter als Sidecar. Dort HAFAS_ADAPTER_URL=http://localhost:3001 setzen.
Die lokale Nginx-Konfiguration nutzt Compose-DNS und wird nicht auf Firebase übernommen.
Dort `/api/**` zu Cloud Run weiterleiten oder VITE_API_BASE_URL beim Build setzen
und CORS_ORIGINS im Backend auf die echte Frontend-Origin konfigurieren.

PORT wird vom Hosting übergeben. Secrets serverseitig bereitstellen.
Persistenz bei Bedarf separat (z. B. Cloud SQL); keine PostgreSQL-Daten im
flüchtigen Cloud-Run-Dateisystem ablegen. Kosten und Zugänge vor Provisionierung klären.
