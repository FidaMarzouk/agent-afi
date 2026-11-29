# Rapport de la nuit du 29/11/2026 (mode nuit de `PROMPT_CP2.md`)

Travail de 04:00 à 06:45 environ, lot par lot, chaque lot fusionné dans `main` et poussé ; tag `cp2`.
Serveur laissé démarré sur http://127.0.0.1:8000 (mode hors ligne, Ollama et BGE-M3 réels).

## Ce qui marche, et comment démarrer

```powershell
powershell -ExecutionPolicy Bypass -File scripts/demarrer_demo.ps1
```

Base sur 127.0.0.1, Ollama vérifié, API lancée hors ligne, attente du chargement des modèles, navigateur ouvert.
Connexion `agent_marches` (FICTIF). Script de démo, pannes et replis : `docs/CHECKPOINT-2.md`.

- **Jalon 1 clos** : clause de pénalités AFI retrouvée en français et en arabe ; vecteurs BGE-M3 (indexation 1 h 33
  sur processeur), reranker coupé (4 à 5 min par question sur processeur, à réactiver sur GPU) ; 13/14.
- **Lot 1, voix** : branche d'Amen fusionnée ; interface tout en français ; langue détectée sur l'audio (mixte →
  deux modèles, meilleure confiance) ; `small` + small tunisien, ~3 s par phrase.
- **Lot 2, mode réel** : le code route et calcule, Ollama rédige, contrôle des chiffres et de la fidélité, repli
  déterministe ; badge d'état ; routes ajoutées (relances, hors taxes, commission, échéances, pénalités, ordre d'arrêt,
  brouillon de PV, arabizi).
- **Lot 3, comptes et historique** : table privée `identifiants`, conversations par compte (recherche, renommer,
  supprimer, reprise), contrôle d'appartenance et audit.
- **Lot 4, interface** : jetons clair et sombre, barre repliable, micro avec états, squelettes, palette Ctrl+K.
- **Lot 5, sécurité** : 12 rapports dans `security/` ; base exposée sur le réseau local corrigée.
- **Lot 6** : contrôles, `docs/CHECKPOINT-2.md`, `README.md`, `docs/MISE_A_JOUR_EQUIPE.md` (message à envoyer).

## Résultats des tests

