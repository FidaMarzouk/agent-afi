"""Routes de transcription vocale locale (STT) : endpoint authentifié, sans écriture disque."""

from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from apps.api.main import _limite, current_user, get_session
from apps.api.voix_engine import (
    MODES_VALIDES,
    get_stt_settings,
    prechauffer,
    reset_stt_cache,
    run_fake_stt,
    run_local_stt,
    validate_and_decode_audio,
)
from core.config import get_settings
from core.context import Principal
from security.audit import audit

def _garder_pour_evaluation(audio, texte: str, langue: str, modele: str, duree_ms: int, user_id: str) -> None:
    """Évaluation sur voix réelle, avec l'accord de la personne : STT_EVAL_DIR (désactivé par défaut) garde l'audio
    16 kHz mono et la transcription dans ce dossier (var/, ignoré par git), à supprimer après l'évaluation."""
    import json
    import os
    import wave
    from datetime import datetime
    from pathlib import Path

    dossier = os.environ.get("STT_EVAL_DIR")
    if not dossier or audio is None:
        return
    import numpy as np

    d = Path(dossier)
    d.mkdir(parents=True, exist_ok=True)
    nom = datetime.now().strftime("%H%M%S_%f")
    with wave.open(str(d / f"{nom}.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes((np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes())
    (d / f"{nom}.json").write_text(json.dumps({"texte": texte, "langue": langue, "modele": modele, "duree_ms": duree_ms,
                                               "user": user_id}, ensure_ascii=False), encoding="utf-8")


router = APIRouter(on_startup=[lambda: prechauffer()])

__all__ = ["router", "get_stt_settings", "reset_stt_cache"]


@router.get("/api/voix/config")
def voix_config() -> dict[str, Any]:
    stt = get_stt_settings()
    return {"stt_provider": stt.stt_provider, "max_secondes": stt.stt_max_secondes}


async def _handle_transcribe(
    fichier: UploadFile = File(...),
    mode: str = Form("auto"),
    session: Session = Depends(get_session),
    p: Principal = Depends(current_user),
) -> dict[str, Any]:
    stt = get_stt_settings()
    _limite(f"voix:{p.user_id}", get_settings().rate_limit_upload_min)
    if mode not in MODES_VALIDES:
        raise HTTPException(400, "Mode vocal invalide (auto, fr_en, tn_ar attendus).")
    if stt.stt_provider == "navigateur":
        raise HTTPException(400, "Transcription serveur désactivée (STT_PROVIDER=navigateur).")

    max_bytes = max(1, stt.stt_max_secondes) * 64_000 + 4096
    data = await fichier.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(413, f"Audio trop volumineux (> {max_bytes // 1024} Ko).")

    audio, duration_s = validate_and_decode_audio(data, stt.stt_max_secondes, decode_samples=(stt.stt_provider == "local"))
    t0 = time.monotonic()
    if stt.stt_provider == "fake":
        texte, langue_detectee, modele = run_fake_stt(mode)
    elif stt.stt_provider == "local":
        assert audio is not None
        texte, langue_detectee, modele = run_local_stt(audio, mode, stt)
    else:
        raise HTTPException(500, f"STT_PROVIDER inconnu : {stt.stt_provider}")
    duree_ms = int((time.monotonic() - t0) * 1000)
    _garder_pour_evaluation(audio, texte, langue_detectee, modele, duree_ms, p.user_id)

    audit(
        session,
        "voix",
        user_id=p.user_id,
        agent="orchestrateur",
        outil="transcribe",
        statut="ok",
        contenu={
            "mode": mode,
            "langue": langue_detectee,
            "modele": modele,
            "duree_audio_s": round(duration_s, 2),
            "duree_ms": duree_ms,
        },
    )
    session.commit()
    return {
        "texte": texte,
        "langue_detectee": langue_detectee,
        "mode": mode,
        "modele": modele,
        "duree_audio_s": round(duration_s, 2),
        "duree_ms": duree_ms,
    }


router.add_api_route("/api/transcribe", _handle_transcribe, methods=["POST"])
router.add_api_route("/api/upload/voix", _handle_transcribe, methods=["POST"])
