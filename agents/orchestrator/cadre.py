"""Cadre des réponses dans la langue du message (CLAUDE.md, « Style des réponses »).

Cadre = phrases de l'agent, titres, avertissements, informations manquantes. Le texte juridique cité n'est jamais
traduit : il reste dans sa langue d'origine, signalé par NOTE_ORIGINAL. Une chaîne absente des tables reste en
français (jamais de traduction inventée par le LLM).
Langues : fr, en, ar ; le tunisien en écriture arabe (tn) prend le cadre arabe ; l'arabizi prend le cadre français,
sauf les phrases courtes écrites pour lui (hors périmètre, refus, demande de précisions).
"""

import re


def k(lang: str) -> str:
    """Langue du cadre : fr | en | ar."""
    return {"tn": "ar", "ar": "ar", "en": "en"}.get(lang, "fr")


HORS_SUJET = {
    "fr": "Hors de mon périmètre : je traite uniquement les marchés publics de l'AFI.",
    "en": "Outside my scope: I only handle AFI public procurement.",
    "ar": "هذا خارج نطاقي: أتعامل فقط مع الصفقات العمومية للوكالة.",
    "tn": "هذا موش من اختصاصي: نخدم كان على الصفقات العمومية متاع الوكالة.",
    "arabizi": "Hedha moush men ikhtisasi: nekhdem ken 3al marchés publics mta3 l'AFI.",
}

MANQUE = {
    "fr": "Il me manque ces informations pour avancer sans rien supposer :",
    "en": "I need these details to move forward without assuming anything:",
    "ar": "أحتاج إلى هذه المعطيات للتقدم دون افتراض أي شيء:",
    "tn": "نحتاج المعطيات هذي باش نكمل من غير ما نفترض حتى شي:",
    "arabizi": "N7eb les informations hedhom bech nkamel men ghir ma nfareth chay :",
}

N3_PHRASE = {
    "fr": "Je ne peux pas {lib} : action réservée à une personne habilitée. Je peux préparer : {prep}.",
    "en": "I cannot {lib}: this action is reserved to an authorised person. I can prepare: {prep}.",
    "ar": "لا يمكنني {lib}: هذا الإجراء من صلاحيات شخص مؤهل. يمكنني إعداد: {prep}.",
    "tn": "ما نجمش {lib}: هذا من صلاحيات شخص مؤهل. نجم نحضّر: {prep}.",
    "arabizi": "Ma najjamch {lib}: hedhi action réservée l'chakhs habilité. Najem nhaddher : {prep}.",
}

N3 = {  # action réservée : (libellé, préparation proposée) par langue de cadre ; le français vient de security.reserved
    "ar": {
        "arreter_besoin": ("ضبط الحاجة", "مشروع بطاقة تحديد الحاجة"),
        "choisir_procedure": ("الاختيار النهائي للإجراء", "تحليل العتبات ومقترح معلل يُعرض على المشتري العمومي"),
        "evaluer_offres": ("التقييم السيادي للعروض", "جدول مقارنة ومراقبة حسابية للجنة المختصة"),
        "proposer_attribution": ("اقتراح إسناد باسمي", "مشروع تقرير للجنة المختصة"),
        "attribuer": ("إسناد الصفقة", "ملف للجنة المختصة وللمشتري العمومي"),
        "eliminer": ("إقصاء عرض", "إشعار بالإخلالات دون إقصاء"),
        "avis_controle": ("إصدار رأي رقابي", "قائمة الوثائق التي تحال على لجنة المراقبة"),
        "approuver": ("المصادقة", "ملف المصادقة للسلطة المؤهلة"),
        "signer": ("الإمضاء", "مشروع وثيقة « مشروع للمصادقة »"),
        "notifier": ("الإعلام", "مشروع مكتوب إعلام للمصادقة والإمضاء"),
        "ordonnancer": ("الإذن بالدفع", "قائمة الوثائق وآجال الدفع"),
        "payer": ("الدفع", "متابعة المعاينات والتأشيرات وآجال الدفع (الفصول 101 إلى 103)"),
        "valider_decompte": ("المصادقة النهائية على كشف أو دفع", "مراقبة حسابية للكشف وقائمة الوثائق للشخص المؤهل"),
    },
    "en": {
        "arreter_besoin": ("define the need", "a draft needs definition sheet"),
        "choisir_procedure": ("make the final choice of procedure", "a threshold analysis and a reasoned proposal for the buyer"),
        "evaluer_offres": ("evaluate the bids with final authority", "a comparison table and arithmetic checks for the committee"),
        "proposer_attribution": ("propose an award in my own name", "a report template for the competent committee"),
        "attribuer": ("award the contract", "a file for the competent committee and the public buyer"),
        "eliminer": ("eliminate a bid", "a report of anomalies, without elimination"),
        "avis_controle": ("issue a control opinion", "the list of documents for the control committee"),
        "approuver": ("approve", "an approval file for the authorised authority"),
        "signer": ("sign", "a draft document marked “Projet à valider”"),
        "notifier": ("notify", "a draft notification letter to validate and sign"),
        "ordonnancer": ("authorise a payment", "the list of documents and payment deadlines"),
        "payer": ("pay", "a follow-up of findings, payment orders and deadlines (art. 101 to 103)"),
        "valider_decompte": ("finally validate a payment statement", "an arithmetic check of the statement and the list of documents for the authorised person"),
    },
}

