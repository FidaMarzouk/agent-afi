"""Bloc A : export PDF d'un PV en arabe (droite à gauche, lettres liées) et en français."""

import io
import re
from datetime import date

import pytest
from pypdf import PdfReader

from tools.documents.drafting import DraftDocument, Section
from tools.documents.export import _navigateur, to_pdf


def _pv(titre, para):
    return DraftDocument(type="pv_ouverture", titre=titre, marche_id="M-FICTIF-2026-001", date_generation=date(2026, 11, 29),
                         sections=[Section(titre=titre, paragraphes=[para])])


@pytest.mark.skipif(_navigateur() is None, reason="aucun navigateur local pour imprimer le PDF")
def test_pv_en_arabe_garde_l_arabe():
    data, warns = to_pdf(_pv("محضر فتح العروض", "اجتمعت لجنة فتح العروض للنظر في العروض الواردة."))
    assert data.startswith(b"%PDF") and not warns
    texte = "".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages)
    assert len(re.findall(r"[؀-ۿﭐ-﷿ﹰ-﻿]", texte)) > 20  # arabe conservé, pas de « ? »
    assert "?" not in texte.replace("؟", "")


def test_pv_en_francais_inchange():
    data, warns = to_pdf(_pv("Procès-verbal d'ouverture des offres", "La commission s'est réunie."))
    assert data.startswith(b"%PDF") and not warns
    assert "Proc" in "".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(data)).pages)


def test_pdf_scanne_message_clair():
    """Pas d'OCR local branché (limite connue) : la réponse le dit clairement au lieu de rien."""
    from fpdf import FPDF

    from tools.documents.readers import read_pdf

    pdf = FPDF()
    pdf.add_page()  # page sans texte : comme un scan
    r = read_pdf(bytes(pdf.output()))
    assert r.ocr_requis and r.avertissements[0].startswith("PDF scanné : texte non lisible")
