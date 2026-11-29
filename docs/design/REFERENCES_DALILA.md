# Références d'interface : projet « Dalila » (équipe C1)

Étude en lecture seule du dépôt public `emna-g/dalila-knowledge-rag`, branche `front` (commit `f0b9ad7`, 28/11).
La branche `main` n'a pas d'interface web. Seule l'interface a été lue. Aucun code n'a été exécuté. Aucun contenu,
aucune donnée et aucune base de connaissances de Dalila n'entrent dans notre projet.

Chemins abrégés dans le tableau : `D` = `frontend/app/src/dalila/Dalila.tsx`, `R` = `frontend/app/src/dalila/rendu.tsx`,
`I` = `frontend/app/src/index.css`, `W` = `frontend/public/dalila/dalila.js`, `WC` = `frontend/public/dalila/dalila.css`.

## Pile de Dalila

- Application : React 19, TypeScript, Vite 8, Tailwind CSS 4, framer-motion (animations), lucide-react (icônes), MapLibre (carte), polices Google Fonts (Lexend, Noto Kufi Arabic).
- Deuxième version sans framework : un widget en JS pur (`W`, `WC`), préfixé `dl-`, qui construit le DOM avec `textContent`.

## Tableau des motifs

| Motif d'interface | Ce que fait Dalila (fichier:ligne) | Repris chez nous ? | Pourquoi |
|---|---|---|---|
| Jetons de couleur avec un rôle par couleur | Variables commentées par rôle : action, lien, écoute, alerte (`I:4-30`, `WC:3-17`) | adapté | Même charte AFI. Nous avons déjà `:root` ; il manque le rôle écrit à côté de chaque jeton. |
| Indicateur d'attente avec étape et secondes | Libellé qui change toutes les 6 s, trois points, compteur de secondes (`D:103-111`, `D:370-378`) | oui | Notre modèle local répond lentement. Un compteur rassure et évite le double envoi. |
| Délai maximal d'appel | `AbortController` et minuteur de 90 s (`W:229-231`), message dédié au délai (`D:147`) | oui | Notre `api()` attend sans limite. Un délai clair vaut mieux qu'une page figée. |
| État du service dans l'en-tête | Pastille verte, orange ou rouge et bandeau « préparation » ou « hors service » (`D:79-89`, `D:238`, `D:272-276`) | adapté | Notre pastille `#modele` montre le moteur. Il lui manque l'état prêt / secours / absent en couleur. |
| Réponse de repli signalée | Bordure de couleur alerte sur la bulle en mode repli (`D:322`, `WC:119`) | adapté | Nous avons le badge « mode secours ». Une bordure le rend visible sans lire. |
| Défilement au début d'une longue réponse | `scrollIntoView` au début de la dernière réponse, pas au bas du fil (`D:91-99`) | oui | Nos réponses ont des blocs (sources, calculs). Aujourd'hui on arrive en bas et on remonte. |
| État vide avec cas d'usage groupés | Cartes par thème, icône colorée, questions en boutons (`D:280-311`) | adapté | Notre `.sugg` existe déjà. Grouper par sous-agent (Passation, Exécution, Direction) aide le jury. |
| Choix rapides sous la réponse | Boutons issus de la réponse, désactivés pendant l'attente (`R:71`, `D:324-333`, `WC:156-163`) | non | Notre sortie est structurée par le code, pas par balises dans le texte. À revoir si l'orchestrateur propose des suites. |
| Sources dans un encart distinct | Encart sable avec libellé « Sources » (`R:137-140`, `WC:150-154`) | non | Nos sources sont déjà dans un bloc repliable avec texte, article, version et lien. |
| Nombres avec unité mis en gras | Expression qui repère montants, durées, pourcentages (`R:17`, `R:82-92`) | non | Risque de mettre en valeur un chiffre non vérifié. Nos calculs ont leur propre bloc. |
| Avis utile / pas utile et commentaire | Pouces avec `aria-pressed`, champ de commentaire après « pas utile » (`D:195-205`, `D:349-364`) | adapté | Utile pour la grille du jury. Exige une route d'API et une ligne de journal : hors interface seule. |
| Consentement avant le micro | Encadré `role="dialog"` avant le premier accès, choix mémorisé (`D:190`, `D:381-392`) | adapté | Notre dictée navigateur envoie l'audio dehors. Un accord explicite au premier clic est plus juste qu'une note de bas de page. |
| Texte dicté relu avant envoi | La transcription remplit le champ, l'envoi reste manuel (`D:177-180`) | oui | Déjà notre comportement en voix locale ; à garder pour la voix navigateur. |
| Zone de saisie avec anneau de focus | `focus-within` : bordure et halo ; couleur « écoute » quand le micro est actif (`D:417-418`) | oui | Nous avons le halo. Il manque l'état micro actif sur la boîte entière. |
| Icône d'envoi retournée en RTL | `scaleX(-1)` en arabe (`D:432`, `WC:225`) | oui | Notre bouton est textuel ; utile si on passe à une icône. |
| Propriétés logiques pour le RTL | Marges et coins `ms-`, `me-`, `rounded-ee` ; bulle visiteur à gauche en RTL (`D:316`, `WC:114`) | oui | Déjà fait chez nous (`margin-inline`, `inset-inline`). Le volet reste à gauche en arabe par choix (`app.css:34`). |
| Échap ferme les panneaux | `keydown` Échap sur le panneau et les menus (`D:230`, `W:627`) | oui | Notre volet latéral mobile ne se ferme qu'au bouton. |
| Panneau plein écran sur mobile | Panneau fixe 420 px, plein écran sous 600 px (`WC:66-76`) | non | Notre mise en page est déjà une page de chat pleine largeur. |
| Animations d'entrée et `prefers-reduced-motion` | framer-motion ; coupure globale des animations (`I:76-78`, `WC:61-63`) | adapté | Nous avons déjà la coupure. Une entrée de 0,25 s en CSS suffit, sans bibliothèque. |
| Avatar animé selon l'état | Anneau SVG : écoute, recherche, parle (`I:50-61`, `D:443-455`) | non | Mascotte propre à leur produit. Un indicateur d'état sobre suffit pour un outil interne. |

