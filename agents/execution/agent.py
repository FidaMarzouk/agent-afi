"""Sous-agent Exécution : ordres de service, délais, avancement, décomptes, paiements (suivi), pénalités, avenants, réceptions, garanties.

Traitements déterministes déplacés depuis l'orchestrateur (même logique, mêmes outils) + boucle LLM propre
(agents/base.py) limitée aux outils ci-dessous.
"""

import re
from decimal import Decimal

from agents.base import SousAgent
from agents.orchestrator import cadre
from agents.orchestrator.chat import _PHASES, ChatOut, _dt, _prefix, _src
from core.schemas import A_CONFIRMER, MENTION_PROJET, Element, Etiquette, Source


class ExecutionAgent(SousAgent):
    nom = "execution"
    mission = ("suivre l'exécution : délais contractuels, prorogations et suspensions, avancement, pénalités selon la "
               "formule du marché, décomptes et délais de paiement (art. 101-103), avenants (art. 83-87), garanties "
               "(art. 105-111), règlement définitif (art. 104). Suivi seulement : jamais payer, restituer ni résilier.")
    delegation = ("Confier au sous-agent Exécution : avancement et retards, pénalités, décomptes et paiements, avenants, "
                  "garanties, réceptions, règlement définitif, délais d'exécution.")
    outils = ("suivi_contractualisation", "compute_alerts", "escalate_alert", "report_error", "compute_deadline", "list_deadlines", "apply_suspension", "compute_penalties", "track_payments",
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

    # ---------------- ajoutées par l'équipe (lots 0 à 6), déplacées depuis l'orchestrateur
    def penalites(self, session, p, out: ChatOut, msg: str, ctx: dict) -> None:
        """Pénalités provisoires par l'outil (formule du CCAP et clause AFI) ; N jours donnés -> achèvement simulé."""
        from datetime import date, timedelta

        mid = ctx["marche_id"]
        r = self.call(session, p, out, "compute_penalties", {"marche_id": mid})
        jours = re.search(r"(\d+)\s*(?:jours?|days?|يوم|أيام)", msg, re.I)
        d = r.donnees if isinstance(r.donnees, dict) else {}
        ech = (d.get("donnees") or {}).get("echeance_contractuelle")
        if r.statut == "ok" and jours and ech:  # hypothèse de l'utilisateur : achèvement N jours après l'échéance
            fin = date.fromisoformat(ech) + timedelta(days=int(jours.group(1)))
            out.outils.pop()
            r = self.call(session, p, out, "compute_penalties", {"marche_id": mid, "date_achevement": fin.isoformat()})
            d = r.donnees if isinstance(r.donnees, dict) else {}
        out.intention, out.agent, out.etiquette = "penalites", "execution", Etiquette.contractuelle
        if r.statut != "ok":
            out.reponse = f"Calcul impossible : {r.message}"
            return
        v = d.get("donnees") or {}
        fictif = " (marché FICTIF)" if "FICTIF" in mid.upper() else ""
        out.reponse = (f"Pénalités provisoires{fictif} : {v.get('penalites', A_CONFIRMER)} DT pour {v.get('jours_retard', A_CONFIRMER)} "
                       f"jour(s) de retard (brut {v.get('brut', A_CONFIRMER)} DT, plafond {v.get('plafond', A_CONFIRMER)} DT"
                       f"{', plafond atteint' if v.get('plafond_atteint') else ''}). {MENTION_PROJET}.")
        out.calculs += [{"etape": c} for c in d.get("calculs") or []]
        out.avertissements += d.get("avertissements") or []
        out.informations_manquantes += d.get("informations_manquantes") or []

    def echeances(self, session, p, out: ChatOut, low: str, ctx: dict, lang: str) -> None:
        """Délais d'une phase, lus dans le référentiel (rules/delais.yaml) : chaque délai séparé, rien d'inventé."""
        from tools.rules.tools import repo

        phase = next((ph for ph, rx in _PHASES if re.search(rx, low)), None)
        if phase is None and ctx["marche_id"]:
            r = self.call(session, p, out, "get_market", {"marche_id": ctx["marche_id"]})
            phase = ((r.donnees or {}).get("marche") or r.donnees or {}).get("phase") if r.statut == "ok" else None
        regle = repo().get("DELAIS")
        delais = [d for d in regle["delais"] if d.get("phase") == phase and d.get("actif", True) is not False]
        out.intention, out.agent, out.etiquette = "echeances", "execution", Etiquette.legale
        if not delais:
            out.reponse = "À confirmer : aucun délai paramétré pour cette phase."
            return
        u = {"jours_ouvrables": "jours ouvrables", "jours_calendaires": "jours calendaires"}
        tete = f"Marché {ctx['marche_id']} : " if ctx["marche_id"] else ""
        lignes = [f"{tete}{len(delais)} délai(s) distinct(s) pour la phase « {phase.replace('_', ' ')} » :"]
        tableau = ["| Délai | Durée | Point de départ | Article |", "|---|---|---|---|"]
        for d in delais:
            duree = f"{d['duree']} {u.get(d.get('unite'), 'jours (type à confirmer)')}" if isinstance(d.get("duree"), int) else A_CONFIRMER
            depart = d.get("declencheur", A_CONFIRMER) + (" (constat de complétude par une personne habilitée)" if d.get("exige_completude") else "")
            art = d.get("article") or "règle interne AFI"
            lignes.append(f"- {d['intitule']} : {duree}, à compter de : {depart} (art. {art}).")
            tableau.append(f"| {d['intitule']} | {duree} | {depart} | {art} |")
            if d.get("article"):
                src = Source(texte=regle["texte_reference"], article=str(d["article"]), version=str(regle["version_reference"]),
                             lien=regle["lien_reference"])
                if src not in out.sources:
                    out.sources.append(src)
        out.reponse = "\n".join(lignes[:1] + tableau) if ctx["detail"] else "\n".join(lignes)
        out.avertissements.append("Type de jours et règles de computation : a_confirmer (référentiel en attente de validation).")
