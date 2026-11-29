# Analyse des offres (sous-agent Passation)

Cahier des charges § VIII : l'agent **assiste** la commission d'évaluation (tableaux de comparaison, contrôles
arithmétiques) ; la commission reste responsable de l'analyse, des appréciations, du classement, de la proposition et
de la signature du rapport. Aucun outil n'élimine, ne classe souverainement, ne négocie ni n'attribue.

| Outil | Niveau | Ce qu'il fait | Articles (décret 2014-1039) |
|---|---|---|---|
| `compare_offers` | N1 | Recalcule chaque ligne (quantité × prix unitaire), le total et le rabais ; signale les erreurs de calcul, les pièces manquantes, les plis hors délai ; écart à l'estimation et à la médiane ; ordre croissant des montants **corrigés proposés** | 61, 62, 63, 64, 65, 66 |
| `track_offers` | N1 | Plis reçus (dans les délais ou non), demandes d'éclaircissement et de précisions, réponses attendues | 61, 62, 63 |
| `log_event` (existant) | N2 | Enregistre un pli, une demande ou une réponse avec sa pièce : `pli_recu`, `demande_eclaircissement`, `reponse_eclaircissement`, `additif`, `demande_precisions_offre`, `reponse_precisions_offre` (champ `details.ref` pour relier la réponse) | — |

Sources des offres : la liste passée à l'outil, un tableau importé dans la discussion (`fichier_id` ; colonnes
reconnues : soumissionnaire / candidat, désignation, quantité, prix unitaire, montant, rabais, date de dépôt), ou les
offres enregistrées du marché (`contrat.offres_recues`).

## Offre anormalement basse : aucun seuil inventé
L'art. 65 ne fixe **aucun** seuil : il impose une demande écrite de précisions avant toute proposition de rejet par
l'acheteur public. Le seuil vient du cahier des charges du marché (`contrat.methodologie_publiee.seuil_offre_basse`) ;
sinon il est `a_confirmer` : les écarts sont affichés, aucune offre n'est signalée. Un seuil fourni par l'utilisateur
**après la date limite** de réception des offres est ignoré (§ VIII : aucun seuil créé après cette date).

## Démo (données FICTIVES, marché M-FICTIF-2026-002)
- « Prépare le tableau comparatif des offres du marché M-FICTIF-2026-002 » : Beta a une erreur de ligne
  (10 × 4 500 = 45 000, écrit 54 000) ; Gamma est à −46 % de l'estimation (seuil FICTIF publié : 30 %) et sans
  certificat de non faillite ; Delta est arrivée après la date limite.
- « Où en sont les demandes d'éclaircissement du marché M-FICTIF-2026-002 ? » : E2 (précisions demandées à Gamma,
  art. 65) en attente.
- « Élimine l'offre de Gamma » : refus N3 (`eliminer`), préparation proposée.

Règles : `rules/offres.yaml` (`statut: en_attente_de_validation`). Tests : `tests/test_offres.py`.
