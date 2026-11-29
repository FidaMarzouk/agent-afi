# Audit des dépendances

> Audit de la nuit du 29/11/2026 (05:50 à 06:15), commit de départ `8dae656`. Périmètre : ce dépôt et le poste de démo
> (localhost, Docker local). Aucune valeur secrète dans ce document. Registre détaillé : `VULNERABILITY_REGISTER.md`.

- Versions fixées dans `pyproject.toml` et `uv.lock` (empreintes dans le verrou). `torch` 2.15.0+cpu depuis l'index
  officiel `download.pytorch.org` (déclaré explicitement).
- SBOM : `security/rapports/sbom.cyclonedx.json` (CycloneDX 1.5, 119 composants, toutes extras).
- **Non réalisé** : recherche de CVE (`pip-audit`, `osv-scanner`) : installation refusée par le contrôle de permissions,
  à lancer avec l'accord de Sifu : `uvx pip-audit -r <(uv export --no-hashes --all-extras)`.
- Dépendances sensibles à surveiller (traitent des fichiers non fiables) : `pypdf`, `openpyxl`, `python-docx`, `av`
  (PyAV, décodage audio), `faster-whisper`/`ctranslate2`.
