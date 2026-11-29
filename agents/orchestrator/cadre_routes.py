"""Textes des routes ajoutées au checkpoint 2 (commission, échéances, pénalités, arrêt, PV), en fr / en / ar.

La réponse de secours (rédaction LLM refusée ou trop lente) est ce texte : elle doit être dans la langue de la question.
Tunisien -> arabe, arabizi -> français (même règle que `cadre.k`). Seuls des libellés fixes sont traduits ; les valeurs
(articles, durées, montants) viennent des outils et des règles.
"""

from agents.orchestrator.cadre import k

T = {
    "proc_simpl": {"fr": "Procédure simplifiée : ", "en": "Simplified procedure: ", "ar": "الإجراءات المبسطة: "},
    "proc_autres": {"fr": "Autres procédures : ", "en": "Other procedures: ", "ar": "الإجراءات الأخرى: "},
    "comm_conf": {"fr": "À confirmer : la commission compétente n'est pas paramétrée pour ce cas.",
                  "en": "To be confirmed: the competent committee is not configured for this case.",
                  "ar": "يتعين التأكيد: اللجنة المختصة غير محددة لهذه الحالة."},
    "proc_manque": {"fr": "procédure retenue par l'acheteur public (simplifiée ou autre)",
                    "en": "procedure chosen by the public buyer (simplified or other)",
                    "ar": "الإجراء الذي يختاره المشتري العمومي (مبسط أو غيره)"},
    "ech_tete": {"fr": "{tete}{n} délai(s) distinct(s) pour la phase « {phase} » :",
                 "en": "{tete}{n} separate deadline(s) for the « {phase} » phase:",
                 "ar": "{tete}{n} آجال منفصلة لمرحلة « {phase} »:"},
    "ech_marche": {"fr": "Marché {m} : ", "en": "Contract {m}: ", "ar": "الصفقة {m}: "},
    "ech_ligne": {"fr": "- {intitule} : {duree}, à compter de : {depart} (art. {art}).",
                  "en": "- {intitule}: {duree}, starting from: {depart} (art. {art}).",
                  "ar": "- {intitule}: {duree}، ابتداء من: {depart} (الفصل {art})."},
    "ech_entete": {"fr": "| Délai | Durée | Point de départ | Article |", "en": "| Deadline | Duration | Starting point | Article |",
                   "ar": "| الأجل | المدة | نقطة الانطلاق | الفصل |"},
    "jours": {"fr": "{d} jours (type à confirmer)", "en": "{d} days (type to be confirmed)", "ar": "{d} يوما (نوع الأيام يتعين تأكيده)"},
    "completude": {"fr": " (constat de complétude par une personne habilitée)",
                   "en": " (completeness confirmed by an authorised person)",
                   "ar": " (بعد معاينة اكتمال الملف من شخص مؤهل)"},
    "regle_interne": {"fr": "règle interne AFI", "en": "AFI internal rule", "ar": "قاعدة داخلية للوكالة"},
    "ech_aucun": {"fr": "À confirmer : aucun délai paramétré pour cette phase.",
                  "en": "To be confirmed: no deadline is configured for this phase.",
                  "ar": "يتعين التأكيد: لا يوجد أجل محدد لهذه المرحلة."},
    "pen": {"fr": "Pénalités provisoires{fictif} : {pen} DT pour {j} jour(s) de retard (brut {brut} DT, plafond {plaf} DT{atteint}). Projet à valider.",
            "en": "Provisional penalties{fictif}: {pen} TND for {j} day(s) of delay (gross {brut} TND, cap {plaf} TND{atteint}). Draft to be validated.",
            "ar": "غرامات تأخير وقتية{fictif}: {pen} دينار عن {j} يوم تأخير (المبلغ الخام {brut} دينار، السقف {plaf} دينار{atteint}). مشروع للمصادقة."},
    "pen_fictif": {"fr": " (marché FICTIF)", "en": " (FICTITIOUS contract)", "ar": " (صفقة وهمية FICTIF)"},
    "pen_atteint": {"fr": ", plafond atteint", "en": ", cap reached", "ar": "، تم بلوغ السقف"},
    "arret": {"fr": "Je n'en tiens pas compte pour l'instant : un arrêt ne modifie les délais et les pénalités qu'avec une pièce "
                    "datée et validée (ordre d'arrêt signé, puis ordre de reprise). Joignez-la : je recalculerai l'échéance "
                    "(outil apply_suspension, validation humaine).",
              "en": "I am not taking it into account yet: a stoppage only changes deadlines and penalties with a dated, "
                    "validated document (signed stop order, then resumption order). Attach it and I will recompute the "
                    "deadline (apply_suspension tool, human validation).",
              "ar": "لا أعتمده حاليا: لا يغير الإيقاف الآجال والغرامات إلا بوثيقة مؤرخة ومصادق عليها (إذن بالإيقاف ممضى ثم "
                    "إذن باستئناف الأشغال). أرفقها لأعيد احتساب الأجل (أداة apply_suspension، مع مصادقة بشرية)."},
    "arret_manque": {"fr": "ordre d'arrêt (ou de reprise) daté et validé par une personne habilitée",
                     "en": "stop (or resumption) order, dated and validated by an authorised person",
                     "ar": "إذن بالإيقاف (أو بالاستئناف) مؤرخ ومصادق عليه من شخص مؤهل"},
    "pv_tete": {"fr": "**{titre}** (Projet à valider, document n° {n})", "en": "**{titre}** (Draft to be validated, document no. {n})",
                "ar": "**{titre}** (مشروع للمصادقة، وثيقة عدد {n})"},
    "art_absent": {"fr": "Source insuffisante : article {n} non trouvé dans le décret n° 2014-1039 ; je ne cite pas d'autre texte.",
                   "en": "Insufficient source: article {n} not found in Decree No. 2014-1039; I do not cite another text.",
                   "ar": "مصدر غير كاف: الفصل {n} غير موجود في الأمر عدد 2014-1039، ولا أستشهد بنص آخر."},
    "d15": {"fr": "Non prévu par le décret : c'est une règle interne de l'AFI (délai D15), inactive tant que la note de la "
                  "Direction générale n'est pas fournie. Note de la Direction générale : non fournie.",
            "en": "Not set by the decree: it is an AFI internal rule (deadline D15), inactive until the Directorate General "
                  "note is provided. Directorate General note: not provided.",
            "ar": "غير منصوص عليه في الأمر: هي قاعدة داخلية للوكالة (الأجل D15)، غير مفعلة ما لم تقدَّم مذكرة الإدارة العامة. "
                  "مذكرة الإدارة العامة: غير مقدمة."},
    "d15_manque": {"fr": "non fourni : note de la Direction générale (référence et date)",
                   "en": "not provided: Directorate General note (reference and date)",
                   "ar": "غير مقدم: مذكرة الإدارة العامة (المرجع والتاريخ)"},
    "export": {"fr": "Brouillon n° {n} exporté en {fmt} (Projet à valider) : [télécharger]({lien})",
               "en": "Draft no. {n} exported as {fmt} (draft to be validated): [download]({lien})",
               "ar": "تم تصدير المسودة عدد {n} بصيغة {fmt} (مشروع للمصادقة): [تحميل]({lien})"},
    "kpi_tete": {"fr": "Indicateurs de pilotage de la Direction Générale au {d} (définitions à valider par la DG) :",
                 "en": "Directorate General steering indicators at {d} (definitions to be validated by the DG):",
                 "ar": "مؤشرات القيادة للإدارة العامة بتاريخ {d} (التعريفات تنتظر مصادقة الإدارة العامة):"},
    "kpi_entete": {"fr": "| Code | Indicateur | Valeur | Formule | Périmètre |",
                   "en": "| Code | Indicator | Value | Formula | Scope |",
                   "ar": "| الرمز | المؤشر | القيمة | طريقة الاحتساب | النطاق |"},
    "liste_marches": {"fr": "Références de {n} marché(s) que vous pouvez consulter, en {fmt} (données FICTIVES) : [télécharger]({lien})",
                      "en": "References of {n} contract(s) you are allowed to see, as {fmt} (FICTITIOUS data): [download]({lien})",
                      "ar": "مراجع {n} صفقة يمكنك الاطلاع عليها، بصيغة {fmt} (معطيات وهمية FICTIF): [تحميل]({lien})"},
    "a_valider": {"fr": "Procédure proposée selon l'art. 50 : à valider par l'AFI.",
                  "en": "Procedure proposed under art. 50: to be validated by AFI.",
                  "ar": "الإجراء المقترح حسب الفصل 50: يتعين أن تصادق عليه الوكالة."},
    "titre_eligibilite": {"fr": "Procédure (art. 50)", "en": "Procedure (art. 50)", "ar": "الإجراء (الفصل 50)"},
    "titre_delais": {"fr": "Délais", "en": "Deadlines", "ar": "الآجال"},
    "titre_commission": {"fr": "Commission", "en": "Committee", "ar": "اللجنة"},
    "composition": {"fr": "Composition :", "en": "Composition:", "ar": "التركيبة:"},
    "pv_signe": {"fr": "Brouillon à compléter et à signer par les membres de la commission ; l'agent ne signe pas.",
                 "en": "Draft to be completed and signed by the committee members; the agent does not sign.",
                 "ar": "مسودة يكملها ويمضيها أعضاء اللجنة؛ المساعد لا يمضي."},
}

