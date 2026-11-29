# Exécution des marchés (BF12, BF13, BF14, garanties)

Règles : `rules/execution.yaml` (décret n° 2014-1039, JORT n° 22 : art. 83 à 87, 101 à 103, 105 à 111) et
`rules/penalites_afi.yaml` (clause type AFI). Code : `tools/execution/tools.py`. Tests : `tests/test_execution.py`.

| Outil | Niveau | Ce qu'il fait | Ce qu'il ne fait jamais |
|---|---|---|---|
| `compute_penalties` | N1 | Assiette × taux × jours de retard (après l'échéance D07, prorogations validées incluses), plafond du marché ; détail pas à pas ; « calcul provisoire » tant que la formule n'est pas validée | Appliquer une formule par défaut ; décider de l'application des pénalités |
| `track_payments` | N2 | Enregistre une étape d'un décompte (terme / demande, livraison, constatation, motifs notifiés, régularisation, mandatement, ordre reçu, paiement) avec sa pièce | Constater, mandater, payer |
| `suivi_delais_decomptes` | N1 | Contrôle les délais 8 / 15 j (art. 101), 15 j (art. 102), 30 j ou 45 j bâtiments civils (art. 103), 15 j paiement ; intérêts moratoires indicatifs (TMM de la BCT fourni) | Conclure sans hypothèse d'unité (non écrite dans le texte) |
| `check_amendment` | N1 | Variation / limite (cahier des charges, défaut 20 %, art. 84) ; avenant et avis préalable (art. 83, 85, 87) ; droits du titulaire (45 j) ; commission d'achats spécifique en procédure simplifiée | Décider de poursuivre, d'avenanter ou de résilier |
| `check_guarantee` | N1 | Plafonds du cautionnement (3 % / 10 %) et de la retenue (10 %, cumul 15 %) ; date de restitution (4 mois / 1 mois) ; blocage si manquement notifié | Restituer une garantie ou délivrer une mainlevée |

Le nom d'outil `etat_paiements` a été refusé par le registre (racine « paie » réservée) : l'outil s'appelle
`suivi_delais_decomptes`.

À fournir : TMM publié par la BCT et base de calcul (360 / 365) pour les intérêts ; unité légale des délais de
paiement ; formules de pénalités validées des vrais marchés ; CCAG.
