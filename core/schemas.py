"""Schémas communs : étiquettes, sources, contrat de réponse d'un sous-agent."""

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field

A_CONFIRMER = "a_confirmer"
MENTION_PROJET = "Projet à valider"


class Etiquette(StrEnum):
    legale = "legale"
    contractuelle = "contractuelle"
    interne = "interne"
    recommandation = "recommandation"


class Confidentialite(StrEnum):
    public = "public"
    interne = "interne"
    confidentiel = "confidentiel"


CONF_RANK = {Confidentialite.public: 0, Confidentialite.interne: 1, Confidentialite.confidentiel: 2}


class Source(BaseModel):
    texte: str
    article: str = A_CONFIRMER
    version: str = A_CONFIRMER
    lien: str = A_CONFIRMER
    page: int | None = None


class Element(BaseModel):
    """Élément de réponse étiqueté (une réponse mixte en contient plusieurs)."""

    texte: str
    etiquette: Etiquette
    sources: list[Source] = Field(default_factory=list)


class ActionProposee(BaseModel):
    outil: str
    niveau: str
    apercu: str
    parametres: dict[str, Any] = Field(default_factory=dict)


class ReponseSousAgent(BaseModel):
    """Contrat de réponse d'un sous-agent (section 6 de la mission)."""

    reponse: str
    etiquette: Etiquette
    elements: list[Element] = Field(default_factory=list)
    sources: list[Source] = Field(default_factory=list)
    calculs: list[dict[str, Any]] = Field(default_factory=list)
    actions_proposees: list[ActionProposee] = Field(default_factory=list)
    informations_manquantes: list[str] = Field(default_factory=list)
    avertissements: list[str] = Field(default_factory=list)
