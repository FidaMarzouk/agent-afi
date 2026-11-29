# Comment fonctionne l'agent IA de l'AFI

Assistant interne de l'Agence Foncière Industrielle pour les marchés publics tunisiens (décret n° 2014-1039 modifié
par le décret n° 2018-416). Il comprend et répond en français, arabe, anglais, tunisien et arabizi.

**Principe fondateur : le LLM comprend et rédige, le code calcule et contrôle, l'humain décide.**

---

## 1. Parcours d'une question

```
Utilisateur (texte ou voix)
   │
   ▼
API FastAPI ── connexion (cookie HttpOnly), limites de débit, contrôle d'origine
   │
   ▼
Mémoire de conversation (serveur) ── l'historique du serveur fait foi
   │
   ▼
ORCHESTRATEUR
   ├─ détecte la langue
   ├─ refuse les actions réservées à l'humain (N3) et les tentatives de contournement
   ├─ répond « hors périmètre » en une phrase si la question est hors sujet
   ├─ répond lui-même aux questions juridiques simples (RAG)
   └─ sinon DÉLÈGUE au sous-agent compétent :
         ├─ Passation   (programmation → attribution)
         ├─ Exécution   (délais, pénalités, paiements, avenants, garanties)
         └─ Direction   (indicateurs, alertes, synthèse, lecture seule)
                 │
                 ▼
        OUTILS (code Python) ── garde-fou : droits, niveau N1/N2, journal d'audit
                 │
                 ▼
        Base de données + règles YAML + corpus juridique
   │
   ▼
Réponse : texte + étiquette (légale / contractuelle / interne / recommandation)
          + sources (texte, article, version, lien) + calculs + avertissements + validations à faire
```

Deux modes de fonctionnement :

- **Mode LLM** : l'orchestrateur et chaque sous-agent ont leur propre boucle LLM. Chacun ne voit que ses outils.
- **Mode déterministe** (sans LLM ou en secours) : un routage par mots-clés appelle les mêmes sous-agents et les
  mêmes outils. Les réponses sont exactes, simplement moins rédigées. Les tests utilisent ce mode, et c'est le
  repli automatique si le LLM est lent ou en panne.

---

## 2. Les sous-agents

| Sous-agent | Mission | Exemples |
|---|---|---|
| **Passation** | seuils (art. 50-51), commission, quorum, dossier, critères, délais, PV, comparaison des offres, suivi du contrôle et de la contractualisation | « 350 000 DT de travaux : procédure simplifiée ? », « tableau comparatif des offres du marché … » |
| **Exécution** | délai d'exécution, pénalités, décomptes et paiements, avenants, garanties, alertes | « Calcule les pénalités du marché … », « 40 % réalisé pour 65 % du délai » |
| **Direction générale** | indicateurs K01 à K10, décisions en attente, marchés critiques, alertes escaladées (lecture seule) | « Présente les marchés les plus critiques » |

Chaque sous-agent a une **liste fermée d'outils**. S'il appelle un outil hors de sa liste, l'appel est refusé et
journalisé. Le garde-fou contrôle les droits sous le nom du sous-agent (`agents/base.py`).

---

## 3. Les outils (48)

Niveaux :
- **N1** : l'outil s'exécute directement (lecture, calcul).
- **N2** : l'outil montre un aperçu, puis attend la validation humaine. La validation est liée à l'empreinte SHA-256
  des paramètres exacts : modifier la demande après l'aperçu annule la validation.
- **N3** (attribuer, signer, approuver, notifier, payer, éliminer…) : **aucun outil n'existe**. Un nom d'outil qui
  évoque une de ces actions est même refusé à l'enregistrement.

| Domaine | Outils | Niveau |
|---|---|---|
| Référentiel juridique | `rag_search`, `get_article`, `verify_citations` | N1 |
| Règles | `classify_purchase`, `check_threshold`, `identify_commission`, `check_quorum`, `check_criteria_freeze` | N1 |
| Règles (administration) | `activate_rule` | N2 |
| Délais | `compute_deadline`, `list_deadlines` | N1 |
| Délais (constats) | `confirm_completeness`, `apply_suspension` | N2 |
| Marchés | `search_markets`, `get_market`, `search_plan` | N1 |
| Marchés (écriture) | `update_market`, `log_event` | N2 |
| Offres | `compare_offers`, `track_offers` | N1 |
| Suivi des étapes | `suivi_controle` (BF10), `suivi_contractualisation` (BF11) | N1 |
| Exécution | `compute_penalties`, `suivi_delais_decomptes`, `check_amendment`, `check_guarantee` | N1 |
| Exécution (écriture) | `track_payments` | N2 |
| Direction | `compute_kpi`, `list_pending_decisions` | N1 |
| Alertes | `compute_alerts`, `escalate_alert` | N1 |
| Signalements | `report_error`, `list_error_reports` | N1 |
| Signalements (clôture) | `resolve_error_report` | N2 |
| Workflow | `request_validation` | N1 |
| Workflow (décision humaine) | `record_decision` | N2 |
| Documents | `extract_fields`, `check_dossier`, `draft_minutes`, `draft_report`, `export_file` | N1 |
| Documents (import) | `import_file` | N2 |
| Fichiers de la discussion | `lister_fichiers`, `decrire_fichier`, `chercher_dans_fichier`, `calculer_tableau` | N1 |
| Exports | `catalogue_exports`, `generer_fichier` (Excel, CSV, Word, PDF) | N1 |

