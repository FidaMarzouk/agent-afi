"""Construction du registre d'outils du core."""

from security.guard import ToolRegistry


def build_registry() -> ToolRegistry:
    from tools.deadlines import tools as deadlines
    from tools.documents import tools as documents
    from tools.legal import tools as legal
    from tools.markets import tools as markets
    from tools.rules import tools as rules
    from tools.workflow import tools as workflow

    reg = ToolRegistry()
    for module in (markets, workflow, rules, deadlines, legal, documents):
        module.register(reg)
    return reg
