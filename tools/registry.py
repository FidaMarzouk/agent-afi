"""Construction du registre d'outils du core."""

from security.guard import ToolRegistry


def build_registry() -> ToolRegistry:
    from tools.deadlines import tools as deadlines
    from tools.alerts import tools as alerts
    from tools.dashboard import tools as dashboard
    from tools.data import tools as data_exports
    from tools.execution import tools as execution
    from tools.documents import conversation
    from tools.documents import tools as documents
    from tools.legal import tools as legal
    from tools.markets import tools as markets
    from tools.offers import tools as offers
    from tools.suivi import tools as suivi
    from tools.rules import tools as rules
    from tools.workflow import tools as workflow

    reg = ToolRegistry()
    for module in (markets, workflow, rules, deadlines, legal, documents, conversation, data_exports, execution, dashboard, offers, alerts, suivi):
        module.register(reg)
    return reg
