"""Moteur vocal local (STT) : validation WAV/conteneur en mémoire et inférence faster-whisper CPU int8."""

from __future__ import annotations

import inspect
import io
import os
import threading
import wave
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Any

from fastapi import HTTPException
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from core.config import ROOT_DIR

if TYPE_CHECKING:
    import numpy as np

INITIAL_PROMPT = (
    "procédure simplifiée, appel d'offres, cahier des charges, décompte, "
    "pénalités de retard, commission d'ouverture des offres, "
    "لجنة فتح العروض، كراس الشروط، طلب عروض"
)
HOTWORDS = (
    "procédure simplifiée appel d'offres cahier des charges décompte "
    "pénalités de retard commission d'ouverture des offres "
    "لجنة فتح العروض كراس الشروط طلب عروض"
)
MODES_VALIDES = {"auto", "fr_en", "tn_ar"}

_MODEL_LOCK = threading.Lock()
_MODELS: dict[str, Any] = {}


class VoixSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT_DIR / ".env", env_file_encoding="utf-8", extra="ignore")

    # Choix du 29/11 (mesures sur ce PC, processeur int8, docs/rapport_voix.md) : les modèles « small » tiennent
    # la cible de 6 s ; large-v3-turbo (14 s) et whisper-tn-int8 (plus lent) restent réglables dans .env.
    stt_provider: str = Field(default="local")
    # Mesuré le 29/11 sur voix réelle : whisper-tn-int8 garde « ما هي » et les mots français des phrases mixtes
    # (CER 3 à 11 % contre 15 à 30 % pour le small tunisien), 7 à 9 s par phrase. Repli si le dossier converti manque.
    stt_modele_tn: str = Field(default="modeles/whisper-tn-int8")
    stt_modele_tn_repli: str = Field(default="TheBiggyBang/whisper-small-tunisian-derja-ct2")
    stt_modele_fr_en: str = Field(default="small")  # sert aussi à détecter la langue
    stt_max_secondes: int = Field(default=30, ge=1, le=120)


@lru_cache
def get_stt_settings() -> VoixSettings:
    return VoixSettings()


def reset_stt_cache() -> None:
    """Réinitialise le cache de configuration (utile dans les tests)."""
    get_stt_settings.cache_clear()


def resolve_model(name_or_path: str) -> str:
    p = Path(name_or_path)
    if not p.is_absolute():
        candidate = ROOT_DIR / p
        if candidate.exists():
            return str(candidate)
        if name_or_path.startswith(("modeles/", "modeles\\")):
            raise HTTPException(503, f"Modèle vocal local introuvable : {name_or_path}.")
    return name_or_path


def get_whisper_model(name_or_path: str):
    resolved = resolve_model(name_or_path)
    with _MODEL_LOCK:
        model = _MODELS.get(resolved)
        if model is None:
            try:
                from faster_whisper import WhisperModel
            except ImportError as exc:
                raise HTTPException(503, "Extra 'voix' absent : exécutez `uv sync --extra voix`.") from exc
            threads = max(1, min(8, os.cpu_count() or 4))
            # Copie locale d'abord : sinon chaque chargement interroge Hugging Face (minutes perdues hors ligne ou réseau lent).
            try:
                model = WhisperModel(resolved, device="cpu", compute_type="int8", cpu_threads=threads, local_files_only=True)
            except Exception:  # premier usage : modèle absent du cache, téléchargé une seule fois
                model = WhisperModel(resolved, device="cpu", compute_type="int8", cpu_threads=threads)
            _MODELS[resolved] = model
        return model


def prechauffer(stt: VoixSettings | None = None) -> threading.Thread | None:
    """Charge les modèles vocaux en arrière-plan au démarrage (mode local) : le premier appel ne paie plus ~6 s."""
    stt = stt or get_stt_settings()
    if stt.stt_provider != "local":
        from core.llm import ETAT_LLM

        ETAT_LLM["prechauffage"].add("voix")
        return None

    def _charger() -> None:
        from core.llm import ETAT_LLM

        for nom in (stt.stt_modele_fr_en, modele_tn(stt)):
            try:
                get_whisper_model(nom)
            except Exception:  # modèle absent ou extra voix manquant : l'erreur sera rendue au premier appel
                pass
        ETAT_LLM["prechauffage"].add("voix")

    th = threading.Thread(target=_charger, name="prechauffage-voix", daemon=True)
    th.start()
    return th


