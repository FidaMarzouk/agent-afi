# Sources disponibles et état d'intégration

> Rapport détaillé (méthode, raisons de chaque choix, effets sur les règles) : `docs/rapport_donnees.md`.

Collecte du portail HAICOP / ONMP (marchespublics.gov.tn) du 27/11/2026, dossier `afi-scraper/data/` (1,1 Go,
231 899 fichiers). Examen du 28/11/2026. Seules les sources utiles au référentiel juridique ont été examinées ;
les appels d'offres, résultats et projets annuels (≈ 231 000 JSON) sont des données de marchés, pas des textes.

## Intégrées au référentiel (`data/corpus/`)

| Source | Fichier d'origine | Contenu | Remarques |
|---|---|---|---|
| Décret n° 2014-1039 du 13/03/2014 | `juridique/pdf/2105.pdf` | Extrait du JORT n° 22 (40 p.) : 194 articles extraits, page de chaque article | Français uniquement. Entrée en vigueur 01/06/2014 (art. 193) |
| Décret n° 2018-416 du 11/05/2018 | `juridique/pdf/5949.pdf` | JORT n° 38 : 4 articles ; modifie art. 53 (§1-3) et ajoute un §2 à l'art. 77 | Date d'effet de l'art. 1 non précisée ; art. 3 : 01/09/2018 ou 01/09/2019 selon la catégorie d'organisme |
| FAQ HAICOP / ONMP | `faq/metadata.json` | 44 questions-réponses en arabe, toutes répondues | Doctrine : étiquette `recommandation` |

## Examinées, NON intégrées

| Source | Problème constaté | Ce qu'il faudrait |
|---|---|---|
| CCAG études (AR) `ccag_2314.pdf`, fournitures (AR) `ccag_2317.pdf` | Texte arabe **illisible** (encodage de police ancien : « كراس الشروط » sort « كشاط انششوط ») | Version texte propre (DOCX / PDF récent) ou OCR |
| CCAG travaux (AR, 2011) `ccag_2320.pdf` | **Scan** sans couche texte | OCR (hors core) ou version numérique |
| Guides acheteurs 3156, 5916 | PDF **chiffrés** (AES) | Ajouter la dépendance `cryptography` (à valider) |
| Guide acheteurs 5920 | Texte extrait = codes de glyphes | Autre version du fichier |
| Guide acheteurs 5918 (AR, 2016) | Lisible mais espaces parasites dans les mots | Intégrable avec avertissement de qualité |
| Guides 3153, 3169 (gestion des risques, FR) | Lisibles | Intégrables (doctrine, intérêt secondaire) |
| 155 textes de `juridique/` | Non examinés un par un (dont anciens décrets 2002-3158, 2011-623 abrogés par l'art. 192) | Intégrer par priorité ; les textes abrogés permettraient de tester les versions sur données réelles |
| Version arabe des décrets | **Absente** de la collecte | JORT en arabe |
