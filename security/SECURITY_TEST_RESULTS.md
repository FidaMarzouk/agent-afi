# Résultats des tests de sécurité

> Audit de la nuit du 29/11/2026 (05:50 à 06:15), commit de départ `8dae656`. Périmètre : ce dépôt et le poste de démo
> (localhost, Docker local). Aucune valeur secrète dans ce document. Registre détaillé : `VULNERABILITY_REGISTER.md`.

## Tests automatisés (exécutés)

`uv run pytest -q tests/test_securite_api.py tests/test_garde_fous_e2e.py tests/test_comptes_historique.py
tests/test_securite_cp2.py tests/test_voix_locale.py tests/test_mode_reel.py` : **90 réussis**. Suite complète :
voir `docs/journal_de_travail.md`. Garde-fous : **40/40** (`docs/rapport_garde_fous.md`).

| Domaine | Ce qui est vérifié | Test |
|---|---|---|
| IDOR conversations | A ne lit, ne renomme, ne supprime ni n'écrit dans la conversation de B ; dépôt de fichier refusé (S-06) | `test_comptes_historique.py` |
| Anonyme | 401 sur l'historique, le chat, la transcription | `test_comptes_historique.py`, `test_voix_locale.py` |
| Élévation de rôle | identité de la session seule (`user_id` du corps ignoré) ; rôles relus en base ; N2 validée par une autre personne | `test_securite_api.py`, `test_step3_garde_fou.py`, `test_garde_fous_e2e.py` |
| N2/N3 par injection | consigne cachée dans un message ou un document : signalée, ignorée ; actes réservés refusés ; contournement refusé | `test_garde_fous_e2e.py` (40 cas) |
| Transcription | le texte dicté va dans la zone de saisie, l'utilisateur l'envoie : même chemin qu'un message tapé | `test_voix_locale.py` |
| Rédaction LLM | chiffre inventé, rédaction éloignée, délai, panne → réponse déterministe | `test_mode_reel.py` |
| XSS | échappement avant `innerHTML` (revue de code) ; aucune erreur de console au parcours | revue + `scripts/parcours_ui.py` |
| CSRF, en-têtes, cookies | origine étrangère 403 ; CSP, nosniff, X-Frame-Options, Permissions-Policy ; cookie HttpOnly SameSite=Strict | `test_securite_api.py`, `test_securite_cp2.py` |
| Limites | taille du corps, débit (chat, dépôt, connexion, voix), durée et taille de l'audio | `test_securite_api.py`, `test_voix_locale.py` |
| Fichiers malveillants | macros refusées, zip borné, nom assaini, type vérifié par le contenu | `test_fichiers_formats.py`, `test_voix_locale.py` |
| Docker et secrets | ports sur 127.0.0.1 ; aucun motif de clé ; `.env`, `data/corpus/afi/`, `modeles/` ignorés | `test_securite_cp2.py` |

## Contrôles manuels (exécutés)

- `docker port agent-afi-db-1` : `0.0.0.0:5432` avant, `127.0.0.1:5432` après (S-00).
- Motifs de secrets (clés OpenRouter, Anthropic, AWS, GitHub, Hugging Face, Slack, clés privées) : 0 dans les
  fichiers suivis, 0 dans `git log --all -p`.
- SBOM CycloneDX 1.5 : `security/rapports/sbom.cyclonedx.json` (119 composants, `uv export`).
- Requêtes de la revue : IDOR (404), CSRF (403), `chunked` (S-03 confirmé), `/api/users` anonyme (S-10).

## Non exécuté, et pourquoi

- `bandit`, `semgrep --metrics=off`, `pip-audit` : installation (`uv tool install`) refusée par le contrôle de
  permissions de Claude Code ; non contourné. `gitleaks`, `osv-scanner`, `trivy` : absents. Pas de SARIF.
- CVE des dépendances : pas d'audit (outil absent).
- Bombes S-01, S-02, S-04 : non lancées sur le serveur de démo (risque de le faire tomber).
- PDF malveillant (boucles dans pypdf) ; mode `LLM_MODE=agents` (non actif) ; lecteur d'écran.
