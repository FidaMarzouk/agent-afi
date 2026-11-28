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


class AuditLog(Base):
    """Journal d'audit en ajout seul, chaîné par empreintes (voir security/audit.py)."""

    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    horodatage: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    user_id: Mapped[str | None] = mapped_column(String(64))
    agent: Mapped[str | None] = mapped_column(String(40))
    type: Mapped[str] = mapped_column(String(40))  # appel_outil, validation, question, reponse, refus...
    outil: Mapped[str | None] = mapped_column(String(80))
    statut: Mapped[str | None] = mapped_column(String(40))
    contenu: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    hash_precedent: Mapped[str] = mapped_column(String(64))
    hash: Mapped[str] = mapped_column(String(64))


class Validation(Base):
    """Demande de validation humaine d'un appel N2, liée aux paramètres exacts."""

    __tablename__ = "validations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    outil: Mapped[str] = mapped_column(String(80))
    agent: Mapped[str] = mapped_column(String(40))
    parametres: Mapped[dict[str, Any]] = mapped_column(JSON)
    empreinte_parametres: Mapped[str] = mapped_column(String(64))
    apercu: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    roles_validateurs: Mapped[list[str]] = mapped_column(JSON, default=list)
    demande_par: Mapped[str] = mapped_column(String(64))
    statut: Mapped[str] = mapped_column(String(20), default="en_attente")  # en_attente|approuvee|rejetee|executee
    decide_par: Mapped[str | None] = mapped_column(String(64))
    motif: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Decision(Base):
    """Décision HUMAINE enregistrée (l'agent ne décide jamais) avec auteur et preuve."""

    __tablename__ = "decisions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    market_id: Mapped[str] = mapped_column(ForeignKey("markets.id"))
    type_decision: Mapped[str] = mapped_column(String(40))
    auteur_id: Mapped[str] = mapped_column(String(64))
    date_decision: Mapped[date] = mapped_column(Date)
    preuve_reference: Mapped[str] = mapped_column(String(300))
    preuve_empreinte: Mapped[str | None] = mapped_column(String(64))
    enregistre_par: Mapped[str] = mapped_column(String(64))
    validation_id: Mapped[str | None] = mapped_column(String(36))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class HumanRequest(Base):
    """Demande adressée à une personne habilitée (request_validation)."""

    __tablename__ = "human_requests"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    market_id: Mapped[str | None] = mapped_column(String(64))
    destinataire_role: Mapped[str] = mapped_column(String(40))
    objet: Mapped[str] = mapped_column(Text)
    details: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    statut: Mapped[str] = mapped_column(String(20), default="en_attente")
    cree_par: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
