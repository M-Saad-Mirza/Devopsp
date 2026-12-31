[CmdletBinding()]
param([switch]$Desktop, [switch]$NoBrowser, [ValidateRange(1024,65535)][int]$Port = 8000)
. (Join-Path $PSScriptRoot "scripts\common.ps1")

try {
    if (-not (Test-Path $BackendPython)) { throw "Run .\setup.ps1 first." }
    if (-not (Test-Path (Join-Path $BackendRoot ".env"))) { throw "backend/.env is missing. Run .\setup.ps1 first." }
    if (-not (Test-Path (Join-Path $FrontendRoot "dist\index.html"))) { throw "The frontend is not built. Run .\setup.ps1 or run npm run build in frontend/." }
    New-Item -ItemType Directory -Force -Path $RuntimeRoot | Out-Null
    $server = Get-OwnedProcess -Name "backend"
    if ($null -eq $server) {
        $listener = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
        if ($listener) { throw "Port $Port is already in use. Stop the other service or use .\start.ps1 -Port 8001. No unrelated process has been stopped." }
        $server = Start-Process -FilePath $BackendPython -ArgumentList @("-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "$Port", "--workers", "1") -WorkingDirectory $BackendRoot -RedirectStandardOutput (Join-Path $RuntimeRoot "backend.log") -RedirectStandardError (Join-Path $RuntimeRoot "backend-error.log") -PassThru -WindowStyle Hidden
        Start-Sleep -Milliseconds 400
        if ($server.HasExited) { throw "Backend exited. Read .runtime/backend-error.log." }
        Write-ProcessReceipt -Process $server -Name "backend" -Port $Port
    } else {
        $record = Get-Content (Join-Path $RuntimeRoot "backend.json") -Raw | ConvertFrom-Json
        $Port = [int]$record.port
        Write-Host "Reusing this project's running backend on port $Port."
    }
    $appUrl = "http://127.0.0.1:$Port"
    $healthy = $false
    for ($attempt = 0; $attempt -lt 10; $attempt++) {
        $server.Refresh()
        if ($server.HasExited) { throw "Backend exited. Read .runtime/backend-error.log." }
        try {
            # The server's optional Ollama availability probe may itself take two seconds.
            $health = Invoke-RestMethod -Uri "$appUrl/api/health" -TimeoutSec 8
            if ($health.status -eq "ok") { $healthy = $true; break }
        } catch { }
        Start-Sleep -Seconds 1
    }
    if (-not $healthy) { throw "Backend did not become ready. Check .runtime/backend-error.log and your database service. The process is recorded; stop it with .\stop.ps1." }

    if ($Desktop) {
        $electron = Join-Path $DesktopRoot "node_modules\electron\dist\electron.exe"
        if (-not (Test-Path $electron)) { throw "Electron is not installed. Run .\setup.ps1 -Desktop -InitOnly." }
        $desktopProcess = Get-OwnedProcess -Name "desktop"
        if ($null -eq $desktopProcess) {
            $oldPort = $env:HANDOVER_PORT
            try {
                $env:HANDOVER_PORT = "$Port"
                $desktopProcess = Start-Process -FilePath $electron -ArgumentList @(".") -WorkingDirectory $DesktopRoot -PassThru
                Start-Sleep -Milliseconds 400
                if (-not $desktopProcess.HasExited) { Write-ProcessReceipt -Process $desktopProcess -Name "desktop" -Port $Port }
            } finally { $env:HANDOVER_PORT = $oldPort }
        }
    } elseif (-not $NoBrowser) { Start-Process $appUrl }
    Write-Host "Handover AI is running at $appUrl" -ForegroundColor Green
    Write-Host "API reference: $appUrl/docs | Stop this project: .\stop.ps1"
    Write-Host "Keep PostgreSQL running if configured, and Ollama running only for its optional generation features."
} catch {
    Write-Host ("Start stopped: " + $_.Exception.Message) -ForegroundColor Red
    exit 1
}
