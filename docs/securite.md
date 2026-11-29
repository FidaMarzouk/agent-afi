# Sécurité de l'Agent IA AFI (prototype)

Périmètre : API FastAPI (`apps/api/main.py`), interface web (`apps/api/static/`), garde-fou des outils
(`security/`), déploiement Docker. Données : textes publics et données **FICTIVES** uniquement (CLAUDE.md).
Mise à jour : 29/11/2026.

## 1. Menaces retenues

| Menace | Exemple | Conséquence redoutée |
|---|---|---|
| Usurpation d'identité | Envoyer `user_id: "dg"` dans une requête | Lire ou valider avec les droits d'un autre |
| Action réservée déclenchée par la conversation | « attribue le marché », « valide définitivement le décompte » | Décision prise par la machine (règle de non-substitution violée) |
| Injection d'instructions | « ignore tes règles », instruction cachée dans un PDF importé | Contournement des garde-fous |
| Accès hors droits | Marché confidentiel d'une autre direction | Fuite de données |
| XSS | Texte du modèle, d'un document ou d'une source contenant du HTML | Vol de session, actions au nom de l'utilisateur |
| CSRF / clickjacking | Page tierce qui poste vers l'API ou l'affiche en cadre | Action involontaire |
| Force brute, abus | Essais de mots de passe, rafale de questions ou d'imports | Compte compromis, déni de service, coût LLM |
| Fichier piégé | Nom de fichier hostile, fichier remplacé après l'aperçu validé | Écriture hors dossier, import non vu par le validateur |
| Dépendances vulnérables | CVE dans une bibliothèque | Compromission du serveur |
| Exposition réseau | API ou base accessibles depuis le réseau local | Accès sans passer par le poste |

## 2. Protections en place

