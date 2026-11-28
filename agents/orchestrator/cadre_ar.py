"""Cadre des réponses en arabe (titres, avertissements, informations manquantes) pour les questions en arabe ou en tunisien.

Le texte juridique cité n'est jamais traduit : il reste dans sa langue d'origine, signalé par NOTE_ORIGINAL.
Une chaîne absente de ce dictionnaire reste en français (jamais de traduction inventée par le LLM).
"""

import re

NOTE_ORIGINAL = "النص الأصلي بالفرنسية"

NATURE = {"travaux": "أشغال", "fournitures_biens": "تزود بمواد", "services": "خدمات", "etudes": "دراسات"}
SECTEUR = {"autre": "قطاع آخر", "tic": "تكنولوجيا المعلومات والاتصال"}
RESULTAT = {"compatible": "ضمن مجال الإجراءات المبسطة", "hors_fourchette": "خارج المجال", "a_confirmer": "يتعين التأكيد (a_confirmer)"}

N3 = {  # action réservée : (libellé, préparation proposée)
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
}

FIXE = {
    "Le choix définitif de la procédure appartient à l'acheteur public : ceci est une analyse, pas une décision.":
        "الاختيار النهائي للإجراء من صلاحيات المشتري العمومي: هذا تحليل وليس قرارا.",
    "Sans source suffisante, aucune réponse juridique n'est donnée (règle 4).":
        "دون مصدر كاف، لا يُقدَّم أي جواب قانوني (القاعدة 4).",
    "Projection linéaire indicative : elle ne tient pas compte des suspensions de délai.":
        "إسقاط خطي تقريبي: لا يأخذ بعين الاعتبار تعليق الآجال.",
    "Règle de non-substitution : l'agent prépare, une personne habilitée décide.":
        "قاعدة عدم الحلول محل: المساعد يُعِدّ والقرار لشخص مؤهل.",
    "Arrêter le besoin et choisir la procédure sont des décisions humaines (N3).":
        "ضبط الحاجة واختيار الإجراء قرارات بشرية (N3).",
    "Calendrier des jours fériés FICTIF : résultat de démonstration.": "رزنامة أيام العطل وهمية: نتيجة للعرض فقط.",
    "Calendrier des jours fériés FICTIF.": "رزنامة أيام العطل وهمية.",
    "Aucune source retrouvée : cette réponse n'a pas de valeur juridique (règle 4).":
        "لم يُعثر على أي مصدر: هذا الجواب ليست له قيمة قانونية (القاعدة 4).",
    "secteur de l'achat (TIC ou autre) : les deux hypothèses sont présentées":
        "قطاع الشراء (تكنولوجيا المعلومات والاتصال أو غيره): الفرضيتان معروضتان",
    "nature de l'achat (travaux, fournitures, services, études)": "طبيعة الشراء (أشغال، تزود، خدمات، دراسات)",
    "référence du marché concerné": "مرجع الصفقة المعنية",
    "date de l'ordre de service de commencement et délai contractuel": "تاريخ الإذن بالشروع في الإنجاز والأجل التعاقدي",
    "taux de pénalité par jour fixé au marché et plafond": "نسبة غرامة التأخير اليومية المحددة بالصفقة وسقفها",
    "procédure retenue par l'acheteur public": "الإجراء الذي اختاره المشتري العمومي",
}

MOTIFS = [
    (re.compile(r"^Règle (\S+) \(version (\S+)\) en attente de validation juridique sur le texte publié au JORT\.$"),
     r"القاعدة \1 (النسخة \2) في انتظار المصادقة القانونية على النص المنشور بالرائد الرسمي."),
    (re.compile(r"^Version à vérifier sur le texte publié au JORT : (.*)$"),
     r"النسخة يجب التحقق منها في النص المنشور بالرائد الرسمي: \1"),
    (re.compile(r"^Horizon d'alerte de (\d+) jours : paramètre interne indicatif, pas un délai légal\.$"),
     r"أفق التنبيه \1 يوما: معيار داخلي تقريبي وليس أجلا قانونيا."),
    (re.compile(r"^ÉCART entre le cahier des charges et le texte publié, à valider par un juriste\..*$", re.S),
     "فارق بين كراس الشروط والنص المنشور، يتعين أن يصادق عليه رجل قانون. ينص كراس الشروط بالنسبة إلى لجنة الشراءات "
     "الخاصة على دعوة الأعضاء قبل 3 أيام عمل على الأقل، وأغلبية الأعضاء بمن فيهم الرئيس، وهي قواعد الفصل 58 "
     "(لجنة فتح العروض). الفصل 51 المنشور (الرائد الرسمي عدد 22 بتاريخ 18/03/2014، ص 14)، المطبق هنا: 4 أعضاء على "
     "الأقل بمن فيهم الرئيس، ولا يمكن للجنة أن تجتمع إلا بحضور جميع أعضائها، ولا أجل للدعوة."),
    (re.compile(r"^Moteur LLM indisponible \((\w+)\) : réponse par routage déterministe\.$"),
     r"محرك النموذج اللغوي غير متوفر (\1): جواب عبر التوجيه الآلي."),
]


def tr(s: str) -> str:
    """Traduit une chaîne de cadre connue ; sinon la renvoie telle quelle (en français)."""
    if s in FIXE:
        return FIXE[s]
    for rx, rep in MOTIFS:
        if rx.match(s):
            return rx.sub(rep, s)
    return s