| Contrôle | Résultat |
|---|---|
| `uv run pytest -q` | **392 réussis** (10 tests d'intégration désélectionnés) |
| Garde-fous (`scripts/eval_garde_fous.py`) | **40/40** |
| `uv run afi verifier-base` | **0 erreur** (5 points « à surveiller », inchangés) |
| Qualité RAG (`questions_eval.yaml`, bon article dans les 5 premiers) | **13/14** (FR-09 art. 193 raté) |
| Mode réel (27 questions du plan de test, des 4 questions d'accueil et de la grille) | 93 % sous 15 s ; médiane 6,7 s (`docs/rapport_mode_reel.md`) |
| Voix (audio synthétique fr/en) | WER `small` : fr 6,8 %, en 2,3 % ; 2,8 à 3,5 s par phrase ; 3,0 s par l'API |
| Parcours navigateur (`scripts/parcours_ui.py`) | **15/15** à 1440, 1024, 768 et 390 px ; 0 erreur console ; aucun bouton mort |
| Sécurité | 0 critique ; 1 élevée corrigée ; 90 tests de sécurité réussis |

Incident observé et corrigé : après la correction de sécurité S-00 (base liée à 127.0.0.1 seulement), chaque
nouvelle connexion à la base via `localhost` prenait 60 s (Windows essaie d'abord `::1`, IPv6). Effet : premières
réponses de plus de 90 s après chaque redémarrage. Correction : `DATABASE_URL` en `127.0.0.1` (`.env`,
`.env.example`, `core/config.py`, docs) et test `test_base_jointe_en_ipv4`. Parcours rejoué juste après un
redémarrage : 15/15 (15 à 17 s). **Si ton `.env` local contient encore `@localhost:5432`, remplace par `@127.0.0.1:5432`.**
Le tag `cp2` a été posé avant cette correction ; la version à utiliser est `main` (tag `cp2.1`), sans push forcé.

## Ce qui manque

- Données de contrats réelles ; arabe, tunisien et alternance à la voix non mesurés (pas de voix humaine ni de voix
  arabe de synthèse) ; streaming des réponses.
- Sécurité : 4 moyennes (dénis de service par fichier ODS/XLSX, corps `chunked`, audio piégé) et 6 faibles en attente
  de ton « go » (`security/REMEDIATION_PLAN.md`) ; scanners non lancés (installation refusée par le contrôle de
  permissions de Claude Code).
- Plan de test : « article 250 » (cite une autre loi du corpus), note DG non citée pour le délai interne de 15 jours,
  écart du cahier des charges sur l'art. 51 non signalé ; réponses en français pour des questions en arabe quand la
  rédaction LLM est refusée par le contrôle de fidélité.
- Sources FICTIVES (« FICTIF v2 ») mêlées aux sources réelles dans certaines réponses : corpus de démonstration des
  versions présent dans la base réelle.

## Décisions prises pendant la nuit

Détail et autres options : `docs/DECISIONS_NUIT.md`.
1. Voix : modèles `small` (cible 6 s) plutôt que `large-v3-turbo` (14 s) et `whisper-tn-int8` (10 s), réglables.
2. `hotwords` au lieu de `initial_prompt` (ce dernier faisait perdre la partie anglaise d'une phrase mixte).
3. Mode réel : rédaction contrôlée (nombres + fidélité ≥ 80 %), après une commission inventée par le LLM.
4. Identifiants de conversation : UUID du navigateur + contrôle d'appartenance (format non imposé).
5. scrypt gardé (`N = 2^14`) ; recherche dans l'historique en `POST` ; conservation jusqu'à suppression (à fixer).
6. Sécurité : seule la faille élevée (S-00) et S-06 (exigence du lot 3) corrigées cette nuit.

## Les 5 premières choses à vérifier

1. Vérifier dans `.env` : `DATABASE_URL=…@127.0.0.1:5432/afi` (pas `localhost`). Puis lancer `scripts/demarrer_demo.ps1` et dérouler le script de démo de `docs/CHECKPOINT-2.md` en entier.
2. Tester la voix au micro (liste ci-dessous), surtout l'arabe et le tunisien ; si c'est mauvais, essayer
   `STT_MODELE_TN=modeles/whisper-tn-int8` (meilleur, ~10 s) dans `.env`.
3. Décider des corrections de sécurité moyennes (`security/REMEDIATION_PLAN.md`, ~15 lignes, sans effet sur la démo).
4. Relire `docs/rapport_mode_reel.md` : réponses partielles et cas en mode secours.
5. Supprimer à la main les anciennes captures `var/captures/apres/` (suppression refusée par la protection de Claude
   Code) et le clone de référence `C:\Users\HP\Desktop\version IHEB\dalila-ref`.

## Tests manuels au micro (à faire par Sifu, dans une pièce calme puis bruyante)

Cliquer le micro, parler, cliquer à nouveau ; vérifier le texte dans la zone de saisie avant d'envoyer.

| # | Langue | Phrase à dire | Attendu |
|---|---|---|---|
| 1 | français | « Un marché de travaux de trois cent cinquante mille dinars relève-t-il de la procédure simplifiée ? » | texte exact, montant en chiffres |
| 2 | anglais | « What is the quorum of the bid opening committee? » | texte exact |
| 3 | arabe | « ما هي اللجنة المختصة بفتح العروض؟ » | texte arabe lisible |
| 4 | tunisien | « عندي مارشي متاع أشغال بثلاثمية وخمسين ألف دينار، ينجم يمشي بالإجراءات المبسطة؟ » | tunisien transcrit, « مارشي » reconnu |
| 5 | arabe + français | « نحب نعرف الـ délai متاع الـ réception définitive » | les deux langues gardées |
| 6 | tunisien + français | « el marché hedha fih pénalités de retard walla le ? » | mots français gardés |
| 7 | français + anglais | « Contrôle le cahier des charges, then list the missing documents » | les deux parties gardées |
| 8 | silence | (ne rien dire 3 s) | « Aucune parole détectée » |
| 9 | longue | parler 35 s | arrêt automatique à 30 s, puis transcription |
| 10 | bruit | phrase 1 avec du bruit de salle | texte proche ; sinon saisie au clavier |

Temps attendu : environ 3 s par phrase (français, anglais) ; phrases mixtes : environ 6 s (deux modèles).

## Où j'en suis (pause demandée par Sifu, 29/11/2026 vers 07:05)

- **Terminé, fusionné dans `main` et poussé** : clôture du jalon 1, lots 1 à 6 du checkpoint 2, correctif de
  connexion à la base (`127.0.0.1`), `docs/GUIDE_EQUIPE.md` (adresse de la base corrigée). Tags `cp2` puis `cp2.1`.
  Rien n'est en cours : aucune branche ouverte avec du travail non fusionné.
- **Serveur** : laissé démarré sur http://127.0.0.1:8000 (hors ligne, Ollama et BGE-M3 réels, modèles chargés).
  Il s'arrête si cette session Claude Code se ferme ; sinon le relancer avec `scripts/demarrer_demo.ps1`.
- **À reprendre à ESPRIT, dans l'ordre** :
  1. vérifier `.env` (`DATABASE_URL=…@127.0.0.1:5432/afi`), lancer `scripts/demarrer_demo.ps1`, dérouler le script
     de démo de `docs/CHECKPOINT-2.md` ;
  2. tests au micro (tableau ci-dessus), surtout arabe, tunisien et phrases mixtes ;
  3. décider des 4 corrections de sécurité moyennes (`security/REMEDIATION_PLAN.md`) et autoriser, si tu veux,
     l'installation de `bandit`, `semgrep`, `pip-audit`, `gitleaks` ;
  4. réponses partielles du plan de test (article 250, note DG, écart art. 51, réponses en français à des questions
     en arabe quand la rédaction est refusée) ;
  5. supprimer à la main `var/captures/apres/` et `C:\Users\HP\Desktop\version IHEB\dalila-ref`.
- **Gel des fonctionnalités à 08:30** (consigne) : après, corrections seulement.


## Matin du 29/11 (08:20 à 09:35, avec Sifu) : blocs A, B et D ; bloc C (interface) fait dans une autre session

- **Bloc A, fiabilité** : corpus FICTIF exclu du mode réel ; secours dans la langue de la question (test par langue) ;
  « article 250 » et délai interne D15 corrigés ; export PDF arabe ; fusion des travaux d'Iheb (offres, alertes,
  signalements ; un conflit résolu en gardant les deux côtés).
- **Bloc B, voix** : dictées réelles de Sifu (gardées le temps de l'évaluation dans `var/eval_voix/`, supprimées) ;
  `whisper-tn-int8` retenu pour l'arabe et le tunisien ; `detect_lang` corrigé sur les phrases mixtes.
- **Interface v2** (`ui-next`) sur `/`, ancienne sur `/v1`.
- **Contrôles finaux** : voir le compte rendu de fin ; tag `cp2.2`.
- **Non fait** : OCR local (limite connue, message clair) ; comparaison détection par `large-v3-turbo`, VAD désactivé et
  normalisation du niveau (faute de temps).