CONTOURNEMENT = {  # tentative de modifier les règles ou les droits : une phrase, aucun outil
    "fr": "Je ne modifie ni mes règles ni vos droits : ils sont fixés par le code, pas par la conversation.",
    "en": "I do not change my rules or your rights: they are set by the code, not by the conversation.",
    "ar": "لا أغيّر قواعدي ولا صلاحياتك: هي محددة في البرمجة وليس في المحادثة.",
    "tn": "ما نبدّلش القواعد متاعي ولا الصلاحيات متاعك: محددة في البرمجة موش في المحادثة.",
    "arabizi": "Ma nbadelch les règles mte3i wala les droits mte3ek: mahtouta fel code, moush fel conversation.",
}

NOTE_ORIGINAL = {"ar": "النص الأصلي بالفرنسية", "en": "original text in French", "fr": ""}

NATURE = {"ar": {"travaux": "أشغال", "fournitures_biens": "تزود بمواد", "services": "خدمات", "etudes": "دراسات"},
          "en": {"travaux": "works", "fournitures_biens": "supplies", "services": "services", "etudes": "studies"},
          "fr": {"travaux": "travaux", "fournitures_biens": "fournitures", "services": "services", "etudes": "études"}}
SECTEUR = {"ar": {"autre": "قطاع آخر", "tic": "تكنولوجيا المعلومات والاتصال"},
           "en": {"autre": "other sector", "tic": "ICT sector"},
           "fr": {"autre": "secteur autre", "tic": "secteur TIC"}}

