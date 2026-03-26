# PII Detection POC - Containerized Deployment Script
#
# Deploys all three Docker containers and starts the FastAPI app.
# All PII processing happens locally — no data leaves your machine.
#
# Usage:
#   .\deploy-containers.ps1                  # Deploy all containers + start app
#   .\deploy-containers.ps1 -ContainersOnly  # Only deploy containers
#   .\deploy-containers.ps1 -Clean           # Remove existing containers first
#
# Prerequisites:
#   - Docker Desktop running
#   - Python venv set up (run deploy.ps1 first if needed)

param(
    [switch]$Clean = $false,
    [switch]$ContainersOnly = $false,
    [int]$Port = 8000
)

$ProjectRoot = $PSScriptRoot
$VenvPath = Join-Path $ProjectRoot "venv"

function Write-Status { param([string]$Msg) Write-Host "[$((Get-Date).ToString('HH:mm:ss'))] $Msg" -ForegroundColor Cyan }
function Write-Ok     { param([string]$Msg) Write-Host "  ✅ $Msg" -ForegroundColor Green }
function Write-Fail   { param([string]$Msg) Write-Host "  ❌ $Msg" -ForegroundColor Red }
function Write-Warn   { param([string]$Msg) Write-Host "  ⚠️  $Msg" -ForegroundColor Yellow }

# ── Check Docker ──────────────────────────────────────────────
Write-Host ""
Write-Host "═══════════════════════════════════════════" -ForegroundColor Magenta
Write-Host "  PII Detection POC - Container Deployment " -ForegroundColor Magenta
Write-Host "═══════════════════════════════════════════" -ForegroundColor Magenta
Write-Host ""

Write-Status "Checking Docker..."
try {
    $dockerVersion = docker version --format '{{.Server.Version}}' 2>$null
    if (-not $dockerVersion) { throw "Docker not responding" }
    Write-Ok "Docker $dockerVersion"
} catch {
    Write-Fail "Docker is not running. Start Docker Desktop first."
    exit 1
}

# ── Clean if requested ────────────────────────────────────────
if ($Clean) {
    Write-Status "Cleaning up existing containers..."
    @("pii-poc-azure-pii", "pii-poc-presidio-analyzer", "pii-poc-presidio-anonymizer") | ForEach-Object {
        docker stop $_ 2>$null | Out-Null
        docker rm $_ 2>$null | Out-Null
    }
    docker network rm pii-detection-network 2>$null | Out-Null
    Write-Ok "Cleanup done"
}

# ── Deploy with docker-compose ────────────────────────────────
Write-Status "Deploying containers with docker-compose..."

$composeFile = Join-Path $ProjectRoot "docker-compose.yml"
if (-not (Test-Path $composeFile)) {
    Write-Fail "docker-compose.yml not found at $composeFile"
    exit 1
}

docker compose -f $composeFile up -d 2>&1 | ForEach-Object { Write-Host "  $_" -ForegroundColor DarkGray }

if ($LASTEXITCODE -ne 0) {
    Write-Fail "docker-compose deployment failed"
    exit 1
}
Write-Ok "Containers deployed"

# ── Wait for containers to be ready ───────────────────────────
Write-Status "Waiting for containers to initialize..."
Write-Warn "Azure PII container may take 60-120 seconds on first start (loading ML model)"

# Wait for Presidio (fast)
$maxWait = 30
for ($i = 0; $i -lt $maxWait; $i++) {
    try {
        $null = Invoke-RestMethod -Uri "http://localhost:3000/health" -TimeoutSec 2
        Write-Ok "Presidio Analyzer ready"
        break
    } catch { Start-Sleep -Seconds 2 }
}

for ($i = 0; $i -lt $maxWait; $i++) {
    try {
        $null = Invoke-RestMethod -Uri "http://localhost:3001/health" -TimeoutSec 2
        Write-Ok "Presidio Anonymizer ready"
        break
    } catch { Start-Sleep -Seconds 2 }
}

# Wait for Azure PII container (slower — loads ML model)
$maxWait = 90
Write-Status "Waiting for Azure PII container (loading model)..."
$piiReady = $false
for ($i = 0; $i -lt $maxWait; $i++) {
    try {
        $status = Invoke-RestMethod -Uri "http://localhost:5000/status" -TimeoutSec 3
        Write-Ok "Azure PII Detection container ready"
        $piiReady = $true
        break
    } catch {
        if ($i % 10 -eq 0 -and $i -gt 0) { Write-Warn "Still loading... ($i seconds)" }
        Start-Sleep -Seconds 2
    }
}

if (-not $piiReady) {
    Write-Fail "Azure PII container did not start in time"
    Write-Warn "Check container logs: docker logs pii-poc-azure-pii"
    Write-Warn "Common issues:"
    Write-Warn "  - Insufficient memory (needs 8GB+ for Docker)"
    Write-Warn "  - Invalid API key or billing endpoint"
    Write-Warn "  - Network connectivity issue for license validation"
}

# ── Show status ───────────────────────────────────────────────
Write-Host ""
Write-Status "Container Status:"
docker ps --filter "name=pii-poc" --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}" | ForEach-Object { Write-Host "  $_" }
Write-Host ""

if ($ContainersOnly) {
    Write-Host "═══════════════════════════════════════════" -ForegroundColor Green
    Write-Host "  Containers deployed. Start app manually: " -ForegroundColor Green
    Write-Host "  .\venv\Scripts\python.exe main.py        " -ForegroundColor Green
    Write-Host "═══════════════════════════════════════════" -ForegroundColor Green
    exit 0
}

# ── Start FastAPI app ─────────────────────────────────────────
$pythonExe = Join-Path $VenvPath "Scripts\python.exe"
if (-not (Test-Path $pythonExe)) {
    Write-Fail "Virtual environment not found. Run .\deploy.ps1 first to set up Python."
    exit 1
}

Write-Host ""
Write-Host "═══════════════════════════════════════════" -ForegroundColor Green
Write-Host "  All services ready!                      " -ForegroundColor Green
Write-Host "═══════════════════════════════════════════" -ForegroundColor Green
Write-Host ""
Write-Host "  App UI:      http://localhost:$Port" -ForegroundColor Cyan
Write-Host "  API Docs:    http://localhost:$Port/docs" -ForegroundColor Cyan
Write-Host ""
Write-Host "  Azure PII:   http://localhost:5000 (local container)" -ForegroundColor DarkGray
Write-Host "  Analyzer:    http://localhost:3000 (Presidio)" -ForegroundColor DarkGray
Write-Host "  Anonymizer:  http://localhost:3001 (Presidio)" -ForegroundColor DarkGray
Write-Host ""
Write-Host "  Press Ctrl+C to stop the application" -ForegroundColor Yellow
Write-Host ""

& $pythonExe -m uvicorn main:app --host 0.0.0.0 --port $Port