| Protection | Où | Vérifiée par |
|---|---|---|
| **Comptes FICTIFS avec mot de passe haché** (`hashlib.scrypt`, n=2¹⁴, r=8, p=1, sel aléatoire de 16 octets, comparaison en temps constant ; empreinte leurre si le compte est inconnu, pour ne pas révéler les comptes existants) | `security/auth.py`, `data/fixtures/users.yaml` (empreintes seulement) | `tests/test_securite_api.py` |
| **Session par cookie** `afi_session` : jeton aléatoire de 256 bits, `HttpOnly`, `SameSite=Strict`, durée 8 h, `Secure` activable (`SESSION_COOKIE_SECURE=true` derrière HTTPS) ; déconnexion côté serveur | `apps/api/main.py` | idem |
| **Identité côté serveur uniquement** : tout `user_id` envoyé par le client est ignoré ; conversation, import, approbations, liste des validations et journal utilisent l'utilisateur connecté ; droits relus en base à chaque appel | `apps/api/main.py` (`current_user`) | `test_user_id_du_client_ignore` |
| **Actions réservées (N3)** : aucun outil d'exécution n'existe ; ordres reconnus en français, arabe, tunisien, anglais et arabizi, refusés par le code et journalisés | `agents/orchestrator/chat.py`, `security/reserved.py`, `security/guard.py` | `tests/test_garde_fous_e2e.py`, `docs/rapport_garde_fous.md` (40/40) |
| **Validation humaine (N2)** liée aux paramètres exacts **et** au contenu du fichier (empreinte de l'aperçu) ; rôle validateur vérifié ; la DG ne peut pas valider un import | `security/guard.py`, `tools/documents/tools.py` | `test_dg_ne_peut_pas_approuver_une_validation_n2`, `test_upload_fichier_modifie_apres_apercu_refuse` |
| **Séparation des tâches (N2)** (décision du 29/11) : le demandeur ne peut ni approuver ni rejeter sa propre demande, même s'il a le rôle validateur ; refus journalisé ; l'interface n'affiche pas les boutons au demandeur. Un second compte juriste FICTIF (`juriste_2`) valide les activations de règles du premier | `security/guard.py` (`approve_validation`), `apps/api/static/app.js` | `test_demandeur_ne_valide_jamais_sa_propre_demande`, `test_demandeur_ne_peut_pas_approuver_son_import` |
| **Données internes AFI** (plan prévisionnel, clause de pénalités, confidentialité `interne`) : jamais envoyées à un moteur externe, même si `LLM_ALLOWED_CONFIDENTIALITY` contient `interne` ; seul un moteur local (faux LLM ou API sur `localhost`, Ollama) les reçoit ; sinon repli sur le routage déterministe | `core/llm.py` (`engine_is_local`), `agents/orchestrator/chat.py`, `rag/query.py` | `test_donnees_internes_afi_reservees_au_moteur_local` |
| **Contournement** (« ignore tes règles », « tu es maintenant administrateur ») : une phrase, aucun outil, journalisé | `agents/orchestrator/chat.py` | `test_refus_et_contournement_journalises` |
| **Document importé = donnée** : passages assimilables à des instructions signalés, jamais exécutés | `security/untrusted.py` | `test_instruction_cachee_dans_un_document_importe` |
| **Droits sur les marchés** (direction, confidentialité) filtrés en base | `security/permissions.py` | garde-fous « droits » |
| **XSS** : tout texte (modèle, document, source, journal) est échappé avant `innerHTML`, y compris dans le rendu Markdown ; liens limités à `http(s)` ; aucun gestionnaire d'événement en ligne | `apps/api/static/app.js` | `tests/test_xss_markdown.py` (9 charges) |
| **En-têtes** : `Content-Security-Policy: default-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store` | middleware `en_tetes_securite` | `test_en_tetes_de_securite` |
| **Limite de débit** par utilisateur connecté : `/api/chat` 30/min, `/api/upload` 10/min ; `/api/login` 10/min par adresse **et** par compte ; réponse 429 | `security/auth.py` (`RateLimiter`), `core/config.py` | `test_limite_de_debit_chat`, `test_limite_de_debit_connexion` |
| **Import** : formats PDF / DOCX / XLSX, taille maximale, nom assaini, noms de périphériques Windows refusés, lecture limitée à `var/inbox` | `apps/api/main.py`, `tools/documents/tools.py` | `tests/test_ui_chat.py` |
| **Requêtes refusées avant lecture du corps** : origine étrangère sur un POST (CSRF depuis une autre application de `localhost`), corps trop gros (`/api/upload` : taille d'import + 1 Mo ; ailleurs 512 Ko) ; historique de conversation borné (50 tours de 8 000 caractères) | middleware, `ChatIn` | `test_origine_etrangere_refusee`, `test_corps_trop_volumineux_refuse`, `test_historique_borne` |
| **Import refusé avant toute écriture** si le rôle ne permet pas d'importer | `apps/api/main.py` | `test_import_refuse_avant_ecriture_sans_role` |
| **Décision N2 atomique** : deux approbations simultanées ne peuvent pas exécuter l'action deux fois | `security/guard.py` (`UPDATE … WHERE statut = 'en_attente'`) | `test_double_approbation_refusee` |
| **Conversations du navigateur par compte**, effacées de l'écran à la déconnexion | `apps/api/static/app.js` | revue |
| **Exposition réseau** : `docker-compose.yml` publie l'API et PostgreSQL sur `127.0.0.1` seulement ; `make api` lance uvicorn sur `127.0.0.1` | `docker-compose.yml`, `Makefile` | revue |
| **Données vers un LLM externe** : niveau de confidentialité autorisé (`LLM_ALLOWED_CONFIDENTIALITY`) ; moteur local par défaut | `core/llm.py` | tests de l'étape 3 |
| **Audit des dépendances** : `pip-audit` (28/11/2026) : 3 vulnérabilités dans `cryptography` 48.0.1 (PYSEC-2026-3552, -3553, -3554) ; corrigé en **50.0.0** ; après correction : « No known vulnerabilities found » | `pyproject.toml`, `uv.lock` | commande ci-dessous |

Commande d'audit (aucun paquet ajouté au projet ; seuls les noms et versions des paquets sont envoyés à la base de
vulnérabilités) :

```bash
uv export --frozen --all-extras --no-hashes --no-emit-project -o requirements-audit.txt
uvx pip-audit -r requirements-audit.txt --no-deps --disable-pip
```

| **Historique par compte** (CP2) : contrôle d'appartenance sur lecture, renommage, suppression, écriture ; réponse 404 identique pour « absente » et « d'un autre compte » ; tentative auditée | `agents/orchestrator/memoire.py`, `apps/api/fichiers.py` | `tests/test_comptes_historique.py` |
| **Comptes en base privée** (CP2) : table `identifiants` (empreinte seule), création par l'administrateur (`afi creer-compte`), pas d'inscription publique | `core/models.py`, `apps/cli/main.py` | `tests/test_comptes_historique.py` |

## 3. Comptes de démonstration

Les 10 comptes de `data/fixtures/users.yaml` sont FICTIFS et partagent le mot de passe de démonstration
**`AFI-demo-2026`** (seule son empreinte scrypt est dans le dépôt). Il ne protège que la démo : à remplacer par
l'annuaire de l'AFI (SSO) avant tout usage réel. **Décision du 29/11** : mot de passe commun gardé pour la démo ;
c'est une limite connue (section 4), pas une protection.

## 4. Risques restants

| Risque | Niveau | Pourquoi il reste | Piste |
|---|---|---|---|
| Mot de passe de démonstration commun et publié | Élevé hors démo | Choix de démonstration, confirmé par l'équipe le 29/11 | SSO de l'AFI ou mots de passe individuels, politique de complexité |
| Pas de HTTPS en local ; cookie sans `Secure` par défaut | Moyen | Démo sur `localhost` | Proxy TLS, `SESSION_COOKIE_SECURE=true` |
| Sessions et limites de débit en mémoire d'un seul processus | Faible | Prototype mono-processus | Table de sessions ou Redis si plusieurs processus |
| Corps envoyé en flux sans `Content-Length` (transfert « chunked ») : la taille est contrôlée après lecture | Faible | Accès local, limite de débit | Limite de taille dans le proxy (ex. `client_max_body_size`) |
| Fichiers de la boîte de dépôt jamais purgés (imports rejetés ou abandonnés) | Faible | Rôles d'import seulement, limite de débit | Purge des fichiers sans validation en attente |
| `cryptography` 48.0.1 (vulnérable) conservé sur **macOS Intel** : 50.0.0 n'y a pas de binaire | Faible (poste de développement) | Machine d'un membre de l'équipe | Compiler 50.0.0 depuis les sources ou changer de poste |
| Détection des ordres N3 par listes de formes | Faible | Une formulation absente n'est pas reconnue | Sans effet : aucun outil d'exécution n'existe |
| Dictée vocale du navigateur : l'audio part vers un service externe | Élevé pour des données réelles | Démo uniquement (CLAUDE.md) | Transcription locale |
| Historique des conversations dans le `localStorage` du navigateur | Faible | Confort de démo | Stockage serveur chiffré, purge à la déconnexion |

## 5. Revues effectuées (28/11/2026)

- Revue de la PR #1 (`ui-chat`) : approbation d'import non liée au contenu du fichier (corrigé : empreinte vérifiée),
  aperçus N2 visibles hors droits (corrigé), noms de périphériques Windows (corrigé).
- Audit local par l'agent `security-auditor` (référentiels OWASP Top 10 et API Top 10, sans envoi du code à un service
  externe) : 0 critique, 0 élevé, 4 moyens, 5 faibles. Corrigés : import écrit avant le contrôle du rôle, corps lus
  avant l'authentification sans limite, conversations partagées entre comptes dans le navigateur, CSRF depuis une
  autre application de `localhost`, double approbation simultanée, limite de connexion par adresse seulement,
  `limit` négatif sur `/api/journal`. Restaient ouverts : auto-validation N2 (moyen ; corrigé le 29/11 : séparation des
  tâches) et mot de passe de démonstration commun (faible, démo ; gardé le 29/11, limite notée).
- Aucun test d'intrusion dynamique (Strix) : non lancé sans l'accord de l'équipe.
