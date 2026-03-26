# PII Detection POC - Quick Start Script
# 
# This script quickly starts the PII Detection application
# Prerequisites: Run .\deploy.ps1 first to set up the environment

param(
    [int]$Port = 8000,
    [switch]$Development = $false
)

$ProjectRoot = $PSScriptRoot
$VenvPath = Join-Path $ProjectRoot "venv"
$PythonExe = Join-Path $VenvPath "Scripts\python.exe"
$MainScript = Join-Path $ProjectRoot "main.py"

function Write-ColorOutput {
    param([string]$Message, [string]$Color = "Green")
    Write-Host $Message -ForegroundColor $Color
}

# Check if environment is set up
if (-not (Test-Path $PythonExe)) {
    Write-Host "❌ Virtual environment not found. Please run .\deploy.ps1 first" -ForegroundColor Red
    exit 1
}

if (-not (Test-Path $MainScript)) {
    Write-Host "❌ Main application file not found: $MainScript" -ForegroundColor Red
    exit 1
}

# Start application
Write-ColorOutput "🚀 Starting PII Detection POC..." "Magenta"
Write-ColorOutput "================================" "Magenta"
Write-Host ""
Write-Host "Application will start on: http://localhost:$Port" -ForegroundColor Cyan
Write-Host "API Documentation: http://localhost:$Port/docs" -ForegroundColor Cyan
Write-Host ""
Write-Host "Press Ctrl+C to stop the application" -ForegroundColor Yellow
Write-Host ""

try {
    if ($Development) {
        # Development mode with auto-reload
        & $PythonExe $MainScript
    } else {
        # Production mode - use uvicorn module directly
        & $PythonExe -m uvicorn main:app --host 0.0.0.0 --port $Port
    }
} catch {
    Write-Host "❌ Failed to start application: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}