Thème sombre et palette de commandes : absents chez Dalila. Notifications : pas de toast, des notes centrées dans le
fil avec `role="alert"` pour les erreurs (`D:394`, `W:341`).

## Ce qui n'est pas repris et pourquoi

- React, Vite, Tailwind, framer-motion, lucide-react : notre interface est en HTML/CSS/JS pur, sans build. Les motifs sont repris en CSS et en DOM natif.
- Polices Google Fonts (Lexend, Noto Kufi Arabic) : chargement externe interdit par notre CSP. Nous gardons les polices système. Une police locale sous licence OFL reste possible plus tard, servie depuis `/static`.
- Mascotte, visage et anneau animé : identité visuelle de leur produit.
- Balises dans le texte du LLM (`[[CHOIX]]`, `[[ZONE]]`, `[[PDF]]`) : chez nous, le code produit une réponse structurée. Le LLM ne pilote pas l'interface.
- Mise en gras automatique des nombres : contraire à notre règle « valeur inconnue = `a_confirmer` » ; un chiffre ne doit pas paraître validé par la mise en forme.
- Carte, fiches de zones, comparateur, demande d'acquisition : hors de notre métier.
- Tout contenu : textes d'accueil, questions types, traductions, sources et données de Dalila. Rien n'est copié.

## Recommandations concrètes pour notre app.css / app.js

1. **Délai d'appel** : dans `api()`, ajouter un `AbortController` avec un minuteur (environ 90 s pour le modèle local). En cas d'abandon, afficher un message « délai dépassé » distinct de l'erreur réseau.
2. **Attente informative** : dans `botMsg({ attente })`, ajouter un compteur de secondes mis à jour par `setInterval`, et un libellé d'étape (« recherche des textes », puis « rédaction »). Arrêter le minuteur à la réponse. Garder `role="status"`.
3. **Défilement** : dans `renderFil()`, après une réponse de l'agent, appeler `scrollIntoView({ block: "start" })` sur la dernière bulle au lieu de `scrollTop = scrollHeight`. Garder le défilement en bas pour les messages de l'utilisateur et l'attente.
4. **État du moteur en couleur** : ajouter une pastille dans `.model` avec trois classes (prêt, secours, absent) liées à `--vert`, `--orange-brule`, `--orange`. Ajouter une classe `.bulle.secours` avec une bordure `--orange-brule` quand `r.chemin` n'est pas `llm`.
5. **Échap** : un seul écouteur `keydown` sur `document` : Échap ferme le volet `.side.open` sur mobile et remet `aria-expanded="false"` sur `#menu`.
6. **Consentement micro** : au premier clic sur `#micro` en mode navigateur, afficher un encadré dans le fil (`role="dialog"`, bouton « Autoriser » avec focus, bouton « Écrire plutôt »). Mémoriser le choix avec la clé `store` existante.
7. **Micro actif visible** : ajouter `.box.ecoute` (bordure et halo `--bleu-clair`) quand `#micro` a `aria-pressed="true"`.
8. **Jetons commentés** : dans `:root`, écrire le rôle de chaque couleur (action, lien et focus, écoute, alerte, interne) ; c'est la base d'un futur thème sombre via `@media (prefers-color-scheme: dark)`.
9. **Erreurs dans le fil** : garder le toast pour les confirmations, et réserver `role="alert"` aux erreurs affichées dans le fil, comme aujourd'hui dans `botMsg`.
