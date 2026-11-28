"""Construction du registre d'outils du core."""

from security.guard import ToolRegistry


def build_registry() -> ToolRegistry:
    from tools.markets import tools as markets
    from tools.rules import tools as rules
    from tools.workflow import tools as workflow

    reg = ToolRegistry()
    for module in (markets, workflow, rules):
        module.register(reg)
    return reg
