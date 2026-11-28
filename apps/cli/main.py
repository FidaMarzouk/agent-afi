"""CLI de démonstration. Étape 1 : affichage de la configuration."""

import typer
from rich.console import Console
from rich.table import Table

from core.config import get_settings

app = typer.Typer(help="Agent IA AFI : démonstration en terminal (données fictives).", no_args_is_help=True)
console = Console()


@app.command()
def info() -> None:
    """Affiche la configuration active (sans la clé)."""
    table = Table(title="Configuration Agent AFI")
    table.add_column("Paramètre")
    table.add_column("Valeur")
    for k, v in get_settings().public_view().items():
        table.add_row(k, str(v))
    console.print(table)


@app.command("init-db")
def init_db_cmd() -> None:
    """Crée les tables et charge les données FICTIVES (utilisateurs, marchés)."""
    from core.db import init_db, make_engine, make_session_factory
    from core.fixtures import load_fixtures

    engine = make_engine(get_settings().database_url)
    init_db(engine)
    with make_session_factory(engine)() as s:
        load_fixtures(s)
    console.print("Base initialisée avec les données FICTIVES.")


@app.command()
def ingest(complet: bool = typer.Option(True, help="Inclure la collecte HAICOP (manifest_collecte.yaml)")) -> None:
    """Indexe le référentiel documentaire (data/corpus/manifest.yaml, et la collecte par défaut)."""
    from core.db import make_engine, make_session_factory
    from rag.ingest import MANIFESTE_COLLECTE, MANIFESTE_PRINCIPAL, ingest_corpus

    noms = (MANIFESTE_PRINCIPAL, MANIFESTE_COLLECTE) if complet else (MANIFESTE_PRINCIPAL,)
    with make_session_factory(make_engine(get_settings().database_url))() as s:
        stats = ingest_corpus(s, manifestes=noms)
    console.print(f"Indexé : {stats['documents']} documents, {stats['passages']} passages.")


@app.command()
def version() -> None:
    """Affiche la version."""
    console.print("agent-afi 0.1.0")


if __name__ == "__main__":
    app()
