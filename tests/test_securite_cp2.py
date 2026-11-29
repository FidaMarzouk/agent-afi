"""CP2, lot 5 : contrôles de sécurité ajoutés pendant l'audit de la nuit du 29/11 (voir security/)."""

import re
from pathlib import Path

import yaml
from fastapi.testclient import TestClient

from apps.api.main import app
from core.config import ROOT_DIR


def test_ports_docker_lies_a_l_hote_local_seulement():
    """S : la base de démo écoutait sur 0.0.0.0:5432 (conteneur ancien) ; toute publication doit viser 127.0.0.1."""
    compose = yaml.safe_load((ROOT_DIR / "docker-compose.yml").read_text(encoding="utf-8"))
    ports = [p for svc in compose["services"].values() for p in svc.get("ports", [])]
    assert ports and all(str(p).startswith("127.0.0.1:") for p in ports), ports


def test_en_tete_permissions_policy():
    h = TestClient(app).get("/health").headers
    assert "microphone=(self)" in h["permissions-policy"] and "camera=()" in h["permissions-policy"]
    assert "frame-ancestors 'none'" in h["content-security-policy"] and h["x-content-type-options"] == "nosniff"


def test_aucun_secret_ni_donnee_interne_dans_le_depot():
    """Motifs de clés courants dans les fichiers suivis ; data/corpus/afi/ et modeles/ ignorés par git."""
    gi = (ROOT_DIR / ".gitignore").read_text(encoding="utf-8")
    assert "data/corpus/afi/" in gi and "modeles/" in gi and re.search(r"^\.env$", gi, re.M)
    motif = re.compile(r"sk-or-v1-[a-f0-9]{20,}|sk-ant-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{30,}|hf_[A-Za-z0-9]{30,}")
    for f in Path(ROOT_DIR).rglob("*"):
        if f.is_file() and f.suffix in {".py", ".md", ".yaml", ".yml", ".toml", ".js", ".html", ".json", ".example"} \
                and not any(x in f.parts for x in (".venv", "var", "node_modules", ".git", "modeles", "data")):
            assert not motif.search(f.read_text(encoding="utf-8", errors="ignore")), f


def test_base_jointe_en_ipv4():
    """Régression du 29/11 : avec la base liée à 127.0.0.1, « localhost » coûtait 60 s par connexion (::1 d'abord)."""
    from core.config import Settings

    assert "@127.0.0.1:" in Settings().database_url
    assert "@localhost:" not in (ROOT_DIR / ".env.example").read_text(encoding="utf-8")


def test_nouvelle_interface_sur_racine_et_ancienne_sur_v1():
    from apps.api.main import V2_INDEX

    c = TestClient(app)
    racine, v1 = c.get("/"), c.get("/v1")
    assert racine.status_code == v1.status_code == 200
    assert 'id="saisie"' in v1.text  # ancienne interface (secours)
    if V2_INDEX.exists():
        assert 'id="root"' in racine.text and "/v2/assets/" in racine.text
        assert c.get(racine.text.split('src="')[1].split('"')[0]).status_code == 200  # script du build servi
    assert "default-src 'self'" in racine.headers["content-security-policy"]
