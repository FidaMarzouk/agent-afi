# Alertes, escalade et signalement d'une réponse erronée

Cahier des charges § VI et annexe 2.5 (« rappel préalable, échéance imminente, échéance atteinte, dépassement,
escalade au responsable et information de la Direction générale selon habilitation ») et § XI (« procédure de
signalement d'une réponse erronée, sa correction et la conservation de l'historique »).

## Alertes (`compute_alerts`, N1)
Sources : dernière échéance calculée de chaque délai (`deadline_computations`) et délai contractuel d'exécution D07
recalculé pour les marchés en exécution. Seuls les marchés visibles par l'utilisateur sont pris en compte.

| Niveau | Condition (jours restants = échéance − date de calcul) |
|---|---|
| rappel | ≤ 5 j (exemple du cahier § VI) |
| imminente | ≤ 2 j |
| échéance | 0 |
| dépassement | < 0, pour une borne maximum ou exacte |
| escalade au responsable | dès le dépassement |
| information DG | dépassement ≥ 5 j |

Tous ces seuils sont des **paramètres internes proposés** (`rules/alertes.yaml`, `statut: en_attente_de_validation`) :
ils ne créent aucun délai légal. Chaque alerte affiche son fondement (calcul n°, délai, article), le rôle
responsable proposé par phase ; le responsable nominatif reste `a_confirmer`.

## Escalade (`escalate_alert`, N1)
Dépose une demande dans la file du rôle responsable (et de la DG si le seuil est atteint), **dans l'application**,
sans envoi externe, une seule fois par alerte (clé marché + délai + échéance). Les demandes apparaissent dans
`list_pending_decisions` (indicateur K08).

## Signalement d'erreur
- `report_error` (N1, tout utilisateur) : description, question et réponse d'origine conservées ; bouton
  « Signaler » sous chaque réponse de l'interface (`POST /api/signalements`) ou phrase « Je signale une erreur… ».
- `list_error_reports` (N1) : l'administrateur juridique voit tout, chacun voit les siens (`GET /api/signalements`).
- `resolve_error_report` (N2, `admin_juridique`) : « corrigé » (avec le texte corrigé) ou « rejeté » (motivé), après
  validation humaine ; l'historique s'ajoute, rien n'est effacé.

Démo (FICTIF) : « Quelles sont les alertes en cours ? » → M-FICTIF-2025-003, D07 dépassé, escalade direction
technique + information DG. Tests : `tests/test_alertes.py`.
