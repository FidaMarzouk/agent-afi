"""Routes fichiers : dépôt dans une discussion, liste, téléchargement d'un fichier généré.

Identité : utilisateur connecté (cookie) uniquement ; un fichier n'est visible que par son propriétaire.
"""

import re
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from apps.api.main import _limite, _registry, current_user, get_session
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
    from agents.orchestrator import memoire

    try:  # S-06 : on ne dépose que dans SA conversation (créée au besoin), jamais dans celle d'un autre compte
        memoire._conversation(session, p, conversation_id, creer=True)
    except memoire.ConversationInterdite as exc:
        raise HTTPException(404, "Conversation introuvable.") from exc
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


# ---------------------------------------------------------------------- conversations (mémoire côté serveur)
def _liste(convs) -> list[dict]:
    return [{"conversation_id": c.id, "titre": c.titre, "maj": c.updated_at.isoformat()} for c in convs]


@router.get("/api/conversations")
def conversations(session: Session = Depends(get_session), p: Principal = Depends(current_user)) -> list[dict]:
    from agents.orchestrator import memoire

    return _liste(memoire.lister(session, p))


class RechercheIn(BaseModel):
    q: str = Field("", max_length=100)


@router.post("/api/conversations/recherche")
def rechercher(inp: RechercheIn, session: Session = Depends(get_session), p: Principal = Depends(current_user)) -> list[dict]:
    """Recherche dans ses propres conversations (POST : le texte cherché n'apparaît pas dans les journaux d'accès)."""
    from agents.orchestrator import memoire

    return _liste(memoire.lister(session, p, inp.q))


class RenommerIn(BaseModel):
    titre: str = Field(min_length=1, max_length=120)


@router.patch("/api/conversations/{conversation_id}")
def renommer_conversation(conversation_id: str, inp: RenommerIn, session: Session = Depends(get_session),
                          p: Principal = Depends(current_user)) -> dict:
    from agents.orchestrator import memoire

    try:
        ok = memoire.renommer(session, p, conversation_id, inp.titre)
    except memoire.ConversationInterdite:
        ok = False
    if not ok:
        raise HTTPException(404, "Conversation introuvable.")
    return {"conversation_id": conversation_id, "titre": inp.titre.strip()[:120]}


@router.get("/api/conversations/{conversation_id}")
def conversation(conversation_id: str, session: Session = Depends(get_session), p: Principal = Depends(current_user)) -> dict:
    from agents.orchestrator import memoire

    try:
        c = memoire._conversation(session, p, conversation_id, creer=False)
    except memoire.ConversationInterdite:
        c = None
    if c is None:
        raise HTTPException(404, "Conversation introuvable.")
    return {"conversation_id": c.id, "titre": c.titre,
            "messages": [{"role": m.role, "contenu": m.contenu, "donnees": m.donnees, "date": str(m.created_at)}
                         for m in memoire.messages(session, c.id)]}


@router.delete("/api/conversations/{conversation_id}")
def supprimer_conversation(conversation_id: str, session: Session = Depends(get_session),
                           p: Principal = Depends(current_user)) -> dict:
    from agents.orchestrator import memoire

    try:
        ok = memoire.supprimer(session, p, conversation_id)
    except memoire.ConversationInterdite:
        ok = False
    if not ok:
        raise HTTPException(404, "Conversation introuvable.")
    return {"supprimee": conversation_id}


# ---------------------------------------------------------------------- signalement d'une réponse erronée (§ XI)
class SignalementIn(BaseModel):
    description: str = Field(min_length=5, max_length=4000)
    reponse: str = Field("", max_length=20000)
    question: str = Field("", max_length=8000)
    conversation_id: str | None = Field(None, max_length=80)


@router.post("/api/signalements")
def signaler(inp: SignalementIn, session: Session = Depends(get_session), p: Principal = Depends(current_user)) -> dict:
    from security.guard import CallContext

    _limite(f"signalement:{p.user_id}", get_settings().rate_limit_chat_min)
    r = _registry.call(CallContext(session, p, "orchestrateur"), "report_error", inp.model_dump())
    if r.statut != "ok":
        raise HTTPException(403, r.message)
    return r.donnees


@router.get("/api/signalements")
def signalements(session: Session = Depends(get_session), p: Principal = Depends(current_user)) -> dict:
    from security.guard import CallContext

    r = _registry.call(CallContext(session, p, "orchestrateur"), "list_error_reports", {})
    if r.statut != "ok":
        raise HTTPException(403, r.message)
    return r.donnees
