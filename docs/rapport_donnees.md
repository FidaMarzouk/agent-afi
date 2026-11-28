# Rapport sur l'exploitation des données collectées

**Objet** : expliquer ce qui a été fait de la collecte `afi-scraper/data`, ce qui a été retenu pour le référentiel
juridique de l'Agent IA AFI, pourquoi, et pourquoi le reste ne l'a pas été (ou pas encore).
**Date** : 28/11/2026. **Commit d'intégration** : `bc5f562`.
**Documents liés** : `docs/sources_disponibles.md` (état par source), `docs/points_ouverts.md` (conflits à
arbitrer), `docs/journal_de_travail.md` (étape 6 bis, détail technique).

---

## 1. En bref

| | Volume |
|---|---|
| Collecte reçue | 1,1 Go, 231 899 fichiers, 13 rubriques du portail HAICOP / ONMP (collecte du 27/11/2026) |
| Retenu et intégré | **3 sources** (832 Ko) : décret n° 2014-1039, décret n° 2018-416, FAQ HAICOP / ONMP (44 Q/R) |
| Passages indexés | 194 articles (2014-1039) + 4 articles (2018-416) + 44 questions-réponses |
| Qualité de recherche | 13 questions sur 14 trouvent le bon article (93 %, objectif 85 %), en français, arabe et tunisien |
| Effet sur les règles | 5 règles confirmées ou complétées par le texte publié ; **1 conflit** découvert (art. 51), non tranché |

**Principe de sélection** : le référentiel juridique ne doit contenir que des **textes faisant foi ou des éclairages
officiels**, **lisibles sans erreur** et **utiles au core**. Mieux vaut un petit référentiel fiable qu'un grand
référentiel qui ferait citer un texte mal lu. Tout ce qui n'est pas retenu est listé ci-dessous avec sa raison.

---

## 2. Inventaire complet de la collecte

| Rubrique | Fichiers | Taille | Nature du contenu | Décision |
|---|---|---|---|---|
| `juridique/` | 155 PDF + métadonnées | 49 Mo | Lois, décrets, arrêtés, circulaires (FR et AR) | **2 retenus**, 153 non retenus à ce stade (§ 5.2) |
| `faq/` | 1 JSON (44 Q/R) | 88 Ko | Questions-réponses officielles du portail, en arabe | **Retenu** |
| `ccag/` | 3 PDF | 2,6 Mo | CCAG travaux, fournitures, études (AR) | Non retenu : illisible (§ 5.3) |
| `guides_acheteurs/` | 6 PDF | 23 Mo | Guides HAICOP / ONMP | Non retenu à ce stade (§ 5.4) |
| `guides_fournisseurs/` | 2 PDF | 7,4 Mo | Guides destinés aux soumissionnaires | Non retenu (§ 5.5) |
| `documentation/` | 21 PDF + 1 DOCX | 34 Mo | Documentation du portail, métadonnées sans titre | Non retenu : à trier (§ 5.6) |
| `procedures/` | 10 pages texte | 64 Ko | Présentations des procédures (art. 42 à 50) par le portail | Non retenu à ce stade (§ 5.7) |
| `formations/` | 22 fiches (+ 22 pages) | 188 Ko | Intitulés et durées de formations | Non retenu (§ 5.8) |
| `actualites/` | 117 fiches | 1,1 Mo | Communiqués et actualités (AR) | Non retenu (§ 5.9) |
| `appels_offres/` | 96 807 fichiers (96 712 lignes JSONL) | 434 Mo | Avis d'appels d'offres d'autres acheteurs publics | Non retenu : données de marchés (§ 5.1) |
| `resultats/` | 56 714 fichiers (57 072 lignes) | 277 Mo | Résultats d'attribution (attributaires, lots) | Non retenu : données de marchés (§ 5.1) |
| `projets_annuels/` | 78 002 fichiers (78 085 lignes) | 338 Mo | Plans prévisionnels d'achats d'autres organismes | Non retenu : données de marchés (§ 5.1) |
| `exclusions/` | 1 JSON | 24 Ko | Liste d'opérateurs exclus | Non retenu : données nominatives (§ 5.1) |