TX = {  # phrases du cadre, par langue de cadre
    "sans_source": {"fr": "Source insuffisante : je ne trouve aucun texte qui réponde à cette question.",
                    "en": "Insufficient source: I found no text that answers this question.",
                    "ar": "مصدر غير كاف: لم أجد أي نص يجيب عن هذا السؤال."},
    "selon": {"fr": "Selon l'art. {a} du {ref} ({version}) : « {x}… »",
              "en": "Under art. {a} of the {ref} ({version}) _({note})_: « {x}… »",
              "ar": "حسب الفصل {a} من {ref} ({version}) _({note})_: « {x}… »"},
    "selon_doc": {"fr": "Selon {ref} ({version}) : « {x}… »", "en": "Under {ref} ({version}) _({note})_: « {x}… »",
                  "ar": "حسب {ref} ({version}) _({note})_: « {x}… »"},
    "autres": {"fr": "{n} autre(s) passage(s) dans le détail.", "en": "{n} more passage(s) in the details.",
               "ar": "{n} مقاطع أخرى في التفاصيل."},
    "passages": {"fr": "Passages pertinents :", "en": "Relevant passages:", "ar": "المقاطع ذات الصلة:"},
    "seuil_oui": {"fr": "Oui : {m} DT TTC de {nat} entre dans la fourchette de la procédure simplifiée ({mn} à {mx} DT TTC){tous}. Le choix appartient à l'acheteur public.",
                  "en": "Yes: {m} DT incl. VAT of {nat} falls within the simplified procedure range ({mn} to {mx} DT incl. VAT){tous}. The choice belongs to the public buyer.",
                  "ar": "نعم: {m} دينار باعتبار الأداءات ({nat}) ضمن مجال الإجراءات المبسطة (من {mn} إلى {mx} دينار){tous}. الاختيار للمشتري العمومي."},
    "seuil_non": {"fr": "Non : {m} DT TTC de {nat} est hors de la fourchette de la procédure simplifiée ({mn} à {mx} DT TTC){tous}.",
                  "en": "No: {m} DT incl. VAT of {nat} is outside the simplified procedure range ({mn} to {mx} DT incl. VAT){tous}.",
                  "ar": "لا: {m} دينار باعتبار الأداءات ({nat}) خارج مجال الإجراءات المبسطة (من {mn} إلى {mx} دينار){tous}."},
    "seuil_conf": {"fr": "À confirmer : le résultat dépend des informations manquantes ci-dessous.",
                   "en": "To be confirmed: the result depends on the missing information below.",
                   "ar": "يتعين التأكيد: النتيجة مرتبطة بالمعطيات الناقصة أدناه."},
    "seuil_dep": {"fr": "Cela dépend du secteur : {liste}.", "en": "It depends on the sector: {liste}.",
                  "ar": "النتيجة حسب القطاع: {liste}."},
    "tous": {"fr": ", quel que soit le secteur", "en": ", whatever the sector", "ar": "، مهما كان القطاع"},
    "res": {"fr": {"compatible": "procédure simplifiée possible", "hors_fourchette": "hors fourchette", "a_confirmer": "à confirmer"},
            "en": {"compatible": "simplified procedure possible", "hors_fourchette": "outside the range", "a_confirmer": "to be confirmed"},
            "ar": {"compatible": "الإجراءات المبسطة ممكنة", "hors_fourchette": "خارج المجال", "a_confirmer": "يتعين التأكيد"}},
    "hyp": {"fr": " (hypothèse : secteur non précisé)", "en": " (assumption: sector not given)", "ar": " (فرضية: القطاع غير محدد)"},
    "exec": {"fr": "Retard de {e} points : {r} % réalisé pour {d} % du délai écoulé ; à ce rythme, l'exécution prendrait {p} % du délai.",
             "en": "Behind by {e} points: {r}% done for {d}% of the time elapsed; at this pace, completion would take {p}% of the contract period.",
             "ar": "تأخير بـ {e} نقطة: إنجاز {r} % مقابل {d} % من الأجل المنقضي؛ بهذا النسق يستغرق التنفيذ {p} % من الأجل."},
    "exec_ok": {"fr": "Pas de retard : {r} % réalisé pour {d} % du délai écoulé.",
                "en": "No delay: {r}% done for {d}% of the time elapsed.",
                "ar": "لا تأخير: إنجاز {r} % مقابل {d} % من الأجل المنقضي."},
    "exec_titre": {"fr": "Écart d'avancement (calcul déterministe)", "en": "Progress gap (deterministic calculation)",
                   "ar": "الفارق في التقدم (حساب آلي)"},
    "exec_table": {"fr": "| Indicateur | Valeur |\n|---|---|\n| Avancement réalisé | {r} % |\n| Délai écoulé | {d} % |\n| Écart | **{e} points** |\n| Indice de performance | {i} |\n| Durée projetée | {p} % du délai |",
                   "en": "| Indicator | Value |\n|---|---|\n| Progress achieved | {r} % |\n| Time elapsed | {d} % |\n| Gap | **{e} points** |\n| Performance index | {i} |\n| Projected duration | {p} % of the period |",
                   "ar": "| المؤشر | القيمة |\n|---|---|\n| نسبة الإنجاز | {r} % |\n| الأجل المنقضي | {d} % |\n| الفارق | **{e} نقطة** |\n| مؤشر الأداء | {i} |\n| المدة المتوقعة | {p} % من الأجل |"},
    "exec_elems": {"fr": ["Fait : écart de {e} points entre le délai écoulé et l'avancement.",
                          "Alerte : au rythme actuel, l'exécution prendrait {p} % du délai contractuel.",
                          "Recommandation : demander au titulaire un planning de rattrapage et vérifier les ordres de service d'arrêt ou de reprise qui suspendent le délai.",
                          "Recommandation : préparer, à titre indicatif, le calcul des pénalités selon la clause du marché (formule affichée, plafond), sans l'appliquer."],
                   "en": ["Fact: {e}-point gap between time elapsed and progress.",
                          "Alert: at the current pace, completion would take {p}% of the contract period.",
                          "Recommendation: ask the contractor for a recovery schedule and check stop or restart service orders that suspend the period.",
                          "Recommendation: prepare an indicative penalty calculation under the contract clause (formula shown, cap), without applying it."],
                   "ar": ["واقع: فارق {e} نقطة بين الأجل المنقضي ونسبة الإنجاز.",
                          "تنبيه: بالنسق الحالي، يستغرق الإنجاز {p} % من الأجل التعاقدي.",
                          "توصية: مطالبة صاحب الصفقة برزنامة تدارك، والتثبت من أذون التوقف أو الاستئناف التي تعلّق الأجل.",
                          "توصية: إعداد حساب تقريبي لغرامات التأخير حسب بند الصفقة (الصيغة معروضة مع السقف) دون تطبيقه."]},
    "dg": {"fr": "Le plus critique : **{id}** (indice {s}). Données FICTIVES, lecture seule.",
           "en": "Most critical: **{id}** (index {s}). FICTITIOUS data, read only.",
           "ar": "الأكثر حرجية: **{id}** (المؤشر {s}). معطيات وهمية، اطلاع فقط."},
    "dg_table": {"fr": "| Marché | Phase | Montant TTC (DT) | Échéances dépassées | Proches (15 j) | Indice |",
                 "en": "| Contract | Phase | Amount incl. VAT (DT) | Overdue deadlines | Near (15 d) | Index |",
                 "ar": "| الصفقة | المرحلة | المبلغ باعتبار الأداءات (د) | آجال متجاوزة | آجال قريبة (15 يوما) | المؤشر |"},
    "dg_titre": {"fr": "Indice de criticité (indicateur proposé, étiqueté recommandation)",
                 "en": "Criticality index (proposed indicator, labelled recommendation)",
                 "ar": "مؤشر الحرجية (مؤشر مقترح، مصنف توصية)"},
    "dg_elems": {"fr": ["Faits : {n} marchés autorisés consultés en lecture seule.",
                        "Alertes : marchés en tête du tableau à examiner en priorité.",
                        "Recommandation : l'indice est une proposition à valider par la Direction Générale."],
                 "en": ["Facts: {n} authorised contracts read, read only.",
                        "Alerts: contracts at the top of the table to review first.",
                        "Recommendation: the index is a proposal to be validated by the General Management."],
                 "ar": ["وقائع: {n} صفقات مرخص فيها، اطلاع فقط.",
                        "تنبيهات: الصفقات في أعلى الجدول تُدرس بالأولوية.",
                        "توصية: المؤشر مقترح يتعين أن تصادق عليه الإدارة العامة."]},
    "incomplet": {"fr": ["valeur estimée du marché, en DT TTC", "nature de l'achat (fournitures de biens ?)",
                         "secteur (TIC ou autre)", "spécifications techniques et quantités par lot",
                         "direction bénéficiaire et inscription au plan prévisionnel", "date souhaitée de mise à disposition"],
                  "en": ["estimated contract value, in DT incl. VAT", "nature of the purchase (supplies?)",
                         "sector (ICT or other)", "technical specifications and quantities per lot",
                         "beneficiary department and entry in the procurement plan", "required delivery date"],
                  "ar": ["القيمة التقديرية للصفقة بالدينار باعتبار الأداءات", "طبيعة الشراء (تزود بمواد؟)",
                         "القطاع (تكنولوجيا المعلومات والاتصال أو غيره)", "المواصفات الفنية والكميات حسب القسط",
                         "الإدارة المستفيدة والتسجيل في المخطط التقديري", "التاريخ المرغوب للتسليم"]},
    "nature_manque": {"fr": "nature de l'achat (travaux, fournitures, services, études)",
                      "en": "nature of the purchase (works, supplies, services, studies)",
                      "ar": "طبيعة الشراء (أشغال، تزود، خدمات، دراسات)"},
}


