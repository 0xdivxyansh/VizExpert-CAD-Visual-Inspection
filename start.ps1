<#
.SYNOPSIS
    Starts the VizExpert Backend (FastAPI on :8000) and Frontend (Vite on :5173).
.DESCRIPTION
    Checks Python, Node.js, npm, and required packages, verifies ports 8000 and 5173
    are free, and launches both services in separate console processes without
    modifying system execution policies.
#>

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "=== VizExpert Startup Check ===" -ForegroundColor Cyan

# 1. Verify runtime dependencies
foreach ($cmd in @("python", "node", "npm")) {
    if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) {
        Write-Error "Required dependency '$cmd' is not available on PATH."
        exit 1
    }
}

python -c "import fastapi, uvicorn, cv2, numpy, scipy, sqlalchemy, reportlab" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Error "Missing required Python packages. Install via: pip install -r backend/requirements.txt"
    exit 1
}

if (-not (Test-Path (Join-Path $ProjectRoot "frontend\node_modules"))) {
    Write-Error "Frontend node_modules missing. Run: cd frontend; npm install"
    exit 1
}

# 2. Check port availability (8000 and 5173)
foreach ($port in @(8000, 5173)) {
    $busy = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    if ($busy) {
        Write-Error "Port $port is already occupied (PID $($busy[0].OwningProcess)). Free the port and retry."
        exit 1
    }
}

# 3. Launch Backend and Frontend
$BackendDir = Join-Path $ProjectRoot "backend"
$FrontendDir = Join-Path $ProjectRoot "frontend"

Write-Host "Starting FastAPI backend at http://127.0.0.1:8000 ..." -ForegroundColor Green
$BackendProc = Start-Process -FilePath "python" `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000" `
    -WorkingDirectory $BackendDir `
    -PassThru

Write-Host "Starting Vite frontend at http://localhost:5173 ..." -ForegroundColor Green
$FrontendProc = Start-Process -FilePath "npm.cmd" `
    -ArgumentList "run", "dev", "--", "--host", "127.0.0.1", "--port", "5173" `
    -WorkingDirectory $FrontendDir `
    -PassThru

Write-Host ""
Write-Host "VizExpert is running:" -ForegroundColor Cyan
Write-Host "  Frontend UI : http://localhost:5173"
Write-Host "  Backend API : http://127.0.0.1:8000/docs"
Write-Host "Press Ctrl+C or close both spawned windows to stop."

Wait-Process -Id $BackendProc.Id, $FrontendProc.Id
