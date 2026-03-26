# PII Detection POC - Final Deployment Script
# 
# This script sets up the complete PII Detection POC environment with:
# - Python virtual environment and dependencies
# - Docker containers for Presidio services
# - FastAPI application startup
# - Validation and health checks
#
# Usage: .\deploy.ps1 [-AzureApiKey "your-key"] [-Clean]

param(
    [string]$AzureApiKey = "a627220806f14e26b9d17f3fba0dc523",
    [string]$AzureEndpoint = "https://odyssey-language.cognitiveservices.azure.com/",
    [switch]$Clean = $false,
    [switch]$SkipContainers = $false
)

# Configuration
$ProjectRoot = $PSScriptRoot
$VenvPath = Join-Path $ProjectRoot "venv"
$ConfigPath = Join-Path $ProjectRoot "config"

function Write-ColorOutput {
    param([string]$Message, [string]$Color = "Green")
    Write-Host $Message -ForegroundColor $Color
}

function Write-ErrorMessage {
    param([string]$Message)
    Write-Host "❌ $Message" -ForegroundColor Red
}

function Write-Success {
    param([string]$Message)
    Write-Host "✅ $Message" -ForegroundColor Green
}

function Write-Info {
    param([string]$Message)
    Write-Host "ℹ️  $Message" -ForegroundColor Cyan
}

# Cleanup function
function Invoke-Cleanup {
    Write-Info "Cleaning up existing deployment..."
    
    # Stop containers
    $containers = @("pii-poc-presidio-analyzer", "pii-poc-presidio-anonymizer", "pii-poc-azure-pii")
    foreach ($container in $containers) {
        docker stop $container 2>$null
        docker rm $container 2>$null
    }
    
    # Remove network
    docker network rm pii-detection-network 2>$null
    
    Write-Success "Cleanup completed"
}

# Setup Python environment
function Setup-PythonEnvironment {
    Write-Info "Setting up Python virtual environment..."
    
    # Create virtual environment if it doesn't exist
    if (-not (Test-Path $VenvPath)) {
        python -m venv $VenvPath
        Write-Success "Virtual environment created"
    } else {
        Write-Success "Virtual environment already exists"
    }
    
    # Activate and install dependencies
    $activateScript = Join-Path $VenvPath "Scripts\Activate.ps1"
    if (Test-Path $activateScript) {
        & $activateScript
        Write-Success "Virtual environment activated"
    }
    
    # Install requirements
    $requirementsPath = Join-Path $ProjectRoot "requirements.txt"
    if (Test-Path $requirementsPath) {
        Write-Info "Installing Python dependencies..."
        & (Join-Path $VenvPath "Scripts\pip.exe") install -r $requirementsPath --quiet
        Write-Success "Dependencies installed"
    }
}

# Deploy containers
function Deploy-Containers {
    Write-Info "Deploying Docker containers..."
    
    # Create network
    Write-Info "Creating Docker network..."
    docker network create pii-detection-network 2>$null
    
    # Deploy Presidio Analyzer
    Write-Info "Deploying Presidio Analyzer..."
    docker run -d --name pii-poc-presidio-analyzer `
        --network pii-detection-network `
        -p 3000:3000 `
        mcr.microsoft.com/presidio-analyzer:2.2.354
    
    if ($LASTEXITCODE -eq 0) {
        Write-Success "Presidio Analyzer deployed"
    } else {
        Write-ErrorMessage "Failed to deploy Presidio Analyzer"
        return $false
    }
    
    # Deploy Presidio Anonymizer
    Write-Info "Deploying Presidio Anonymizer..."
    docker run -d --name pii-poc-presidio-anonymizer `
        --network pii-detection-network `
        -p 3001:3000 `
        mcr.microsoft.com/presidio-anonymizer:2.2.354
    
    if ($LASTEXITCODE -eq 0) {
        Write-Success "Presidio Anonymizer deployed"
    } else {
        Write-ErrorMessage "Failed to deploy Presidio Anonymizer"
        return $false
    }
    
    # Wait for containers to start
    Write-Info "Waiting for containers to initialize..."
    Start-Sleep -Seconds 10
    
    return $true
}

