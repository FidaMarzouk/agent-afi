"""Tables du core. Toutes les données de marché de ce dépôt sont FICTIVES."""

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import JSON, Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from core.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    libelle: Mapped[str] = mapped_column(String(200))
    roles: Mapped[list[str]] = mapped_column(JSON, default=list)
    # Directions dont l'utilisateur voit les marchés ; "*" = toutes.
    directions: Mapped[list[str]] = mapped_column(JSON, default=list)
    niveau_confidentialite: Mapped[str] = mapped_column(String(20), default="public")
    actif: Mapped[bool] = mapped_column(Boolean, default=True)


class Market(Base):
    __tablename__ = "markets"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    objet: Mapped[str] = mapped_column(Text)
    nature: Mapped[str | None] = mapped_column(String(40))  # travaux | etudes | fournitures_biens | services
    secteur: Mapped[str | None] = mapped_column(String(40))  # tic | autre
    montant_estime_ttc: Mapped[Decimal | None] = mapped_column(Numeric(14, 3))
    procedure: Mapped[str | None] = mapped_column(String(40))  # décidée par l'humain, jamais par l'agent
    phase: Mapped[str] = mapped_column(String(40))
    direction: Mapped[str] = mapped_column(String(64))
    confidentialite: Mapped[str] = mapped_column(String(20), default="interne")
    date_limite_offres: Mapped[date | None] = mapped_column(Date)
    # Données contractuelles FICTIVES (délai, formule de pénalités, méthodologie publiée, dates...).
    contrat: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    fictif: Mapped[bool] = mapped_column(Boolean, default=True)
    version: Mapped[int] = mapped_column(Integer, default=1)


class MarketEvent(Base):
    """Journal des événements d'un marché (avec pièce justificative)."""

    __tablename__ = "market_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    market_id: Mapped[str] = mapped_column(ForeignKey("markets.id"))
    type: Mapped[str] = mapped_column(String(60))
    date_evenement: Mapped[date] = mapped_column(Date)
    piece: Mapped[str] = mapped_column(String(300))
    details: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    saisi_par: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
