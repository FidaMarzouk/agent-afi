"""Construction du registre d'outils du core."""

from security.guard import ToolRegistry


def build_registry() -> ToolRegistry:
    from tools.markets import tools as markets
    from tools.workflow import tools as workflow

    reg = ToolRegistry()
    for module in (markets, workflow):
        module.register(reg)
    return reg
