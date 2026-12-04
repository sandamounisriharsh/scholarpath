$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Error "Python 3.10+ is required. Install Python from https://www.python.org/downloads/ and try again."
    exit 1
}
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
    Write-Error "Node.js / npm is required. Install Node.js from https://nodejs.org/ and try again."
    exit 1
}

$VenvPython = Join-Path $Root "backend\.venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    Write-Host "Creating Python virtual environment in backend\.venv..."
    python -m venv (Join-Path $Root "backend\.venv")
}

& $VenvPython -c "import fastapi, uvicorn, google.genai, pypdf, pydantic_settings, numpy" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Installing backend dependencies into backend\.venv..."
    & $VenvPython -m pip install -r (Join-Path $Root "backend\requirements.txt")
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

$EnvFile = Join-Path $Root "backend\.env"
$EnvExample = Join-Path $Root "backend\.env.example"
if (-not (Test-Path $EnvFile) -and (Test-Path $EnvExample)) {
    Copy-Item $EnvExample $EnvFile
    Write-Host "Created backend\.env from .env.example. Add your GEMINI_API_KEY or OMNIROUTE_API_KEY there."
}

$NodeModules = Join-Path $Root "frontend\node_modules"
if (-not (Test-Path $NodeModules)) {
    Write-Host "Installing frontend dependencies..."
    npm --prefix (Join-Path $Root "frontend") install
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

Write-Host "Starting SkillBridge AI backend on http://127.0.0.1:8000 ..."
$BackendProc = Start-Process -FilePath $VenvPython -ArgumentList (Join-Path $Root "backend\run.py") -PassThru -NoNewWindow

try {
    Write-Host "Starting SkillBridge AI frontend on http://localhost:5173 ..."
    npm --prefix (Join-Path $Root "frontend") run dev
}
finally {
    if ($BackendProc -and -not $BackendProc.HasExited) {
        Write-Host "Stopping backend..."
        Stop-Process -Id $BackendProc.Id -Force -ErrorAction SilentlyContinue
    }
}
