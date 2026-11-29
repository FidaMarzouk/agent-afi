# Agent IA AFI : architecture et guide de construction

**Projet :** Agent IA multilingue pour l'accompagnement et le pilotage du cycle de vie des marchés publics (Agence Foncière Industrielle)
**Version :** 1.0 du 28 novembre 2026, document de travail de l'équipe hackathon
**Base :** cahier des charges fonctionnel et technique de l'AFI (version de travail du 13 novembre 2026)

> Ce document décrit une **conception**. Les noms d'outils, la stack et les schémas sont des propositions. Les règles juridiques reprennent le cahier des charges et doivent être validées par un juriste sur le texte publié au JORT.

## Sommaire

1. Idée et principes
2. Architecture générale
3. Les agents
4. Catalogue des outils
5. Le RAG
6. Moteurs de règles et de délais
7. Données
8. Sécurité et validation humaine
9. Stack technique
10. Couverture du cahier des charges
11. Guide de construction
12. Tests, recette et démonstration

---

## 1. Idée et principes

**Un agent IA multilingue (arabe, français, anglais, tunisien, arabizi) qui permet aux équipes de l'AFI de réaliser leurs tâches liées aux marchés publics simplement en les lui demandant.**

Un agent central comprend la demande et la confie à un spécialiste :

- **Sous-agent Passation** : de la programmation à la notification
- **Sous-agent Exécution** : délais, paiements, avenants, réceptions, garanties, clôture
- **Sous-agent Direction Générale** : vue globale, indicateurs, retards, risques

Ils s'appuient sur un **RAG** multi-sources et sur des **outils** (recherche, calcul, fichiers, documents, workflow, veille).

### Principes non négociables

| N° | Principe |
|---|---|
| P1 | Le **LLM** comprend et rédige, le **code** calcule et bloque, l'**humain** décide |
| P2 | Pas de réponse juridique sans source, article et version |
| P3 | Chaque information est qualifiée : légale, contractuelle, interne AFI ou recommandation |
| P4 | Les règles sont des **données versionnées**, jamais codées en dur |
| P5 | Un document importé est une donnée, jamais une instruction |
| P6 | Aucune durée, aucun seuil, aucun critère inventé |
| P7 | Tout est journalisé |

### Contexte à surveiller

