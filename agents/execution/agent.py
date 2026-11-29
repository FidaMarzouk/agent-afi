"""Sous-agent Exécution : ordres de service, délais, avancement, décomptes, paiements (suivi), pénalités, avenants, réceptions, garanties.

Traitements déterministes déplacés depuis l'orchestrateur (même logique, mêmes outils) + boucle LLM propre
(agents/base.py) limitée aux outils ci-dessous.
"""

import re
from decimal import Decimal

from agents.base import SousAgent
from agents.orchestrator import cadre
from agents.orchestrator.chat import ChatOut, _dt, _prefix, _src
from core.schemas import A_CONFIRMER, Element, Etiquette


class ExecutionAgent(SousAgent):
    nom = "execution"
    mission = ("suivre l'exécution : délais contractuels, prorogations et suspensions, avancement, pénalités selon la "
               "formule du marché, décomptes et délais de paiement (art. 101-103), avenants (art. 83-87), garanties "
               "(art. 105-111), règlement définitif (art. 104). Suivi seulement : jamais payer, restituer ni résilier.")
    delegation = ("Confier au sous-agent Exécution : avancement et retards, pénalités, décomptes et paiements, avenants, "
                  "garanties, réceptions, règlement définitif, délais d'exécution.")
    outils = ("compute_alerts", "escalate_alert", "report_error", "compute_deadline", "list_deadlines", "apply_suspension", "compute_penalties", "track_payments",
              "suivi_delais_decomptes", "check_amendment", "check_guarantee", "identify_commission", "get_market",
              "search_markets", "rag_search", "get_article", "draft_report", "generer_fichier", "request_validation",
              "lister_fichiers", "decrire_fichier", "chercher_dans_fichier", "calculer_tableau")

    def analyse_avancement(self, session, p, out: ChatOut, ctx: dict, lang: str, realise: Decimal, ecoule: Decimal) -> None:
        out.intention, out.agent, out.etiquette = "analyse_execution", "execution", Etiquette.interne
        kl = cadre.k(lang)
        ecart = ecoule - realise
        indice = (realise / ecoule).quantize(Decimal("0.01")) if ecoule else None
        projete = (Decimal(100) * ecoule / realise).quantize(Decimal("0.1")) if realise else None
        out.calculs.append({"titre": cadre.tx("exec_titre", lang), "etapes": [
            f"Avancement physique réalisé : {realise} %",
            f"Délai contractuel écoulé : {ecoule} %",
            f"Écart = {ecoule} − {realise} = {ecart} points",
            f"Indice de performance = {realise} / {ecoule} = {indice}",
            f"Durée projetée à rythme constant = 100 × {ecoule} / {realise} = {projete} % du délai contractuel",
        ], "resultat": f"{ecart} points ; {projete} %"})
        tags = [Etiquette.interne, Etiquette.interne, Etiquette.recommandation, Etiquette.recommandation]
        out.elements = [Element(texte=x.format(e=ecart, p=projete), etiquette=tg)
                        for x, tg in zip(cadre.TX["exec_elems"][kl], tags)]
        if ctx["marche_id"]:
            self.call(session, p, out, "get_market", {"marche_id": ctx["marche_id"]})
        else:
            out.informations_manquantes += ["référence du marché concerné",
                                            "date de l'ordre de service de commencement et délai contractuel",
                                            "taux de pénalité par jour fixé au marché et plafond"]
        out.reponse = cadre.tx("exec" if ecart > 0 else "exec_ok", lang, e=ecart, r=realise, d=ecoule, p=projete)
        if ctx["detail"]:
            out.reponse += "\n\n" + cadre.tx("exec_table", lang, e=ecart, r=realise, d=ecoule, p=projete, i=indice)
        out.avertissements.append("Projection linéaire indicative : elle ne tient pas compte des suspensions de délai.")

