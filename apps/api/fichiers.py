"""Routes fichiers : dépôt dans une discussion, liste, téléchargement d'un fichier généré.

Identité : utilisateur connecté (cookie) uniquement ; un fichier n'est visible que par son propriétaire.
"""

import re
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from apps.api.main import _limite, current_user, get_session
from core.config import get_settings
from core.context import Principal
from core.models import GeneratedFile
from tools.documents.conversation import fichiers_de_conversation, joindre_fichier
from tools.documents.formats import FormatError

router = APIRouter()
MEDIA = {"xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "csv": "text/csv; charset=utf-8",
         "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "pdf": "application/pdf"}


@router.post("/api/upload/discussion")
async def deposer(fichier: UploadFile = File(...), conversation_id: str = Form(..., min_length=1, max_length=80),
                  session: Session = Depends(get_session), p: Principal = Depends(current_user)) -> dict:
    s = get_settings()
    _limite(f"upload:{p.user_id}", s.rate_limit_upload_min)
    nom = re.sub(r"[^\w.\- ]", "_", Path(fichier.filename or "fichier").name).strip() or "fichier"
    data = await fichier.read(s.max_import_mo * 1024 * 1024 + 1)
    try:
        f = joindre_fichier(session, p, conversation_id, nom, data)
    except FormatError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"fichier_id": f.id, "nom": f.nom, "format": f.format, "pages": len(f.pages),
            "tableaux": [{"nom": t["nom"], "colonnes": t["entetes"], "lignes": len(t["lignes"])} for t in f.tableaux],
            "ocr_requis": f.ocr_requis, "avertissements": f.avertissements}


@router.get("/api/discussions/{conversation_id}/fichiers")
def lister(conversation_id: str, session: Session = Depends(get_session), p: Principal = Depends(current_user)) -> list[dict]:
    return [{"fichier_id": f.id, "nom": f.nom, "format": f.format, "taille": f.taille}
            for f in fichiers_de_conversation(session, p, conversation_id)]


@router.get("/api/fichiers/generes/{fichier_id}")
def telecharger(fichier_id: int, session: Session = Depends(get_session), p: Principal = Depends(current_user)):
    g = session.get(GeneratedFile, fichier_id)
    if g is None or g.user_id != p.user_id or not Path(g.chemin).exists():
        raise HTTPException(404, "Fichier introuvable.")
    return FileResponse(g.chemin, media_type=MEDIA.get(g.format, "application/octet-stream"), filename=g.nom)
