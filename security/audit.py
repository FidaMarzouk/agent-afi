"""Journal d'audit : ajout seul, chaîné par empreintes SHA-256.

- Toute modification ou suppression d'une entrée est refusée au niveau de la session SQLAlchemy.
- Chaque entrée contient l'empreinte de la précédente : `verify_chain` détecte une altération
  faite directement en base. (En production : ajouter un trigger PostgreSQL et des droits SQL.)
"""

import hashlib
import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import event, select
from sqlalchemy.orm import Session

from core.models import AuditLog, utcnow

GENESIS = "0" * 64


class AuditTamperError(RuntimeError):
    pass


def canonical(data: Any) -> str:
    return json.dumps(data, sort_keys=True, ensure_ascii=False, default=str, separators=(",", ":"))


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _utc_iso(ts: datetime) -> str:
    """Horodatage normalisé en UTC (SQLite ne conserve pas le fuseau, PostgreSQL oui)."""
    if ts.tzinfo is not None:
        ts = ts.astimezone(timezone.utc).replace(tzinfo=None)
    return ts.isoformat()


def _entry_hash(prev: str, e: AuditLog) -> str:
    payload = {
        "horodatage": _utc_iso(e.horodatage),
        "user_id": e.user_id,
        "agent": e.agent,
        "type": e.type,
        "outil": e.outil,
        "statut": e.statut,
        "contenu": e.contenu,
    }
    return sha256(prev + canonical(payload))


def audit(
    session: Session,
    type: str,
    *,
    user_id: str | None = None,
    agent: str | None = None,
    outil: str | None = None,
    statut: str | None = None,
    contenu: dict[str, Any] | None = None,
) -> AuditLog:
    last = session.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(1)).first()
    prev = last.hash if last else GENESIS
    e = AuditLog(
        horodatage=utcnow(),
        user_id=user_id,
        agent=agent,
        type=type,
        outil=outil,
        statut=statut,
        contenu=json.loads(canonical(contenu or {})),
        hash_precedent=prev,
    )
    e.hash = _entry_hash(prev, e)
    session.add(e)
    session.flush()
    return e


def verify_chain(session: Session) -> bool:
    prev = GENESIS
    for e in session.scalars(select(AuditLog).order_by(AuditLog.id)):
        if e.hash_precedent != prev or _entry_hash(prev, e) != e.hash:
            raise AuditTamperError(f"Journal altéré à l'entrée {e.id}")
        prev = e.hash
    return True


@event.listens_for(Session, "before_flush")
def _append_only(session: Session, flush_context, instances) -> None:
    for obj in list(session.dirty) + list(session.deleted):
        if isinstance(obj, AuditLog) and (obj in session.deleted or session.is_modified(obj)):
            raise AuditTamperError("Le journal d'audit est en ajout seul : modification ou suppression interdite.")
