# Rapport de choix et mesures — Voix locale (`amen-voix-locale`)

> Date : 29/11/2026 · Machine : CPU (`int8`, 4 threads), sans GPU afin de réserver les 4 Go de VRAM au moteur LLM local (Ollama).

---

## 1. Modèles évalués et licences

| Rôle | Modèle | Format | Taille / Mémoire (CPU `int8`) | Licence (fiche Hugging Face) |
|---|---|---|---|---|
| **Arabe & Tunisien (alternance codique)** | `oddadmix/Whisperv3-tunisian-codeswitch` → `modeles/whisper-tn-int8` | CTranslate2 `int8` (converti avec `tokenizer.json` + `preprocessor_config.json` 128 bandes) | `1 486,73 Mio` (`model.bin`) · RSS **`1 683,8 Mo`** (chargement `2,7–3,3 s`) | **Licence non affichée sur la fiche HF** (à vérifier avant toute mise en production hors hackathon ; modèle issu de Whisper large-v3, NADI 2026 Subtask 1.3, WER publié `15,22 %`). |
| **Français & Anglais** | `large-v3-turbo` (`mobiuslabsgmbh/faster-whisper-large-v3-turbo`) | CTranslate2 `int8` | RSS **`1 001,2 Mo`** (`+932,5 Mo`) | MIT (Whisper large-v3-turbo) |
| **Repli rapide (tunisien / arabe)** | `TheBiggyBang/whisper-small-tunisian-derja-ct2` | CTranslate2 `int8` | RSS **`413,5 Mo`** (`+344,5 Mo`) | Apache-2.0 |

---

## 2. Mesures préliminaires (latence CPU) et évaluation C4

Le jeu d'évaluation complet de 40 phrases FICTIVES (10 `fr`, 10 `ar`, 10 `tn`, 10 `en`) est prêt dans [`data/eval/voix/phrases_eval.yaml`](../data/eval/voix/phrases_eval.yaml) avec son script [`data/eval/voix/evaluer_voix.py`](../data/eval/voix/evaluer_voix.py).

### A. Mesures techniques réalisées sur CPU (`int8`, audio synthétique EN `7,12 s`, 1re exécution)

> Test technique de latence, mémoire et décodage sur « *Does a 350,000 dinar works contract fall under the simplified procedure?* » (synthèse Windows `System.Speech`, **ne remplace pas** les voix humaines de l'équipe).

| Modèle | Langue forcée / détectée | Temps (s) | Mémoire RSS | WER (synth. EN) | CER (synth. EN) | Remarque observée |
|---|---|---|---|---|---|---|
| `modeles/whisper-tn-int8` | `language="ar"` | `18,25 s` | `1 683,8 Mo` | `41,7 %` | `53,3 %` | Hallucination arabe ponctuelle (`"fiftyخity"`) sur de l'anglais pur ; confirme le routage vers `large-v3-turbo` pour `FR-EN`. |
| `modeles/whisper-tn-int8` | `language=None` (auto) | `27,03 s` | `1 683,8 Mo` | `41,7 %` | `53,3 %` | Détecte `ar` par défaut sur de l'anglais (biais du fine-tuning tunisien). |
| `large-v3-turbo` | `language=None` (`det=en`) | `28,57 s` | `1 001,2 Mo` | **`0,0 %`** | **`0,0 %`** | Transcription exacte (`350,000` inclus). `detect_language` seul : `14,65 s` (1,00 `en`). |
| `small-tunisian-derja-ct2` | `language="ar"` | **`3,56 s`** | **`413,5 Mo`** | — | — | **~5× plus rapide** sur CPU (`0,5×` temps réel), mais fort biais du `initial_prompt` français sur une entrée anglaise (`"d'offres..."`). |

### B. Tableau C4 — Voix humaines de l'équipe (40 phrases `data/eval/voix/phrases_eval.yaml`)

> **Statut : enregistrements humains de l'équipe en attente.** Déposez les WAV 16 kHz mono dans `data/eval/voix/audio/<id>.wav` (avec accord des participants) puis exécutez `uv run python data/eval/voix/evaluer_voix.py` pour remplir ce tableau.

| Modèle | Langue | Échantillons | WER moyen | CER moyen | Temps moyen (s) | Mémoire RSS |
|---|---|---|---|---|---|---|
| `modeles/whisper-tn-int8` | `ar` | 0 / 10 | à mesurer | à mesurer | à mesurer | `1 683,8 Mo` |
| `modeles/whisper-tn-int8` | `tn` | 0 / 10 | à mesurer | à mesurer | à mesurer | `1 683,8 Mo` |
| `large-v3-turbo` | `fr` | 0 / 10 | à mesurer | à mesurer | à mesurer | `1 001,2 Mo` |
| `large-v3-turbo` | `en` | 0 / 10 | à mesurer | à mesurer | à mesurer | `1 001,2 Mo` |
| `small-tunisian-derja-ct2` | `ar` | 0 / 10 | à mesurer | à mesurer | à mesurer | `413,5 Mo` |
| `small-tunisian-derja-ct2` | `tn` | 0 / 10 | à mesurer | à mesurer | à mesurer | `413,5 Mo` |

---

## 3. Choix et recommandation (section C1.2)

1. **Par défaut conservé : `STT_PROVIDER=navigateur`** dans `.env.example` (dictée instantanée pour la démo tant que les mesures C4 sur les voix humaines de l'équipe ne sont pas complètes et validées par Sifu avant 08:00 dimanche).
2. **En mode `STT_PROVIDER=local` :**
   - `large-v3-turbo` est validé sur `FR-EN` (`0,0 %` WER/CER sur le test synthétique, `1 Go` RAM).
   - Pour l'arabe/tunisien sur CPU `int8`, `whisper-tn-int8` (`~18 s` pour `7 s` d'audio, `1,68 Go` RAM) vs `small-tunisian-derja-ct2` (`3,56 s`, `413 Mo` RAM) devront être tranchés après mesure des 10 phrases `tn` et 10 phrases `ar` lues par l'équipe : si `whisper-tn-int8` dépasse ~15–20 s par question en démo CPU et que `small-derja-ct2` reste lisible sur le lexique AFI, basculer `STT_MODELE_TN=TheBiggyBang/whisper-small-tunisian-derja-ct2` ; sinon présenter `whisper-tn-int8` comme démonstration souveraine « en cours d'optimisation » avec ces chiffres mesurés.
3. **Remarque mémoire :** charger simultanément `whisper-tn-int8` (`1,68 Go`) et `large-v3-turbo` (`1,00 Go`) consomme `~2,7 Go` de RAM (dans la limite des `15,75 Go` disponibles, tout en laissant les `4 Go` de VRAM GPU libres pour Ollama).
