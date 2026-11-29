# PROMPT CP2 : de la version actuelle à la version finale du checkpoint 2

Le checkpoint 2 a lieu dimanche 29/11, avec l'équipe présente à ESPRIT avant 10:00. **Gel des fonctionnalités à 08:30.**

Travaille en autonomie, lot par lot, dans l'ordre ci-dessous. Tu ne t'arrêtes qu'aux points **STOP**.

---

## Règles de travail

1. **Lis d'abord en entier :**
   - `CLAUDE.md` ;
   - dans `docs/` : `architecture.md`, `securite.md`, `grille_evaluation_jury.md`, `journal_de_travail.md` ;
   - ce fichier ;
   - les deux directives `docs/directives/DIRECTIVE_DESIGN.md` et `docs/directives/DIRECTIVE_SECURITE.md`.
2. **En cas de conflit, l'ordre de priorité est :**
   1. les règles non négociables de `CLAUDE.md` : garde-fous, N3 sans outil, rien d'inventé (articles, seuils, délais), confidentialité des données internes AFI ;
   2. ce fichier ;
   3. les deux directives.
3. **Branches :** une branche par lot, créée depuis `main`. Fusion dans `main` quand tous les tests passent, puis push. Pull request avec `gh` si disponible. Jamais de push forcé.
4. **Horaires :** au début de chaque lot, regarde l'heure (`Get-Date -Format HH:mm`) et respecte les créneaux. **À 08:30, quoi qu'il arrive, passe au lot 6.**
5. **Honnêteté :** ne dis jamais qu'une chose est faite ou testée sans l'avoir vérifiée.
6. **Boîte à outils :**
   - Utilise les skills et plugins Claude installés localement : design front, accessibilité, tests navigateur (Playwright), revue de code, sécurité.
   - Sifu autorise les outils locaux de sécurité : `bandit`, `semgrep --metrics=off`, `pip-audit` ou `osv-scanner`, `gitleaks`. Installe-les avec `uv tool install` ou `pipx`, sans toucher aux dépendances du projet.
   - **Aucun contenu du projet vers un service tiers** : Figma, Vercel, 21st, Canva, Strix cloud, API d'IA externes.
   - Les données internes AFI ne vont qu'au moteur local.
7. **STOP**, tu t'arrêtes dans ces cas :
   - (a) à la fin de l'audit de sécurité (lot 5), pour présenter le plan de correction ;
   - (b) devant une décision que ce fichier ne couvre pas : propose 2 ou 3 options simples, avec ta recommandation ;
   - (c) quand une commande échoue deux fois ;
   - (d) avant toute action destructive : suppression de données, ou remise à zéro d'une base autre qu'une base de test.
8. **Après chaque lot :**
   - ajoute une entrée à la fin de `docs/journal_de_travail.md` ;
   - mets à jour la section « Avancement » de `CLAUDE.md` ;
   - donne un compte rendu de 3 lignes à Sifu.

---

## Mode nuit : Sifu dort, tu travailles seul (prioritaire sur les STOP)

Tu n'attends jamais Sifu. À la place des STOP :

- **STOP (a), audit de sécurité :** écris les constats et le plan dans `security/REMEDIATION_PLAN.md`. Corrige ensuite les failles critiques et élevées dont la correction ne change pas le comportement attendu en démo, chacune avec son test. Le reste reste dans le plan, marqué « en attente de Sifu ».
- **STOP (b), décision non couverte :** choisis l'option la plus sûre que les sources permettent. Note-la avec les autres options dans `docs/DECISIONS_NUIT.md`, puis continue.
- **STOP (c), commande qui échoue deux fois :** essaie une autre approche. Si le point reste bloqué, note pourquoi dans le journal et passe au point suivant.
- **STOP (d), action destructive :** ne la fais pas. Note-la dans `docs/DECISIONS_NUIT.md`.

Et en plus :

- Chaque lot terminé est fusionné dans `main` et poussé : rien ne reste seulement sur ce PC.
- Environ toutes les heures, ajoute une entrée courte dans `docs/journal_de_travail.md` : fait, en cours, prochaine étape.
- Gel à 08:30 au plus tard.
- À la fin, écris `docs/RAPPORT_NUIT.md` :
  - ce qui marche, et comment démarrer ;
  - les résultats des tests ;
  - ce qui manque ;
  - les décisions prises pendant la nuit ;
  - les 5 premières choses que Sifu doit vérifier ;
  - la liste des tests manuels au micro.
