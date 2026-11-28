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


@app.command()
def version() -> None:
    """Affiche la version."""
    console.print("agent-afi 0.1.0")


if __name__ == "__main__":
    app()