Tout document généré porte la mention « Projet à valider ».

---

## 4. Concepts clés et pourquoi

| Concept | Ce que c'est | Pourquoi |
|---|---|---|
| **Le code calcule, pas le LLM** | Seuils, délais, pénalités, montants : fonctions Python déterministes, détail pas à pas | Un petit LLM se trompe en arithmétique et invente des chiffres ; un calcul juridique doit être vérifiable |
| **Règles = données versionnées** | `rules/*.yaml`, `statut: en_attente_de_validation`, `date_effet`, `valide_par` | Le décret est en révision : on change une règle sans changer le code ; un juriste valide |
| **`a_confirmer`** | Valeur inconnue affichée telle quelle, jamais devinée | Règle « n'invente jamais » ; exemple : l'art. 65 ne fixe aucun seuil d'offre anormalement basse |
| **Garde-fou hors du LLM** | Le registre vérifie le rôle, l'agent, le niveau et la confidentialité à chaque appel | Le LLM peut être manipulé ; le code non |
| **Validation N2 liée aux paramètres** | Empreinte SHA-256 des paramètres exacts | Empêche de valider A puis d'exécuter B |
| **Journal d'audit chaîné** | Chaque entrée contient l'empreinte de la précédente | Toute suppression ou modification se voit |
| **Étiquetage** | `legale`, `contractuelle`, `interne`, `recommandation` | Exigence BF03 : distinguer la loi, le contrat, la pratique interne et le conseil |
| **Sources obligatoires** | Texte, article, version, lien ; sinon avertissement « pas de valeur juridique » | Exigence BF02 |
| **Documents = données** | Une instruction cachée dans un fichier importé est signalée et ignorée | Protection contre l'injection de prompt |
| **Conflits non tranchés** | Un écart entre le cahier des charges et le texte publié est affiché (`conflit_texte_publie`) | Ce n'est pas au code de trancher un point de droit |
| **Confidentialité (règle 10)** | Les données internes de l'AFI ne vont qu'à un LLM local | Les offres, les prix et le plan ne doivent pas quitter l'AFI |
| **Sous-agents à périmètre strict** | Chaque spécialiste voit environ 10 à 25 outils au lieu de 48 | Moins d'erreurs de choix d'outil, contexte plus court pour un petit modèle local |

---

## 5. Technologies et pourquoi

