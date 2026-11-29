# Audit des secrets

> Audit de la nuit du 29/11/2026 (05:50 à 06:15), commit de départ `8dae656`. Périmètre : ce dépôt et le poste de démo
> (localhost, Docker local). Aucune valeur secrète dans ce document. Registre détaillé : `VULNERABILITY_REGISTER.md`.

- `.env` : ignoré par git, jamais commité (vérifié dans tout l'historique). Il contient la clé `LLM_API_KEY` (non lue,
  non affichée) : envoyée seulement au moteur configuré (Ollama local en démo).
- Motifs de clés (OpenRouter, Anthropic, AWS, GitHub, Hugging Face, Slack, clés privées) : 0 dans les fichiers suivis
  et 0 dans `git log --all -p`. Test permanent : `tests/test_securite_cp2.py::test_aucun_secret_ni_donnee_interne_dans_le_depot`.
- Empreintes scrypt des comptes FICTIFS dans `data/fixtures/users.yaml` : mot de passe de démo commun, assumé et
  documenté (`docs/securite.md`) ; à remplacer hors démo.
- Mot de passe PostgreSQL de développement en clair dans `docker-compose.yml` : base liée à 127.0.0.1 ; à changer
  hors démo.
- `gitleaks` non exécuté (absent) : recherche faite par motifs, moins complète.
