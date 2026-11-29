# Sécurité de l'infrastructure (poste de démo)

> Audit de la nuit du 29/11/2026 (05:50 à 06:15), commit de départ `8dae656`. Périmètre : ce dépôt et le poste de démo
> (localhost, Docker local). Aucune valeur secrète dans ce document. Registre détaillé : `VULNERABILITY_REGISTER.md`.

- PostgreSQL + pgvector en Docker : port publié sur `127.0.0.1:5432` seulement (corrigé cette nuit, S-00) ; volume
  nommé `agent-afi_pgdata`.
- API : uvicorn sur `127.0.0.1:8000` (hors Docker en démo) ; dans Docker, publiée sur 127.0.0.1.
- Ollama : `localhost:11434` (GPU) ; ne reçoit que les données autorisées par la règle 10.
- Image Docker : `COPY . .` ; `.dockerignore` à compléter (S-08) avant tout partage d'image.
- Pas de cloud, pas de CI, pas de DNS ni de pare-feu modifiés.
- Sauvegarde : aucune sauvegarde automatique de la base de démo. Recréation possible (`afi init-db`, `afi ingest`,
  `afi importer-plan`) à partir des sources ; l'historique des conversations serait perdu. Restauration non testée.
