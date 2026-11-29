# Mémoire des conversations

- Les conversations sont conservées **côté serveur** (tables `conversations`, `conversation_messages`), par
  utilisateur. L'historique stocké **fait foi** : les réponses « assistant » envoyées par le client sont ignorées
  (impossible d'injecter un faux historique). Pour une conversation inconnue du serveur, seules les questions de
  l'utilisateur envoyées par le navigateur sont reprises.
- À chaque question : les faits (marché, montant, nature, secteur) sont extraits de **toute** la conversation ; le
  LLM reçoit les 8 derniers échanges et une **mémoire structurée** (`ctx["memoire"]`) : nombre d'échanges, premières
  et dernières questions antérieures, articles cités, outils utilisés, refus d'actions réservées, validations
  demandées, fichiers joints.
- Routes : `GET /api/conversations`, `GET /api/conversations/{id}`, `DELETE /api/conversations/{id}` (supprime
  aussi les fichiers joints). Une conversation d'un autre utilisateur répond 404.
- Code : `agents/orchestrator/memoire.py` ; branchement dans `POST /api/chat`. Tests : `tests/test_memoire_conversation.py`.
- Reste possible : afficher dans l'interface la liste des conversations du serveur (aujourd'hui l'interface garde
  aussi sa copie locale), et un résumé rédigé par le LLM pour les conversations très longues.

## Comptes et historique par utilisateur (CP2, lot 3, 29/11/2026)

- **Comptes** : table `users` (rôles, directions, niveau) et table privée `identifiants` (empreinte scrypt seulement,
  jamais renvoyée par l'API). Création par l'administrateur seulement, sur le poste du serveur :
  `uv run afi creer-compte <id> --libelle "…" --role <rôle>` (mot de passe saisi masqué, 12 caractères minimum,
  audité `compte_cree`). Pas d'inscription publique. Les comptes FICTIFS de démonstration viennent de
  `data/fixtures/users.yaml` (`afi init-db`).
- **Hachage** : scrypt conservé (accepté par l'OWASP) : `N = 2^14`, `r = 8`, `p = 1`, sel aléatoire de 16 octets,
  empreinte de 32 octets, comparaison à temps constant (`security/auth.py`) ; un compte inconnu passe par une
  empreinte leurre (même temps de réponse). Passage à Argon2id non fait : il ajoute une dépendance pour un gain
  faible ici. L'OWASP recommande `N = 2^17` pour scrypt : à relever en production (choix noté dans
  `docs/DECISIONS_NUIT.md`).
- **Historique** : tables `conversations` et `conversation_messages`, liées au compte. Routes : `GET
  /api/conversations` (les siennes), `POST /api/conversations/recherche` (titre et contenu ; en POST pour que le texte
  cherché n'apparaisse pas dans les journaux d'accès), `GET`, `PATCH` (renommer) et `DELETE
  /api/conversations/{id}`. Contrôle d'appartenance côté serveur sur chaque route ; une conversation d'un autre
  compte répond « introuvable » (404), comme une conversation absente, et la tentative est auditée
  (`conversation_refusee`). Créations, renommages, suppressions audités.
- **Contexte par compte** : le LLM ne reçoit que la conversation en cours de l'utilisateur connecté (historique du
  serveur, 4 derniers échanges pour la rédaction) ; jamais de mélange entre comptes.
- **Conservation** : prototype : jusqu'à suppression par l'utilisateur ; durée à fixer par l'AFI avant tout usage
  réel (proposition : 12 mois, purge par commande d'administration à écrire). Le journal d'audit garde questions
  et réponses (règle 9) ; les journaux techniques (accès HTTP) ne contiennent pas le contenu des messages.
