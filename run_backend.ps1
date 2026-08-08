$PSScriptRoot = Split-Path -Parent $MyInvocation.MyCommand.Definition
Set-Location $PSScriptRoot

try {
    if (-not (Test-Path ".venv")) {
        Write-Host "Creating virtual environment..." -ForegroundColor Cyan
        try {
            py -3.11 -m venv .venv
        } catch {
            python -m venv .venv
        }
    }

    Write-Host "Activating virtual environment..." -ForegroundColor Cyan
    & .\.venv\Scripts\Activate.ps1

    Write-Host "Installing/updating dependencies..." -ForegroundColor Cyan
    python -m pip install --upgrade pip
    pip install -r requirements.txt

    Write-Host "Starting backend on http://127.0.0.1:8000" -ForegroundColor Green
    python -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
} catch {
    Write-Host "`nBackend failed to start:" -ForegroundColor Red
    Write-Host $_.Exception.Message -ForegroundColor Red
    Read-Host "Press Enter to exit..."
}