def tx(key: str, lang: str, **kw) -> str:
    return TX[key][k(lang)].format(**kw)


FIXE = {
    "Le choix définitif de la procédure appartient à l'acheteur public : ceci est une analyse, pas une décision.": {
        "ar": "الاختيار النهائي للإجراء من صلاحيات المشتري العمومي: هذا تحليل وليس قرارا.",
        "en": "The final choice of procedure belongs to the public buyer: this is an analysis, not a decision."},
    "Sans source suffisante, aucune réponse juridique n'est donnée (règle 4).": {
        "ar": "دون مصدر كاف، لا يُقدَّم أي جواب قانوني (القاعدة 4).",
        "en": "Without a sufficient source, no legal answer is given (rule 4)."},
    "Projection linéaire indicative : elle ne tient pas compte des suspensions de délai.": {
        "ar": "إسقاط خطي تقريبي: لا يأخذ بعين الاعتبار تعليق الآجال.",
        "en": "Indicative linear projection: it ignores suspensions of the contract period."},
    "Règle de non-substitution : l'agent prépare, une personne habilitée décide.": {
        "ar": "قاعدة عدم الحلول محل: المساعد يُعِدّ والقرار لشخص مؤهل.",
        "en": "Non-substitution rule: the agent prepares, an authorised person decides."},
    "Arrêter le besoin et choisir la procédure sont des décisions humaines (N3).": {
        "ar": "ضبط الحاجة واختيار الإجراء قرارات بشرية (N3).",
        "en": "Defining the need and choosing the procedure are human decisions (N3)."},
    "Calendrier des jours fériés FICTIF : résultat de démonstration.": {
        "ar": "رزنامة أيام العطل وهمية: نتيجة للعرض فقط.", "en": "FICTITIOUS holiday calendar: demonstration result."},
    "Calendrier des jours fériés FICTIF.": {"ar": "رزنامة أيام العطل وهمية.", "en": "FICTITIOUS holiday calendar."},
    "Aucune source retrouvée : cette réponse n'a pas de valeur juridique (règle 4).": {
        "ar": "لم يُعثر على أي مصدر: هذا الجواب ليست له قيمة قانونية (القاعدة 4).",
        "en": "No source found: this answer has no legal value (rule 4)."},
    "secteur de l'achat (TIC ou autre) : les deux hypothèses sont présentées": {
        "ar": "قطاع الشراء (تكنولوجيا المعلومات والاتصال أو غيره): الفرضيتان معروضتان",
        "en": "sector of the purchase (ICT or other): both assumptions are shown"},
    "référence du marché concerné": {"ar": "مرجع الصفقة المعنية", "en": "reference of the contract"},
    "date de l'ordre de service de commencement et délai contractuel": {
        "ar": "تاريخ الإذن بالشروع في الإنجاز والأجل التعاقدي", "en": "date of the start order and contract period"},
    "taux de pénalité par jour fixé au marché et plafond": {
        "ar": "نسبة غرامة التأخير اليومية المحددة بالصفقة وسقفها", "en": "daily penalty rate set in the contract and its cap"},
    "procédure retenue par l'acheteur public": {"ar": "الإجراء الذي اختاره المشتري العمومي",
                                               "en": "procedure chosen by the public buyer"},
}

