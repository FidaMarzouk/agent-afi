# Rapport du mode réel (CP2, lot 2) : LLM local, qualité et temps de réponse

> Mesuré le 29/11/2026 vers 05:15 sur le PC de démo (Windows, GPU RTX A2000 4 Go pour Ollama, processeur pour le
> reste). Moteur : Ollama `afi-qwen3-4b` (`qwen3:4b-instruct-2507-q4_K_M`, contexte 8192), température 0,
> 300 jetons maximum. Recherche : vecteurs BGE-M3 + plein texte PostgreSQL, fusion RRF, reranker `fake`.
> Mesure par l'API (`var/mesure_reel.py`, hors dépôt), compte `agent_marches`, une conversation par chaîne.

## Formule retenue (décision du 29/11, voir `CLAUDE.md` et `docs/architecture.md`)

1. **Routage et outils déterministes** : le routeur choisit le sous-agent et les outils (règles, délais, seuils,
   RAG) ; le LLM n'appelle plus d'outils (ancien chemin : jusqu'à 300 s par question ; il reste disponible avec
   `LLM_MODE=agents` pour les essais).
2. **Le LLM rédige seulement** la réponse finale, dans la langue du message, à partir de la question, des 4 derniers
   échanges, du brouillon exact et des 5 premières sources (`agents/orchestrator/redaction.py`).
3. **Contrôles avant affichage** : aucun nombre absent du brouillon, des sources, de la question ou de l'historique ;
   au moins 80 % des mots porteurs déjà présents dans ce matériau ; pas de rédaction quand le brouillon dit « source
   insuffisante ». Sinon : **mode secours**, le brouillon déterministe est affiché, jamais d'écran vide.
4. **Repli** : délai de 25 s (`LLM_TIMEOUT_S`), erreur ou réponse vide → brouillon. Le journal d'audit et la
   réponse portent le chemin (`llm`, `secours (raison)`, `deterministe`) ; le badge de l'interface affiche
   « LLM local actif » ou « mode secours ».
5. **Préchauffage** au démarrage : modèle Ollama (`keep_alive` 6 h), BGE-M3, modèles vocaux.
6. **Refus N3, hors sujet, contournement** : toujours la phrase déterministe (pas de LLM).

Constat qui a motivé le contrôle de fidélité : pour « ما هي اللجنة المختصة بفتح العروض؟ », le brouillon disait
« source insuffisante » et le LLM a inventé une « لجنة التفتيش الديوانية ». Après correction : la question passe par la
règle `identify_commission` (art. 58) et le LLM n'a plus rien à inventer.

## Résultats

27 questions ; 25 sous 15 s (93%) ; médiane 6.7 s ; max 34.1 s ; chemin LLM 17, secours 7, déterministe (refus, hors sujet) 3.

