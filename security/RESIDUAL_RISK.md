# Risques résiduels

> Audit de la nuit du 29/11/2026 (05:50 à 06:15), commit de départ `8dae656`. Périmètre : ce dépôt et le poste de démo
> (localhost, Docker local). Aucune valeur secrète dans ce document. Registre détaillé : `VULNERABILITY_REGISTER.md`.

| Risque | Probabilité (démo) | Impact | Mesure en place | Décision attendue |
|---|---|---|---|---|
| Déni de service par fichier ou audio piégé (S-01 à S-04) | faible (utilisateurs de l'équipe) | arrêt du serveur pendant la démo | limites partielles ; relance du serveur | Sifu : appliquer les corrections (≈ 15 lignes) |
| Mot de passe de démo commun et liste publique des comptes (S-10) | moyenne | accès à un compte FICTIF | comptes et données FICTIFS | accepté pour la démo ; à remplacer hors démo |
| Base avec mot de passe de développement | faible (127.0.0.1) | lecture de la base | liaison locale | changer hors démo |
| Règle 10 au seul niveau `interne` (S-05) | faible | donnée `confidentiel` FICTIVE lue par le LLM local | moteur local, aucun envoi externe possible | Sifu |
| Image Docker avec fichiers internes (S-08) | faible | fuite du plan et de la clause | image non partagée | corriger avant tout partage |
| Dépendances non auditées (CVE) | inconnue | variable | versions fixées, SBOM | lancer `pip-audit` |
| Cookie sans `Secure` (HTTP local) | faible en local | vol de session sur réseau | HttpOnly, SameSite=Strict, 127.0.0.1 | HTTPS hors démo |
| Sessions en mémoire | — | déconnexion au redémarrage | conversations en base | accepté |
| Aucune sauvegarde de la base | moyenne | perte de l'historique | recréation depuis les sources | accepté pour la démo |

Aucun de ces risques n'autorise l'agent à agir à la place d'une personne (N2 et N3 tiennent).
