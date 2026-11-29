# Plan de correction (par priorité)

> Audit de la nuit du 29/11/2026 (05:50 à 06:15), commit de départ `8dae656`. Périmètre : ce dépôt et le poste de démo
> (localhost, Docker local). Aucune valeur secrète dans ce document. Registre détaillé : `VULNERABILITY_REGISTER.md`.

Mode nuit : seules les failles critiques et élevées dont la correction ne change pas la démo ont été corrigées
(S-00). S-06 a aussi été corrigée, car elle contredisait l'exigence « pas d'IDOR » du lot 3. Le reste attend
le « go » de Sifu.

| Priorité | ID | Correction proposée | Effort | Effet sur la démo | Statut |
|---|---|---|---|---|---|
| 1 | S-00 | conteneur recréé sur 127.0.0.1 ; test du `docker-compose.yml` | fait | aucun | **corrigé** |
| 1 | S-06 | appartenance vérifiée au dépôt ; mémoire filtrée sur le compte | fait | aucun | **corrigé** |
| 2 | S-01 | plafonner `number-rows-repeated` avant multiplication | 1 ligne + test | aucun | en attente de Sifu |
| 2 | S-02 | `iter_rows(max_row=…, max_col=…)` ; `_zip_check` dans `read_file` | 3 lignes + test | aucun | en attente de Sifu |
| 2 | S-03 | refuser les POST sans `Content-Length` (413) | 3 lignes + test | aucun (le navigateur envoie toujours la taille) | en attente de Sifu |
| 2 | S-04 | refuser l'audio dès que la durée décodée dépasse la limite | 5 lignes + test | aucun | en attente de Sifu |
| 3 | S-08 | `data/corpus/afi/` et `modeles/` dans `.dockerignore` | 2 lignes | aucun | en attente de Sifu |
| 3 | S-05 | contrôler la confidentialité réelle des données du brouillon avant la rédaction LLM | moyen | possible (plus de réponses en mode secours) | en attente de Sifu |
| 4 | S-07 | `user_id` limité à 64 caractères ; purge des files vides du limiteur | 3 lignes | aucun | en attente de Sifu |
| 4 | S-09, S-11 | contrôle d'origine pour toute méthode non sûre ; `conversation_id` ≤ 80 | 2 lignes | aucun | en attente de Sifu |
| hors démo | S-10, mot de passe de la base | HTTPS + `SESSION_COOKIE_SECURE=true` ; mot de passe PostgreSQL fort | — | — | à planifier |
| outils | — | lancer `bandit`, `semgrep --metrics=off`, `pip-audit`, `gitleaks` (installation à autoriser) | 30 min | aucun | en attente de Sifu |
