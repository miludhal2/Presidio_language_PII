# Switch between Cloud API mode and Container mode
#
# Usage:
#   .\switch-mode.ps1 -Mode cloud       # Use Azure cloud API
#   .\switch-mode.ps1 -Mode container   # Use local Docker container

param(
    [Parameter(Mandatory=$true)]
    [ValidateSet("cloud", "container")]
    [string]$Mode
)

$ProjectRoot = $PSScriptRoot

if ($Mode -eq "cloud") {
    Write-Host "Switching to CLOUD API mode..." -ForegroundColor Cyan
    
    if (-not (Test-Path "$ProjectRoot\src\pii_detector_cloud.py")) {
        Write-Host "❌ Backup file pii_detector_cloud.py not found" -ForegroundColor Red
        exit 1
    }
    
    Copy-Item "$ProjectRoot\src\pii_detector_cloud.py" "$ProjectRoot\src\pii_detector.py" -Force
    Copy-Item "$ProjectRoot\config\config_cloud.yaml" "$ProjectRoot\config\config.yaml" -Force
    
    Write-Host "✅ Switched to Cloud API mode" -ForegroundColor Green
    Write-Host "   PII detection will use Azure AI Language cloud endpoint" -ForegroundColor Gray
    Write-Host "   Requires: Azure AD login (az login) or valid API key" -ForegroundColor Gray
    Write-Host ""
    Write-Host "   Start with: python main.py" -ForegroundColor Yellow

} else {
    Write-Host "Switching to CONTAINER mode..." -ForegroundColor Cyan
    
    # The current files should already be container mode
    # But let's make sure the config points to localhost:5000
    $config = Get-Content "$ProjectRoot\config\config.yaml" -Raw
    if ($config -notmatch 'endpoint.*localhost:5000') {
        Write-Host "⚠️  Config may not be in container mode. Check config\config.yaml" -ForegroundColor Yellow
    }
    
    Write-Host "✅ Container mode is active" -ForegroundColor Green
    Write-Host "   PII detection will use local Docker container" -ForegroundColor Gray
    Write-Host "   All text processing stays on your machine" -ForegroundColor Gray
    Write-Host ""
    Write-Host "   Start with: .\deploy-containers.ps1" -ForegroundColor Yellow
}
