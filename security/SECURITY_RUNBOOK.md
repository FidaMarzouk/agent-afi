# Runbook de sécurité (démo)

> Audit de la nuit du 29/11/2026 (05:50 à 06:15), commit de départ `8dae656`. Périmètre : ce dépôt et le poste de démo
> (localhost, Docker local). Aucune valeur secrète dans ce document. Registre détaillé : `VULNERABILITY_REGISTER.md`.

## Avant la démo

1. `docker port agent-afi-db-1` → doit afficher `127.0.0.1:5432` seulement. Sinon : `docker compose up -d db`
   (le volume est conservé).
2. `git status` : aucun fichier de `data/corpus/afi/` ni `modeles/` suivi ; `.env` jamais ajouté.
3. `uv run pytest -q` (tout vert) et `uv run python scripts/eval_garde_fous.py` (40/40).
4. Le badge de l'interface affiche « LLM local actif » (Ollama sur `localhost`).

## Pendant la démo

- Serveur bloqué (fichier piégé, S-01 à S-04) : arrêter puis relancer
  `uv run uvicorn apps.api.main:app --host 127.0.0.1 --port 8000`.
- Compte bloqué 60 s après des erreurs de mot de passe : attendre ou prendre le compte de secours (`juriste_2`).
- Moteur LLM en panne : les réponses passent en « mode secours » (déterministe) ; rien à faire.

## Incident

- Journal d'audit : `GET /api/journal` (rôles autorisés) ou table `audit_log` ; chaîne d'empreintes à vérifier.
- Fuite suspectée de la clé `LLM_API_KEY` : la révoquer chez le fournisseur (Sifu), puis remplacer dans `.env`.

## Outils à lancer (avec l'accord de Sifu)

```bash
uvx bandit -r apps agents core rag security tools -f sarif -o security/rapports/bandit.sarif
uvx semgrep --metrics=off --config p/python --config p/owasp-top-ten --sarif -o security/rapports/semgrep.sarif .
uv export --no-hashes --all-extras > var/req.txt && uvx pip-audit -r var/req.txt
gitleaks detect --redact -r security/rapports/gitleaks.json
```
