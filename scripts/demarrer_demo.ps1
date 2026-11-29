# Démarrage de la démo en une commande (PC Windows de démo) :
#   powershell -ExecutionPolicy Bypass -File scripts/demarrer_demo.ps1
# Base PostgreSQL (127.0.0.1 seulement), Ollama local, modèles en cache (hors ligne), puis API sur :8000.
# Le script attend que les modèles soient chargés (/health "pret") avant d'ouvrir le navigateur.
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
docker compose up -d db | Out-Null
$port = docker port agent-afi-db-1
if ($port -notmatch "127\.0\.0\.1:5432") { throw "La base n'est pas liée à 127.0.0.1 : $port" }
try { Invoke-RestMethod http://localhost:11434/api/tags -TimeoutSec 5 | Out-Null } catch { Write-Warning "Ollama ne répond pas : les réponses passeront en mode secours." }
$env:HF_HUB_OFFLINE = "1"         # modèles déjà en cache : aucun appel réseau au démarrage
$env:PYTHONIOENCODING = "utf-8"
$api = Start-Process -PassThru -NoNewWindow uv -ArgumentList "run", "uvicorn", "apps.api.main:app", "--host", "127.0.0.1", "--port", "8000"
Write-Host "API lancée (processus $($api.Id)), chargement des modèles…"
for ($i = 0; $i -lt 120; $i++) {
  Start-Sleep -Seconds 2
  try { $h = Invoke-RestMethod http://127.0.0.1:8000/health -TimeoutSec 3; if ($h.pret) { break } } catch { }
}
if (-not $h.pret) { Write-Warning "Modèles encore en chargement : la première réponse sera lente." }
Write-Host "Prêt : http://127.0.0.1:8000 (comptes FICTIFS, mot de passe de démo dans docs/securite.md)"
if (-not $env:AFI_SANS_NAVIGATEUR) { Start-Process http://127.0.0.1:8000 }
