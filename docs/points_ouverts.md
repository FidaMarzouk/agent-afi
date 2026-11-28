# Points ouverts, conflits et décisions

Mise à jour : 2026-11-28. Tant qu'un point n'est pas confirmé, le paramètre vaut `a_confirmer` et l'agent l'affiche.

## Conflits entre sources

### ⚠️ C13 : article 51, commission d'achats spécifique (cahier des charges contre texte publié) : TEXTE PUBLIÉ APPLIQUÉ, À VALIDER PAR UN JURISTE
| Point | Cahier des charges (section IV) | Décret 2014-1039 publié (JORT n° 22, texte initial) |
|---|---|---|
| Réunion | majorité des membres dont le président | présence de **tous** les membres (au moins 4 dont le président) |
| Convocation | au moins 3 jours ouvrables avant l'ouverture | aucun délai prévu à l'art. 51 |
| Séance | le jour de la date limite de réception des offres | non mentionné à l'art. 51 |
Les règles du cahier sont celles de l'**art. 58** (commission d'ouverture). Hypothèses : confusion dans le cahier, ou
modification ultérieure de l'art. 51 absente de notre corpus. Traitement (décision de l'équipe, 28/11/2026, après
vérification du texte indexé, JORT n° 22 p. 14 : « La commission d'achat ne peut se réunir qu'en présence de tous ses
membres », « ne peut être inférieur à quatre y compris son président ») : **le texte publié est appliqué**.
`check_quorum` (commission d'achats spécifique) exige au moins 4 membres, tous présents, président compris, sans
contrôle de convocation ni de date de séance ; D01 n'a pas de durée (`a_confirmer`, aucune date produite). L'écart avec
le cahier est affiché en tête de chaque réponse (`ecart_cahier`), avec la mention « à valider par un juriste ».

| Réf. | Conflit | Traitement retenu |
|---|---|---|
| C5 | Tests exigés (version selon date, contradiction, ONMP, complétude, suspension, D15) sans outil dédié dans la liste du core | Fonctions internes de `rag_search` / `compute_deadline` + outils N2 `confirm_completeness`, `apply_suspension`, `activate_rule` (rôle `admin_juridique`) |
| C6 | `get_article` : architecture sans la DG, mission « tous » | Mission appliquée : tous |
| C12 | Évaluation : art. 63 à 71 (§2.1) contre 63 à 67 (phase 6) ; art. 163 cité sans outil | Signalé ; aucun outil art. 163 dans le core |

## Interprétations prudentes retenues dans le code (à valider par un juriste)
- Seuils art. 50 : montant égal à une borne → `a_confirmer` ; hors fourchette → aucune procédure déduite.
- Convocation (art. 51 et 58) : inclusion du jour de convocation non écrite → les deux calculs sont faits ; seul un
  résultat identique dans les deux cas est affirmé.
- Commission d'ouverture (art. 58) : unité du délai de 3 jours et règle de quorum non fournies → jamais « conforme ».
- Commission d'évaluation : article de fondement `a_confirmer` (le cahier renvoie aux art. 63 à 71).
- Procédure autre que simplifiée : organe compétent pour avenant, litige et proposition d'attribution non paramétré.
- Gel des critères : fondé sur la section VIII du cahier (étiquette `interne`) en attendant l'article exact.
- Délais : inclusion du jour initial, report d'une échéance tombant un jour non ouvrable et mode d'application des
  suspensions non écrits → `a_confirmer` pour tous les délais (sauf clauses contractuelles qui les précisent).
- Une suspension prolonge l'échéance du nombre de jours suspendus (seul mode pris en charge : `report_duree`, à valider).
- RAG : la doctrine ONMP/HAICOP est étiquetée `recommandation` (les quatre étiquettes de la mission ne prévoient
  pas « doctrine ») avec la nature « éclairage, pas un texte réglementaire ». À confirmer.
- RAG : la contradiction est détectée sur des assertions déclarées (`<!-- regle: cle=valeur -->`) ; méthode à
  industrialiser avec le corpus réel.
- Habilitations des auteurs de décisions (`rules/habilitations_decisions.yaml`) : FICTIVES.

## Points issus du texte publié (à confirmer)
- Décret 2018-416, art. 3 : TUNEPS obligatoire au 01/09/2018 (ministères, établissements publics à caractère non
  administratif, entreprises publiques) ou au 01/09/2019 (établissements publics, collectivités locales) : **catégorie de l'AFI ?**
- Décret 2018-416, art. 1 (art. 53 §1-3) : date d'effet non précisée ; borne retenue : publication (11/05/2018).
- Art. 191 (transitoire) : un dossier suit la réglementation en vigueur à la date de **publication de son appel à la
  concurrence** : c'est la « date des faits » à utiliser pour choisir la version.
- Art. 50 : « De … à … » : inclusion des bornes toujours non tranchée par le texte (`a_confirmer` maintenu).
- Texte consolidé non établi : un article modifié est affiché dans sa version d'origine avec le passage modificatif.

## Données manquantes (à fournir par l'AFI ou l'équipe)
- Textes officiels : décret 2014-1039 consolidé et 2018-416 (FR, AR). En attendant : documents `FICTIF`.
- Unités de computation (calendaires / ouvrables) de D04, D06, D08 à D14 : `a_confirmer`.
- D11 : description du « cas particulier » des 45 jours. D08 : déclencheur.
- Liste officielle des jours fériés (calendrier fictif en attendant) ; jours ouvrables = lundi–vendredi (décision équipe).
- Pièces et mentions obligatoires des art. 29 et 30 (liste fictive en attendant).
- Seuils de compétence des commissions de contrôle : `a_confirmer`.
- Note DG fixant le délai interne de 15 jours ouvrables (D15) : note fictive pour les tests uniquement.
- CCAG applicables et formules de pénalités (formule fictive par marché de test uniquement).
- Tunisien : lexique de reformulation fictif pour les tests sans LLM.

## Rôles fictifs retenus
`service_marches`, `acheteur_public`, `direction_technique`, `direction_financiere`, `direction_generale`,
`membre_commission`, `secretariat_permanent`, `admin_juridique`.

## Indicateurs DG proposés (étiquette `recommandation` jusqu'à validation)
Marchés par phase, échéances dépassées, échéances à moins de N jours, délai moyen entre constatation et paiement,
décisions humaines en attente.
