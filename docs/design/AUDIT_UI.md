# Audit de l'interface (CP2, lot 4, nuit du 29/11/2026)

Référence : `docs/directives/DIRECTIVE_DESIGN.md`, appliquée dans le cadre de `PROMPT_CP2.md` (HTML, CSS et JS servis
par FastAPI, sans build ni CDN, CSP inchangée, charte AFI). Motifs étudiés chez Dalila : `docs/design/REFERENCES_DALILA.md`.

Vérification :
- `scripts/parcours_ui.py` (Edge sans fenêtre, micro simulé) : connexion → question → voix → réponse → palette →
  historique → thème → déconnexion. **15/15 à 1440, 1024 et 390 px**, 0 erreur de console, aucun bouton mort
  (bouton visible sans action, contrôlé par `getEventListeners`).
- `scripts/capture_ui.py` : captures avant (`var/captures/avant/`) et après (`var/captures/lot4/`), clair et sombre,
  1440, 1024, 768 et 390 px, 0 erreur de console. Les captures restent hors dépôt (`var/`).

Légende : **fait** ; **non pertinent** (pourquoi) ; **reporté** (pourquoi).

| Point de la directive | État | Détail |
|---|---|---|
| 1. Philosophie (moins mais mieux, pas d'esthétique IA générique) | fait | verre décoratif retiré (contraste en sombre), une seule couleur d'action (bleu de la charte), aucun dégradé ajouté |
| 2. Typographie | fait | Arial / police système (charte), arabe en repli système ; échelle `--fs-xs` à `--fs-xl` |
| 2. Espacements 4/8 px | fait | jetons `--s1` à `--s6` (4 à 32 px) ; anciens composants pas tous convertis (reporté, sans effet visible) |
| 2. Surfaces et profondeur | fait | `--bg`, `--surface`, `--surface-2`, `--surface-3`, bordures ; ombre seulement pour l'élévation (`--shadow-pop` : palette, toasts, tiroir) |
| 2. Couleurs sémantiques, clair et sombre | fait | `--accent`, `--success`, `--warning`, `--danger`, `--muted` ; thème sombre par choix (bouton ◐, mémorisé) ou préférence du système ; logo sur pastille blanche, jamais recoloré |
| 2. Composants cohérents | fait | boutons (primaire, discret, icône, danger), états survol, focus, actif, désactivé |
| 3. Micro-interactions | fait | pression des boutons, apparition des messages, toasts, palette ; `prefers-reduced-motion` coupe tout |
| 3. Glisser-déposer, graphiques interactifs, menus contextuels | non pertinent | dépôt de fichier déjà présent ; pas de graphique dans le chat ; actions directes plutôt que menus |
| 4. Barre latérale repliable | fait | bouton ⇤ (bureau, mémorisé), tiroir avec voile sur mobile, fermeture par Échap ou clic |
| 4. Palette de commandes Ctrl+K | fait | recherche floue, commandes (nouvelle conversation, recherche, dictée, thème, historique, déconnexion) et conversations ; flèches, Entrée, Échap ; focus gardé dans la fenêtre |
| 4. Panneaux redimensionnables, favoris, espaces de travail, fil d'Ariane | non pertinent | un seul écran de discussion ; ajouter ces éléments n'aiderait pas l'utilisateur (la directive le demande elle-même) |
| 5. Historique (renommer, rechercher, supprimer) | fait | lot 3 ; groupes Aujourd'hui, Hier, 7 derniers jours, Plus ancien |
| 5. Annuler / rétablir, édition multiple, vues sauvegardées | non pertinent | les actions sur les marchés passent par la validation N2, pas par l'interface |
| 6. Tableaux lisibles | fait | défilement horizontal, en-têtes contrastés ; tri et filtres reportés (tableaux courts dans les réponses) |
| 7. États : vide, chargement, erreur, succès | fait | accueil avec suggestions ; squelette + compteur de secondes pendant la réponse ; délai de 90 s et serveur injoignable distingués ; toasts typés (erreur en rouge) ; bulle bordée en « mode secours » |
| 7. Micro : enregistrement, durée, niveau, arrêt, transcription, texte modifiable | fait | bandeau sous la saisie : point rouge, durée, niveau sonore, consigne d'arrêt ; puis « Transcription en cours… » ; le texte arrive dans la zone de saisie, l'utilisateur le relit et l'envoie |
| 7. Messages : réponse d'abord, étiquettes, sources dépliables, copier, « Projet à valider », cartes N2 | fait | la vue se place sur le début de la réponse (et non sur le bas du fil) |
| 8. Affichage adapté 1440, 1024, 768, 390 px | fait | tiroir sous 900 px ; saisie et bulles resserrées sous 480 px |
| 9. Accessibilité | fait | clavier complet, focus visible, ARIA (palette `combobox`/`listbox`, `aria-expanded`, `aria-pressed`, statut du micro en `aria-live`), lien d'évitement ; contraste AA des textes en clair et en sombre (texte courant foncé ou clair, couleurs de charte faibles réservées aux bordures) ; audit par lecteur d'écran réel : reporté |
| 10. Qualité : 0 erreur console, aucun bouton mort, pas de fausse interaction | fait | vérifié par `scripts/parcours_ui.py` |
| 11. Performance | fait | aucun fichier ajouté ; pas de bibliothèque ; animations CSS courtes |
| Effet verre | non pertinent | retiré : la directive prime sur l'ancien choix, et il gênait la lisibilité en sombre |