# Dénominations des commissions et intitulés des délais (rules/*.yaml, en français) : traductions des libellés connus.
LIBELLES = {
    "Commission d'achats spécifique aux marchés à procédure simplifiée": {
        "en": "Specific purchasing committee for simplified-procedure contracts", "ar": "لجنة الشراءات الخاصة بالصفقات بالإجراءات المبسطة"},
    "Commission d'ouverture des offres": {"en": "Bid opening committee", "ar": "لجنة فتح العروض"},
    "Commission d'évaluation des offres": {"en": "Bid evaluation committee", "ar": "لجنة تقييم العروض"},
    "Commission de contrôle des marchés compétente": {"en": "Competent procurement control committee", "ar": "لجنة مراقبة الصفقات المختصة"},
    "Soumission du règlement définitif à la commission de contrôle compétente": {
        "en": "Submission of the final settlement to the competent control committee", "ar": "عرض الختم النهائي على لجنة المراقبة المختصة"},
    "Examen du règlement définitif par la commission de contrôle": {
        "en": "Review of the final settlement by the control committee", "ar": "دراسة الختم النهائي من قبل لجنة المراقبة"},
    "réception définitive": {"en": "final acceptance", "ar": "الاستلام النهائي"},
    "réception de toutes les pièces et éclaircissements requis": {
        "en": "receipt of all required documents and clarifications", "ar": "تسلم كل الوثائق والتوضيحات المطلوبة"},
    "reglement definitif": {"en": "final settlement", "ar": "الختم النهائي"},
    "ouverture": {"en": "bid opening", "ar": "فتح العروض"},
    "evaluation": {"en": "evaluation", "ar": "تقييم العروض"},
    "execution": {"en": "execution", "ar": "التنفيذ"},
}


