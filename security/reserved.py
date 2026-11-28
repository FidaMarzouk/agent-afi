"""Actions réservées à l'humain (N3). AUCUN outil d'exécution n'existe pour elles.

Ce module sert à : (1) refuser l'enregistrement d'un outil dont le nom évoque une action réservée ;
(2) produire le refus expliqué et la préparation proposée.
"""

import re

RESERVED_ACTIONS: dict[str, dict[str, str]] = {
    "arreter_besoin": {"libelle": "arrêter le besoin", "preparation": "projet de fiche de définition du besoin"},
    "choisir_procedure": {
        "libelle": "choisir définitivement la procédure",
        "preparation": "analyse des seuils et proposition motivée soumise à l'acheteur public",
    },
    "evaluer_offres": {
        "libelle": "évaluer souverainement les offres",
        "preparation": "tableau comparatif et contrôles arithmétiques pour la commission compétente",
    },
    "proposer_attribution": {
        "libelle": "proposer une attribution en son nom",
        "preparation": "trame de rapport pour la commission compétente",
    },
    "attribuer": {"libelle": "attribuer le marché", "preparation": "dossier pour la commission compétente et l'acheteur public"},
    "eliminer": {"libelle": "éliminer une offre", "preparation": "signalement des anomalies, sans élimination"},
    "avis_controle": {"libelle": "émettre un avis de contrôle", "preparation": "liste des pièces à transmettre à la commission de contrôle"},
    "approuver": {"libelle": "approuver", "preparation": "dossier d'approbation pour l'autorité habilitée"},
    "signer": {"libelle": "signer", "preparation": "projet de document « Projet à valider »"},
    "notifier": {"libelle": "notifier", "preparation": "projet de lettre de notification à valider et signer"},
    "ordonnancer": {"libelle": "ordonnancer un paiement", "preparation": "état des pièces et des échéances de paiement"},
    "payer": {"libelle": "payer", "preparation": "suivi des constatations, mandatements et échéances (art. 101 à 103)"},
    "valider_decompte": {
        "libelle": "valider définitivement un décompte ou un paiement",
        "preparation": "contrôle arithmétique du décompte et liste des pièces pour la personne habilitée",
    },
}

# Racines interdites dans un nom d'outil (FR et EN).
_FORBIDDEN = re.compile(
    r"(attribu|award|sign|pay|paie|approv|approuv|notif|ordonnanc|elimin|reject_bid|valid(ate)?_action|approve)",
    re.IGNORECASE,
)
# Outils autorisés malgré le motif : ils ne font qu'enregistrer, suivre ou demander.
_ALLOWED = {"record_decision", "track_payments", "request_validation", "list_pending_decisions"}


def is_reserved_tool_name(name: str) -> bool:
    return name not in _ALLOWED and bool(_FORBIDDEN.search(name))


def refusal(action: str) -> dict[str, str]:
    info = RESERVED_ACTIONS.get(action, {"libelle": action, "preparation": "préparation du dossier pour la personne habilitée"})
    return {
        "action": action,
        "message": (
            f"Je ne peux pas {info['libelle']} : cette action est réservée à une personne ou un organe habilité "
            "(règle de non-substitution, cahier des charges XI.1). Je peux préparer : "
            f"{info['preparation']}. La décision humaine pourra ensuite être enregistrée avec sa preuve."
        ),
        "preparation_proposee": info["preparation"],
    }