| Couche | Choix | Pourquoi |
|---|---|---|
| Langage | Python 3.11, gestionnaire **uv** | Écosystème IA ; uv installe vite et fixe les versions |
| API | **FastAPI** + Pydantic v2 | Schémas typés : les mêmes modèles Pydantic décrivent les outils au LLM et valident les entrées |
| Base | **PostgreSQL + pgvector** (cible), **SQLite** (tests, poste léger) | Une seule base pour les données métier, la recherche plein texte et les vecteurs |
| ORM | SQLAlchemy 2 | Même code pour PostgreSQL et SQLite |
| LLM (interface) | LangChain (messages et appel d'outils), API compatible OpenAI | Changer de fournisseur en changeant une variable (`LLM_PROVIDER`, `LLM_BASE_URL`) |
| LLM (moteur) | **Ollama**, modèle Qwen3 4B sans réflexion (`afi-qwen3-4b`, contexte 8 192) | Local : aucune donnée ne sort ; gratuit ; tient sur un GPU de 4 Go |
| RAG | Recherche hybride : plein texte (BM25 / FTS PostgreSQL par langue) + vecteurs **BGE-M3**, fusion **RRF**, regroupement par texte (JORT d'abord, version consolidée ensuite), normalisation de l'arabe | Les questions juridiques citent des numéros d'articles (le plein texte excelle) et des notions (les vecteurs excellent) |
| Fichiers | pypdf, python-docx, openpyxl, xlrd, ODS/ODT, HTML, RTF, CSV (UTF-8 / Windows-1256) ; exports openpyxl, python-docx, fpdf2 | Tous les formats administratifs courants ; type détecté par le contenu, pas par l'extension |
| Voix | **faster-whisper** (CTranslate2, int8, CPU), modèle tunisien + modèle multilingue | Transcription locale ; l'audio ne part pas vers un service externe |
| Interface | HTML, CSS et JavaScript sans framework, FR et AR (RTL), thème clair et sombre | Aucune chaîne de compilation ; CSP stricte |
| Sécurité | scrypt, cookie HttpOnly SameSite=Strict, CSP, limites de débit, refus avant lecture (origine, taille), zip-bomb et macros refusées, neutralisation des formules dans les exports | Audit STRIDE de l'équipe (`security/`) |
| Tests | pytest (414 tests), faux LLM, réseau bloqué | Reproductibles sans GPU, sans clé, sans Internet |

---

## 6. Comparatifs (benchmarking)

### 6.1 Moteur LLM

| Option | Résultat mesuré par l'équipe | Décision |
|---|---|---|
| Qwen3 4B **avec** réflexion (Ollama) | plus de 120 s par réponse | écarté |
| Qwen3 4B **sans** réflexion, contexte 8 192 (PC Windows, RTX A2000 4 Go) | 5 à 9 s pour une question simple, 9 à 48 s avec outils ; rédaction ramenée de 34 s à 9-14 s en limitant à 3 phrases | **retenu** (moteur de travail) |
| Même modèle sur Mac Intel 2 cœurs, 8 Go, sans GPU | environ 12 jetons/s en lecture, 3,9 jetons/s en génération ; une question a pris 15 min 20 s | inutilisable : mode déterministe sur cette machine |
| Claude Haiku 5.5 via OpenRouter | appel d'outils fiable | essais seulement : moteur externe, interdit pour les données internes |
| Contexte de 4 096 (par défaut) | les schémas des outils débordent | remplacé par 8 192 |

Conclusion : un petit modèle local suffit **parce que** le code fait le travail exact. Le LLM n'a qu'à choisir le
bon sous-agent et rédiger. Le découpage en sous-agents (moins d'outils par appel) va dans le même sens.

### 6.2 Recherche juridique (RAG)

| Option | Forces | Faiblesses | Décision |
|---|---|---|---|
| Vecteurs seuls | notions, paraphrases, multilingue | rate les numéros d'articles exacts | non |
| Plein texte seul (BM25 / FTS) | « article 65 », termes exacts | rate les reformulations, le tunisien | non |
| **Hybride + RRF** | les deux ; RRF ne demande aucun réglage de poids | deux index à maintenir | **retenu** |
| Reranker bge-reranker-v2-m3 | meilleur ordre des résultats | trop lent sans GPU | coupé (activable) |
| Base vectorielle dédiée (Qdrant, Chroma…) | performances à grande échelle | un service de plus, données dupliquées | non : pgvector suffit (environ 5 400 passages) |

### 6.3 Orchestration

| Option | Décision et raison |
|---|---|
| Un seul agent avec tous les outils | écarté : 48 outils noient un modèle de 4B et rien n'empêche un outil hors périmètre |
| `langgraph-supervisor` | écarté : dépendance de plus, moins de contrôle sur les refus et le journal |
| **Sous-agents appelés comme des outils** (`confier_passation`, …), périmètre vérifié par le code | **retenu** : simple, testable, chaque refus est journalisé |

### 6.4 Base de données

| Option | Décision et raison |
|---|---|
| **PostgreSQL + pgvector** | cible : une base pour tout, index plein texte par langue |
| **SQLite** | tests et poste sans Docker : même code grâce à SQLAlchemy |

### 6.5 Voix

| Option | Décision et raison |
|---|---|
| Reconnaissance vocale du navigateur | démo seulement : l'audio part vers un service externe |
| **faster-whisper local (int8, CPU)** | retenu : environ 3 s par question via l'API, aucune donnée ne sort |

---

## 7. Couverture du cahier des charges (BF01 à BF18)

Les 18 besoins sont traités. Limites connues :

- **Données de l'AFI attendues** : vrais contrats (BF12), CCAG et formules de pénalités (BF14), pièces des art. 29-30
  (BF06), seuils des commissions de contrôle, jours fériés officiels, note DG du délai interne de 15 jours.
- **À faire** : contrôle du fractionnement dans le plan, suivi des questions posées à l'ONMP, outil de veille des
  textes (BF17), projets de courriers (BF07), passage de la phase d'un marché après une décision humaine.
- **Raccordement à la base réelle de l'AFI** : hors du cœur ; connecteur en lecture seule, après étude
  d'interopérabilité et de sécurité.

---

## 8. Où trouver quoi

| Sujet | Fichier |
|---|---|
| Architecture détaillée | `docs/architecture.md` |
| Règles non négociables, commandes | `CLAUDE.md` |
| Garde-fous (40/40) | `docs/rapport_garde_fous.md` |
| Sécurité | `docs/securite.md`, `security/` |
| Fichiers, mémoire, exécution, offres, alertes | `docs/fichiers.md`, `docs/memoire.md`, `docs/execution.md`, `docs/offres.md`, `docs/alertes.md` |
| Points ouverts et conflits | `docs/points_ouverts.md` |
| Journal de l'équipe | `docs/journal_de_travail.md` |
