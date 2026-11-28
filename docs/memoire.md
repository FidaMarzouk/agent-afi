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
