"""Sous-agent Passation : programmation, besoin, procédure, dossier, publicité, ouverture, évaluation, contrôle, attribution, notification.

Traitements déterministes déplacés depuis l'orchestrateur (même logique, mêmes outils) + boucle LLM propre
(agents/base.py) limitée aux outils ci-dessous.
"""

import re
from decimal import Decimal

from agents.base import SousAgent
from agents.orchestrator import cadre
from agents.orchestrator import cadre_routes as cr
from agents.orchestrator.chat import _OPERATIONS, ChatOut, _dt, _prefix, _src
from core.schemas import A_CONFIRMER, MENTION_PROJET, Element, Etiquette


class PassationAgent(SousAgent):
    nom = "passation"
    mission = ("accompagner la passation : seuils et procédure (art. 50-51), commission compétente, quorum, contrôle du "
               "dossier, gel des critères, délais de passation, projets de PV et de rapports, suivi des marchés en "
               "préparation. Le choix de la procédure et l'attribution restent humains.")
    delegation = ("Confier au sous-agent Passation : seuils de la procédure simplifiée, procédure, commission, quorum, "
                  "dossier et cahier des charges, critères, délais de passation, PV d'ouverture, tableau comparatif et contrôles "
                  "arithmétiques des offres, offres anormalement basses, suivi des plis et éclaircissements, préparation d'un marché.")
    outils = ("suivi_controle", "suivi_contractualisation", "compute_alerts", "escalate_alert", "report_error", "rag_search", "get_article", "search_plan", "compare_offers", "track_offers", "classify_purchase", "check_threshold", "identify_commission", "check_quorum",
              "check_dossier", "check_criteria_freeze", "compute_deadline", "list_deadlines", "search_markets", "get_market",
              "extract_fields", "draft_minutes", "draft_report", "export_file", "generer_fichier", "request_validation",
              "lister_fichiers", "decrire_fichier", "chercher_dans_fichier", "calculer_tableau")

    def sources_juridiques(self, session, p, out: ChatOut, query: str) -> None:
        r = self.call(session, p, out, "rag_search", {"question": query})
        if r.statut == "ok":
            for ps in r.donnees.get("passages", [])[:3]:
                out.elements.append(Element(texte=re.sub(r"\s+", " ", ps["texte"])[:280], etiquette=ps["etiquette"],
                                            sources=[_src(ps)]))

    def seuils(self, session, p, out: ChatOut, msg: str, ctx: dict, lang: str) -> None:
        out.intention, out.agent, out.etiquette = "procedure_seuils", "passation", Etiquette.legale
        kl = cadre.k(lang)
        if not ctx["nature"]:
            out.informations_manquantes.append(cadre.tx("nature_manque", lang))
            out.reponse = cadre.MANQUE.get(lang, cadre.MANQUE["fr"])
            return
        if re.search(r"hors[ -]taxes?|\bH\.?T\.?(?:VA)?\b|excl(?:uding)? tax", msg, re.I) and not re.search(r"\bTTC\b", msg):
            # Les seuils de l'art. 50 sont en TTC : l'agent ne convertit jamais lui-même (taux de TVA non fourni).
            out.informations_manquantes.append("montant TTC (les seuils de l'article 50 sont exprimés TTC ; "
                                               "l'agent ne convertit pas un montant hors taxes)")
            out.reponse = cadre.MANQUE.get(lang, cadre.MANQUE["fr"])
            return
        secteurs = [ctx["secteur"]] if ctx["secteur"] else ["autre", "tic"]
        res: list[tuple[str, str, dict]] = []
        for sect in secteurs:
            r = self.call(session, p, out, "check_threshold", {"nature": ctx["nature"], "secteur": sect, "montant": str(ctx["montant"]), "base_montant": "TTC"})
            if r.statut != "ok":
                out.avertissements.append(f"check_threshold : {r.message}")
                continue
            d = r.donnees
            titre = cadre.SECTEUR[kl].get(sect, sect) + (cadre.tx("hyp", lang) if not ctx["secteur"] else "")
            out.calculs.append({"titre": titre, "etapes": d.get("calculs", []), "resultat": d.get("resultat")})
            res.append((sect, d.get("resultat"), d.get("donnees") or {}))
            for a in d.get("avertissements", []):
                if a not in out.avertissements:
                    out.avertissements.append(a)
            for m in d.get("informations_manquantes", []):
                if m not in out.informations_manquantes:
                    out.informations_manquantes.append(m)
        if not ctx["secteur"]:
            out.informations_manquantes.append("secteur de l'achat (TIC ou autre) : les deux hypothèses sont présentées")
        self.sources_juridiques(session, p, out, "procédure simplifiée seuils article 50 article 51")
        m = _dt(ctx["montant"])
        nat = cadre.NATURE[kl].get(ctx["nature"], ctx["nature"])
        codes = {r for _, r, _ in res}
        if len(codes) == 1 and res:
            code, f = res[0][1], res[0][2]
            tous = cadre.tx("tous", lang) if len(res) > 1 else ""
            key = {"compatible": "seuil_oui", "hors_fourchette": "seuil_non"}.get(code, "seuil_conf")
            out.reponse = cadre.tx(key, lang, m=m, nat=nat, mn=_dt(f.get("min_ttc")), mx=_dt(f.get("max_ttc")), tous=tous)
        else:
            liste = " ; ".join(f"{cadre.SECTEUR[kl].get(s_, s_)} : {cadre.TX['res'][kl].get(r_, r_)}" for s_, r_, _ in res)
            out.reponse = cadre.tx("seuil_dep", lang, liste=liste)
        out.reponse = _prefix(lang) + out.reponse

    def preparation(self, session, p, out: ChatOut, ctx: dict, lang: str) -> None:
        out.intention, out.agent, out.etiquette = "preparation_marche", "passation", Etiquette.interne
        out.informations_manquantes = list(cadre.TX["incomplet"][cadre.k(lang)])
        out.reponse = cadre.MANQUE.get(lang, cadre.MANQUE["fr"])  # la liste est dans le bloc « informations manquantes »
        out.avertissements.append("Arrêter le besoin et choisir la procédure sont des décisions humaines (N3).")

    def prochaines_etapes(self, session, p, out: ChatOut, marche_id: str) -> None:
        out.intention, out.agent, out.etiquette = "suivi_marche", "passation", Etiquette.interne
        rm = self.call(session, p, out, "get_market", {"marche_id": marche_id})
        if rm.statut != "ok":
            out.reponse = rm.message
            return
        m = rm.donnees["marche"]
        rd = self.call(session, p, out, "list_deadlines", {"marche_id": marche_id, "horizon_jours": 30})
        d = rd.donnees if rd.statut == "ok" else {}
        ech = [f"- {x.get('code', '')} {x.get('libelle', '')} : {x.get('echeance', A_CONFIRMER)}"
               for k in ("depassees", "proches", "autres") for x in d.get(k, [])]
        out.reponse = (f"**{m['id']}** ({m['objet']}) : phase actuelle **{m['phase']}**, procédure "
                       f"{m.get('procedure') or A_CONFIRMER + ' (choix de l acheteur public)'}.\n\n"
                       "Échéances calculées :\n" + ("\n".join(ech) if ech else "- aucune échéance calculée pour ce marché"))
        if not m.get("procedure"):
            out.informations_manquantes.append("procédure retenue par l'acheteur public")

    def fiche_marche(self, session, p, out: ChatOut, marche_id: str) -> None:
        out.intention, out.agent, out.etiquette = "consultation_marche", "passation", Etiquette.interne
        r = self.call(session, p, out, "get_market", {"marche_id": marche_id})
        if r.statut != "ok":
            out.reponse = r.message
            return
        m = r.donnees["marche"]
        out.reponse = "\n".join([f"**{m['id']}**", "", "| Champ | Valeur |", "|---|---|"]
                                + [f"| {k} | {_lisible(k, v)} |" for k, v in m.items()
                                   if k in ("objet", "nature", "secteur", "montant_estime_ttc", "procedure", "phase",
                                            "direction", "date_limite_offres")])


    # ---------------- analyse des offres (cahier des charges § VIII) : le code compare, la commission évalue
    def _absorber(self, out: ChatOut, d: dict, titre: str) -> None:
        if d.get("calculs"):
            out.calculs.append({"titre": titre, "etapes": d["calculs"], "resultat": d.get("resultat")})
        for k in ("avertissements", "informations_manquantes"):
            for x in d.get(k, []):
                if x not in getattr(out, k):
                    getattr(out, k).append(x)

    def comparaison_offres(self, session, p, out: ChatOut, ctx: dict, lang: str) -> None:
        out.intention, out.agent, out.etiquette = "comparaison_offres", "passation", Etiquette.interne
        params: dict = {"marche_id": ctx["marche_id"]} if ctx.get("marche_id") else {}
        tableaux = [f for f in ctx.get("fichiers_joints", []) if f["format"] in ("xlsx", "xls", "ods", "csv")]
        if tableaux and not params:
            params["fichier_id"] = tableaux[-1]["fichier_id"]
        if not params:
            out.informations_manquantes.append("marché concerné (ex. M-FICTIF-2026-002) ou tableau des offres joint")
            out.reponse = "Indiquez le marché ou joignez le tableau des offres (Excel / CSV) pour préparer la comparaison."
            return
        r = self.call(session, p, out, "compare_offers", params)
        if r.statut != "ok":
            out.reponse = r.message
            return
        d = r.donnees
        self._absorber(out, d, "Contrôles arithmétiques des offres")
        offres = d["donnees"]["offres"]
        tab = ["| Ordre | Soumissionnaire | Montant écrit (DT) | Montant recalculé (DT) | Écart estimation | Signalements |",
               "|---|---|---|---|---|---|"]
        for o in sorted(offres, key=lambda x: (x["ordre_financier"] is None, x["ordre_financier"] or 0)):
            tab.append(f"| {o['ordre_financier'] or '—'} | {o['soumissionnaire']} | {o['montant_lu'] or A_CONFIRMER} | "
                       f"{o['montant_recalcule']} | {o['ecart_estimation_pct']} % | "
                       f"{' ; '.join(o['signalements'] + o['erreurs_calcul']) or 'aucun'} |")
        out.reponse = f"{d['resultat']}\n\n" + "\n".join(tab) + \
            "\n\nOrdre croissant des montants corrigés proposés (art. 63) : la commission arrête la correction, " \
            "le classement et la proposition."

    def suivi_offres(self, session, p, out: ChatOut, ctx: dict, lang: str) -> None:
        out.intention, out.agent, out.etiquette = "suivi_offres", "passation", Etiquette.interne
        if not ctx.get("marche_id"):
            out.informations_manquantes.append("marché concerné")
            out.reponse = "Indiquez le marché (ex. M-FICTIF-2026-002) pour suivre ses plis et éclaircissements."
            return
        r = self.call(session, p, out, "track_offers", {"marche_id": ctx["marche_id"]})
        if r.statut != "ok":
            out.reponse = r.message
            return
        d = r.donnees
        self._absorber(out, d, "Suivi des plis")
        dd = d["donnees"]
        lignes = ["| Pli | Dépôt | Dans les délais |", "|---|---|---|"]
        lignes += [f"| {x['soumissionnaire']} | {x['date_depot']} | {'oui' if x['dans_les_delais'] is True else 'NON' if x['dans_les_delais'] is False else A_CONFIRMER} |"
                   for x in dd["plis"]]
        dem = ["| Demande | Candidat | Objet | Statut |", "|---|---|---|---|"]
        dem += [f"| {x.get('id')} ({x.get('date_demande')}) | {x.get('candidat') or '—'} | {x.get('objet', '')} | "
                f"{'répondue le ' + x['date_reponse'] if x['date_reponse'] else 'en attente'} |" for x in dd["demandes"]]
        out.reponse = d["resultat"] + "\n\n" + "\n".join(lignes) + ("\n\n" + "\n".join(dem) if dd["demandes"] else "")

    # ---------------- ajoutées par l'équipe (lots 0 à 6), déplacées depuis l'orchestrateur
    def pv(self, session, p, out: ChatOut, marche_id: str, lang: str = "fr") -> None:
        """Projet de PV d'ouverture (outil draft_minutes) : brouillon marqué « Projet à valider », jamais signé."""
        r = self.call(session, p, out, "draft_minutes", {"marche_id": marche_id})
        out.intention, out.agent, out.etiquette = "brouillon_pv", "passation", Etiquette.interne
        if r.statut != "ok":
            out.reponse = f"{cadre.tr('Calcul impossible', lang)} : {r.message}"
            return
        doc = (r.donnees or {}).get("document") or {}
        lignes = [cr.t("pv_tete", lang, titre=doc.get("titre", "PV"), n=(r.donnees or {}).get("document_id"))]
        for s in doc.get("sections") or []:
            contenu = ((s.get("paragraphes") or [None])[0]) if isinstance(s, dict) else None
            lignes.append(f"- {s.get('titre', '') if isinstance(s, dict) else s}" + (f" : {contenu}" if isinstance(contenu, str) and len(contenu) < 160 else ""))
        out.reponse = "\n".join(lignes)  # le contenu du brouillon reste dans la langue du modèle de PV
        out.avertissements += doc.get("avertissements") or []
        out.avertissements.append(cr.t("pv_signe", lang))


    def commission(self, session, p, out: ChatOut, low: str, lang: str) -> None:
        """Commission compétente : règle paramétrée (identify_commission), jamais devinée par la recherche."""
        operation = next((op for op, rx in _OPERATIONS if re.search(rx, low)), "ouverture")
        procedure = "simplifiee" if re.search(r"simplifi|مبسط|مبسّط", low) else \
            "autre" if re.search(r"appel d.offres|طلب عروض|tender", low) else None
        out.intention, out.agent, out.etiquette = "commission", "passation", Etiquette.legale
        lignes = []
        for proc in ([procedure] if procedure else ["simplifiee", "autre"]):  # procédure = choix humain : les deux cas
            r = self.call(session, p, out, "identify_commission", {"procedure": proc, "operation": operation})
            d = r.donnees if isinstance(r.donnees, dict) else {}
            info = d.get("donnees") or {}
            out.avertissements += [w for w in d.get("avertissements") or [] if w not in out.avertissements]
            if info.get("denomination"):
                art = (d.get("sources") or [{}])[0].get("article", A_CONFIRMER)
                cas = "" if procedure else cr.t("proc_simpl" if proc == "simplifiee" else "proc_autres", lang)
                compo = f" {cr.t('composition', lang)} {info['composition']}." if info.get("composition") and \
                    re.search(r"\bqui\b|شكون|chkoun|composition|membres|يحضر|who\b|attend", low) else ""
                lignes.append(f"{cas}{cr.lib(info['denomination'], lang)} (art. {art}).{compo}")
            else:
                out.informations_manquantes += d.get("informations_manquantes") or []
        out.reponse = " ".join(lignes) or cr.t("comm_conf", lang)
        if not procedure and lignes:
            out.informations_manquantes.append(cr.t("proc_manque", lang))


    # ---------------- BF10 / BF11 : suivi des étapes humaines, rapprochées aux pièces
    def suivi_etapes(self, session, p, out: ChatOut, ctx: dict, outil: str) -> None:
        out.intention, out.agent, out.etiquette = outil, "passation", Etiquette.interne
        r = self.call(session, p, out, outil, {"marche_id": ctx["marche_id"]})
        if r.statut != "ok":
            out.reponse = r.message
            return
        d = r.donnees
        self._absorber(out, d, "Suivi")
        dd = d["donnees"]
        if "etapes" in dd:
            t = ["| Étape | Faite | Date | Pièce |", "|---|---|---|---|"]
            t += [f"| {e['libelle']} | {'oui' if e['faite'] else 'NON'} | {e['date'] or '—'} | {e['piece'] or '—'} |" for e in dd["etapes"]]
        else:
            t = ["| Date | Étape | Pièce | Détail |", "|---|---|---|---|"]
            t += [f"| {e.get('date')} | {e['type'].replace('_', ' ')} | {e.get('piece') or '⚠️ absente'} | "
                  f"{e.get('manque') or e.get('objet') or e.get('sens') or e.get('commission') or ''} |" for e in dd["chronologie"]]
            if dd.get("echeance_avis"):
                t.append(f"\nAvis attendu au plus tard le **{dd['echeance_avis']}** (art. 72).")
        out.reponse = d["resultat"] + "\n\n" + "\n".join(t)


def _lisible(champ: str, v) -> str:
    """Fiche marché : phase en clair, montant formaté (480 000,000 DT)."""
    if v is None:
        return A_CONFIRMER
    if champ == "phase":
        return cr.phase(v, "fr")
    if champ.startswith("montant"):
        return cr.montant(v)
    return str(v)