PHASES = {
    "programmation": {"fr": "Programmation", "en": "Planning", "ar": "البرمجة"},
    "preparation": {"fr": "Préparation", "en": "Preparation", "ar": "الإعداد"},
    "publicite": {"fr": "Publicité", "en": "Advertising", "ar": "الإشهار"},
    "ouverture": {"fr": "Ouverture des offres", "en": "Bid opening", "ar": "فتح العروض"},
    "evaluation": {"fr": "Évaluation des offres", "en": "Bid evaluation", "ar": "تقييم العروض"},
    "controle": {"fr": "Contrôle", "en": "Review", "ar": "المراقبة"},
    "attribution": {"fr": "Attribution", "en": "Award", "ar": "الإسناد"},
    "execution": {"fr": "Exécution", "en": "Execution", "ar": "التنفيذ"},
    "reglement": {"fr": "Règlement", "en": "Settlement", "ar": "الخلاص"},
    "reglement_definitif": {"fr": "Règlement définitif", "en": "Final settlement", "ar": "الختم النهائي"},
}


def phase(code, lang: str) -> str:
    """Libellé lisible d'une phase (code inconnu : rendu tel quel, jamais inventé)."""
    return PHASES.get(str(code), {}).get(k(lang), str(code).replace("_", " ")) if code else "a_confirmer"


def montant(v, unite: str = "DT") -> str:
    """480000.000 -> « 480 000,000 DT » (3 décimales : millimes) ; valeur non numérique rendue telle quelle."""
    from decimal import Decimal, InvalidOperation

    try:
        d = Decimal(str(v)).quantize(Decimal("0.001"))
    except (InvalidOperation, ValueError):
        return str(v)
    ent, dec = f"{d:.3f}".split(".")
    signe = "-" if ent.startswith("-") else ""
    ent = ent.lstrip("-")
    groupes = []
    while ent:
        groupes.insert(0, ent[-3:])
        ent = ent[:-3]
    return f"{signe}{' '.join(groupes)},{dec}" + (f" {unite}" if unite else "")


def t(cle: str, lang: str, **kw) -> str:
    return T[cle][k(lang)].format(**kw)


def lib(texte: str, lang: str) -> str:
    """Libellé traduit s'il est connu, sinon le texte d'origine (jamais inventé)."""
    kl = k(lang)
    return texte if kl == "fr" else LIBELLES.get(texte, {}).get(kl, texte)
