"""Référentiel de règles versionnées (fichiers YAML de rules/).

Choix de version selon la date de référence (date des faits) :
- une règle au statut `projet`, `abroge` ou `rejete` n'est JAMAIS appliquée ;
- parmi les autres, on retient celle dont la période [date_effet, date_fin[ contient la date ;
- une règle dont la date d'effet vaut `a_confirmer` reste utilisable, avec un avertissement.
"""

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from core.config import ROOT_DIR
from core.schemas import A_CONFIRMER

RULES_DIR = ROOT_DIR / "rules"
NON_APPLICABLES = {"projet", "abroge", "rejete"}


class RuleUnavailable(LookupError):
    pass


@dataclass
class SelectedRule:
    data: dict[str, Any]
    avertissements: list[str] = field(default_factory=list)

    def __getitem__(self, key: str) -> Any:
        return self.data[key]

    def get(self, key: str, default: Any = None) -> Any:
        return self.data.get(key, default)


def _as_date(v: Any) -> date | None:
    if v in (None, A_CONFIRMER):
        return None
    return v if isinstance(v, date) else date.fromisoformat(str(v))


class RuleRepository:
    def __init__(self, rules_dir: Path = RULES_DIR):
        self.rules: list[dict[str, Any]] = []
        for path in sorted(rules_dir.glob("*.yaml")):
            doc = yaml.safe_load(path.read_text(encoding="utf-8"))
            if isinstance(doc, dict) and "id" in doc:
                doc["_fichier"] = path.name
                self.rules.append(doc)

    def get(self, rule_id: str, date_reference: date | None = None) -> SelectedRule:
        versions = [r for r in self.rules if r["id"] == rule_id]
        if not versions:
            raise RuleUnavailable(f"Règle {rule_id} absente du référentiel.")
        applicables = [r for r in versions if str(r.get("statut")) not in NON_APPLICABLES]
        if not applicables:
            raise RuleUnavailable(f"Règle {rule_id} : seules des versions non applicables (projet, abrogée) existent.")

        warns: list[str] = []
        if date_reference is not None:
            dated = [
                r for r in applicables
                if _as_date(r.get("date_effet")) is not None
                and _as_date(r["date_effet"]) <= date_reference
                and (_as_date(r.get("date_fin")) is None or date_reference < _as_date(r["date_fin"]))
            ]
            undated = [r for r in applicables if _as_date(r.get("date_effet")) is None]
            if dated:
                chosen = max(dated, key=lambda r: _as_date(r["date_effet"]))
            elif undated:
                chosen = undated[-1]
                warns.append(f"Date d'effet de la règle {rule_id} à confirmer : version {chosen.get('version')} utilisée.")
            else:
                raise RuleUnavailable(f"Aucune version de {rule_id} applicable au {date_reference.isoformat()}.")
        else:
            chosen = max(applicables, key=lambda r: _as_date(r.get("date_effet")) or date.min)
            if _as_date(chosen.get("date_effet")) is None:
                warns.append(f"Date d'effet de la règle {rule_id} à confirmer.")

        statut = chosen.get("statut")
        if statut == "en_attente_de_validation":
            warns.append(
                f"Règle {rule_id} (version {chosen.get('version')}) en attente de validation juridique "
                "sur le texte publié au JORT."
            )
        elif statut == "FICTIF":
            warns.append(f"Règle {rule_id} FICTIVE : à remplacer par la donnée officielle.")
        return SelectedRule(chosen, warns)