# Validate configuration
function Test-Configuration {
    Write-Info "Validating configuration..."
    
    # Check Azure API key
    if ([string]::IsNullOrEmpty($AzureApiKey)) {
        Write-ErrorMessage "Azure API key is required"
        return $false
    }
    
    # Check config file exists
    $configFile = Join-Path $ConfigPath "config.yaml"
    if (-not (Test-Path $configFile)) {
        Write-ErrorMessage "Configuration file not found: $configFile"
        return $false
    }
    
    Write-Success "Configuration validated"
    return $true
}

# Health check function
function Test-Services {
    Write-Info "Performing health checks..."
    
    # Check Presidio services
    try {
        $analyzerHealth = Invoke-RestMethod -Uri "http://localhost:3000/health" -Method Get -TimeoutSec 5
        Write-Success "Presidio Analyzer is healthy"
    } catch {
        Write-ErrorMessage "Presidio Analyzer health check failed"
    }
    
    try {
        $anonymizerHealth = Invoke-RestMethod -Uri "http://localhost:3001/health" -Method Get -TimeoutSec 5
        Write-Success "Presidio Anonymizer is healthy"
    } catch {
        Write-ErrorMessage "Presidio Anonymizer health check failed"
    }
}

# Start application
function Start-Application {
    Write-Info "Starting PII Detection POC application..."
    
    $pythonExe = Join-Path $VenvPath "Scripts\python.exe"
    $mainScript = Join-Path $ProjectRoot "main.py"
    
    if (Test-Path $pythonExe -and Test-Path $mainScript) {
        Write-Success "Application starting at http://localhost:8000"
        Write-Info "Access the API documentation at: http://localhost:8000/docs"
        Write-Info "Press Ctrl+C to stop the application"
        
        & $pythonExe -m uvicorn main:app --host 0.0.0.0 --port 8000 --no-reload
    } else {
        Write-ErrorMessage "Failed to start application - missing files"
    }
}

# Main deployment process
function Start-Deployment {
    Write-ColorOutput "`n🚀 PII Detection POC Deployment Starting..." "Magenta"
    Write-ColorOutput "===========================================" "Magenta"
    
    # Cleanup if requested
    if ($Clean) {
        Invoke-Cleanup
    }
    
    # Validate configuration
    if (-not (Test-Configuration)) {
        exit 1
    }
    
    # Setup Python environment
    Setup-PythonEnvironment
    
    # Deploy containers (unless skipped)
    if (-not $SkipContainers) {
        if (-not (Deploy-Containers)) {
            Write-ErrorMessage "Container deployment failed"
            exit 1
        }
        
        # Health check containers
        Test-Services
    }
    
    Write-ColorOutput "`n🎉 Deployment completed successfully!" "Green"
    Write-ColorOutput "=====================================" "Green"
    Write-Info "Application is ready to start"
    Write-Info ""
    Write-Info "To start the application:"
    Write-Info "  .\venv\Scripts\python.exe main.py"
    Write-Info ""
    Write-Info "Or run with uvicorn directly:"
    Write-Info "  .\venv\Scripts\python.exe -m uvicorn main:app --host 0.0.0.0 --port 8000 --no-reload"
    Write-Info ""
    Write-Info "API Documentation: http://localhost:8000/docs"
    Write-Info ""
    
    # Ask if user wants to start application now
    $response = Read-Host "Start application now? (y/n)"
    if ($response -eq 'y' -or $response -eq 'Y' -or $response -eq '') {
        Start-Application
    }
}

# Execute deployment
try {
    Start-Deployment
} catch {
    Write-ErrorMessage "Deployment failed: $($_.Exception.Message)"
    exit 1
}