Les fichiers `errors.jsonl` (111 et 362 lignes) sont des erreurs de la collecte elle-même, sans contenu exploitable.

---

## 3. Méthode d'examen

Chaque source candidate a été examinée selon quatre critères, dans cet ordre :

1. **Nature** : est-ce un texte du référentiel juridique (texte réglementaire, doctrine ONMP/HAICOP, CCAG) ou une
   donnée de marché ? Seuls les premiers vont dans le RAG.
2. **Autorité** : rang dans la hiérarchie des sources du cahier des charges (texte réglementaire > doctrine ONMP >
   interne AFI > contractuel).
3. **Qualité technique** : le texte est-il réellement lisible par la machine ? Pour chaque PDF : nombre de pages,
   nombre de caractères extraits, proportion de caractères arabes, détection des marqueurs d'articles, lecture d'un
   échantillon. Un document dont le texte extrait est faux est **écarté**, même s'il est important : le citer
   produirait des réponses fausses présentées comme sourcées.
4. **Utilité pour le core** : couvre-t-il les articles prioritaires du cahier des charges (6, 29-30, 50-51, 52-60,
   63-73, 83-87, 99-104, 105 et suivants) et le scénario de démonstration ?

Les fichiers ont été traités comme des **données** : aucun script ni contenu de la collecte n'a été exécuté ; la
lecture s'est faite dans un environnement Python isolé.

---

## 4. Ce qui a été retenu, et pourquoi

### 4.1 Décret n° 2014-1039 du 13 mars 2014 (`juridique/pdf/2105.pdf`)

**Pourquoi** : c'est le texte de base de tout le projet (cahier des charges, section XV). Rang 1. PDF du JORT n° 22
du 18/03/2014 avec une vraie couche texte, en français.

**Ce qui a été fait** :

| Traitement | Détail |
|---|---|
| Copie intacte | `data/corpus/officiel/decret_2014-1039_JORT-22_2014-03-18.pdf`, empreinte SHA-256 recalculée à chaque ingestion |
| Délimitation | L'extrait du JORT (40 pages) contient d'autres textes avec leurs propres « Article premier » ; le décret est isolé entre son intitulé et « Tunis, le 13 mars 2014. » |
| Nettoyage | En-têtes de page du JORT retirés ; intitulés de titre / chapitre / section situés entre deux articles écartés du texte de l'article |
| Découpage | Un passage par article (« Article premier », « Art. N - », « Art. N. - », « Art. N Les… ») ; un numéro n'est accepté que s'il suit le précédent, pour ne pas confondre un article cité avec un nouvel article ; article long découpé avec rappel de l'article |
| Métadonnées | Référence, version « JORT n° 22 du 18/03/2014 (texte initial) », page de chaque article, lien officiel, date d'effet **1er juin 2014** (lue à l'art. 193), statut « modifié » |
| Contrôle | **194 articles sur 194**, aucun trou, aucun doublon |

Essai abandonné : rattacher chaque article à son titre / chapitre / section. Les intitulés du JORT sont trop
irréguliers et produisaient des rattachements faux (l'art. 104, sur le règlement définitif, classé sous
« Sous-traitance »). Un contexte faux étant pire qu'une absence de contexte, la fonction a été retirée.

### 4.2 Décret gouvernemental n° 2018-416 du 11 mai 2018 (`juridique/pdf/5949.pdf`)

**Pourquoi** : c'est le texte modificatif cité par le cahier des charges ; sans lui, l'agent présenterait comme
applicable un article 53 modifié. Rang 1, texte propre (3 pages).

**Ce qui a été fait** : même traitement (4 articles), puis **liaison déclarée** avec les articles qu'il modifie,
après lecture intégrale du texte :