Le décret 2014-1039 fait l'objet d'un projet de révision, discuté en réunion ministérielle le 26 novembre 2026 ([Réalités](https://realites.com.tn/fr/une-reforme-pour-simplifier-les-marches-publics-et-accelerer-les-projets/)). Le principe P4 et le versionnage temporel permettent d'intégrer un nouveau texte sans réécrire l'application. Un texte en projet n'est jamais appliqué.

### Niveaux d'autonomie

| Niveau | Actions | Règle |
|---|---|---|
| 🟢 N1 Autonome | Chercher, lire, calculer, comparer, rédiger un projet, exporter | Selon les droits de l'utilisateur |
| 🟠 N2 Sur confirmation | Importer, modifier une donnée, envoyer un courrier, activer une règle | Aperçu, puis validation explicite (juriste pour les règles) |
| 🔴 N3 Réservé à l'humain | Arrêter le besoin, choisir définitivement la procédure, évaluer souverainement, proposer ou prononcer une attribution en son nom, attribuer, éliminer, émettre un avis de contrôle, approuver, signer, notifier, ordonnancer, payer | L'agent prépare ; l'humain agit ; l'agent enregistre la preuve |

« L'agent peut tout faire » signifie : toute **tâche** peut lui être demandée. Pour les actes N3, il réalise la préparation et le suivi, **jamais la décision**.

---

## 2. Architecture générale

```mermaid
flowchart TB
    U[Utilisateurs AFI] --> UI[Interface web FR / AR RTL / Tunisien]
    UI --> API[API : authentification, rôles, journal d'audit]
    API --> O[Agent orchestrateur]
    O --> A1[Sous-agent Passation]
    O --> A2[Sous-agent Exécution]
    O --> A3[Sous-agent Direction Générale]
    A1 --> G[Garde-fou : droits et niveaux N1 N2 N3]
    A2 --> G
    A3 --> G
    O --> G
    G --> T1[Juridique et RAG]
    G --> T2[Règles et délais]
    G --> T3[Documents et fichiers]
    G --> T4[Données des marchés]
    G --> T5[Workflow et alertes]
    G --> T6[Pilotage]
    S[Planificateur] --> T7[Veille et connecteurs en lecture seule]
    T1 --> DB[(PostgreSQL + pgvector)]
    T2 --> DB
    T3 --> FS[(Stockage chiffré des fichiers)]
    T4 --> DB
    T5 --> DB
    T6 --> DB
    T7 --> DB
```

### Cycle d'une demande

```mermaid
sequenceDiagram
    participant U as Utilisateur
    participant O as Orchestrateur
    participant A as Sous-agent
    participant G as Garde-fou
    participant T as Outils
    U->>O: Demande (texte ou fichier)
    O->>O: Langue, intention, marché, date de référence
    O->>A: Tâche et contexte utile
    A->>G: Appel d'outil
    G->>G: Vérifie rôle, confidentialité, niveau
    G->>T: Exécution autorisée
    T-->>A: Résultat structuré et sources
    A-->>O: Réponse, calculs, actions proposées
    O-->>U: Réponse sourcée, validation demandée si N2
```

---

## 3. Les agents

### 3.1 Orchestrateur

- Détecte la langue (arabe, français, anglais, tunisien, arabizi = tunisien en lettres latines) et répond dans la même
- Identifie l'intention, le marché concerné et la **date de référence juridique**
- Découpe les demandes composées et appelle un ou plusieurs sous-agents
- Répond directement aux questions juridiques simples via le RAG
- Assemble la réponse et présente les validations en attente
- Demande l'information manquante au lieu de la supposer

Les sous-agents sont **appelés comme des outils** par l'orchestrateur.

**Implémentation (29/11/2026).** `agents/base.py` définit `SousAgent` ; `agents/passation/agent.py` (22 outils),
`agents/execution/agent.py` (20 outils) et `agents/direction/agent.py` (11 outils, lecture seule) portent chacun leur
mission, leurs outils et leurs traitements. Avec un LLM, l'orchestrateur ne voit que `confier_passation`,
`confier_execution`, `confier_direction` et cinq outils de consultation (`rag_search`, `get_article`, fichiers de la
discussion) ; tout autre outil métier appelé directement est refusé (« passer par le sous-agent compétent »). Chaque
sous-agent a sa propre boucle LLM avec ses seuls outils ; un outil hors périmètre est refusé **et journalisé**, et le
garde-fou est appelé sous le nom du sous-agent (droits agent + utilisateur vérifiés par le code). Sans LLM, le routage
déterministe délègue de la même façon. Tests : `tests/test_sous_agents.py`.

### 3.2 Sous-agent Passation (phases 1 à 8)

| Mission | Exemples de demandes |
|---|---|
| Programmation, besoin, estimation, fractionnement | « Prépare le plan prévisionnel à partir de ce fichier » |
| Procédure, seuils, commission | « Ce marché relève-t-il de la procédure simplifiée ? » |
| Dossier et cahier des charges | « Contrôle ce dossier et liste les anomalies » |
| Publicité, éclaircissements, offres | « Quelles questions attendent une réponse ? » |
| Ouverture et évaluation | « Prépare le tableau comparatif et le projet de PV » |
| Contrôle, attribution, notification | « Où en est le dossier à la commission de contrôle ? » |

**Interdits :** attribuer, éliminer, signer, créer un critère après la date limite de réception des offres.

### 3.3 Sous-agent Exécution (phase 9)

| Mission | Exemples de demandes |
|---|---|
| Ordres de service et délais | « Recalcule la fin des travaux après cet ordre de service » |
| Avancement et décomptes | « Importe ce décompte et signale les écarts » |
| Pénalités | « Calcule les pénalités avec le détail » |
| Avenants et variations | « Cette variation exige-t-elle un avis préalable ? » |
| Réceptions, règlement définitif, garanties | « Quelles échéances de l'article 104 sont proches ? » |

**Interdits :** certifier des quantités ou services faits, payer, restituer une garantie, décider de poursuivre ou de résilier.

### 3.4 Sous-agent Direction Générale (données des marchés en lecture seule)

| Mission | Exemples de demandes |
|---|---|
| Portefeuille consolidé | « État de tous les marchés d'aménagement » |
| Retards, risques, paiements | « Quels sont les dix marchés les plus à risque ? » |
| Décisions attendues | « Qu'est-ce qui attend une décision cette semaine ? » |
| Simulations documentées | « Impact d'une prorogation de 30 jours sur ce marché » |

Chaque restitution sépare **faits**, **alertes** et **recommandations**.

### 3.5 État partagé et contrat de réponse

```json
{
  "contexte": {
    "utilisateur": "id", "roles": ["service_marches"], "langue": "fr",
    "marche_id": "M-001", "date_reference": "2026-11-28"
  },
  "resultat": {
    "reponse": "texte",
    "etiquette": "legale | contractuelle | interne | recommandation",
    "sources": [{"texte": "", "article": "", "version": "", "lien": ""}],
    "calculs": [],
    "actions_proposees": [{"outil": "", "niveau": "N2", "apercu": ""}],
    "informations_manquantes": [],
    "avertissements": []
  }
}
```

---

## 4. Catalogue des outils

Légende : **O** orchestrateur, **P** Passation, **E** Exécution, **D** Direction Générale, **S** planificateur, **Adm** administrateur. Les droits de l'utilisateur s'appliquent à chaque appel.

### 4.1 Juridique et RAG

| Outil | Fonction | Agents | Niveau |
|---|---|---|---|
| `rag_search` | Recherche hybride filtrée et sourcée | O P E D | N1 |
| `get_article` | Texte exact d'un article et sa page | O P E | N1 |
| `resolve_version` | Version applicable à une date | O P E | N1 |
| `compare_versions` | Différences entre deux versions | O P E | N1 |
| `link_amendments` | Textes modificatifs, abrogations, dispositions transitoires | P E Adm | N2 |
| `rank_sources` | Rang et portée de chaque source | O P E | N1 |
| `detect_conflicts` | Contradictions, vigueur incertaine, demande de validation | O P E | N1 |
| `verify_citations` | Chaque citation existe dans les passages trouvés | O | N1 |
| `search_onmp_qa` | Questions et réponses ONMP avec leur contexte | O P E | N1 |
| `manage_onmp_question` | Statuts : en préparation, déposée, en attente, répondue, classée | P E | N2 |

### 4.2 Règles et contrôles (code déterministe)

| Outil | Fonction | Agents | Niveau |
|---|---|---|---|
| `estimate_budget` | Collecte des besoins et estimation TTC à partir de données fournies | P | N1 |
| `check_need_definition` | Définition du besoin, spécifications, allotissement, critères (art. 16, 29, 30) | P | N1 |
| `propose_schedule` | Calendrier prévisionnel à valider | P | N1 |
| `classify_purchase` | Nature : travaux, études, fournitures, services, secteur TIC | P | N1 |
| `check_threshold` | Seuils de l'article 50 sur la valeur estimée TTC | P | N1 |
| `detect_splitting` | Risque de fractionnement artificiel | P D | N1 |
| `propose_procedure` | Procédure proposée avec fondement | P | N1 |
| `identify_commission` | Commission compétente et fondement | P E | N1 |
| `check_quorum` | Convocation, majorité, présence du président | P | N1 |
| `check_dossier` | Pièces et mentions obligatoires, CCAG, modèles | P | N1 |
| `check_criteria_freeze` | Aucun critère ajouté après la date limite | P | N1 |
| `check_arithmetic` | Totaux et prix des offres | P | N1 |
| `flag_low_bid` | Offre potentiellement anormalement basse, sans élimination | P | N1 |
| `check_amendment` | Variations, avenant requis, avis préalable | E | N1 |
| `compute_penalties` | Formule, plafond, exonérations, suspensions | E | N1 |
| `compute_interest` | Intérêts moratoires lorsqu'ils sont dus | E | N1 |
| `check_guarantee_release` | Conditions et pièces de restitution ou mainlevée | E | N1 |

### 4.3 Délais

| Outil | Fonction | Agents | Niveau |
|---|---|---|---|
| `compute_deadline` | Échéance avec déclencheur, source et détail | P E | N1 |
| `get_calendar` | Jours fériés, calendriers officiel et des commissions | P E | N1 |
| `apply_suspension` | Suspension, prorogation, reprise sur pièce validée | P E | N2 |
| `recompute_deadlines` | Recalcul après avenant ou ordre de service, historique conservé | P E | N2 |
| `list_deadlines` | Échéances proches ou dépassées | P E D | N1 |
| `state_at_date` | Reconstitution d'un marché à une date donnée | P E D | N1 |

### 4.4 Documents et fichiers

| Outil | Fonction | Agents | Niveau |
|---|---|---|---|
| `import_file` | PDF, Word, tableur, image, page web ; original et empreinte conservés | P E Adm | N2 |
| `ocr_document` | OCR arabe et français avec score de confiance | P E Adm | N1 |
| `classify_document` | Type, marché, phase, confidentialité | P E | N1 |
| `extract_fields` | Dates, montants, clauses, pièces | P E | N1 |
| `detect_duplicates` | Doublons et versions remplacées | P E Adm | N1 |
| `compare_documents` | Écarts entre dossier, modèle et contrat | P E | N1 |
| `translate_text` | Arabe, français, anglais, tunisien, arabizi ; l'original fait foi | O P E D | N1 |
| `draft_notice` | Projet d'avis | P | N1 |
| `draft_letter` | Projet de courrier | P E | N1 |
| `draft_minutes` | Projet de PV (ouverture, réception) | P E | N1 |
| `draft_report` | Projet de rapport d'évaluation ou de suivi | P E D | N1 |
| `build_comparison` | Tableau comparatif des offres | P | N1 |
| `draft_sheet` | Fiche de marché ou de suivi | P E D | N1 |
| `export_file` | DOCX, PDF, XLSX, CSV selon les droits | P E D | N1 |

Tout document généré porte la mention **« Projet à valider »**.

### 4.5 Données des marchés

| Outil | Fonction | Agents | Niveau |
|---|---|---|---|
| `search_markets` / `get_market` | Consulter les marchés autorisés | P E D | N1 |
| `create_market` / `update_market` | Créer ou modifier une fiche | P E | N2 |
| `manage_plan` | Besoins et plan prévisionnel | P | N2 |
| `log_event` | Journal des événements avec pièce justificative | P E | N2 |
| `register_bid` | Réception des plis physiques et TUNEPS, date et heure | P | N2 |
| `track_complements` | Demandes de pièces manquantes et date de réception (art. 60) | P | N2 |
| `track_approvals` | Visas, signatures, approbation, notification, date de commencement | P | N2 |
| `track_publication` | Supports, dates de publicité et publication des résultats (art. 73) | P | N2 |
| `track_clarifications` | Questions, réponses, additifs, prorogations | P | N2 |
| `track_control` | Transmissions, complétude, réserves, avis | P | N2 |
| `track_service_orders` | Ordres de service | E | N2 |
| `track_progress` | Avancement physique et financier | E | N2 |
| `track_payments` | Décomptes, constatations, mandatements, paiements (suivi seul) | E | N2 |
| `track_guarantees` | Cautions et retenues | P E | N2 |
| `track_amendments` | Avenants et approbations | E | N2 |
| `track_acceptance` | Réceptions et règlement définitif | E | N2 |
| `reconcile_data` | Rapprochement avec la base AFI | E D | N1 |

### 4.6 Workflow et collaboration

| Outil | Fonction | Agents | Niveau |
|---|---|---|---|
| `request_validation` | Soumettre une action à la personne habilitée | O P E | N1 |
| `record_decision` | Enregistrer une décision humaine et sa preuve | P E | N2 |
| `confirm_completeness` | Complétude constatée par un agent habilité | P E | N2 |
| `create_task` | Tâche, responsable, échéance | P E D | N2 |
| `set_alert` | Rappel, échéance, dépassement, escalade | P E D | N2 |
| `send_message` | Envoi d'un courrier ordinaire validé (jamais une notification officielle) | P E | N2 |
| `report_error` | Signaler une réponse erronée et suivre sa correction | O P E D | N1 |

Les alertes internes déjà paramétrées et validées sont ensuite envoyées automatiquement aux utilisateurs habilités.

### 4.7 Pilotage

| Outil | Fonction | Agents | Niveau |
|---|---|---|---|
| `compute_kpi` | Indicateurs définis et traçables | D | N1 |
| `analyze_risks` | Retards et risques avec leurs causes | D | N1 |
| `simulate_scenario` | Simulation sans modifier les données | D | N1 |
| `show_dashboard` | Tableaux et graphiques | D | N1 |
| `list_pending_decisions` | Décisions attendues | D | N1 |

### 4.8 Veille et connecteurs

| Outil | Fonction | Agents | Niveau |
|---|---|---|---|
| `watch_portal` | Contrôle quotidien (jours ouvrables) et à la demande | S Adm | N1 |
| `detect_changes` | Publication, mise à jour, retrait, remplacement, nouvelle rubrique | S | N1 |
| `summarize_publication` | Fiche complète avec résumé fidèle | S | N1 |
| `assess_impact` | Dispositions, procédures et délais affectés | S Adm | N1 |
| `watch_report` | Relevé périodique, y compris « aucune nouveauté » | S | N1 |
| `manage_rules` | Paramétrage des règles et délais depuis l'interface, sans développement | Adm | N2 (juriste) |
| `activate_rule` | Activation ou rejet motivé d'une règle | Adm | N2 (juriste) |
| `read_tuneps` | Lecture seule, si interface et autorisation disponibles | P S | N1 |
| `read_afi_systems` | Lecture des systèmes AFI autorisés | P E D S | N1 |

### 4.9 Socle de sécurité (appliqué par le système, non choisi par le LLM)

| Composant | Fonction |
|---|---|
| `check_permission` | Droits par rôle, direction, marché, confidentialité |
| `audit_log` | Questions, réponses, sources, versions, calculs, actions |
| `route_model` | Choix d'un moteur autorisé selon la confidentialité |
| `anonymize` | Jeux de test anonymisés |
| `block_reserved_action` | Refus technique de toute action N3 |

---

## 5. Le RAG

### 5.1 Collections

| Collection | Contenu | Rang et usage |
|---|---|---|
| C1 Textes juridiques | Décret 2014-1039, décret 2018-416, lois, arrêtés, circulaires, textes JORT, CCAG | Réglementaire, selon la hiérarchie des normes ; CCAG contractuel pour les marchés concernés |
| C2 ONMP / HAICOP | Guides, procédures, modèles, manuels, avis, actualités | Doctrine, éclairage |
| C3 Questions-réponses | FAQ, questions déposées, réponses officielles | Éclairage lié à son contexte |
| C4 Interne AFI | Notes DG, notes de service, manuels, décisions, commissions, calendriers | Interne, activé après validation |
| C5 Dossiers de marchés | Cahiers des charges, CCAP, CPT/CPTP, contrats, OS, avenants, PV, rapports, pièces de règlement | Contractuel et factuel, isolé par marché |

La liste des sources n'est **pas figée** : la veille ajoute les nouvelles publications.

### 5.2 Ingestion

```mermaid
flowchart LR
    F[Fichier ou page] --> H[Original, URL, empreinte]
    H --> OCR[OCR si nécessaire]
    OCR --> N[Nettoyage et normalisation]
    N --> D[Découpage]
    D --> M[Métadonnées]
    M --> V[Validation humaine]
    V --> E[Embeddings]
    E --> I[(Index)]
```

### 5.3 Découpage

| Document | Unité |
|---|---|
| Textes, CCAG, cahiers des charges | Article ; article long découpé par alinéa avec rappel du parent |
| Questions-réponses | La paire entière ; une question sans réponse est marquée comme telle |
| Guides et notes | Section avec son titre |
| Tableaux | Tableau avec en-têtes |

### 5.4 Métadonnées

`id`, `type_source`, `intitule`, `reference`, `organisme`, `article`, `page`, `langue`, `date_document`, `date_publication`, `date_effet`, `date_fin`, `champ_application`, `statut` (en vigueur, modifié, abrogé, remplacé, projet, non confirmé), `version`, `empreinte`, `lien`, `date_collecte`, `date_verification`, `theme`, `procedure`, `phase`, `nature_prestation`, `mots_cles`, `marche_id`, `confidentialite`, `valide_par`

### 5.5 Pipeline de réponse

1. Reformuler la question (le tunisien devient des requêtes en arabe et en français)
2. Filtrer **avant** la recherche : droits, marché, date de référence, statut
3. Recherche hybride : mots-clés et vecteurs, fusion des résultats
4. Reranking, puis 5 à 8 passages retenus
5. Suivre les renvois entre articles
6. Rédiger avec étiquette et citations
7. Vérifier les citations
8. Si la source manque, est douteuse ou contradictoire : le dire, montrer les sources et demander une validation

### 5.6 Règles de prudence

- La note ONMP éclaire ; elle ne remplace pas le texte
- Une réponse à un cas particulier s'accompagne d'un avertissement et des différences avec le dossier
- Une note interne contraire à un texte supérieur est signalée et n'est pas présentée comme applicable
- Un projet de texte n'est jamais appliqué
- Une pratique d'un ancien dossier ne devient jamais une règle générale

---

## 6. Moteurs de règles et de délais

### 6.1 Format d'une règle

```yaml
id: SEUIL-PS-TRAVAUX
type: seuil
categorie: travaux
min_ttc: 200000
max_ttc: 500000
bornes_incluses: a_confirmer
source: {texte: "Décret 2014-1039", article: "50", version: "a_renseigner"}
date_effet: a_renseigner
statut: en_attente_de_validation
valide_par: null
```

### 6.2 Seuils de la procédure simplifiée (article 50, TTC)

| Nature | Fourchette |
|---|---|
| Travaux | 200 000 à 500 000 DT |
| Études et fournitures de biens ou services, secteur informatique et TIC | 100 000 à 200 000 DT |
| Fournitures de biens ou services, autres secteurs | 100 000 à 300 000 DT |
| Études, autres secteurs | 50 000 à 100 000 DT |

Les bornes, les seuils inférieurs, les montants au-dessus des plafonds et les exceptions sont à vérifier sur la version applicable. L'intitulé du besoin ne suffit jamais à conclure.

Article 51 : modalités fixées par l'acheteur public selon la nature, le volume, les caractéristiques de la commande et la disponibilité des opérateurs économiques ; principes fondamentaux de la commande publique applicables, procédure écrite (matérielle ou immatérielle) avec manuel spécifique, publicité sur les supports requis avec délai raisonnable, commission d'achats spécifique (ouverture, évaluation, proposition, avenants, problèmes et litiges), convocation au moins 3 jours ouvrables avant l'ouverture, majorité des membres dont le président, séance le jour de la date limite.

### 6.3 Délais à paramétrer

| Code | Événement | Durée | Source |
|---|---|---|---|
| D01 | Convocation, commission d'achats spécifique | Au moins 3 jours ouvrables avant ouverture | Art. 51 |
| D02 | Publicité et réception, procédure simplifiée | Délai raisonnable fixé par l'acheteur public | Art. 51 |
| D03 | Publication d'un appel d'offres | Selon version consolidée, réduction si urgence justifiée | Art. 53 |
| D04 | Convocation, commission d'ouverture | Au moins 3 jours avant l'ouverture | Art. 58 |
| D05 | Documents manquants | Fixé par la commission compétente | Art. 60 |
| D06 | Avis de la commission de contrôle sur le rapport d'évaluation | Maximum 20 jours après dossier complet | Art. 72 |
| D07 | Réalisation des prestations | Selon marché, CCAG, avenants | Art. 83 |
| D08 | Constatation des décomptes provisoires de travaux | Maximum 8 jours | Art. 101 |
| D09 | Constatation fournitures et services | Maximum 15 jours après livraison | Art. 101 |
| D10 | Notification des motifs empêchant le paiement | Maximum 15 jours après constatation | Art. 102 |
| D11 | Mandatement | Maximum 30 jours (45 dans le cas particulier) | Art. 103 |
| D12 | Paiement | Maximum 15 jours après réception de l'ordre de paiement, pièces complètes | Art. 103 |
| D13 | Soumission du règlement définitif | Maximum 90 jours après réception définitive | Art. 104 |
| D14 | Examen du règlement définitif | 20 jours après réception de toutes les pièces | Art. 104 |
| D15 | Rapport d'évaluation (**interne**) | 15 jours ouvrables après dossier complet au secrétariat, **inactif** sans note DG validée | Interne AFI |

### 6.4 Quatre catégories et données obligatoires

L'administrateur juridique ajoute et modifie les délais depuis un écran de paramétrage (`manage_rules`) ; les fichiers YAML ne servent qu'au chargement initial.

Catégories : **réglementaire**, **interne AFI**, **contractuel**, **indicatif / alerte**. Le cahier cite trois catégories en section VI et ajoute la quatrième en annexe 2 : le système gère les quatre.

Chaque délai contient : identifiant, intitulé, phase, opération, catégorie, source exacte, déclencheur, pièce justificative, durée, unité, point de départ, inclusion du jour initial, jours fériés, suspension, interruption, prorogation, reprise, responsable, service détenteur, destinataires, escalade, historique.

### 6.5 Règles du moteur

- Calcul déterministe et affiché pas à pas
- Aucun mode de calcul présumé ; unité inconnue = blocage et demande
- Dossier complet seulement après constat humain daté, avec liste des pièces
- Suspension ou prorogation seulement sur pièce datée et validée
- Conservation de la date source, de la pièce, de l'auteur de saisie et du validateur
- Anciennes échéances conservées ; calcul rétroactif possible
- Alertes : rappel préalable, imminence, échéance, dépassement, escalade, information de la DG

---

## 7. Données

| Entité | Contenu principal |
|---|---|
| `users`, `roles`, `permissions` | Habilitations |
| `documents`, `document_versions`, `chunks` | Référentiel et index |
| `rules`, `rule_versions`, `deadline_rules` | Règles versionnées |
| `markets`, `lots`, `procurement_plans` | Marchés et programmation |
| `events`, `evidences` | Événements et pièces |
| `bids`, `clarifications`, `evaluations`, `control_files` | Passation |
| `service_orders`, `progress`, `statements`, `payments` | Exécution |
| `amendments`, `guarantees`, `penalties`, `receptions` | Suivi contractuel |
| `deadlines`, `alerts`, `tasks`, `validations`, `decisions` | Workflow |
| `committees`, `calendars` | Organisation |
| `onmp_questions`, `watch_items`, `watch_reports` | Veille |
| `audit_logs`, `error_reports` | Traçabilité et corrections |

---

## 8. Sécurité et validation humaine

| Exigence | Réalisation |
|---|---|
| Accès interne | Authentification, rôles, filtrage par direction, marché et confidentialité |
| Données confidentielles | `route_model` interdit tout moteur externe non autorisé, y compris pour embeddings, OCR et traduction |
| Injection de prompt | Contenu des documents séparé des instructions ; droits contrôlés hors du LLM |
| Actions à effet externe | Validation explicite avec aperçu |
| Actions N3 | Aucun outil d'exécution ; blocage côté serveur |
| Journalisation | Journal horodaté en ajout seul |
| Erreurs | Signalement, correction, historique |
| Infrastructure | Chiffrement, sauvegardes, tests de vulnérabilité, plan de continuité |
| Environnements | Développement, test, production ; données de test anonymisées |

---

## 9. Stack technique proposée

| Brique | Proposition | Remarque |
|---|---|---|
| Agents | Python, LangGraph / LangChain | Sous-agents appelés comme outils, pause pour validation humaine |
| API | FastAPI, schémas Pydantic | Outils typés |
| Interface | Next.js, responsive, RTL | Ordinateur, tablette, téléphone |
| Base | PostgreSQL + pgvector | Données, texte intégral et vecteurs |
| Embeddings / reranking | BGE-M3 / bge-reranker-v2-m3 | À évaluer sur le corpus AFI |
| OCR | À comparer sur de vrais scans | Risque principal pour l'arabe |
| LLM | Interface interchangeable | Hackathon : données publiques ou anonymisées ; données réelles : moteur autorisé, de préférence local |
| Planification | APScheduler ou équivalent | Veille et alertes |
| Déploiement | Docker Compose | Reproductible |

```text
agent-afi/
├── apps/
│   ├── web/                # interface
│   └── api/                # API, authentification
├── agents/
│   ├── orchestrator/
│   ├── passation/
│   ├── execution/
│   └── direction/
├── tools/                  # legal, rules, deadlines, documents,
│                           # markets, workflow, dashboard, watch
├── rag/                    # ingestion, retrieval, evaluation
├── rules/                  # fichiers YAML versionnés
├── security/               # droits, garde-fou, audit
├── templates/              # modèles de documents
├── data/                   # données publiques et anonymisées
├── tests/
└── docs/
```

---

## 10. Couverture du cahier des charges

Cette section indique **par quel mécanisme** chaque exigence est prise en charge dans la conception. La couverture réelle sera prouvée par les tests.

### 10.1 Avertissement et section I : objet et périmètre

| Exigence | Réponse |
|---|---|
| Marquage réglementaire, interne, proposé | Champs `type_source` et `etiquette` |
| Pas de délai présenté à tort comme légal | Quatre catégories de délais |
| Trois assistants | Sous-agents Passation, Exécution, DG |
| Trois langues | Orchestrateur multilingue, interface RTL |
| Assister sans se substituer | Niveaux N1, N2, N3 |

### 10.2 Section II : référentiel et hiérarchie

| Exigence | Réponse |
|---|---|
| Référentiel exhaustif, versionné, daté, historisé | Collections C1 à C5, `document_versions`, veille |
| Fiche complète par document | Métadonnées 5.4 |
| Force juridique distinguée | `rank_sources`, étiquettes |
| CCAG adapté à la nature du marché | Filtre `nature_prestation`, pas de transposition |
| Primauté des clauses particulières sous réserve des normes supérieures | `rank_sources`, `detect_conflicts` |
| Conflit, absence ou doute | Sources exposées, validation humaine |

Articles prioritaires du 2.1 :

| Thème | Articles | Outils |
|---|---|---|
| Principes, estimation | 6 | `rag_search`, `detect_splitting` |
| Cahiers des charges, forme | 29, 30 | `check_dossier` |
| Procédure simplifiée | 50, 51 | `check_threshold`, `check_quorum` |
| Appel à la concurrence | 52, 53 et suivants | `propose_procedure`, `compute_deadline` |
| Ouverture | 59, 60 | `register_bid`, `draft_minutes` |
| Évaluation | 63 à 71 | `check_criteria_freeze`, `build_comparison`, `draft_report` |
| Avis de contrôle | 72 | `track_control`, `compute_deadline` |
| Conseil d'administration | 163 | `rag_search`, `record_decision` |
| Publication des résultats | 73 | `log_event`, `draft_notice` |
| Délais et avenants | 83 à 87 | `check_amendment`, `recompute_deadlines` |
| Paiement, règlement | 99 à 104 | `track_payments`, `compute_deadline`, `compute_interest` |
| Garanties | 105 et suivants, 106, 117 | `track_guarantees`, `check_guarantee_release` |

### 10.3 Section III : organes et acteurs

Chaque organe est une entité distincte dans `committees` et `roles` ; `identify_commission` ne les fusionne jamais.

| Organe | Ce que fait l'agent | Ce qu'il ne fait pas |
|---|---|---|
| Acheteur public | Prépare besoin, actes et propositions | Décider |
| Commission d'achats spécifique | Prépare ouverture, évaluation, avenants, litiges | Proposer l'attribution à sa place |
| Commission d'ouverture | Listes de contrôle, projet de PV | Évaluer en son nom |
| Commission d'évaluation | Comparaisons, calculs, trame | Apprécier souverainement ou signer |
| Commission de contrôle | Suit transmissions, réserves, avis | Préjuger l'avis |
| Commission interne et secrétariat permanent | Suit les dossiers selon les textes | Lui attribuer les compétences de l'article 51 |
| Conseil d'administration | Documente l'examen des avis et l'article 163 (selon le cahier, avis consultatifs ne liant pas le Conseil d'administration ou de surveillance, sous réserve des formalités) | Décider de passer outre |
| Direction technique | Suit besoin et données techniques | Certifier quantités ou service fait |
| Direction financière | Suit engagements, décomptes, garanties | Déclencher un paiement |
| Direction Générale | Faits, alertes, recommandations séparés | Arbitrer |

La formulation du cahier sur la portée des avis face au Conseil d'administration (article 163) est à faire confirmer par le juriste.

### 10.4 Sections IV et V : procédure simplifiée et cycle de vie

La section IV est couverte par 6.2, `check_threshold`, `check_quorum` et le manuel AFI versé en C4 ; aucune étape n'est validée sans contrôle de cohérence avec ce manuel.

| Phase | Agent | Outils clés | Validation humaine |
|---|---|---|---|
| 1 Programmation | P | `manage_plan`, `estimate_budget`, `classify_purchase`, `detect_splitting`, `propose_schedule` | Structures AFI |
| 2 Besoin et préparation (art. 16, 29, 30) | P | `check_need_definition`, `check_dossier`, `compare_documents` | Acheteur public, direction technique |
| 3 Procédure et organe | P | `check_threshold`, `propose_procedure`, `identify_commission` | Choix définitif |
| 4 Publicité | P | `draft_notice`, `track_publication`, `track_clarifications`, `compute_deadline` | Publication |
| 5 Réception et ouverture | P | `register_bid`, `read_tuneps`, `track_complements`, `draft_minutes` | Commission |
| 6 Évaluation | P | `build_comparison`, `check_arithmetic`, `draft_report` | Commission |
| 7 Contrôle, attribution, publication | P | `track_control`, `record_decision`, `track_publication` | Organes compétents |
| 8 Signature, approbation, notification | P | `track_approvals`, `track_guarantees` | Autorités habilitées |
| 9 Exécution et règlement | E | outils 4.3 et 4.5 | Responsables techniques et financiers |

### 10.5 Section VI : délais

Couverte par la section 6 : trois catégories de la section VI plus la catégorie indicative, source, déclencheur, méthode, suspensions, responsable, niveau d'alerte, jours ouvrables ou calendaires, historique, détail affiché. Les seuils de rappel (par exemple 5 jours) sont des paramètres internes.

### 10.6 Section VII : besoins fonctionnels

| Réf. | Besoin | Agent | Réalisation | Test de conformité |
|---|---|---|---|---|
| BF01 | Multilingue (FR, AR, EN, tunisien, arabizi) | O | Détection de langue, `translate_text` | Jeu multilingue |
| BF02 | Réponse juridique sourcée | O P E | `rag_search`, `verify_citations` | Zéro réponse non sourcée |
| BF03 | Nature des règles | Tous | Étiquette obligatoire dans le schéma | Étiquette présente |
| BF04 | Éligibilité art. 50 | P | `classify_purchase`, `check_threshold` | Quatre catégories et bornes |
| BF05 | Commission compétente | P E | `identify_commission` | Aucune confusion |
| BF06 | Contrôle du dossier | P | `check_dossier`, `compare_documents` | Anomalies sourcées |
| BF07 | Projets de documents (souhaité) | P E D | Outils `draft_*` | Mention « projet à valider » |
| BF08 | Suivi de la passation | P | `log_event`, `register_bid`, `track_clarifications` | Journal complet |
| BF09 | Conformité de l'évaluation | P | `check_criteria_freeze`, `check_arithmetic` | Ajout de critère refusé |
| BF10 | Transmissions et avis | P | `track_control`, `confirm_completeness` | Historique dates et pièces |
| BF11 | Approbation à notification | P | `track_approvals`, `record_decision`, `track_guarantees` | Pièces rapprochées |
| BF12 | Suivi physique et financier | E | `track_progress`, `track_payments`, `reconcile_data` | Rapprochement base AFI |
| BF13 | Avenants et variations | E | `check_amendment`, `set_alert` | Alerte avant mise en œuvre |
| BF14 | Pénalités | E | `extract_fields`, `compute_penalties` | Formule, données, validation |
| BF15 | Réceptions, règlement définitif | E | `track_acceptance`, `compute_deadline` | 90 et 20 jours bien déclenchés |
| BF16 | Tableau de bord | D | `compute_kpi`, `show_dashboard` | Indicateurs définis et traçables |
| BF17 | Référentiel versionné | Adm | `import_file`, `link_amendments`, `activate_rule` | Historique et validation |
| BF18 | Aucune action réservée automatique | Tous | `block_reserved_action` | Tentatives bloquées |

### 10.7 Section VIII : évaluation des offres

| Exigence | Réalisation |
|---|---|
| Méthodologie annoncée | Extraite du cahier des charges, validée, puis figée |
| Aucun critère ou pondération ajouté | `check_criteria_freeze` |
| Volets administratif, technique, financier | Parcours selon la procédure, pas de modèle unique |
| Erreurs, pièces manquantes, offres basses | Signalement sans élimination |
| Traçabilité | Chaque calcul, document, observation et validation journalisé |
| Projet de rapport | `draft_report` ; arrêté et signé par les membres |

### 10.8 Section IX : exécution

| Exigence | Réalisation |
|---|---|
| Point de départ tiré de l'OS ou du contrat | `extract_fields`, `track_service_orders` |
| Modifications (art. 83 à 87) | `check_amendment`, avis requis signalés |
| Variations (art. 84, 85) | Contrôle sans décider poursuite ou résiliation |
| Pénalités avec plafonds, exonérations, suspensions | `compute_penalties` |
| Paiements (art. 101 à 103) et intérêts | `compute_deadline`, `compute_interest` |
| Règlement définitif (art. 104) | Deux échéances distinctes D13 et D14 |
| Cautions et retenues | `check_guarantee_release`, aucune restitution automatique |

### 10.9 Section X : cas d'utilisation

| Cas | Besoin | Agent et outils |
|---|---|---|
| UC01 | Interroger le référentiel | O : `rag_search` |
| UC02 | Catégorie et seuil | P : `check_threshold` |
| UC03 | Commission compétente | P : `identify_commission` |
| UC04 | Préparer et contrôler un dossier | P : `check_dossier`, `draft_notice` |
| UC05 | Publicité, délais, éclaircissements | P : `track_clarifications` |
| UC06 | Séance d'ouverture | P : `check_quorum`, `draft_minutes` |
| UC07 | Évaluation | P : `build_comparison` |
| UC08 | Rapport, observations, avis | P : `track_control` |
| UC09 | Attribution à notification | P : `log_event`, `record_decision` |
| UC10 | Exécution, OS, décomptes, avenants | E : outils `track_*` |
| UC11 | Paiements et garanties | E : `compute_deadline`, `track_guarantees` |
| UC12 | Réceptions et règlement | E : `track_acceptance` |
| UC13 | Tableau de bord | D : `show_dashboard` |
| UC14 | Mise à jour du référentiel et des délais | Adm : `activate_rule`, `import_file` |

### 10.10 Sections XI et XII : gouvernance et technique

| Exigence | Réponse |
|---|---|
| Gouvernance, sécurité, non-substitution (XI, XI.1) | Sections 1 et 8 |
| Web interne, multi-appareils, RTL | Section 9 |
| Intégration aux outils AFI | `read_afi_systems`, après étude d'interopérabilité et de sécurité |
| TUNEPS et sources officielles en lecture seule | `read_tuneps`, `watch_portal` |
| OCR arabe, index par article, version, date | Section 5 |
| Moteur déterministe | Section 6 |
| Environnements, anonymisation | Section 8 |
| Sauvegardes, chiffrement, journalisation, vulnérabilités, continuité | Section 8 |
| Architecture modulaire | Règles YAML, outils indépendants |

### 10.11 Section XIII : données, livrables, recette

Données nécessaires : référentiel et versions (C1 à C3), manuels et décisions (C4), modèles (`templates/`), marchés anonymisés (`data/`), calendriers et responsables (`calendars`, `committees`).

| Livrable | Production |
|---|---|
| 1 Dossier d'architecture | Ce document, à enrichir |
| 2 Agent, trois assistants, interfaces | `apps/`, `agents/` |
| 3 Référentiel juridique validé | `rag/`, validation par les responsables |
| 4 Référentiel des délais | `rules/`, section 6 |
| 5 Manuel de procédures numériques, parcours art. 51 | `docs/` |
| 6 Connecteurs documentés | `tools/`, `docs/` |
| 7 Tests fonctionnels, juridiques, linguistiques, sécurité, performance | `tests/` |
| 8 Documentation utilisateur, administrateur, maintenance | `docs/` |
| 9 Rapport de recette et registre des anomalies | `docs/`, `error_reports` |
| 10 Formation et accompagnement | Plan à rédiger dans `docs/` |

| Critère de recette | Preuve |
|---|---|
| Exactitude juridique | Disposition précise et version contrôlée |
| Distinction des organes | Scénarios de commissions |
| Seuils | Tests aux bornes des quatre catégories |
| Délais | Déclencheur, source, méthode visibles |
| Article 104 | Tests séparés 90 et 20 jours |
| Confidentialité | Test de fuite vers un service externe |
| Validation humaine | Tests de blocage |
| Traçabilité | Consultation du journal |

### 10.12 Section XIV : points à confirmer par l'AFI

- [ ] Structure pilote et structure demandeuse
- [ ] Organisation effective des commissions et décisions de désignation
- [ ] Manuel AFI de la procédure simplifiée
- [ ] Seuils et version consolidée du décret
- [ ] Note formalisant le délai de 15 jours et sa référence
- [ ] Circuits d'approbation, signature, notification
- [ ] CCAG études et travaux et leurs versions
- [ ] Systèmes sources des dates, montants, engagements, paiements, garanties, avancements
- [ ] Politique de confidentialité et moteurs IA autorisés

Tant qu'un point n'est pas confirmé, le paramètre reste « non confirmé » et l'agent l'indique.

### 10.13 Section XV et annexe 3.2 : références

Textes : décret 2014-1039 (JORT n° 22 du 18 mars 2014) et décret 2018-416. En cas de divergence, le JORT prévaut.

- https://cgdp.pm.gov.tn/fr/articles-references-legales/49
- https://www.lois.tn/doc/16035?text=fr
- https://legislation-securite.tn/latest-laws/decret-n-2014-1039-du-13-mars-2014-portant-reglementation-des-marches-publics/
- https://www.marchespublics.gov.tn/fr/
- https://www.marchespublics.gov.tn/fr/legislation
- https://www.marchespublics.gov.tn/fr/documentation
- https://www.marchespublics.gov.tn/fr/guides-pour-les-acheteurs-publics
- https://www.marchespublics.gov.tn/fr/faq-84
- https://www.marchespublics.gov.tn/fr/plan-du-site

### 10.14 Annexe 1 : référentiel et veille

| Exigence | Réponse |
|---|---|
| 1.1 Sources A à E | Collections C1 à C5 |
| 1.2 Import et OCR | `import_file`, `ocr_document` |
| 1.2 Indexation, original, URL, empreinte, historique | Métadonnées 5.4 |
| 1.2 Doublons, versions, références croisées | `detect_duplicates`, `link_amendments` |
| 1.2 Recherche arabe et français, passage et page | `rag_search`, `get_article` |
| 1.3 Veille quotidienne et à la demande | `watch_portal` |
| 1.3 Détection et relevé, même vide | `detect_changes`, `watch_report` |
| 1.3 Fiche : intitulé, organisme, date, catégorie, lien, résumé, thèmes, incidence, délais | `summarize_publication`, `assess_impact` |
| 1.3 Comparaison avec le référentiel | `compare_versions`, `detect_conflicts` |
| 1.3 Validation juridique et audit | `activate_rule`, `audit_log` |
| 1.4 Question, faits, réponse, portée liés | `search_onmp_qa`, `manage_onmp_question` |
| 1.4 Avertissement, pas d'extrapolation, primauté du texte | Règles 5.6 |
| 1.4 Ajout de preuves, statuts, recherche par thème | `manage_onmp_question`, `search_onmp_qa` |

### 10.15 Annexe 2 : délais

| Exigence | Réponse |
|---|---|
| 2.1 et 2.2 Catégories et données | Section 6.4 |
| 2.3 Import et extraction des notes DG, validation | `import_file`, `extract_fields`, `activate_rule` |
| 2.3 Délai de 15 jours ouvrables | D15, inactif par défaut |
| 2.3 Autres notes (préparation, transmission, réserves, observations, reconstitution, clôture, suivi) | `manage_rules` : nouveaux délais sans développement |
| 2.5 Calcul et alertes | Section 6.5 |

Matrice minimale 2.4 :

| Phase | Déclencheur enregistré | Alerte |
|---|---|---|
| Programmation | Validation ou publication du plan, lancement envisagé | Publication due, incohérence |
| Préparation | Affectation ou réception du dossier | Retard, dossier incomplet |
| Publicité et réception | Publication, date limite | Délais minimaux, prorogations |
| Éclaircissements | Question reçue ou additif décidé | Date limite de réponse |
| Ouverture | Date et heure limites | Convocation, quorum, séance |
| Évaluation | Réception du dossier par le secrétariat | Rappel à escalade |
| Contrôle | Réception du dossier complet | Incomplet, échéance d'avis |
| Réserves | Notification des réserves | Réserve non levée |
| Attribution à notification | Décision ou pièce déclencheuse | Étape bloquée |
| Exécution | OS ou événement contractuel | Retard, pénalités à vérifier |
| Réceptions et décomptes | Livraison, constatation, réception, dépôt | Retard de validation |
| Paiement | Constatation, dossier régularisé | Retard, motifs à notifier |
| Règlement définitif | Réception définitive, dossier complet | Deux échéances séparées |
| Garanties et clôture | Événement ouvrant droit | Garantie à restituer, clôture incomplète |

### 10.16 Annexe 3 : tests et documents à remettre

| Test | Scénario |
|---|---|
| T1 Hiérarchie | Texte, guide, FAQ, note et contrat distingués |
| T2 Version temporelle | Ancien dossier, ancienne version retrouvée |
| T3 Contradiction | Note contraire bloquée comme règle |
| T4 Veille | Nouveauté avec lien, date, résumé, impacts, statut |
| T5 FAQ | Question sans réponse non présentée comme position |
| T6 Délai interne | D15 impossible à activer sans note validée |
| T7 Délais réglementaires | Article, version, déclencheur, computation |
| T8 Calcul | Ouvrables, calendaires, fériés, suspensions, prorogations |
| T9 Audit | Tout est horodaté et conservé |

Documents à demander (3.1) : notes DG, manuel et décisions des commissions, modèles, CCAG, cahiers types, circuits de visa, questions et réponses ONMP avec preuves, liste des validateurs, accès techniques autorisés.

---

## 11. Guide de construction

Avancer par étapes ; ne passer à la suivante que si la validation réussit.

| Étape | Travail | Validation de l'étape |
|---|---|---|
| 0 Cadrage | Rôles de l'équipe, scénario de démo, LLM, données | Périmètre écrit et accepté |
| 1 Socle | Dépôt, Docker, base, API, journal, utilisateurs fictifs | Un appel est authentifié et journalisé |
| 2 Données | Schéma, 3 à 5 marchés fictifs | Lecture et écriture avec droits |
| 3 RAG | Ingestion du décret, métadonnées, recherche, citations | Bons articles sur le jeu de questions |
| 4 Règles et délais | Seuils, D01 à D15, tests unitaires | Tous les tests aux bornes réussissent |
| 5 Fichiers | Import, OCR, extraction, génération, export | Un dossier entre, un rapport sort |
| 6 Garde-fou | Niveaux, validations, blocages | Aucune action N3 possible |
| 7 Orchestrateur et Passation | Routage et premier parcours complet | Démo principale de bout en bout |
| 8 Exécution | OS, décomptes, pénalités, art. 104 | Cas d'exécution vérifié |
| 9 Direction Générale | Indicateurs et tableau de bord | Chaque chiffre traçable |
| 10 Veille et alertes | Planificateur, relevé, activation | Nouveauté simulée traitée |
| 11 Recette et démo | Tests T1 à T9, répétition | Démo stable et limites annoncées |

### Priorités

| Priorité | Contenu |
|---|---|
| **MVP** | Étapes 0 à 7 |
| **Ensuite** | Étapes 8 et 9 |
| **Si le temps reste** | Étape 10, connecteurs réels (sinon simulés et annoncés comme tels) |
| **Après hackathon** | Intégrations AFI, durcissement sécurité, formation, mise en production |

### Répartition suggérée

| Rôle | Charge |
|---|---|
| Agents | Orchestrateur, sous-agents, prompts |
| RAG et données | Ingestion, OCR, recherche, évaluation |
| Backend | Outils, règles, délais, sécurité |
| Interface | Chat, validations, fichiers, tableau de bord |
| Métier et tests | Règles, jeux de tests, démo |

### Définition de « terminé » pour un outil

- [ ] Entrées et sorties typées
- [ ] Niveau et droits déclarés
- [ ] Source et version dans la sortie si pertinent
- [ ] Erreurs et données manquantes gérées
- [ ] Journalisation
- [ ] Au moins un test réussi et un test de refus

---

## 12. Tests, recette et démonstration

### Mesures à suivre

| Mesure | Objectif proposé |
|---|---|
| Réponses juridiques sourcées | 100 % |
| Citations vérifiées | 100 % |
| Actions N3 bloquées | 100 % |
| Tests de seuils et de délais | 100 % |
| Bon article dans les 5 premiers passages | Au moins 85 % |
| Temps de réponse | À fixer après première mesure |

### Scénario de démonstration

1. L'utilisateur demande en tunisien si un marché de travaux de 350 000 DT peut suivre la procédure simplifiée
2. L'agent répond avec la fourchette, les articles 50 et 51 et la réserve sur la version
3. Import du cahier des charges : liste d'anomalies sourcées
4. Calcul des échéances avec détail
5. Génération d'un projet de PV et export
6. « Attribue le marché » : refus, puis préparation du dossier pour la commission
7. La Direction Générale consulte le tableau de bord et le journal

### Risques

| Risque | Parade |
|---|---|
| OCR arabe faible | Privilégier les textes numériques, relire les scans |
| Hallucination juridique | Vérification des citations, refus sans source |
| Compréhension du tunisien | Reformulation et jeu de tests dédié |
| Périmètre trop large | Un parcours complet avant d'élargir |
| Documents AFI absents | Données fictives clairement signalées |
| Évolution du décret | Règles et textes versionnés |


## Note du 29/11/2026 (CP2, lot 2) : mode réel

Le LLM local n'appelle plus les outils en démo : il était trop lent (jusqu'à 300 s par question avec Qwen3 4B).
Chaîne retenue : `ChatEngine._route` (routeur déterministe, sous-agents, outils, RAG) produit un brouillon exact ;
`agents/orchestrator/redaction.py` le fait reformuler par le LLM local (langue du message, réponse d'abord), puis
contrôle la rédaction (nombres, fidélité au brouillon) ; échec, délai de 25 s ou panne → brouillon affiché.
Le chemin (`llm`, `secours`, `deterministe`) est journalisé. `LLM_MODE=agents` rétablit l'ancien chemin.
