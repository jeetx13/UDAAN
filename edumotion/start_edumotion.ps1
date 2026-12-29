# EduMotion AI - One-Command Local Launcher
# Preserves all existing scripts and videos in the repository root.

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $RepoRoot ".venv\Scripts\python.exe"
$BackendDir = Join-Path $PSScriptRoot "backend"
$FrontendDir = Join-Path $PSScriptRoot "frontend"

Write-Host "Starting EduMotion AI backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$BackendDir'; & '$Python' -u server.py"

Start-Sleep -Seconds 2

Write-Host "Starting EduMotion AI frontend on http://127.0.0.1:5173 ..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$FrontendDir'; npm run dev"

Write-Host "`nEduMotion AI is launching!" -ForegroundColor Green
Write-Host "Open http://127.0.0.1:5173 in your browser." -ForegroundColor Yellow
