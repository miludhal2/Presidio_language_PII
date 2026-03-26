# PII Detection POC - Simple Deployment Script
# Fixed version with proper PowerShell syntax

param(
    [string]$AzureApiKey = "a627220806f14e26b9d17f3fba0dc523",
    [string]$AzureEndpoint = "https://odyssey-language.cognitiveservices.azure.com/",
    [switch]$Clean = $false,
    [switch]$SkipContainers = $false
)

# Configuration
$ProjectRoot = $PSScriptRoot
$VenvPath = Join-Path $ProjectRoot "venv"

function Write-ColorMessage {
    param([string]$Message, [string]$Color = "Green")
    Write-Host $Message -ForegroundColor $Color
}

function Write-SuccessMessage {
    param([string]$Message)
    Write-Host "✅ $Message" -ForegroundColor Green
}

function Write-InfoMessage {
    param([string]$Message)
    Write-Host "ℹ️  $Message" -ForegroundColor Cyan
}

function Write-WarningMessage {
    param([string]$Message)
    Write-Host "⚠️  $Message" -ForegroundColor Yellow
}

function Cleanup-Environment {
    Write-InfoMessage "Cleaning up existing deployment..."
    
    # Stop and remove containers
    $containers = @("pii-poc-presidio-analyzer", "pii-poc-presidio-anonymizer")
    foreach ($container in $containers) {
        docker stop $container 2>$null | Out-Null
        docker rm $container 2>$null | Out-Null
    }
    
    # Remove network
    docker network rm pii-detection-network 2>$null | Out-Null
    
    Write-SuccessMessage "Cleanup completed"
}

function Setup-Python {
    Write-InfoMessage "Setting up Python environment..."
    
    # Create virtual environment if needed
    if (-not (Test-Path $VenvPath)) {
        python -m venv $VenvPath
        Write-SuccessMessage "Virtual environment created"
    } else {
        Write-SuccessMessage "Virtual environment exists"
    }
    
    # Install requirements
    $requirementsPath = Join-Path $ProjectRoot "requirements.txt"
    if (Test-Path $requirementsPath) {
        Write-InfoMessage "Installing Python dependencies..."
        $pipExe = Join-Path $VenvPath "Scripts\pip.exe"
        & $pipExe install -r $requirementsPath --quiet
        Write-SuccessMessage "Dependencies installed"
    }
}

function Deploy-PresidioContainers {
    Write-InfoMessage "Deploying Presidio containers..."
    
    # Create network
    docker network create pii-detection-network 2>$null | Out-Null
    
    # Deploy Presidio Analyzer
    Write-InfoMessage "Starting Presidio Analyzer..."
    docker run -d --name pii-poc-presidio-analyzer --network pii-detection-network -p 3000:3000 mcr.microsoft.com/presidio-analyzer:2.2.354
    
    if ($LASTEXITCODE -eq 0) {
        Write-SuccessMessage "Presidio Analyzer started"
    } else {
        Write-Host "❌ Failed to start Presidio Analyzer" -ForegroundColor Red
        return $false
    }
    
    # Deploy Presidio Anonymizer  
    Write-InfoMessage "Starting Presidio Anonymizer..."
    docker run -d --name pii-poc-presidio-anonymizer --network pii-detection-network -p 3001:3000 mcr.microsoft.com/presidio-anonymizer:2.2.354
    
    if ($LASTEXITCODE -eq 0) {
        Write-SuccessMessage "Presidio Anonymizer started"
    } else {
        Write-Host "❌ Failed to start Presidio Anonymizer" -ForegroundColor Red
        return $false
    }
    
    # Wait for startup
    Write-InfoMessage "Waiting for containers to initialize..."
    Start-Sleep -Seconds 10
    
    return $true
}

function Test-PresidioHealth {
    Write-InfoMessage "Testing Presidio health..."
    
    try {
        Invoke-RestMethod -Uri "http://localhost:3000/health" -Method Get -TimeoutSec 5 | Out-Null
        Write-SuccessMessage "Presidio Analyzer is healthy"
    } catch {
        Write-WarningMessage "Presidio Analyzer health check failed (this is normal on first startup)"
    }
    
    try {
        Invoke-RestMethod -Uri "http://localhost:3001/health" -Method Get -TimeoutSec 5 | Out-Null
        Write-SuccessMessage "Presidio Anonymizer is healthy"
    } catch {
        Write-WarningMessage "Presidio Anonymizer health check failed (this is normal on first startup)"
    }
}

# Main execution
Write-ColorMessage "`n🚀 PII Detection POC Deployment" "Magenta"
Write-ColorMessage "===============================" "Magenta"

try {
    # Cleanup if requested
    if ($Clean) {
        Cleanup-Environment
    }
    
    # Setup Python environment
    Setup-Python
    
    # Deploy containers unless skipped
    if (-not $SkipContainers) {
        if (Deploy-PresidioContainers) {
            Test-PresidioHealth
        } else {
            Write-Host "`n❌ Container deployment failed" -ForegroundColor Red
            exit 1
        }
    }
    
    Write-ColorMessage "`n🎉 Deployment completed successfully!" "Green"
    Write-ColorMessage "====================================" "Green"
    Write-InfoMessage ""
    Write-InfoMessage "Next steps:"
    Write-InfoMessage "1. Start the application: .\start.ps1"
    Write-InfoMessage "2. Access API docs: http://localhost:8000/docs"
    Write-InfoMessage ""
    
    # Ask to start application
    $response = Read-Host "Start application now? (y/n) [default: y]"
    if ($response -eq "" -or $response -eq "y" -or $response -eq "Y") {
        Write-InfoMessage "Starting application..."
        & ".\start.ps1"
    }
    
} catch {
    Write-Host "`n❌ Deployment failed: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}