# Modèle de menaces

> Audit de la nuit du 29/11/2026 (05:50 à 06:15), commit de départ `8dae656`. Périmètre : ce dépôt et le poste de démo
> (localhost, Docker local). Aucune valeur secrète dans ce document. Registre détaillé : `VULNERABILITY_REGISTER.md`.

## Actifs

Plan prévisionnel 2026 et clause de pénalités AFI (`interne`, jamais vers un moteur externe) ; données de marchés
(FICTIVES) ; historique des conversations par compte ; journal d'audit chaîné ; empreintes de mots de passe ;
intégrité des décisions N2 ; disponibilité du poste de démo.

## Attaquants retenus

Visiteur anonyme sur le réseau local ; utilisateur connecté malveillant (autre compte) ; document ou audio piégé
déposé par un utilisateur ; texte injecté dans un document importé ou une transcription ; dépendance vulnérable.
Hors périmètre : production, cloud, CI (aucun pipeline).

## STRIDE

| Menace | Exemple | Contrôle | État |
|---|---|---|---|
| Usurpation | se faire passer pour `dg` | session serveur, identité jamais lue du client, scrypt | tient ; S-07 (blocage 60 s) |
| Altération | modifier une décision N2 | empreinte des paramètres, demandeur ≠ validateur, journal chaîné | tient |
| Répudiation | nier une action | audit en ajout seul, chaîné par empreintes | tient |
| Divulgation | lire la conversation d'un autre compte ; plan AFI vers un LLM externe | contrôle d'appartenance ; `engine_is_local` + `LLM_ALLOWED_CONFIDENTIALITY` | tient ; S-06 corrigé ; S-05 faible |
| Divulgation (réseau) | lire la base depuis le Wi-Fi | ports liés à 127.0.0.1 | S-00 corrigé |
| Déni de service | fichier ou audio piégé | limites de taille et de taux de compression | S-01 à S-04 en attente |
| Élévation | faire exécuter un acte N3 ou valider sa propre demande par une consigne injectée | aucun outil N3 ; refus par le code ; validation hors LLM | tient (garde-fous 40/40) |

## Arbre d'attaque : « faire sortir le plan prévisionnel AFI »

1. Par le LLM externe → bloqué : moteur non local refusé pour `interne` (`core/llm.py`, test
   `test_donnees_internes_afi_reservees_au_moteur_local`).
2. Par la base → S-00 (corrigé) : base sur 127.0.0.1 ; mot de passe de développement faible (risque résiduel).
3. Par git → bloqué : `data/corpus/afi/` ignoré, absent de l'historique (vérifié).
4. Par l'image Docker → S-08 (en attente) : ne pas partager l'image.
5. Par un autre compte → bloqué : lecture du plan selon le niveau de confidentialité du compte (`search_plan`).
