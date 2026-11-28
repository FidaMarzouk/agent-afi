"""Contexte d'appel : construit par le serveur à partir de l'utilisateur authentifié.

Il est immuable : ni le LLM ni un document ne peuvent modifier les droits.
"""

from datetime import date

from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from core.models import User


class Principal(BaseModel):
    model_config = ConfigDict(frozen=True)

    user_id: str
    roles: tuple[str, ...]
    directions: tuple[str, ...]
    niveau_confidentialite: str
    langue: str = "fr"
    date_reference: date | None = None


class UnknownUserError(PermissionError):
    pass


def load_principal(session: Session, user_id: str, **extra) -> Principal:
    user = session.get(User, user_id)
    if user is None or not user.actif:
        raise UnknownUserError(f"Utilisateur inconnu ou inactif : {user_id}")
    return Principal(
        user_id=user.id,
        roles=tuple(user.roles),
        directions=tuple(user.directions),
        niveau_confidentialite=user.niveau_confidentialite,
        **extra,
    )
