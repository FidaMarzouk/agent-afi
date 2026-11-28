"""Consultation des marchés, filtrée par les droits de l'utilisateur."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.context import Principal
from core.models import Market, MarketEvent
from security.permissions import can_read_market, market_read_filter


class MarketNotFound(LookupError):
    """Marché introuvable OU non autorisé (même message : pas de fuite d'existence)."""


def market_to_dict(m: Market) -> dict[str, Any]:
    return {
        "id": m.id,
        "objet": m.objet,
        "nature": m.nature,
        "secteur": m.secteur,
        "montant_estime_ttc": str(m.montant_estime_ttc) if m.montant_estime_ttc is not None else None,
        "procedure": m.procedure,
        "phase": m.phase,
        "direction": m.direction,
        "confidentialite": m.confidentialite,
        "date_limite_offres": m.date_limite_offres.isoformat() if m.date_limite_offres else None,
        "contrat": m.contrat,
        "fictif": m.fictif,
        "version": m.version,
    }


def search_markets(
    session: Session, p: Principal, texte: str | None = None, phase: str | None = None, nature: str | None = None
) -> list[Market]:
    stmt = select(Market).where(market_read_filter(p))
    if texte:
        stmt = stmt.where(Market.objet.ilike(f"%{texte}%") | Market.id.ilike(f"%{texte}%"))
    if phase:
        stmt = stmt.where(Market.phase == phase)
    if nature:
        stmt = stmt.where(Market.nature == nature)
    return list(session.scalars(stmt.order_by(Market.id)))


def get_market(session: Session, p: Principal, market_id: str) -> Market:
    m = session.get(Market, market_id)
    if m is None or not can_read_market(p, m):
        raise MarketNotFound(f"Marché {market_id} introuvable ou non autorisé.")
    return m


def list_events(session: Session, p: Principal, market_id: str) -> list[MarketEvent]:
    get_market(session, p, market_id)
    stmt = select(MarketEvent).where(MarketEvent.market_id == market_id).order_by(MarketEvent.id)
    return list(session.scalars(stmt))
