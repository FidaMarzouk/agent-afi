# Front-end en urgence (checkpoint du samedi 28/11 à 17h30)

À lire après PROMPT_SESSION.md. Checkpoint imminent : de l'étape 0, fais seulement `git pull`, `uv sync --extra openai` et `uv run pytest -q`, puis passe directement à ce qui suit, sans attendre mon « go ».

Branche `ui-chat`. Applique la section « Boîte à outils Claude » de PROMPT_SESSION.md : frontend-ui-engineering, taste-skill ou impeccable, accessibility-review, test dans Claude Browser.

Interface servie par FastAPI sur `/`, sans build et sans CDN (HTML, CSS et JS dans `apps/api/static`), comme Claude mais pour l'AFI :
- à gauche, les conversations et un bouton « Nouvelle conversation » ; à droite, le fil des messages et la zone de saisie ;
- bascule d'interface FR / AR (arabe en `dir=rtl`) ; l'agent répond dans la langue de la question (français, arabe, anglais, tunisien, arabizi) ;
- bouton micro : dictée par la reconnaissance vocale du navigateur (fr-FR, ar-TN, en-US), le texte s'affiche avant l'envoi ;
- trombone et glisser-déposer : envoi vers la boîte de dépôt, puis `import_file` (N2) et `check_dossier` ;
- rendu Markdown, tableaux compris ;
- pour chaque réponse : étiquette (legale, contractuelle, interne, recommandation), sources repliables (texte, article, version), calculs pas à pas, informations manquantes, avertissements ; carte « Validation requise » pour une action N2, avec Approuver et Rejeter si le rôle le permet ; refus N3 visible avec la préparation proposée ; « Projet à valider » sur les brouillons ;
- menu de l'utilisateur fictif (`data/fixtures/users.yaml`), indicateur du modèle utilisé, mention « Prototype : données FICTIVES » ;
- conversation vide : 4 suggestions cliquables : « Un marché de travaux de 350 000 DT relève-t-il de la procédure simplifiée ? », « L'AFI souhaite acquérir 50 ordinateurs. Aide-moi à préparer ce marché. », « Le marché est réalisé à 40 % alors que 65 % du délai est écoulé. Analyse la situation. », « Présente les marchés les plus critiques pour la Direction Générale. »

Backend : `POST /api/chat` {conversation_id, historique, message, user_id}, avec l'historique pour suivre « ce même marché » et les corrections. Version minimale de l'étape 8 : LLM local (Ollama, section LLM de PROMPT_SESSION.md) avec appels d'outils via le registre et le garde-fou ; en `LLM_PROVIDER=fake`, routage par mots-clés vers les mêmes outils. Une question hors sujet (« 2x + 5 = 15 ») est refusée poliment, avec un rappel du domaine. Endpoints d'upload et d'approbation N2.

Tests : endpoint, refus N3, refus hors sujet, réponse sourcée. Lance tous les tests, commit, pousse la branche, puis donne-moi la commande de lancement et l'URL. Ne modifie ni les règles ni les outils existants.
