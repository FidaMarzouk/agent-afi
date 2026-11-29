"""Sous-agent Direction Générale : vue consolidée, indicateurs, retards, risques, décisions attendues (lecture seule).

Traitements déterministes déplacés depuis l'orchestrateur (même logique, mêmes outils) + boucle LLM propre
(agents/base.py) limitée aux outils ci-dessous.
"""

import re
from decimal import Decimal

from agents.base import SousAgent
from agents.orchestrator import cadre
from agents.orchestrator import cadre_routes as cr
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

    def indicateurs(self, session, p, out: ChatOut, lang: str) -> None:
        """Indicateurs K01 à K10 (compute_kpi) : valeur, formule, périmètre ; définitions à valider par la DG."""
        out.intention, out.agent, out.etiquette = "indicateurs_dg", "direction", Etiquette.recommandation
        r = self.call(session, p, out, "compute_kpi", {})
        if r.statut != "ok":
            out.reponse = r.message
            return
        d = r.donnees
        lignes = [cr.t("kpi_tete", lang, d=d.get("date_calcul")), "", cr.t("kpi_entete", lang), "|---|---|---|---|---|"]
        for k in d.get("indicateurs") or []:
            lignes.append(f"| {k['code']} | {k['libelle']} | {_valeur_kpi(k, lang)} | {k['formule']} | {k['perimetre']} |")
            out.calculs.append({"titre": f"{k['code']} {k['libelle']}", "etapes": k.get("calcul") or [], "resultat": _valeur_kpi(k, lang)})
            out.avertissements += [w for w in k.get("avertissements") or [] if w not in out.avertissements]
        out.reponse = "\n".join(lignes)
        out.avertissements.append(d.get("statut_definitions") or "Définitions proposées : à valider par la DG.")
        out.avertissements += [w for w in d.get("avertissements") or [] if w not in out.avertissements]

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
            mt = cr.montant(m["montant_estime_ttc"], "") if m.get("montant_estime_ttc") else A_CONFIRMER
            table.append(f"| {m['id']} | {cr.phase(m['phase'], lang)} | {mt} | {dep} | {pro} | {score} |")
        out.calculs.append({"titre": cadre.tx("dg_titre", lang), "etapes": [
            "indice = 3 × échéances dépassées + 2 × échéances proches + 2 si en exécution + 1 si clause de pénalités non validée"],
            "resultat": "classement décroissant"})
        tags = [Etiquette.interne, Etiquette.interne, Etiquette.recommandation]
        out.elements = [Element(texte=x.format(n=len(rows)), etiquette=tg) for x, tg in zip(cadre.TX["dg_elems"][kl], tags)]
        head = cadre.tx("dg", lang, id=rows[0][1]["id"], s=rows[0][0]) if rows else ""
        out.reponse = head + "\n\n" + "\n".join(table)
        out.avertissements += deadlines.get("avertissements", []) if deadlines else []



def _valeur_kpi(k: dict, lang: str) -> str:
    """Valeur lisible : montants formatés, phases en clair, répartitions « Phase : valeur »."""
    v, unite = k.get("valeur"), k.get("unite") or ""
    argent = unite.startswith("DT") or unite == "kDT"

    def un(x):
        return cr.montant(x, unite.split()[0]) if argent and x is not None else ("a_confirmer" if x is None else str(x))

    if isinstance(v, dict):
        return " ; ".join(f"{cr.phase(ph, lang)} : {un(x)}" for ph, x in v.items()) or "0"
    return un(v) if argent else (f"{v} {unite}".strip() if v is not None else "a_confirmer")