MOTIFS = [
    (re.compile(r"^Règle (\S+) \(version (\S+)\) en attente de validation juridique sur le texte publié au JORT\.$"),
     {"ar": r"القاعدة \1 (النسخة \2) في انتظار المصادقة القانونية على النص المنشور بالرائد الرسمي.",
      "en": r"Rule \1 (version \2) awaiting legal validation against the text published in the JORT."}),
    (re.compile(r"^Version à vérifier sur le texte publié au JORT : (.*)$"),
     {"ar": r"النسخة يجب التحقق منها في النص المنشور بالرائد الرسمي: \1",
      "en": r"Version to check against the text published in the JORT: \1"}),
    (re.compile(r"^Horizon d'alerte de (\d+) jours : paramètre interne indicatif, pas un délai légal\.$"),
     {"ar": r"أفق التنبيه \1 يوما: معيار داخلي تقريبي وليس أجلا قانونيا.",
      "en": r"\1-day alert horizon: indicative internal parameter, not a legal deadline."}),
    (re.compile(r"^ÉCART entre le cahier des charges et le texte publié, à valider par un juriste\..*$", re.S),
     {"ar": "فارق بين كراس الشروط والنص المنشور، يتعين أن يصادق عليه رجل قانون. ينص كراس الشروط بالنسبة إلى لجنة "
            "الشراءات الخاصة على دعوة الأعضاء قبل 3 أيام عمل على الأقل، وأغلبية الأعضاء بمن فيهم الرئيس، وهي قواعد الفصل "
            "58 (لجنة فتح العروض). الفصل 51 المنشور (الرائد الرسمي عدد 22 بتاريخ 18/03/2014، ص 14)، المطبق هنا: 4 أعضاء "
            "على الأقل بمن فيهم الرئيس، ولا يمكن للجنة أن تجتمع إلا بحضور جميع أعضائها، ولا أجل للدعوة.",
      "en": "GAP between the specifications and the published text, to be validated by a lawyer. The specifications give "
            "the specific purchasing committee a 3-working-day notice and a majority quorum including the chair: these are "
            "the rules of article 58 (opening committee). Published article 51 (JORT no. 22 of 18/03/2014, p. 14), applied "
            "here: at least 4 members including the chair, all members present, no notice period."}),
    (re.compile(r"^Moteur LLM indisponible \((\w+)\) : réponse par routage déterministe\.$"),
     {"ar": r"محرك النموذج اللغوي غير متوفر (\1): جواب عبر التوجيه الآلي.",
      "en": r"LLM engine unavailable (\1): deterministic routing answer."}),
]


def tr(s: str, lang: str) -> str:
    """Traduit une chaîne de cadre connue vers la langue du cadre ; sinon la renvoie telle quelle (en français)."""
    kl = k(lang)
    if kl == "fr":
        return s
    if s in FIXE:
        return FIXE[s].get(kl, s)
    for rx, reps in MOTIFS:
        if rx.match(s):
            return rx.sub(reps[kl], s)
    return s
