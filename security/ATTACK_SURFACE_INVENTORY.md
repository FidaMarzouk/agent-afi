# Inventaire de la surface d'attaque

> Audit de la nuit du 29/11/2026 (05:50 à 06:15), commit de départ `8dae656`. Périmètre : ce dépôt et le poste de démo
> (localhost, Docker local). Aucune valeur secrète dans ce document. Registre détaillé : `VULNERABILITY_REGISTER.md`.

| Entrée | Authentification | Contrôles | Fichier |
|---|---|---|---|
| `GET /`, `/static/*`, `/health`, `/api/info`, `/api/voix/config` | non | lecture seule, en-têtes de sécurité | `apps/api/main.py`, `routes_voix.py` |
| `GET /api/users` | non | liste des comptes FICTIFS (sans empreinte) | `main.py` (S-10) |
| `POST /api/login`, `/api/logout`, `GET /api/me` | — | scrypt, limite de débit par adresse et par compte, cookie HttpOnly SameSite=Strict | `main.py`, `security/auth.py` |
| `POST /api/chat` | oui | limite de débit, historique du serveur, garde-fou des outils, N2/N3, mode réel contrôlé | `main.py`, `agents/orchestrator/` |
| `GET/PATCH/DELETE /api/conversations/{id}`, `GET /api/conversations`, `POST /api/conversations/recherche` | oui | contrôle d'appartenance, audit | `apps/api/fichiers.py`, `memoire.py` |
| `POST /api/upload` (import N2), `POST /api/upload/discussion` | oui | taille, types, macros refusées, zip borné, nom assaini, appartenance (S-06) | `main.py`, `fichiers.py`, `tools/documents/` (S-01, S-02) |
| `GET /api/discussions/{id}/fichiers`, `GET /api/fichiers/generes/{id}` | oui | propriétaire vérifié | `fichiers.py` |
| `POST /api/transcribe`, `/api/upload/voix` | oui | limite de débit, taille, format par le contenu, durée, audio jamais écrit sur disque | `routes_voix.py`, `voix_engine.py` (S-03, S-04) |
| `GET/POST /api/validations…` | oui | rôles validateurs, demandeur ≠ validateur | `main.py`, `security/guard.py` |
| `GET /api/journal` | oui (3 rôles) | rôle vérifié | `main.py` |
| CLI `afi …` (dont `creer-compte`) | accès au poste | administrateur seulement | `apps/cli/main.py` |
| PostgreSQL 5432 | mot de passe de développement | lié à 127.0.0.1 (S-00 corrigé) | `docker-compose.yml` |
| Ollama 11434 | aucune | service local (hors dépôt) | — |

Frontières de confiance : navigateur ↔ API (cookie, origine) ; API ↔ LLM (règle 10, rédaction contrôlée) ;
documents et transcriptions (données, jamais instructions : `security/untrusted.py`).
