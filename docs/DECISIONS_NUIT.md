# Décisions prises pendant la nuit du 29/11/2026 (mode nuit de `PROMPT_CP2.md`)

Chaque décision : l'option retenue (la plus sûre que les sources permettent) et les autres options, pour Sifu.

| # | Sujet | Retenu | Autres options | Pourquoi |
|---|---|---|---|---|
| 1 | Modèles vocaux (cible 6 s pour 10 s d'audio, processeur) | `small` (détection, FR/EN) + `whisper-small-tunisian-derja-ct2` (arabe, tunisien) | `large-v3-turbo` (14 s, WER FR 4,7 %) ; `whisper-tn-int8` (10 s pour 11,6 s) ; Whisper sur le GPU (la carte de 4 Go est prise par Ollama) | seuls les `small` tiennent la cible ; les grands restent réglables dans `.env` |
| 2 | Termes métier pour Whisper | `hotwords` seuls | `initial_prompt` (consigne) | l'`initial_prompt` faisait perdre la partie anglaise d'une phrase mixte, à WER égal |
| 3 | Mode réel | le LLM rédige un brouillon déterministe, sous contrôle | laisser le LLM appeler les outils (300 s) | formule recommandée par la consigne ; contrôle de fidélité ajouté après une invention constatée |
| 4 | Identifiants de conversation | UUID v4 du navigateur + contrôle d'appartenance serveur | identifiants créés par le serveur ; format imposé (cassait le dépôt de fichiers et les tests de mémoire) | la sécurité repose sur l'appartenance, vérifiée à chaque route |
| 5 | Hachage des mots de passe | scrypt conservé (`N = 2^14`) | Argon2id (nouvelle dépendance) ; `N = 2^17` (recommandation OWASP pour scrypt) | consigne : Argon2id seulement sans risque ; relever `N` au passage en production |
| 6 | Recherche dans l'historique | `POST` avec le texte dans le corps | `GET ?q=` | le texte cherché n'est pas écrit dans les journaux d'accès |
| 7 | Durée de conservation des conversations | jusqu'à suppression par l'utilisateur (prototype) | 12 mois avec purge | à fixer par l'AFI ; noté dans `docs/memoire.md` |
