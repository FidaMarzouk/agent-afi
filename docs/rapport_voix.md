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


---

## 4. Mesures sur le PC de démo et choix final (Sifu, nuit du 29/11, lot 1 de `PROMPT_CP2.md`)

> Processeur seul (`int8`, 16 cœurs logiques), la carte graphique de 4 Go reste à Ollama. Audio **synthétique**
> (voix Windows Hortense fr-FR et Zira en-US, 16 kHz mono) pour les 10 phrases `fr` et les 10 phrases `en` de
> `phrases_eval.yaml` : aucune voix humaine enregistrée, et aucune voix de synthèse arabe sur ce PC.
> Fichiers et script de mesure : `var/voix_synth/` (hors dépôt).

| Modèle | Langue | WER | CER | Temps moyen par phrase (≈ 5 s d'audio) | Mémoire |
|---|---|---|---|---|---|
| `large-v3-turbo` | fr | 4,7 % | 3,4 % | **14,3 s** (détection 7 s + transcription 7 s) | ~1,0 Go |
| `large-v3-turbo` | en | 1,4 % | 2,0 % | **14,4 s** | ~1,0 Go |
| `small` (multilingue) | fr | 7,5 % (6,8 % avec `hotwords`) | 4,4 % | **2,8 s** | ~0,4 Go |
| `small` (multilingue) | en | 2,3 % | 2,3 % | **3,5 s** | ~0,4 Go |
| `whisper-small-tunisian-derja-ct2` | fr | 50,3 % (le français est détecté comme de l'arabe, 9 fois sur 10) | 49,8 % | 3,6 à 5,6 s | ~0,45 Go |
| `whisper-small-tunisian-derja-ct2` | en | 2,3 % | 2,3 % | 3,6 s | ~0,45 Go |

- **Cible (6 s pour 10 s d'audio) :** `large-v3-turbo` la manque sur ce processeur (l'encodeur coûte environ 7 s par
  passage, plus de threads n'y change presque rien : 7,5 s à 16 threads, 9,6 s à 4). `small` la tient : chaîne
  complète « détection + transcription » mesurée sur 8 à 12 s d'audio : **3,0 à 3,4 s**.
- **Choix (défauts de `apps/api/voix_engine.py` et `.env.example`) :** `STT_PROVIDER=local` ;
  détection de la langue et français / anglais : `small` ; arabe et tunisien : `whisper-small-tunisian-derja-ct2`
  (repli prévu par la consigne, ~3,6 s). `large-v3-turbo` et `modeles/whisper-tn-int8` restent réglables dans `.env`
  (meilleure qualité attendue, mais 14 s ou plus par phrase sur ce processeur).
- **Mode automatique seul** (remarque du jury) : la langue est détectée sur l'audio ; arabe → modèle tunisien ;
  français / anglais → `small` ; détection incertaine (< 0,7, phrase mixte) → les deux modèles, on garde la meilleure
  confiance moyenne (`avg_logprob`) ; surcoût : une transcription de plus (~3 s). Test : `test_routage_automatique_de_la_voix`.
- **Termes métier :** `hotwords` seuls. Avec `initial_prompt`, la partie anglaise d'une phrase mixte français + anglais
  disparaissait (« contrôle le cahier des charges… What quorum… » → seule la partie française) ; les `hotwords` la
  gardent, à WER égal.
- **Préchauffage :** les deux modèles sont chargés au démarrage du serveur (le premier appel prenait 9,3 s au lieu de 2,8 s).
- **Non mesuré, à faire au micro par l'équipe :** arabe standard, tunisien et phrases à alternance (AR+FR, TN+FR,
  FR+EN) : pas d'enregistrement humain ni de voix arabe de synthèse sur ce PC. Liste des tests manuels :
  `docs/RAPPORT_NUIT.md`.

## 5. Voix réelle (Sifu, 29/11/2026, 08:55 à 09:05, micro du PC de démo)

Enregistrements faits dans l'interface, gardés temporairement avec son accord (`STT_EVAL_DIR=var/eval_voix`, désactivé
par défaut, dossier supprimé après l'évaluation). Phrases du tableau de `docs/RAPPORT_NUIT.md`.

| Phrase | Combinaison du matin (small + small tunisien) | Retenue (small + whisper-tn-int8) |
|---|---|---|
| 1 français | juste (2,8 s) | inchangée (3,0 s) |
| 2 anglais | juste (2,7 s) | inchangée (2,9 s) |
| 3 arabe « ما هي اللجنة المختصة بفتح العروض » | « ما هي » mal écrit à chaque essai ; CER 15 %, WER 54 % | **CER 3 %, WER 12 %** (« ما هي » juste) ; 7,3 s |
| 4 tunisien | CER 3 %, WER 33 % | CER 11 %, WER 25 % (« marché » en lettres latines) ; 9 s |
| 5 arabe + français « … ال délai متاع ال réception définitive » | « délai » mal reconnu ; CER 30 %, WER 38 % ; une fois lue comme du polonais | **CER 11 %, WER 19 %** (« délai » juste) ; 7,4 à 8,6 s |
| 6 tunisien + français | CER 51 % (français écrit en arabe) | **CER 20 %** (« pénalité de retard » en lettres latines) ; 8,5 s |
| 7 français + anglais | juste | inchangée (deux modèles, 10 s) |
| 8 silence | « Aucune parole » attendu | non retesté |

- **Choix** : arabe et tunisien, même mêlés de français, vers `modeles/whisper-tn-int8` (repli automatique sur le small
  tunisien si le dossier converti manque) ; détection incertaine hors arabe : les deux modèles, le modèle français /
  anglais borné à fr ou en. Temps : 3 s (fr, en), 7 à 9 s (arabe, tunisien), 10 s (phrases mixtes fr+en).
- **Hotwords complétés** (« ما هي », « délai ») : gain sur la phrase 3 avec le small, perte sur la phrase 5 : non retenus.
- **Non comparé faute de temps** : détection par l'encodeur de `large-v3-turbo` (7 s de plus par phrase sur ce
  processeur, mesuré cette nuit), VAD désactivé, normalisation du niveau. Le filtre VAD reste activé ; l'audio est
  déjà converti en 16 kHz mono.
- **Détection de langue du texte** (`detect_lang`) : phrases arabes mêlées de français classées « tunisien » (et non
  arabizi ou français) ; arabizi reconnu avec deux marqueurs tunisiens ; tests sur les transcriptions réelles.
