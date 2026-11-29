# Synthèse pour la direction

> Audit de la nuit du 29/11/2026 (05:50 à 06:15), commit de départ `8dae656`. Périmètre : ce dépôt et le poste de démo
> (localhost, Docker local). Aucune valeur secrète dans ce document. Registre détaillé : `VULNERABILITY_REGISTER.md`.

- Prototype local, sans exposition prévue sur un réseau : la seule faille élevée trouvée (base de données
  joignable depuis le réseau local) est corrigée et vérifiée.
- Aucune faille critique. Les contrôles d'accès entre comptes, les validations humaines (N2), le refus des actes
  réservés (N3) et la confidentialité des données internes AFI tiennent aux essais.
- Quatre faiblesses moyennes restent : un fichier ou un enregistrement audio piégé peut saturer la mémoire du poste
  (déni de service). Corrections de quelques lignes prêtes, à valider par Sifu avant la démo.
- Les scanners automatiques n'ont pas pu être installés cette nuit (permission refusée) : à lancer avec l'accord
  de Sifu (`SECURITY_RUNBOOK.md`).