def _is_wav(data: bytes) -> bool:
    return len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WAVE"


def _is_container_audio(data: bytes) -> bool:
    return (
        data.startswith(b"OggS")
        or data.startswith(b"\x1a\x45\xdf\xa3")
        or data.startswith(b"fLaC")
        or data.startswith(b"ID3")
        or (len(data) >= 2 and data[0] == 0xFF and (data[1] & 0xE0) == 0xE0)
    )


def _resample_mono_16k(samples: np.ndarray, src_rate: int) -> np.ndarray:
    import numpy as np

    if src_rate == 16000 or samples.size == 0:
        return samples.astype(np.float32, copy=False)
    dst_len = max(1, int(round(samples.size * 16000 / src_rate)))
    x_old = np.linspace(0.0, 1.0, samples.size, endpoint=False)
    x_new = np.linspace(0.0, 1.0, dst_len, endpoint=False)
    return np.interp(x_new, x_old, samples).astype(np.float32)


def validate_and_decode_audio(data: bytes, max_secondes: int, *, decode_samples: bool) -> tuple[np.ndarray | None, float]:
    """Valide le format par le contenu et décode (si `decode_samples`) uniquement en mémoire."""
    if len(data) < 44:
        raise HTTPException(400, "Fichier audio vide ou tronqué.")
    if _is_wav(data):
        try:
            with wave.open(io.BytesIO(data), "rb") as w:
                nchannels = w.getnchannels()
                sampwidth = w.getsampwidth()
                framerate = w.getframerate()
                nframes = w.getnframes()
                comptype = w.getcomptype()
                raw = w.readframes(nframes) if decode_samples else b""
        except Exception as exc:
            raise HTTPException(400, "Fichier WAV illisible.") from exc
        if comptype != "NONE" or framerate <= 0 or nchannels not in (1, 2) or sampwidth not in (1, 2, 4):
            raise HTTPException(400, "Format WAV non pris en charge (PCM 8/16/32 bits mono ou stéréo attendu).")
        duration = nframes / float(framerate)
        if duration <= 0:
            raise HTTPException(400, "Audio vide.")
        if duration > max_secondes:
            raise HTTPException(400, f"Audio trop long ({duration:.1f} s > {max_secondes} s maximum).")
        if not decode_samples:
            return None, duration
        import numpy as np

        if sampwidth == 2:
            arr = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
        elif sampwidth == 1:
            arr = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
        else:
            arr = np.frombuffer(raw, dtype="<i4").astype(np.float32) / 2147483648.0
        if nchannels == 2:
            arr = arr.reshape(-1, 2).mean(axis=1)
        return _resample_mono_16k(arr, framerate), duration

    if _is_container_audio(data):
        try:
            import av
            import numpy as np
        except ImportError as exc:
            raise HTTPException(400, "Format conteneur non pris en charge sans PyAV (WAV 16 kHz mono attendu).") from exc
        try:
            resampler = av.AudioResampler(format="flt", layout="mono", rate=16000)
            chunks: list[np.ndarray] = []
            with av.open(io.BytesIO(data)) as container:
                stream = next((s for s in container.streams if s.type == "audio"), None)
                if stream is None:
                    raise HTTPException(400, "Aucune piste audio détectée.")
                for frame in container.decode(stream):
                    for out_frame in resampler.resample(frame):
                        chunks.append(out_frame.to_ndarray().reshape(-1))
                for out_frame in resampler.resample(None):
                    chunks.append(out_frame.to_ndarray().reshape(-1))
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(400, "Flux audio illisible.") from exc
        if not chunks:
            raise HTTPException(400, "Audio vide.")
        audio = np.concatenate(chunks).astype(np.float32, copy=False)
        duration = audio.size / 16000.0
        if duration > max_secondes:
            raise HTTPException(400, f"Audio trop long ({duration:.1f} s > {max_secondes} s maximum).")
        return audio, duration

    raise HTTPException(400, "Format audio non supporté (WAV PCM attendu).")


SEUIL_DETECTION = 0.7  # en dessous : phrase mixte probable, on transcrit avec les deux modèles