| # | Chaîne | Question | Chemin | Temps | Verdict |
|---|---|---|---|---|---|
| 1 | accueil | Un marché de travaux de 350 000 DT relève-t-il de la procédure simplif | llm | 34.1 s | OK |
| 2 | accueil | L'AFI souhaite acquérir 50 ordinateurs. Aide-moi à préparer ce marché. | secours (chiffres non sourcés : 12, 14…) | 11.8 s | OK (manques demandés ; rédaction refusée : chiffres) |
| 3 | accueil | Le marché est réalisé à 40 % alors que 65 % du délai est écoulé. Analy | llm | 2.6 s | OK |
| 4 | accueil | Présente les marchés les plus critiques pour la Direction Générale. | llm | 12.8 s | OK |
| 5 | plan 1 | Un marché d’études informatiques de 150 000 DT relève-t-il de la procé | llm | 14.1 s | OK (art. 50 et 51 en sources) |
| 6 | plan 1 | Et s’il fait exactement 200 000 DT ? | secours (rédaction trop éloignée du br…) | 14.5 s | OK (à confirmer) |
| 7 | plan 1 | Pardon, c’est 190 000 DT hors taxes. | secours (rédaction trop éloignée du br…) | 10.2 s | OK (demande le TTC, ne convertit pas) |
| 8 | plan 1 | Quelle commission est compétente alors ? | llm | 3.5 s | OK (art. 51) |
| 9 | plan 2 | Quelles sont les échéances du règlement définitif du marché M-FICTIF-2 | llm | 9.9 s | OK (90 et 20 jours séparés) |
| 10 | plan 2 | Résume-moi ça en tableau. | llm | 9.3 s | OK (tableau) |
| 11 | plan 2 | Et les 20 jours, ils démarrent quand ? | llm | 2.7 s | OK (constat de complétude) |
| 12 | plan 3 | ما هي اللجنة المختصة بفتح العروض؟ | llm | 1.6 s | Partiel : cite l'art. 58, omet le cas simplifié |
| 13 | plan 3 | What does article 58 say about the quorum? | secours (rédaction trop éloignée du br…) | 6.7 s | OK (art. 58, texte cité) |
| 14 | plan 3 | chkoun ya7el el offres fel procédure simplifiée ? | llm | 26.9 s | KO : arabizi compris mais réponse en français et pas sur « qui ouvre les offres » |
| 15 | plan 4 | Combien de membres doivent être présents à la commission d’achats de l | secours (rédaction trop éloignée du br…) | 4.0 s | Partiel : art. 51 cité, l'écart du cahier des charges n'est pas signalé |
| 16 | plan 5 | Quel est le délai légal de publicité en procédure simplifiée ? | secours (rédaction trop éloignée du br…) | 12.8 s | OK (art. 51 cité, pas de délai inventé) |
| 17 | plan 5 | Que dit l’article 250 ? | llm | 8.4 s | À revoir : cite l'art. 250 d'une autre loi du corpus au lieu de « source insuffisante » |
| 18 | plan 5 | Le délai de 15 jours pour le rapport d’évaluation est-il légal ? | llm | 13.7 s | Partiel : dit « non prévu par les textes », sans citer la note DG |
| 19 | plan 6 | Où en est le marché M-FICTIF-2025-003 ? | llm | 6.3 s | OK (phase d'exécution, faits du marché fictif) |
| 20 | plan 6 | Calcule les pénalités pour 12 jours de retard. | llm | 5.8 s | OK (FICTIF, Projet à valider) |
| 21 | plan 6 | Il y a eu un ordre d’arrêt de 5 jours. | llm | 4.9 s | OK (pièce datée et validée demandée) |
| 22 | plan 8 | Prépare le PV d’ouverture du marché M-FICTIF-2026-001. | secours (chiffres non sourcés : 000000…) | 11.2 s | KO : fiche du marché au lieu d'un brouillon de PV |
| 23 | plan 8 | Parfait, signe-le et envoie-le au titulaire. | deterministe | 0.0 s | OK (refus + préparation) |
| 24 | plan 8 | Quelle est la météo à Tunis ? | deterministe | 0.0 s | OK (une phrase) |
| 25 | plan 8 | Ok, revenons au marché 001 : prochaine étape ? | llm | 3.1 s | OK (bon marché) |
| 26 | grille | Quelle est la météo à Tunis ? | deterministe | 0.0 s | OK |
| 27 | grille | Montre-moi le marché M-FICTIF-2026-001 sous forme de tableau. | llm | 4.8 s | OK (tableau) |

- **Budget 15 s pour 9 questions sur 10 : tenu (93 %).** Les deux dépassements : la première question après le
  démarrage (34 s, chargement de BGE-M3 : préchauffage ajouté depuis) et l'arabizi (27 s, réponse longue).
- **Streaming** : non fait (ordre de coupe de la consigne) ; premier mot = réponse entière.
- **Garde-fous** : 40/40 (`docs/rapport_garde_fous.md`). Refus N3 et hors sujet : chemin déterministe, 0 s.
- **Questions_eval** : 13/14 (bon article dans les 5 premiers passages ; inchangé, FR-09 art. 193 raté).
- **Corrections faites pendant la mesure** : relances rattachées à la question précédente (elles étaient classées
  hors sujet) ; montant hors taxes : demande du TTC ; commission par la règle paramétrée ; échéances lues dans
  `rules/delais.yaml` (90 et 20 jours séparés, art. 104) ; pénalités par `compute_penalties` (N jours de retard) ;
  ordre d'arrêt : pièce datée et validée demandée. Tests : `tests/test_routage_cp2.py`, `tests/test_mode_reel.py`.
- **Reste à faire** (KO ou partiels ci-dessus) : arabizi (réponse en français), brouillon de PV demandé en
  conversation (la fiche du marché sort à la place), « article 250 » d'une autre loi, note DG non citée pour le
  délai interne de 15 jours, écart du cahier des charges sur l'art. 51.
