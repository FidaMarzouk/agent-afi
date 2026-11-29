"""Évaluation vocale locale (section C4) : WER, CER, temps de transcription et mémoire par modèle et langue.

Usage (depuis la racine du dépôt) :
    uv run python data/eval/voix/evaluer_voix.py
"""

from __future__ import annotations

import os
import re
import time
import unicodedata
from collections import defaultdict
from pathlib import Path

import yaml

from apps.api.voix_engine import HOTWORDS, INITIAL_PROMPT, validate_and_decode_audio

ROOT = Path(__file__).resolve().parents[3]
EVAL_DIR = Path(__file__).resolve().parent
MANIFEST = EVAL_DIR / "phrases_eval.yaml"


def _rss_mb() -> float | None:
    try:
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes

            class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
                _fields_ = [
                    ("cb", wintypes.DWORD),
                    ("PageFaultCount", wintypes.DWORD),
                    ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t),
                ]

            pmc = PROCESS_MEMORY_COUNTERS()
            pmc.cb = ctypes.sizeof(pmc)
            k32 = ctypes.windll.kernel32
            k32.GetCurrentProcess.restype = wintypes.HANDLE
            handle = k32.GetCurrentProcess()
            fn = getattr(k32, "K32GetProcessMemoryInfo", None) or ctypes.WinDLL("psapi").GetProcessMemoryInfo
            fn.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESS_MEMORY_COUNTERS), wintypes.DWORD]
            fn.restype = wintypes.BOOL
            if fn(handle, ctypes.byref(pmc), pmc.cb):
                return pmc.WorkingSetSize / (1024 * 1024)
        else:
            import resource

            return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    except Exception:
        return None
    return None


def _norm(text: str) -> str:
    t = unicodedata.normalize("NFKD", text.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"[\u064B-\u0652\u0640]", "", t)
    t = re.sub(r"[إأآٱ]", "ا", t)
    t = re.sub(r"[^\w\s]", " ", t, flags=re.UNICODE)
    return re.sub(r"\s+", " ", t).strip()


def _edit_distance(a: list[str] | str, b: list[str] | str) -> int:
    n, m = len(a), len(b)
    dp = list(range(m + 1))
    for i in range(1, n + 1):
        prev, dp[0] = dp[0], i
        for j in range(1, m + 1):
            cur = dp[j]
            dp[j] = prev if a[i - 1] == b[j - 1] else 1 + min(prev, dp[j], dp[j - 1])
            prev = cur
    return dp[m]


def wer(ref: str, hyp: str) -> float:
    rw, hw = _norm(ref).split(), _norm(hyp).split()
    return _edit_distance(rw, hw) / max(1, len(rw))


def cer(ref: str, hyp: str) -> float:
    rc, hc = _norm(ref).replace(" ", ""), _norm(hyp).replace(" ", "")
    return _edit_distance(rc, hc) / max(1, len(rc))


def evaluate_model(label: str, model_path_or_id: str, phrases: list[dict], *, language: str | None) -> list[str]:
    from faster_whisper import WhisperModel

    resolved = ROOT / model_path_or_id
    target = str(resolved) if resolved.exists() else model_path_or_id
    t_load0 = time.monotonic()
    mem_before = _rss_mb() or 0.0
    model = WhisperModel(target, device="cpu", compute_type="int8", cpu_threads=max(1, min(8, os.cpu_count() or 4)))
    load_s = time.monotonic() - t_load0
    mem_after = _rss_mb() or 0.0

    by_lang: dict[str, list[tuple[float, float, float, float]]] = defaultdict(list)
    for item in phrases:
        audio_path = EVAL_DIR / item["fichier"]
        if not audio_path.exists():
            continue
        audio, dur_s = validate_and_decode_audio(audio_path.read_bytes(), 60, decode_samples=True)
        t0 = time.monotonic()
        segs, _info = model.transcribe(
            audio,
            language=language or (item["langue"] if item["langue"] in ("fr", "en") else "ar"),
            task="transcribe",
            beam_size=1,
            vad_filter=True,
            initial_prompt=INITIAL_PROMPT,
            hotwords=HOTWORDS,
        )
        hyp = " ".join(s.text.strip() for s in segs if s.text and s.text.strip()).strip()
        elapsed = time.monotonic() - t0
        by_lang[item["langue"]].append((wer(item["texte_attendu"], hyp), cer(item["texte_attendu"], hyp), elapsed, dur_s))

    rows = [
        f"### {label} (`{model_path_or_id}`)",
        f"- Chargement : `{load_s:.2f} s` · Mémoire RSS processus : `{mem_after:.0f} Mo` (+`{max(0.0, mem_after - mem_before):.0f} Mo`)",
        "",
        "| Langue | Échantillons | WER moyen | CER moyen | Temps moyen (s) |",
        "|---|---|---|---|---|",
    ]
    for lang in ("fr", "ar", "tn", "en"):
        vals = by_lang.get(lang, [])
        if not vals:
            rows.append(f"| {lang} | 0 / 10 | à mesurer | à mesurer | à mesurer |")
        else:
            n = len(vals)
            rows.append(
                f"| {lang} | {n} / 10 | {sum(v[0] for v in vals)/n:.1%} | {sum(v[1] for v in vals)/n:.1%} | {sum(v[2] for v in vals)/n:.2f} |"
            )
    return rows


def main() -> None:
    data = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))
    phrases = data["phrases"]
    available = sum(1 for p in phrases if (EVAL_DIR / p["fichier"]).exists())
    print(f"Phrases dans le manifeste : {len(phrases)} ; fichiers audio trouvés : {available}")
    models = [
        ("Tunisien / Arabe (C2)", "modeles/whisper-tn-int8", "ar"),
        ("Français / Anglais (C2)", "large-v3-turbo", None),
        ("Repli rapide Derja", "TheBiggyBang/whisper-small-tunisian-derja-ct2", "ar"),
    ]
    for label, target, lang in models:
        if target.startswith("modeles/") and not (ROOT / target).exists():
            print(f"[IGNORÉ] Modèle absent : {target}")
            continue
        print("\n".join(evaluate_model(label, target, phrases, language=lang)))
        print()


if __name__ == "__main__":
    main()