def transcribe_with_model(model: Any, audio: np.ndarray, *, language: str | None) -> tuple[str, str, float]:
    """Retourne (texte, langue, confiance moyenne `avg_logprob` des segments)."""
    kwargs: dict[str, Any] = {
        "language": language,
        "task": "transcribe",
        "beam_size": 1,
        "vad_filter": True,
    }
    # hotwords seuls si possible : l'initial_prompt faisait perdre la partie anglaise d'une phrase mixte (mesuré
    # le 29/11 : « contrôle le cahier… » + « What quorum… » -> seule la partie française), à WER égal.
    if "hotwords" in inspect.signature(model.transcribe).parameters:
        kwargs["hotwords"] = HOTWORDS
    else:
        kwargs["initial_prompt"] = INITIAL_PROMPT
    segments, info = model.transcribe(audio, **kwargs)
    segs = [s for s in segments if s.text and s.text.strip()]
    texte = " ".join(s.text.strip() for s in segs).strip()
    conf = sum(s.avg_logprob for s in segs) / len(segs) if segs else -99.0
    detected = getattr(info, "language", None) or language or "fr"
    return texte, detected, conf


def detect_language(model: Any, audio: np.ndarray) -> tuple[str, float]:
    """Détection seule (pas de transcription) ; repli : (« fr », 0) si la version ne la propose pas."""
    if not hasattr(model, "detect_language"):
        return "fr", 0.0
    lang, prob, _ = model.detect_language(audio, vad_filter=True)
    return lang, float(prob)


def modele_tn(stt: VoixSettings) -> str:
    """Modèle arabe / tunisien : le converti local s'il existe, sinon le repli téléchargeable."""
    nom = stt.stt_modele_tn
    if nom.startswith(("modeles/", "modeles\\")) and not (ROOT_DIR / nom).exists():
        return stt.stt_modele_tn_repli
    return nom


def run_local_stt(audio: np.ndarray, mode: str, stt: VoixSettings) -> tuple[str, str, str]:
    """Mode automatique (seul mode de l'interface) : la langue est détectée sur l'audio par `large-v3-turbo`.

    arabe → modèle tunisien (entraîné sur l'alternance tunisien ↔ français) ; français / anglais → turbo ;
    détection incertaine (< 0,7, phrase mixte) → les deux modèles, on garde la meilleure confiance moyenne.
    """
    tn = modele_tn(stt)
    if mode == "tn_ar":
        texte, lang, _ = transcribe_with_model(get_whisper_model(tn), audio, language="ar")
        return texte, lang, tn
    model_fr = get_whisper_model(stt.stt_modele_fr_en)
    if mode == "fr_en":
        texte, lang, _ = transcribe_with_model(model_fr, audio, language=None)
        return texte, lang, stt.stt_modele_fr_en
    lang, prob = detect_language(model_fr, audio)
    if lang in ("ar", "aeb"):  # arabe ou tunisien, même mêlé de français : le modèle tunisien seul (alternance apprise)
        texte, _, _ = transcribe_with_model(get_whisper_model(tn), audio, language="ar")
        return texte, "ar", tn
    if prob >= SEUIL_DETECTION:
        texte, _, _ = transcribe_with_model(model_fr, audio, language=lang if lang in ("fr", "en") else None)
        return texte, lang, stt.stt_modele_fr_en
    # incertain : les deux ; le modèle français / anglais est borné à fr ou en (une dictée mixte sortait en polonais)
    ar = transcribe_with_model(get_whisper_model(tn), audio, language="ar")
    fr = transcribe_with_model(model_fr, audio, language=lang if lang in ("fr", "en") else "fr")
    if ar[2] >= fr[2]:
        return ar[0], "ar", f"{tn} (mixte, {prob:.2f})"
    return fr[0], fr[1], f"{stt.stt_modele_fr_en} (mixte, {prob:.2f})"


def run_fake_stt(mode: str) -> tuple[str, str, str]:
    if mode == "tn_ar":
        return "عندي مارشي متاع أشغال بـ 350 ألف دينار، ينجم يمشي بالإجراءات المبسطة؟", "ar", "fake"
    return "Un marché de travaux de 350 000 DT relève-t-il de la procédure simplifiée ?", "fr", "fake"