| Article du 2018-416 | Effet sur le 2014-1039 | Date d'effet |
|---|---|---|
| Art. 1 | Art. 53, paragraphes 1, 2 et 3 abrogés et remplacés (publication via TUNEPS, 30 jours, 15 en urgence) | Non précisée par le texte : `a_confirmer` (pas avant le 11/05/2018) |
| Art. 2 | Art. 77 : deuxième paragraphe ajouté (passage obligatoire par TUNEPS) | Art. 3 : 01/09/2018 ou 01/09/2019 selon la catégorie d'organisme : **catégorie de l'AFI à confirmer** |

Le texte consolidé n'est **pas reconstitué** automatiquement (un remplacement de paragraphes ne se fusionne pas sans
risque) : l'agent affiche l'article d'origine, l'avertissement « modifié par … » et le passage modificatif.

### 4.3 FAQ HAICOP / ONMP (`faq/metadata.json`)

**Pourquoi** : la doctrine ONMP est une source prévue par le cahier (annexe 1, § 1.4) ; ces 44 réponses sont
officielles, toutes répondues, en arabe (la seule source arabe exploitable de la collecte) et citent souvent les
articles du décret (ex. art. 51, 82).

**Ce qui a été fait** : une question et sa réponse forment **un seul passage** (jamais séparées) ; étiquette
`recommandation`, nature « éclairage lié à un cas particulier, le texte réglementaire prime », avec la page du
portail d'origine.

### 4.4 Ce qui a été vérifié après intégration

| Vérification | Résultat |
|---|---|
| Seuils de l'art. 50 paramétrés (repris du cahier) contre le texte publié | **Identiques** ; un test automatique le contrôle à chaque exécution |
| Version selon la date | Art. 50 introuvable au 31/05/2014, trouvé au 01/06/2014 (art. 193) |
| Recherche trilingue sur 14 questions (articles attendus vérifiés dans le texte) | 13/14 (93 %) ; échec restant : « entrée en vigueur » (art. 193), laissé sans ajustement ad hoc |
| Recherche plein texte sur PostgreSQL réel | Réussie (arabe et français) ; recherche vectorielle à vérifier sous Docker (pgvector absent en local) |

Deux défauts de la recherche n'apparaissaient pas sur le corpus fictif et ont été corrigés grâce aux vraies
données : la FAQ (arabe) évinçait le décret (français) pour une question en arabe ; des reformulations d'un seul mot
faussaient le classement.

---

## 5. Ce qui n'a pas été retenu, et pourquoi

### 5.1 Données de marchés : appels d'offres, résultats, projets annuels, exclusions (≈ 231 600 fichiers)

**Raisons** :

- **Ce ne sont pas des textes juridiques** : le RAG sert à répondre « que dit le texte ? ». Un avis d'appel d'offres
  d'un autre acheteur n'est pas une règle ; le cahier des charges interdit d'ériger une pratique observée dans un
  dossier en règle générale (annexe 1, § 1.2).
- **Règle du hackathon** : textes publics et **données fictives** uniquement pour les marchés. Ces données sont
  réelles (acheteurs, attributaires, montants) ; `exclusions/` contient des noms d'opérateurs exclus.
- **Hors core** : leur usage naturel est la veille du portail, les statistiques ou la comparaison de prix, exclus du
  périmètre du core.

**Usage possible plus tard** : alimenter un module de veille ou des indicateurs de référence pour la Direction
Générale, avec une analyse de confidentialité préalable.

### 5.2 Les 153 autres textes de `juridique/`

Ils n'ont pas été examinés un par un (temps du hackathon). Classement indicatif d'après leurs titres : 27 portent sur
les marchés / la commande publique, 34 sont des arrêtés ou circulaires, 94 des lois ou décrets d'autres domaines
(concurrence, comptabilité publique, participations publiques…).

Textes repérés comme **prioritaires pour une prochaine intégration** :

