# Fichiers : lecture dans la discussion et génération

## Lire un fichier joint à une discussion
- Route : `POST /api/upload/discussion` (multipart : `fichier`, `conversation_id`), utilisateur connecté.
- Formats reconnus **par le contenu** : PDF, DOCX, XLSX, XLS, ODT, ODS, CSV (UTF-8 ou Windows-1256 arabe, séparateur
  détecté), TXT, HTML, RTF. Images / PDF scannés : « OCR requis » (non activé). DOC (Word 97) : demander un DOCX.
- Refusés : fichiers à macros (`.xlsm`, `.docm`), archives piégées, binaires inconnus, taille > `MAX_IMPORT_MO`.
- Le fichier reste **dans la discussion** (jamais dans le référentiel) et n'est visible que par son propriétaire.
- Outils de l'agent (N1) : `lister_fichiers`, `decrire_fichier`, `chercher_dans_fichier`, `calculer_tableau`
  (somme, moyenne, min, max, comptage, valeurs distinctes, filtres, regroupement : **calcul fait par le code**).
- Le contexte du chat contient `conversation_id` et `fichiers_joints` (identifiants des fichiers de la discussion).

## Générer un fichier
- Outils : `catalogue_exports` (jeux disponibles) et `generer_fichier(jeu, format, filtres, colonnes, titre)`.
- Jeux : `plan_annuel` (interne), `marches`, `echeances`, `validations_en_attente`, `articles` (texte juridique).
- Formats : `xlsx` (feuilles Garde / Données / Anomalies, filtres automatiques, droite-à-gauche si arabe), `csv`
  (« ; », UTF-8 avec BOM pour Excel), `docx`, `pdf` (police Unicode du système si présente).
- Toujours « Projet à valider », date, auteur, filtres et source sur la feuille de garde.
- Formules neutralisées (`=`, `+`, `-`, `@` en tête de cellule) : protection contre l'injection CSV / Excel.
- Droits : seulement ce que l'utilisateur voit déjà (direction, confidentialité) ; invité : rien.
- Téléchargement : `GET /api/fichiers/generes/{id}` (son seul demandeur).

## Limites connues
- OCR non activé ; DOC ancien sans LibreOffice ; liaison des lettres arabes en PDF selon la police disponible
  (préférer XLSX / DOCX pour l'arabe).
