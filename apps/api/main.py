"""API de l'agent : santé, conversation, import (N2), validation humaine, journal, interface web sur `/`.

L'utilisateur est choisi dans un menu d'utilisateurs FICTIFS (prototype sans authentification) : ses droits
sont relus en base à chaque appel, jamais fournis par le LLM.
"""

import re
import threading
from collections.abc import Iterator
from pathlib import Path

import yaml
from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from agents.orchestrator.chat import ChatEngine, ChatIn, ChatOut, validation_card
from core.config import get_settings
from core.context import Principal, UnknownUserError, load_principal
from core.fixtures import FIXTURES_DIR
from core.models import AuditLog, Chunk, Validation
from core.schemas import MENTION_PROJET
from security.guard import CallContext, ValidationDecisionError, approve_validation
from tools.registry import build_registry

STATIC = Path(__file__).parent / "static"
FORMATS = {".pdf", ".docx", ".xlsx"}

app = FastAPI(title="Agent IA AFI (core)", version="0.2.0")
app.mount("/static", StaticFiles(directory=STATIC), name="static")

_registry = build_registry()
_factory = None
_lock = threading.Lock()


def get_session() -> Iterator[Session]:
    """Base de l'API ; au premier appel : tables, données FICTIVES et corpus si absents."""
    global _factory
    with _lock:
        if _factory is None:
            from core.db import init_db, make_engine, make_session_factory
            from core.fixtures import load_fixtures
            from rag.ingest import ingest_corpus

            engine = make_engine(get_settings().database_url)
            init_db(engine)
            factory = make_session_factory(engine)
            with factory() as s:
                load_fixtures(s)
                if not s.scalar(select(func.count()).select_from(Chunk)):
                    ingest_corpus(s)
            _factory = factory
    with _factory() as s:
        yield s


def get_engine() -> ChatEngine:
    s = get_settings()
    if s.llm_provider == "fake":
        return ChatEngine(_registry, None, "fake (routage par mots-clés)")
    from core.llm import get_chat_model

    return ChatEngine(_registry, get_chat_model(s), f"{s.llm_provider}:{s.llm_model}")


def _principal(session: Session, user_id: str) -> Principal:
    try:
        return load_principal(session, user_id)
    except UnknownUserError as exc:
        raise HTTPException(403, str(exc)) from exc


# ---------------------------------------------------------------------- pages et informations
@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict:
    s = get_settings()
    return {
        "statut": "ok",
        "env": s.app_env,
        "llm_provider": s.llm_provider,
        "avertissement": "Prototype hackathon : textes publics et données fictives uniquement.",
    }


@app.get("/api/info")
def info() -> dict:
    s = get_settings()
    return {"llm_provider": s.llm_provider, "llm_model": s.llm_model or "routage par mots-clés",
            "donnees": "FICTIVES", "mention": MENTION_PROJET}


@app.get("/api/users")
def users() -> list[dict]:
    data = yaml.safe_load((FIXTURES_DIR / "users.yaml").read_text(encoding="utf-8"))
    return [{"id": u["id"], "libelle": u["libelle"], "roles": u["roles"]} for u in data]


# ---------------------------------------------------------------------- conversation
@app.post("/api/chat", response_model=ChatOut)
def chat(inp: ChatIn, session: Session = Depends(get_session), engine: ChatEngine = Depends(get_engine)) -> ChatOut:
    return engine.answer(session, _principal(session, inp.user_id), inp)


