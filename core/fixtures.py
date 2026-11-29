"""Chargement des données FICTIVES (utilisateurs, marchés) depuis data/fixtures."""

from datetime import date
from decimal import Decimal
from pathlib import Path

import yaml
from sqlalchemy.orm import Session

from core.config import ROOT_DIR
from core.models import Identifiant, Market, User

FIXTURES_DIR = ROOT_DIR / "data" / "fixtures"


def _load(path: Path) -> list[dict]:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or []


def load_fixtures(session: Session, fixtures_dir: Path = FIXTURES_DIR) -> None:
    for u in _load(fixtures_dir / "users.yaml"):
        session.merge(User(**{k: v for k, v in u.items() if k != "mot_de_passe"}))  # empreinte : security/auth
        if u.get("mot_de_passe"):  # table privée des identifiants (empreinte scrypt seulement)
            session.flush()
            session.merge(Identifiant(user_id=u["id"], empreinte=u["mot_de_passe"], cree_par="fixtures"))
    for m in _load(fixtures_dir / "markets.yaml"):
        m = dict(m)
        if m.get("montant_estime_ttc") is not None:
            m["montant_estime_ttc"] = Decimal(m["montant_estime_ttc"])
        if m.get("date_limite_offres"):
            m["date_limite_offres"] = date.fromisoformat(str(m["date_limite_offres"]))
        session.merge(Market(fictif=True, **m))
    session.commit()
