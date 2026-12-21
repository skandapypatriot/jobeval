#!/usr/bin/env pwsh
<#
.SYNOPSIS
    Kills old backend/frontend processes and restarts both servers with the current code.
#>

$ErrorActionPreference = "Stop"

Write-Host "=== Killing old processes ===" -ForegroundColor Yellow
Get-Process python -ErrorAction SilentlyContinue | Where-Object { 
    $_.CommandLine -like '*uvicorn*' -or $_.CommandLine -like '*http.server*' 
} | Stop-Process -Force -ErrorAction SilentlyContinue

Get-Process chrome -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue

Start-Sleep -Seconds 2

# Verify ports are free
$ports = @(8000, 8080)
foreach ($port in $ports) {
    $conn = Get-NetTCPConnection -LocalPort $port -ErrorAction SilentlyContinue
    if ($conn) {
        Write-Warning "Port $port still in use: $($conn.State)"
    }
}

Write-Host "=== Starting backend (port 8000) ===" -ForegroundColor Green
cd C:\Users\casmm\jobeval\backend
$backendProc = Start-Process -FilePath ".\.venv\Scripts\python.exe" `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000" `
    -WorkingDirectory "C:\Users\casmm\jobeval\backend" `
    -WindowStyle Hidden -PassThru

Write-Host "Backend started (PID: $($backendProc.Id))" -ForegroundColor Cyan
Start-Sleep -Seconds 3

# Verify backend health
try {
    $health = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/health" -TimeoutSec 10
    Write-Host "Backend health: $($health.status) v$($health.version)" -ForegroundColor Green
} catch {
    Write-Error "Backend health check failed: $_"
    exit 1
}

# Verify CORS preflight for 5173
$cors = curl -X OPTIONS http://127.0.0.1:8000/api/v1/intake `
    -H "Origin: http://localhost:5173" `
    -H "Access-Control-Request-Method: POST" `
    -H "Access-Control-Request-Headers: content-type" -i
if ($cors.StatusCode -eq 200) {
    Write-Host "CORS preflight OK" -ForegroundColor Green
} else {
    Write-Warning "CORS preflight failed: $($cors.StatusCode)"
}

Write-Host "=== Starting frontend (port 8080) ===" -ForegroundColor Green
cd C:\Users\casmm\jobeval\frontend\build\web
$frontendProc = Start-Process -FilePath "C:\Users\casmm\jobeval\backend\.venv\Scripts\python.exe" `
    -ArgumentList "-m", "http.server", "8080" `
    -WorkingDirectory "C:\Users\casmm\jobeval\frontend\build\web" `
    -WindowStyle Hidden -PassThru

Write-Host "Frontend started (PID: $($frontendProc.Id))" -ForegroundColor Cyan
Start-Sleep -Seconds 2

# Verify frontend
try {
    $resp = Invoke-WebRequest -Uri "http://localhost:8080/" -TimeoutSec 10
    if ($resp.StatusCode -eq 200) {
        Write-Host "Frontend serving OK" -ForegroundColor Green
    }
} catch {
    Write-Warning "Frontend check failed: $_"
}

Write-Host "`n=== Servers running ===" -ForegroundColor Green
Write-Host "Backend:  http://127.0.0.1:8000" -ForegroundColor Cyan
Write-Host "Frontend: http://localhost:8080" -ForegroundColor Cyan
Write-Host "WebSocket: ws://127.0.0.1:8000/api/v1/ws/runs/{run_id}" -ForegroundColor Cyan
Write-Host "`nPress Ctrl+C to stop both servers." -ForegroundColor Yellow

# Keep script running to show output
try {
    while ($true) { Start-Sleep -Seconds 10 }
} finally {
    Write-Host "`nStopping servers..." -ForegroundColor Yellow
    $backendProc | Stop-Process -Force -ErrorAction SilentlyContinue
    $frontendProc | Stop-Process -Force -ErrorAction SilentlyContinue
}