# ---------------------------------------------------------------------- import (N2)
@app.post("/api/upload")
async def upload(fichier: UploadFile = File(...), user_id: str = Form(...), marche_id: str | None = Form(None),
                 session: Session = Depends(get_session)) -> dict:
    p = _principal(session, user_id)
    s = get_settings()
    name = re.sub(r"[^\w.\- ]", "_", Path(fichier.filename or "").name).strip()
    if not name or Path(name).suffix.lower() not in FORMATS:
        raise HTTPException(400, "Formats acceptés : PDF, DOCX, XLSX.")
    if re.fullmatch(r"(con|prn|aux|nul|com\d|lpt\d)", Path(name).stem, re.I):  # noms de périphériques Windows
        raise HTTPException(400, "Nom de fichier réservé.")
    if any(v.outil == "import_file" and (v.parametres or {}).get("fichier") == name for v in
           session.scalars(select(Validation).where(Validation.statut == "en_attente"))):
        raise HTTPException(409, "Un import de ce fichier attend déjà une validation : renommez le fichier.")
    data = await fichier.read(s.max_import_mo * 1024 * 1024 + 1)
    if len(data) > s.max_import_mo * 1024 * 1024:
        raise HTTPException(413, f"Fichier trop volumineux (> {s.max_import_mo} Mo).")
    s.inbox_dir.mkdir(parents=True, exist_ok=True)
    (s.inbox_dir / name).write_bytes(data)
    params = {"fichier": name, "marche_id": marche_id or None}
    r = _registry.call(CallContext(session, p, "passation"), "import_file", params)
    out = {"statut": r.statut, "message": r.message, "fichier": name}
    if r.statut == "validation_requise":
        out["validation"] = validation_card(_registry, "import_file", r, p)
    return out


# ---------------------------------------------------------------------- validation humaine N2
class DecisionIn(BaseModel):
    user_id: str
    approuve: bool
    motif: str | None = None


@app.post("/api/validations/{validation_id}")
def decide(validation_id: str, inp: DecisionIn, session: Session = Depends(get_session)) -> dict:
    approver = _principal(session, inp.user_id)
    try:
        v = approve_validation(session, approver, validation_id, inp.approuve, inp.motif)
    except ValidationDecisionError as exc:
        raise HTTPException(403, str(exc)) from exc
    out: dict = {"validation_id": v.id, "statut": v.statut, "outil": v.outil}
    if not inp.approuve:
        return out
    requester = _principal(session, v.demande_par)
    r = _registry.call(CallContext(session, requester, v.agent), v.outil, v.parametres, validation_id=v.id)
    out.update(statut=r.statut if r.statut != "ok" else "executee", resultat=r.donnees, message=r.message)
    if v.outil == "import_file" and r.statut == "ok":  # import validé : contrôle du dossier (N1)
        c = _registry.call(CallContext(session, requester, "passation"), "check_dossier",
                           {"fichier_id": r.donnees["fichier_id"]})
        out["controle"] = {"statut": c.statut, "message": c.message, "donnees": c.donnees}
    return out


@app.get("/api/validations")
def pending(user_id: str, session: Session = Depends(get_session)) -> list[dict]:
    p = _principal(session, user_id)
    rows = [v for v in session.scalars(select(Validation).where(Validation.statut == "en_attente"))
            if v.demande_par == p.user_id or set(p.roles) & set(v.roles_validateurs)]  # pas d'aperçu hors de ses droits
    return [{"validation_id": v.id, "outil": v.outil, "apercu": v.apercu, "demande_par": v.demande_par,
             "peut_valider": bool(set(p.roles) & set(v.roles_validateurs))} for v in rows]


# ---------------------------------------------------------------------- journal
@app.get("/api/journal")
def journal(user_id: str, limit: int = 50, session: Session = Depends(get_session)) -> list[dict]:
    p = _principal(session, user_id)
    if not set(p.roles) & {"direction_generale", "admin_juridique", "service_marches"}:
        raise HTTPException(403, "Consultation du journal réservée (DG, service des marchés, admin juridique).")
    rows = session.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(min(limit, 200))).all()
    return [{"id": a.id, "type": a.type, "user_id": a.user_id, "agent": a.agent, "outil": a.outil,
             "statut": a.statut, "date": str(a.horodatage)} for a in rows]
