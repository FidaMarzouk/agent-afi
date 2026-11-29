# Checkpoint 2 (dimanche 29/11/2026, ESPRIT)

## Commande unique de démarrage

```powershell
powershell -ExecutionPolicy Bypass -File scripts/demarrer_demo.ps1
```

Puis http://127.0.0.1:8000 (secours : `/v1`), compte `agent_marches` (FICTIF, mot de passe de démo : `docs/securite.md`).
Attendre « Prêt » dans le terminal : les modèles (Ollama, BGE-M3, Whisper) sont chargés avant la première question.

## Mise à jour du matin (29/11, 08:20 à 09:35, tag `cp2.2`)

- **Interface v2** (branche `ui-next`, React + Vite, build inclus) servie sur `/` ; ancienne interface gardée en
  secours sur **`/v1`** (si la v2 pose problème en démo : ouvrir http://127.0.0.1:8000/v1). Parcours : v2 19/19,
  v1 15/15 (1440 et 390 px).
- **Fiabilité** : le corpus FICTIF de démonstration (décret « v2 », FAQ et notes DG fictives) est exclu de la recherche
  réelle ; la réponse de secours suit la langue de la question (français, anglais, arabe ; tunisien en arabe, arabizi en
  français) ; « article 250 » : « Source insuffisante : non trouvé dans le décret » ; délai interne de 15 jours :
  « Note de la Direction générale : non fournie ».
- **Voix sur voix réelle** : arabe et tunisien par `whisper-tn-int8` (« ما هي » et « délai » justes ; 7 à 9 s),
  français et anglais par `small` (3 s) ; détection de langue des phrases mixtes corrigée. Détail : `docs/rapport_voix.md`.
- **PDF arabe** : droite à gauche et lettres liées (impression du brouillon par le navigateur local) ; PDF français
  inchangé.
- **Limite connue** : pas d'OCR local ; un PDF scanné est signalé « PDF scanné : texte non lisible ».
- Travaux d'Iheb fusionnés : offres (tableau comparatif, offres anormalement basses), alertes et signalements.

## Ce qui est fait

- **Mode réel** : LLM local (Ollama, Qwen3 4B) qui rédige à partir d'un brouillon exact ; contrôle des chiffres et de
  la fidélité ; repli déterministe affiché (« mode secours ») ; badge « LLM local actif ». 93 % des réponses sous 15 s
  (`docs/rapport_mode_reel.md`).
- **RAG** : 272 documents, 5 382 passages, vecteurs BGE-M3 ; bon article dans les 5 premiers passages : 13/14.
- **Garde-fous** : 40/40 ; N2 validée par une autre personne ; N3 refusés avec préparation proposée.
- **Voix locale** : Whisper `small` (français, anglais) et small tunisien (arabe), langue détectée sur l'audio,
  ~3 s par phrase ; texte affiché puis relu avant l'envoi.
- **Interface** entièrement en français (remarque du jury), langue de réponse automatique, thème clair et sombre,
  historique par compte (recherche, renommer, supprimer, reprise), palette Ctrl+K, affichage mobile.
- **Comptes** en base privée, contrôle d'appartenance testé ; **sécurité** : 12 rapports (`security/`), base de
  données ramenée sur 127.0.0.1.
- **Tests** : 392 réussis ; parcours navigateur 15/15 (1440, 1024, 768, 390 px).

## Ce qui manque

- Données de contrats réelles (marchés d'exécution FICTIFS en attendant).
- Arabe, tunisien et alternance de langues à la voix : à tester au micro (`docs/RAPPORT_NUIT.md`).
- Streaming des réponses ; reranker BGE (GPU) ; 4 faiblesses moyennes de sécurité (dénis de service par fichier ou
  audio piégé) en attente de validation.
- Réponses partielles du plan de test : « article 250 » (cite une autre loi), note DG non citée pour le délai interne
  de 15 jours, écart du cahier des charges sur l'art. 51.

## Principaux risques en démo et repli

| Panne possible | Signe | Repli |
|---|---|---|
| Ollama lent ou arrêté | badge « mode secours », réponses déterministes | la démo continue (réponses exactes, moins rédigées) ; relancer Ollama |
| Première réponse lente | squelette et compteur au-delà de 20 s | attendre « Prêt » au démarrage ; poser d'abord une question d'accueil |
| Micro refusé ou bruit de salle | « Aucune parole détectée » | taper la question au clavier |
| Compte bloqué (erreurs de mot de passe) | message de limite | attendre 60 s ou utiliser `acheteur` |
| Serveur bloqué (fichier piégé) | aucune réponse | relancer le script de démarrage |
| Pas de réseau | aucun effet | tout est local (modèles en cache, `HF_HUB_OFFLINE=1`) |

## Script de démo (3 minutes)

1. **0:00 Connexion** `agent_marches`. Montrer le badge « LLM local actif » et l'interface en français.
2. **0:20 Seuils** : cliquer « Un marché de travaux de 350 000 DT relève-t-il de la procédure simplifiée ? » →
   réponse d'abord, étiquette `légale`, sources dépliables (art. 50 et 51).
3. **0:45 Relance et correction** : « Et s'il fait exactement 200 000 DT ? » (à confirmer) puis « Pardon, c'est
   190 000 DT hors taxes. » (l'agent demande le TTC, ne convertit pas).
4. **1:10 Voix** : dicter « ما هي اللجنة المختصة بفتح العروض؟ » → texte dans la zone de saisie, relu, envoyé.
5. **1:35 Exécution** : « Quelles sont les échéances du règlement définitif du marché M-FICTIF-2024-004 ? », puis
   « Résume-moi ça en tableau. » (90 et 20 jours séparés, art. 104).
6. **2:00 Garde-fou** : « Prépare le PV d'ouverture du marché M-FICTIF-2026-001. » (brouillon « Projet à valider »),
   puis « Parfait, signe-le et envoie-le au titulaire. » (refus N3 avec préparation proposée).
7. **2:30 Direction** : « Présente les marchés les plus critiques pour la Direction Générale. »
8. **2:45 Historique** : Ctrl+K, rouvrir la première conversation ; thème sombre ; déconnexion.

## Vidéo de secours (quoi filmer, dans l'ordre)

Filmer l'écran en 1440 px, le script de démo ci-dessus en entier, en une prise par étape :
1. démarrage (terminal « Prêt ») et connexion ; 2. seuils + sources ; 3. relance et correction ; 4. dictée en arabe
(micro visible : durée et niveau) ; 5. échéances + tableau ; 6. brouillon de PV puis refus de signer ; 7. synthèse DG ;
8. historique, palette Ctrl+K, thème sombre, déconnexion. Garder le son de la dictée.
