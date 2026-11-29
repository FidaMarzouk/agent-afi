"""Sous-agent Direction Générale : vue consolidée, indicateurs, retards, risques, décisions attendues (lecture seule).

Traitements déterministes déplacés depuis l'orchestrateur (même logique, mêmes outils) + boucle LLM propre
(agents/base.py) limitée aux outils ci-dessous.
"""

import re
from decimal import Decimal

from agents.base import SousAgent
from agents.orchestrator import cadre
from agents.orchestrator.chat import ChatOut, _dt, _prefix, _src
from core.schemas import A_CONFIRMER, Element, Etiquette


class DirectionAgent(SousAgent):
    nom = "direction"
    mission = ("éclairer la Direction Générale : indicateurs définis et traçables, marchés critiques, retards et risques, "
               "décisions attendues, synthèses et exports. Lecture seule : séparer faits, alertes et recommandations.")
    delegation = ("Confier au sous-agent Direction Générale : tableau de bord, indicateurs, marchés critiques ou à risque, "
                  "décisions attendues, synthèse pour la DG.")
    outils = ("suivi_controle", "suivi_contractualisation", "compute_alerts", "report_error", "compute_kpi", "list_pending_decisions", "search_plan", "track_offers", "search_markets", "get_market", "list_deadlines", "rag_search",
              "draft_report", "generer_fichier", "lister_fichiers", "decrire_fichier", "calculer_tableau")

    def synthese(self, session, p, out: ChatOut, lang: str) -> None:
        out.intention, out.agent, out.etiquette = "pilotage", "direction", Etiquette.recommandation
        kl = cadre.k(lang)
        rm = self.call(session, p, out, "search_markets", {})
        rd = self.call(session, p, out, "list_deadlines", {"horizon_jours": 15})
        if rm.statut != "ok":
            out.reponse = rm.message
            return
        deadlines = rd.donnees if rd.statut == "ok" else {}
        rows = []
        for m in rm.donnees["marches"]:
            dep = sum(1 for x in deadlines.get("depassees", []) if x.get("marche_id") == m["id"])
            pro = sum(1 for x in deadlines.get("proches", []) if x.get("marche_id") == m["id"])
            pen = (m.get("contrat") or {}).get("penalites")
            score = dep * 3 + pro * 2 + (2 if m["phase"] == "execution" else 0) + (1 if pen and not pen.get("valide_par") else 0)
            rows.append((score, m, dep, pro))
        rows.sort(key=lambda r: -r[0])
        table = [cadre.tx("dg_table", lang), "|---|---|---|---|---|---|"]
        for score, m, dep, pro in rows[:5]:
            table.append(f"| {m['id']} | {m['phase']} | {m.get('montant_estime_ttc') or A_CONFIRMER} | {dep} | {pro} | {score} |")
        out.calculs.append({"titre": cadre.tx("dg_titre", lang), "etapes": [
            "indice = 3 × échéances dépassées + 2 × échéances proches + 2 si en exécution + 1 si clause de pénalités non validée"],
            "resultat": "classement décroissant"})
        tags = [Etiquette.interne, Etiquette.interne, Etiquette.recommandation]
        out.elements = [Element(texte=x.format(n=len(rows)), etiquette=tg) for x, tg in zip(cadre.TX["dg_elems"][kl], tags)]
        head = cadre.tx("dg", lang, id=rows[0][1]["id"], s=rows[0][0]) if rows else ""
        out.reponse = head + "\n\n" + "\n".join(table)
        out.avertissements += deadlines.get("avertissements", []) if deadlines else []