- À la fin, laisse le serveur démarré sur http://127.0.0.1:8000.

---

## Lot 0 : préparation (10 min)

1. Copie ce fichier à la racine du dépôt sous le nom `PROMPT_CP2.md`, et les deux directives dans `docs/directives/`. Supprime `docs/JALON2_VOIX_LOCALE.md` (abandonné). Commit.
2. `git fetch origin`, puis :
   - liste les branches distantes (`git branch -r`) et les pull requests ouvertes (`gh pr list`) ;
   - repère `origin/amen` (la voix) et toute branche ou PR d'un collègue sur les comptes utilisateurs ou la mémoire du chat.
3. Vérifie que `main` contient la clôture du jalon 1 (BGE, clause, garde-fous). Sinon, STOP.
4. Vérifie les services :
   - `docker compose up -d db` ;
   - Ollama : `ollama ps`, avec le modèle `afi-qwen3-4b` (`qwen3:4b-instruct-2507-q4_K_M`) ;
   - `.env` : `EMBEDDING_PROVIDER=bge`, `RERANKER_PROVIDER=fake`.

---

## Lot 1 : intégrer la voix d'Amen (04:20 – 05:15)

**Source :** la branche `origin/amen` (https://github.com/Iheeeb/agent-afi/tree/amen). Elle suit `ENVOI_VOIX_LOCALE.md` : modèles, endpoint `/api/transcribe`, tests. Amen l'a testée chez lui, mais pas sur la version de référence.

1. **Lis le diff complet** (`git diff origin/main...origin/amen`) et ses fichiers (`docs/rapport_voix.md`, tests, `data/eval/voix/`).
   - Classe chaque fichier : ajout, point d'extension ou socle.
   - Un fichier du socle modifié n'est accepté que si c'est un ajout pur. Sinon, STOP avec des options.
2. **Fusionne :** crée la branche `integration-voix` depuis `main`, puis `git merge origin/amen`. En cas de conflit :
   - `uv.lock` : prendre la version de `main`, puis relancer `uv lock` ;
   - `.env.example` et `apps/api/main.py` : garder les deux côtés ;
   - piliers : prendre la version de `main`.
3. **Modèles sur ce PC :**
   - si le dossier converti `modeles/whisper-tn-int8` (environ 1,6 Go) a été fourni par Amen, copie-le au lieu de reconvertir ;
   - sinon, convertis-le (section C2 d'`ENVOI_VOIX_LOCALE.md`), plus `large-v3-turbo` via faster-whisper ;
   - mesure le temps et la mémoire.
4. **Remarque reçue du jury : interface entièrement en français, langue automatique.**
   - Supprimer le bouton FR / ع en haut à droite. Toute l'interface est en français.
   - Supprimer le sélecteur de langue à côté du micro (`#voixlang`, et les 3 boutons Auto / FR-EN / عربي-تونسي s'ils existent). Le mode automatique est le seul mode.
   - Zone de saisie et bulles en `dir="auto"` : l'arabe s'aligne à droite, le français et l'anglais à gauche.
   - La réponse est rédigée dans la langue du message de l'utilisateur, tapé ou dicté (règle « Style des réponses » de `CLAUDE.md`, que tu ne modifies pas).
   - Mets à jour `scripts/capture_ui.py` et les tests d'interface concernés : adapte seulement ce qui vérifiait les éléments supprimés, note-le dans le journal, et n'affaiblis aucun autre test.
5. **Voix automatique qui tolère l'alternance des langues**, y compris de l'arabe ou du tunisien avec des mots français ou anglais, et l'inverse. Formule recommandée :
   - détecter la langue sur l'audio avec `large-v3-turbo` (détection seule) ;
   - arabe → modèle tunisien (entraîné sur l'alternance tunisien ↔ français) ; français ou anglais → `large-v3-turbo` ;
   - si la probabilité de détection est inférieure à 0,7 (cas mixtes), transcrire avec les deux modèles et garder celle qui a la meilleure confiance moyenne (`avg_logprob`), en mesurant le surcoût ;
   - transmettre les termes métier à Whisper (`initial_prompt`, plus `hotwords` si disponible) ;
   - le texte s'affiche dans la zone de saisie, l'utilisateur le relit, puis l'envoie ;
   - `STT_PROVIDER=local` par défaut si le test du point 6 passe. La dictée du navigateur n'apparaît plus dans l'interface : repli désactivé, réglable dans `.env`.
6. **Tests :**
   - tous les tests verts, anciens et ceux d'Amen ;
   - rejoue sur ce PC le test des 10 phrases par langue d'Amen (`data/eval/voix/`) : WER et CER par langue, temps par phrase ;
   - s'il n'y a pas de phrases à alternance (AR+FR, TN+FR, FR+EN), ne bloque pas : liste-les dans le rapport et prépare pour Sifu une liste de tests manuels au micro ;
   - **cible : 6 s maximum pour une phrase de 10 s.** Sinon, mesure le modèle de repli `TheBiggyBang/whisper-small-tunisian-derja-ct2` et motive le choix.
7. Mets à jour `docs/rapport_voix.md` avec les chiffres de ce PC, puis fusion dans `main` et push.

---

## Lot 2 : mode réel, qualité et latence (05:15 – 06:00)

**But :** plus de « LLM : fake » en démo. Tout tourne sur le vrai moteur, sans sacrifier ni la qualité ni le temps de réponse.

1. **Recherche :** BGE-M3 pour les vecteurs, reranker coupé sur processeur (décision de fin du jalon 1 : 4 à 5 min par question). On garde la recherche hybride : plein texte, vecteurs et fusion RRF.
2. **LLM local Ollama** sur la carte graphique, avec `afi-qwen3-4b` (`qwen3:4b-instruct-2507-q4_K_M`). Mesure d'abord le chemin actuel sur :
   - les 4 questions d'accueil ;
   - les 25 questions de `C:\Users\HP\Desktop\version IHEB\Plan_de_test_chatbot_AFI.docx` ;
   - les cas de `docs/grille_evaluation_jury.md`.
3. **Si le temps de réponse dépasse le budget du point 4,** applique cette formule recommandée :
   - **Routage et outils déterministes.** Le routeur actuel choisit le sous-agent et les outils. Le LLM n'appelle pas d'outils : c'était la cause des 300 s mesurées.
   - **Règles, délais, seuils :** moteur déterministe, jamais le LLM.
   - **Le LLM rédige seulement la réponse finale**, dans la langue de l'utilisateur, à partir de : la question, les derniers échanges de la conversation, la sortie des outils, et les 5 meilleurs passages.
   - **Réglages :** température basse, contexte limité, réponse courte qui commence par la réponse. `keep_alive` long et préchauffage du modèle au démarrage du serveur.
   - **Vérification :** `verify_citations`, et aucun article, chiffre ou délai absent des passages ou des outils.
   - **Repli :** en cas d'échec ou de délai dépassé (par exemple 25 s), afficher la réponse déterministe actuelle. Jamais d'écran vide. Le journal d'audit indique le chemin utilisé.
   - **Affichage progressif** de la réponse (streaming), si le temps le permet.
   - Consigne cette décision dans la section « Décisions » de `CLAUDE.md`, et ajoute une note datée dans `docs/architecture.md`.
4. **Budgets cibles sur ce PC :**
   - réponse texte : 15 s maximum pour 9 questions sur 10 ;
   - premier mot affiché en 5 s maximum, si streaming ;
   - transcription de la voix : 6 s maximum.
5. **Qualité :**
   - rejoue `questions_eval.yaml`, les garde-fous (**40/40 obligatoire**) et le plan de test de 25 questions ;
   - rejoue les cas de la grille : 50 ordinateurs, 40 % / 65 %, marchés critiques pour la DG, hors sujet, relances, corrections, tableau à la demande, analyse de document ;
   - écris le tableau dans `docs/rapport_mode_reel.md` : question, chemin (LLM ou secours), temps, verdict ;
   - le badge en haut de l'interface affiche l'état réel (« LLM local actif » ou « mode secours »), jamais « fake ».
6. **Données :**
   - on reste sur les données réelles disponibles : corpus juridique, collecte publique, plan prévisionnel interne ;
   - les marchés d'exécution restent FICTIFS, et marqués comme tels, tant qu'Iheb ou l'AFI n'a pas fourni les données de contrats. Rien n'est inventé ;
   - les tests automatiques restent en `fake` (inchangé).

---

## Lot 3 : comptes et historique par utilisateur (06:00 – 06:50)

0. **Si un collègue a déjà poussé** une branche ou une PR sur ce sujet (vu au lot 0), intègre-la selon les règles d'`INTEGRER_SON_TRAVAIL.md` (ajouts, rien de cassé) au lieu de tout réécrire, puis complète ce qui manque.
1. **Base privée des comptes** (PostgreSQL, tables dédiées) :
   - seul l'administrateur crée les comptes, pas d'inscription publique (c'est un outil interne) ;
   - les 6 comptes FICTIFS existants restent, avec le même mot de passe de démo ;
   - hachage : garder le scrypt en place (accepté par l'OWASP) et documenter ses paramètres. Argon2id seulement si le changement n'ajoute aucun risque ;
   - rôles et séparation des tâches inchangés, identité toujours définie côté serveur.
2. **Historique, comme dans Claude :**
   - tables conversations et messages liées à l'utilisateur ;
   - panneau de gauche : liste groupée (Aujourd'hui, Hier, 7 derniers jours, Plus ancien), recherche, nouvelle conversation, renommer, supprimer (seulement ses propres conversations) ;
   - reprise d'une conversation avec son contexte : ce sont les relances et corrections testées par la grille du jury.
3. **Contexte par compte :** chaque appel au LLM ne reçoit que la conversation en cours de l'utilisateur connecté (les N derniers échanges). Jamais de mélange entre comptes.
4. **Sécurité dès la conception :**
   - contrôle d'appartenance côté serveur sur chaque route (pas d'IDOR) ;
   - identifiants impossibles à deviner ;
   - limites de taille et de débit ;
   - contenu des messages jamais écrit dans les journaux techniques ;
   - audit des créations et suppressions ;
   - données internes AFI jamais envoyées à l'extérieur ;
   - durée de conservation documentée.
5. **Tests :**
   - l'utilisateur A ne peut ni lire, ni renommer, ni supprimer une conversation de B, même en changeant l'identifiant ;
   - un visiteur anonyme est refusé ;
   - les conversations sont toujours là après redémarrage du serveur ;
   - le contexte est bien repris quand on rouvre une conversation.

---

## Lot 4 : interface (06:50 – 07:45)

**Références :** `docs/directives/DIRECTIVE_DESIGN.md` (à appliquer) et le dépôt Dalila de l'équipe C1 : https://github.com/emna-g/dalila-knowledge-rag

1. **Dalila :**
   - clone-la en lecture seule, hors de notre dépôt : `C:\Users\HP\Desktop\version IHEB\dalila-ref` ;
   - étudie seulement l'interface : mise en page, composants, animations, états, typographie, interactions ;
   - rien de son contenu, de sa base de connaissances ni de ses données n'entre dans notre projet ;
   - écris `docs/design/REFERENCES_DALILA.md` : ce qui est repris (quel motif) et ce qui ne l'est pas (pourquoi).
2. **Pile inchangée :**
   - HTML, CSS et JS servis par FastAPI, sans build ni CDN ;
   - la CSP actuelle est respectée ;
   - charte AFI conservée : palette, logo en haut à gauche jamais recoloré, Arial ou police système, arabe en repli système ;
   - la directive l'emporte sur l'ancien choix « glassmorphism » : un effet verre discret, seulement là où il se justifie.
3. **À livrer au minimum, dans cet ordre :**
   - jetons de design (couleurs sémantiques, espacements 4/8 px, rayons, ombres, typographie), en clair et en sombre, avec un bouton de thème ;
   - barre latérale de l'historique (lot 3), repliable, en tiroir sur mobile ;
   - zone de saisie soignée : micro avec état d'enregistrement, durée, niveau sonore, arrêt, transcription en cours et texte modifiable ; pièce jointe ; Envoyer ;
   - messages : la réponse d'abord, étiquettes juridiques, sources dépliables, tableaux lisibles, bouton copier, mention « projet à valider », cartes de validation N2 existantes ;
   - états vides, chargement (squelettes), erreurs, notifications (toasts) ;
   - palette de commandes Ctrl+K : nouvelle conversation, recherche dans l'historique, raccourcis ;
   - animations sobres, avec `prefers-reduced-motion` ;
   - affichage adapté à 1440, 1024, 768 et 390 px ;
   - accessibilité : clavier, focus visible, ARIA, contraste AA.
4. **Audit :** pour chaque point de la directive, écris dans `docs/design/AUDIT_UI.md` s'il est fait, non pertinent pour cet outil (et pourquoi), ou reporté. N'ajoute rien qui ne serve pas l'utilisateur : la directive le demande elle-même.
5. **Vérification :**
   - captures Playwright avant et après, en clair et en sombre, aux 4 largeurs ;
   - 0 erreur console, aucun bouton mort ;
   - parcours complet : connexion → question → voix → réponse → historique → déconnexion.

---

## Lot 5 : audit et durcissement de sécurité (07:45 – 08:30)

**Directive :** `docs/directives/DIRECTIVE_SECURITE.md`, avec la note « Important » de Sifu.

**Périmètre autorisé :** ce dépôt et l'environnement local uniquement. Pas de test destructif, pas de déni de service, pas de service tiers.

1. **Découverte et modèle de menaces,** sur le code réel : API, connexion, comptes, historique, `/api/transcribe`, téléversement de documents, RAG, LLM local, Docker, secrets, dépendances.
2. **Outils locaux,** s'ils s'installent : `bandit`, `semgrep --metrics=off`, `pip-audit` ou `osv-scanner`, `gitleaks`. Résultats en SARIF, et SBOM CycloneDX si possible. Dis clairement ce qui n'a pas tourné, et pourquoi.
3. **Tests ciblés :**
   - IDOR sur les conversations ;
   - élévation de rôle ;
   - contournement de N2 ou N3 par injection, dans un message, un document ou une transcription ;
   - fuite entre comptes ;
   - XSS dans les messages et l'historique ;
   - CSRF, en-têtes, cookies ;
   - limites de taille et de débit ;
   - fichiers audio et documents malveillants.
4. **STOP :** présente à Sifu les constats (confirmés ou à vérifier) et le plan de correction par priorité. Attends son « go ».
5. **Corrections :** les critiques et élevées d'abord, chacune avec un test de non-régression. N'affaiblis jamais un contrôle pour faire passer un test.
6. **Rapports dans `security/` :** les 12 fichiers de la directive, sans aucune valeur secrète.
   - À compléter entièrement : `SECURITY_ASSESSMENT`, `VULNERABILITY_REGISTER`, `SECURITY_TEST_RESULTS`, `RESIDUAL_RISK`.
   - Si le temps manque, les autres restent courts et honnêtes (« non réalisé : raison »).

---

## Lot 6 : gel et checkpoint (08:30 – 09:15)

Plus aucune nouvelle fonctionnalité : seulement des corrections.

1. **Contrôles :** tous les tests, `verifier-base` (0 erreur), garde-fous 40/40, évaluation de la qualité, test de la voix.
2. **Démo :** parcours complet dans le navigateur, avec Ollama et BGE réels. Liste les points de panne possibles et le repli de chacun : mode secours du LLM, saisie au clavier si le micro ne marche pas, compte de secours.
3. **`docs/CHECKPOINT-2.md` :**
   - ce qui est fait, ce qui manque, les principaux risques ;
   - le script de démo de 3 minutes ;
   - la commande unique de démarrage ;
   - la liste pour la vidéo de secours : quoi filmer, dans quel ordre.
4. **Documentation :** `README.md` à jour (démarrage, architecture, limites), et `docs/MISE_A_JOUR_EQUIPE.md` avec un « Message à envoyer ».
5. **Livraison :** fusion dans `main`, tag `cp2`, push. Compte rendu final à Sifu en 10 lignes maximum.

---

## Ordre de coupe si le temps manque

1. On réduit d'abord la profondeur de l'interface (lot 4). On garde l'interface française, l'historique, les états et l'affichage adapté. On reporte la palette de commandes, le thème sombre et les animations.
2. Puis les rapports de sécurité secondaires, en version courte.
3. Puis l'affichage progressif de la réponse (streaming).

**Ne jamais couper :** tests verts, garde-fous 40/40, voix qui fonctionne, mode réel avec repli, isolation entre comptes, lot 6.
