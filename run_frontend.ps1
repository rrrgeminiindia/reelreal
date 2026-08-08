$PSScriptRoot = Split-Path -Parent $MyInvocation.MyCommand.Definition
Set-Location (Join-Path $PSScriptRoot "frontend")

try {
    if (-not (Test-Path "node_modules")) {
        Write-Host "Installing frontend dependencies (npm install)..." -ForegroundColor Cyan
        npm install
    }

    Write-Host "Starting frontend dev server on http://127.0.0.1:5173" -ForegroundColor Green
    npm run dev
} catch {
    Write-Host "`nFrontend failed to start:" -ForegroundColor Red
    Write-Host $_.Exception.Message -ForegroundColor Red
    Read-Host "Press Enter to exit..."
}