| Texte | Pourquoi il compte |
|---|---|
| Décret-loi n° 2020-20 du 21/05/2020 (exécution des marchés, dispositions dérogatoires) | Abandonne des pénalités de retard non payées : impact sur `compute_penalties` (étape 9). Extraction courte (1 692 caractères) : à vérifier |
| Décret-loi n° 2022-68 du 19/10/2022 (efficacité de la réalisation des projets) | Cité par la FAQ et une formation ; recherche rapide par mots-clés : pas de mention de l'art. 51 ni de la procédure simplifiée (vérification sommaire seulement) |
| Décret n° 2022-764 du 19/10/2022 (révision exceptionnelle des prix des marchés de travaux) et circulaire n° 04-2023 | Exécution des marchés de travaux |
| Arrêté du 31/08/2018 (manuel de procédures TUNEPS) | Auquel renvoie le 2018-416 |
| Arrêté du 09/05/2023 (modèles de cautions) | Garanties (art. 105 et suivants) |
| Décret n° 2016-498 (exclusion de la participation aux marchés) | Passation |
| Décrets n° 2002-3158 et n° 2011-623 (abrogés par l'art. 192) | Anciennes versions réelles : permettraient de tester le choix de version sur données réelles |

**Pourquoi pas maintenant** : chaque texte demande la même vérification que le 2014-1039 (délimitation, contrôle
des articles, liens de modification déclarés après lecture). Intégrer vite sans ce contrôle reviendrait à indexer
des textes potentiellement mal découpés ou mal datés.

### 5.3 Les 3 CCAG (`ccag/`)

| Fichier | Problème constaté |
|---|---|
| CCAG études (AR) `ccag_2314.pdf` | Texte arabe extrait **brouillé** par un encodage de police ancien : « كراس الشروط الإدارية العامة » devient « كشاط انششوط الإداسَخ انقبيخ » |
| CCAG fournitures (AR) `ccag_2317.pdf` | Même problème |
| CCAG travaux (AR, 2011) `ccag_2320.pdf` | **Scan** : aucune couche texte (caractères aléatoires) ; l'OCR est hors du core |

**Pourquoi c'est rédhibitoire** : la recherche ne trouverait pas les bons passages, et les extraits cités seraient
faux. **Conséquence** : le calcul des pénalités (étape 9) s'appuiera sur le CCAP FICTIF du marché de démonstration,
comme prévu (« aucune formule par défaut »). **Besoin** : une version texte propre (DOCX ou PDF récent) ou un OCR.

### 5.4 Guides acheteurs (`guides_acheteurs/`, 6 PDF)

| Fichier | État | Raison de ne pas l'intégrer maintenant |
|---|---|---|
| 3156, 5916 | **Chiffrés** (AES) | Lecture impossible sans le paquet `cryptography` (dépendance à valider) |
| 5920 | Texte extrait = codes de glyphes (`/i255 /1/2/3…`) | Illisible |
| 5918 (AR, 2016) | Lisible, espaces parasites dans les mots (« الدّ ليل الخاص للصّ فقات ») | Qualité dégradée : intégrable avec un avertissement, après test |
| 3153, 3169 (gestion des risques, FR) | Lisibles | Doctrine d'intérêt secondaire pour le core (pas de règle de passation) : reportés |

### 5.5 Guides fournisseurs (2 PDF)

Destinés aux soumissionnaires, pas aux acheteurs : non prioritaires pour un agent interne AFI. Non examinés.

### 5.6 Documentation (21 PDF + 1 DOCX)

Les métadonnées n'ont **pas de titre** (seulement des numéros) : impossible de savoir sans ouvrir chaque fichier
s'il s'agit de textes, de modèles ou de présentations. Non examinés ; à trier.

### 5.7 Procédures (10 pages)

Résumés des procédures (appel d'offres ouvert, restreint, en deux étapes, avec concours, procédure simplifiée,
marchés négociés) rédigés par le portail. Utiles comme doctrine, mais redondants avec les articles du décret
désormais indexés. Candidats faciles pour une prochaine intégration (texte propre, étiquette `recommandation`).

### 5.8 Formations (22 fiches)

Ne contiennent que l'intitulé et la durée de chaque formation (« 02 jours ») : aucun contenu juridique.

### 5.9 Actualités (117 fiches)

Communiqués et annonces du portail. Leur traitement relève de la **veille documentaire**, explicitement hors du
core. Certains annoncent des cahiers des charges types : à reprendre lors de la construction de la veille.

### 5.10 Ce qui manque dans la collecte

- **Version arabe** des décrets n° 2014-1039 et n° 2018-416 : absente. Les questions en arabe atteignent le texte
  français grâce à la reformulation arabe → français ; un texte arabe officiel améliorerait les réponses en arabe.
- **Version consolidée datée** du décret n° 2014-1039.
- **CCAG lisibles**, **notes DG** et **manuel AFI** de la procédure simplifiée (documents internes, hors portail).

---

## 6. Effets sur les règles du système

La lecture du texte publié a été confrontée aux règles déjà paramétrées (qui reprenaient le cahier des charges).
Toutes restent `en_attente_de_validation` : la validation juridique reste à faire.

| Règle | Avant (cahier des charges) | Après (texte publié, JORT n° 22) |
|---|---|---|
| Seuils art. 50 | Valeurs du cahier | Valeurs **identiques**, vérifiées automatiquement ; date d'effet 01/06/2014 |
| D03 : publication de l'avis | `a_confirmer` | Art. 53 : 30 jours au moins, 15 en urgence dûment justifiée (unité non écrite : toujours `a_confirmer`) |
| D04 et commission d'ouverture | « 3 jours », quorum inconnu | Art. 58 : 3 jours **ouvrables**, majorité dont le président, séance le jour de la date limite, 3 membres |
| Commission d'évaluation | Article `a_confirmer` | Art. 63 |
| **Commission d'achats spécifique (art. 51), D01** | Majorité dont le président, convocation 3 jours ouvrables | **CONFLIT** : l'art. 51 publié exige la présence de **tous** les membres (au moins 4) et ne prévoit pas de délai de convocation |

**Le conflit de l'art. 51 n'est pas tranché dans le code** : l'agent affiche les deux versions et ne conclut jamais
« conforme » sur ce point (seul un échec selon les deux lectures est affirmé). Les règles du cahier correspondent
mot pour mot à l'art. 58 : soit le cahier les a transposées par erreur, soit une modification de l'art. 51 manque
dans notre corpus. **Arbitrage d'un juriste nécessaire.**

---

## 7. Limites

- Le référentiel ne couvre que **le décret de base, un texte modificatif et la FAQ** : d'autres modifications
  éventuelles du décret ne sont pas connues du système. Toute réponse porte l'avertissement « version à vérifier sur
  le texte publié au JORT ».
- Le texte consolidé n'est pas établi : un article modifié est présenté avec son modificatif, pas fusionné.
- L'évaluation (14 questions) est courte ; elle doit être élargie avec des questions métier réelles.
- La recherche vectorielle n'a pas été testée sur PostgreSQL + pgvector (machine locale sans Docker).

---

## 8. Prochaines intégrations recommandées

1. Arbitrage du conflit de l'art. 51 et, si elle existe, version consolidée de l'art. 51.
2. Décret-loi n° 2020-20 (pénalités) avant l'étape 9.
3. Pages `procedures/` (rapide, texte propre).
4. Arrêté TUNEPS du 31/08/2018, décret n° 2022-764, arrêté des cautions de 2023.
5. Anciens décrets n° 2002-3158 et n° 2011-623 (tests de version sur données réelles).
6. Guides 3156 et 5916 après accord sur la dépendance `cryptography`.
7. CCAG : obtenir une version texte, sinon OCR.

## 9. Reproduire

```bash
uv run afi init-db          # tables + données FICTIVES de marchés
uv run afi ingest           # indexe data/corpus/manifest.yaml (sources officielles + documents FICTIFS des marchés)
uv run pytest -q tests/test_step6b_corpus_reel.py   # contrôles du corpus réel
```

Ajouter un texte : copier le fichier dans `data/corpus/officiel/`, ajouter son entrée dans
`data/corpus/manifest.yaml` (format, bornes d'extraction, dates, version, statut, lien, et `modifications` s'il
modifie un autre texte), relancer `uv run afi ingest`, puis vérifier le nombre d'articles extraits.
