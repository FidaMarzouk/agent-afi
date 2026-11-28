# Interface : charte graphique AFI et finition (glassmorphism)

Source : `C:\Users\HP\Downloads\assets\Charte Graphique AFI.pdf` (lecture seule). Le logo officiel est déjà converti dans `apps/api/static/brand/logo-afi.png` (rogné, fond transparent). Supprime `apps/api/static/brand/logo-afi.svg.unused` (page A4 entière, inutile).

Ne touche qu'au HTML, au CSS et au JS d'affichage de `apps/api/static/` : aucune logique métier, aucun outil, aucune règle. Les tests doivent rester verts. Utilise la boîte à outils (taste-skill ou impeccable pour la direction visuelle, frontend-ui-engineering pour le code, accessibility-review pour le contraste et le RTL) et vérifie le rendu dans Claude Browser, en français et en arabe.

## Couleurs de la charte (variables CSS, aucune autre teinte saturée)
- Bleus : `#0A6FA9` (principal), `#17598B` (foncé, titres), `#04B4E3` (clair), `#2C89AA` (la charte imprime par erreur `#04B4E3` pour ce bleu ; les valeurs RVB 44, 137, 170 donnent `#2C89AA`).
- Accents : vert `#008D36`, orange `#E94E1B`, orange brûlé `#CE651B`, jaune `#FFED00` (avec parcimonie, jamais en texte sur fond clair).
- Neutres d'accompagnement : `#E6E8F0`, `#D4DFE4`, `#BAD4DB`, `#E3ECD6`, `#E0CBBD`.
- Usage proposé : étiquettes `legale` `#17598B`, `contractuelle` `#2C89AA`, `interne` `#CE651B`, `recommandation` `#008D36` ; refus N3 `#E94E1B` ; carte « Validation requise » N2 bordée de `#FFED00` avec texte foncé.

## Typographie
Arial pour le latin (charte). Pour l'arabe, la charte demande « Monotype Koufi Bold », police sous licence non disponible : utilise une police système (Segoe UI, Tahoma), sans CDN.

## Logo (règles de la charte)
Toujours en haut à gauche du site, y compris en arabe. Jamais recoloré, étiré ni déformé. Zone de protection autour égale à la hauteur du « A » de AFI. Sur un fond chargé ou en verre, posé sur une pastille blanche unie.

## Glassmorphism et finition
- Fond : dégradé doux des bleus et du vert de la charte, très désaturé.
- Panneaux (barre latérale, fil, zone de saisie, cartes) : blanc semi-transparent (0,55 à 0,75), `backdrop-filter: blur(16px) saturate(140%)`, bordure blanche fine, ombre légère ; repli opaque si `backdrop-filter` n'est pas pris en charge.
- Contraste du texte d'au moins 4,5:1 sur chaque panneau ; focus clavier visible ; `prefers-reduced-motion` respecté.
- Accueil d'une conversation vide : logo, une phrase d'accueil, les 4 suggestions en cartes de verre.
- Détails : indicateur « en train d'écrire », apparition douce des messages, bouton copier sur chaque réponse, sources en pastilles repliables, Entrée pour envoyer et Maj+Entrée pour aller à la ligne, Ctrl+K pour une nouvelle conversation, recherche dans les conversations, notifications discrètes pour les validations N2.
- Responsive : ordinateur, tablette et téléphone (cahier §XII) ; barre latérale repliable sur petit écran ; RTL complet en arabe.

Lance les tests, commit « Interface : charte graphique AFI, glassmorphism », push, puis recharge la page de démo.
