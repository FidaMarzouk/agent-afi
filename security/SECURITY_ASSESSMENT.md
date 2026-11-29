# Évaluation de sécurité : Agent IA AFI (CP2)

> Audit de la nuit du 29/11/2026 (05:50 à 06:15), commit de départ `8dae656`. Périmètre : ce dépôt et le poste de démo
> (localhost, Docker local). Aucune valeur secrète dans ce document. Registre détaillé : `VULNERABILITY_REGISTER.md`.

## Méthode

1. **Découverte** sur le code réel : API FastAPI (`apps/api/main.py`, `fichiers.py`, `routes_voix.py`), sessions et
   mots de passe (`security/auth.py`), garde-fou des outils (`security/guard.py`, `permissions.py`, `reserved.py`,
   `untrusted.py`), moteur de chat et mode réel (`agents/orchestrator/`), extraction de documents (`tools/documents/`),
   interface (`apps/api/static/app.js`), Docker, secrets, dépendances. Inventaire : `ATTACK_SURFACE_INVENTORY.md`.
2. **Modèle de menaces** STRIDE et arbre d'attaque : `THREAT_MODEL.md`.
3. **Revue de code** (deux passes indépendantes : la mienne et celle d'un agent de revue en lecture seule), avec
   requêtes HTTP non destructives sur 127.0.0.1 pour confirmer.
4. **Outils automatiques** : non exécutés (installation de `bandit`, `semgrep`, `pip-audit` refusée par le contrôle de
   permissions de Claude Code ; `gitleaks`, `osv-scanner` absents). Remplacés en partie : SBOM CycloneDX par `uv
   export`, recherche de motifs de secrets dans les fichiers suivis et tout l'historique git. Voir
   `SECURITY_TEST_RESULTS.md`.
5. **Tests ciblés** automatisés (IDOR, rôle, N2/N3, injection, en-têtes, cookies, limites, fichiers) : 90 tests de
   sécurité réussis.

## Résultat

- **0 critique.** **1 élevée, corrigée** : S-00, base PostgreSQL exposée sur `0.0.0.0:5432` (conteneur ancien).
- **1 faible corrigée** (exigence du lot 3) : S-06, dépôt de fichier dans la conversation d'un autre compte.
- **4 moyennes en attente de Sifu** : dénis de service par fichier ou audio piégé (S-01 à S-04) ; corrections
  courtes proposées dans `REMEDIATION_PLAN.md`.
- **Faibles et informations** : S-05 (règle 10 appliquée au seul niveau `interne`, moteur local), S-07, S-08, S-09,
  S-10, S-11.

## Contrôles vérifiés qui tiennent

- Conversations : A ne lit, ne renomme, ne supprime ni n'écrit dans celle de B (404 identique à « absente »,
  tentative auditée) ; anonyme refusé (401).
- Identité côté serveur (cookie HttpOnly, SameSite=Strict, jeton aléatoire de 32 octets, 8 h) ; rôles relus en base.
- CSRF : POST d'une origine étrangère refusé (403) ; CSP sans `unsafe-inline`, `frame-ancestors 'none'`, nosniff,
  no-referrer, no-store, Permissions-Policy (ajoutée cette nuit).
- Mots de passe : scrypt, comparaison à temps constant, empreinte leurre pour un compte inconnu.
- N2 : empreinte des paramètres, demandeur ≠ validateur, décision atomique, approbation hors LLM ; N3 : aucun outil,
  refus par le code avant le LLM ; garde-fous 40/40.
- Mode réel : le LLM n'appelle aucun outil ; sa rédaction est contrôlée (nombres, fidélité) ; règle 10 : un moteur
  non local ne reçoit jamais de donnée `interne`.
- XSS : `esc()` avant tout `innerHTML`, markdown échappé avant transformation, liens `http(s)` seulement.
- Secrets : `.env` jamais suivi ni commité ; aucun motif de clé dans les fichiers ni l'historique ; `data/corpus/afi/`
  et `modeles/` jamais commités.
- Docker : ports publiés sur 127.0.0.1 seulement (après correction de S-00).

## Non vérifié

Voir `SECURITY_TEST_RESULTS.md`, section « Non exécuté » : CVE des dépendances, PDF malveillant, bombes S-01 à S-04
(non lancées pour ne pas faire tomber la démo), mode `LLM_MODE=agents`, lecteur d'écran.
