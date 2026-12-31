[CmdletBinding()]
param(
    [switch]$SQLite,
    [switch]$Demo,
    [switch]$InstallAI,
    [switch]$DownloadModels,
    [switch]$Desktop,
    [switch]$Ollama,
    [switch]$InitOnly
)
. (Join-Path $PSScriptRoot "scripts\common.ps1")

try {
    Assert-Node
    if (Test-Path $BackendPython) {
        $previousPreference = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        try { & $BackendPython -m pip --version 2>$null; $pipStatus = $LASTEXITCODE }
        finally { $ErrorActionPreference = $previousPreference }
        if ($pipStatus -ne 0) {
            Move-Item (Join-Path $BackendRoot ".venv") (Join-Path $BackendRoot (".venv.incomplete." + [guid]::NewGuid().ToString("N")))
        }
    } elseif (Test-Path (Join-Path $BackendRoot ".venv")) {
        Move-Item (Join-Path $BackendRoot ".venv") (Join-Path $BackendRoot (".venv.incomplete." + [guid]::NewGuid().ToString("N")))
    }
    if (-not (Test-Path $BackendPython)) {
        $python = Find-SupportedPython
        Invoke-CheckedNative -FilePath $python.Command -ArgumentList (@($python.Prefix) + @("-m", "venv", (Join-Path $BackendRoot ".venv")))
    }
    Assert-BackendPython
    New-Item -ItemType Directory -Force -Path (Join-Path $BackendRoot "data") | Out-Null
    Invoke-CheckedNative -FilePath $BackendPython -ArgumentList @("-m", "pip", "install", "--upgrade", "pip")
    Invoke-CheckedNative -FilePath $BackendPython -ArgumentList @("-m", "pip", "install", "-r", (Join-Path $BackendRoot "requirements.txt"))

    $configureArguments = @((Join-Path $PSScriptRoot "scripts\configure.py"))
    if ($SQLite) { $configureArguments += "--sqlite" }
    Invoke-CheckedNative -FilePath $BackendPython -ArgumentList $configureArguments

    if ($InstallAI -or $DownloadModels -or $Ollama) {
        Invoke-CheckedNative -FilePath $BackendPython -ArgumentList @("-m", "pip", "install", "torch==2.9.1", "--index-url", "https://download.pytorch.org/whl/cpu")
        Invoke-CheckedNative -FilePath $BackendPython -ArgumentList @("-m", "pip", "install", "-r", (Join-Path $BackendRoot "requirements-ai.txt"))
    }
    Push-Location $FrontendRoot
    try {
        if (Test-Path "package-lock.json") { Invoke-CheckedNative -FilePath "npm.cmd" -ArgumentList @("ci") }
        else { Invoke-CheckedNative -FilePath "npm.cmd" -ArgumentList @("install") }
        Invoke-CheckedNative -FilePath "npm.cmd" -ArgumentList @("run", "build")
    } finally { Pop-Location }

    Push-Location $BackendRoot
    try {
        $bootstrapArguments = @("-m", "app.bootstrap")
        if ($Demo) { $bootstrapArguments += "--demo" }
        elseif ($InitOnly) { $bootstrapArguments += "--init-only" }
        Invoke-CheckedNative -FilePath $BackendPython -ArgumentList $bootstrapArguments
        if ($DownloadModels) {
            Invoke-CheckedNative -FilePath $BackendPython -ArgumentList @("-m", "app.services.prepare_models", "--trained", "--embeddings", "--whisper")
        }
        if ($Ollama) {
            if (-not (Get-Command ollama -ErrorAction SilentlyContinue)) {
                throw "Install and open Ollama first. Then rerun setup with -Ollama. Your existing .env and data will be kept."
            }
            $modelConfigJson = & $BackendPython -c "from app.config import get_settings; import json; s=get_settings(); print(json.dumps({'model':s.ollama_model, 'host':s.ollama_base_url}))"
            if ($LASTEXITCODE -ne 0) { throw "Could not read the configured local model settings from backend/.env." }
            $modelConfig = $modelConfigJson | ConvertFrom-Json
            $previousOllamaHost = $env:OLLAMA_HOST
            try {
                $env:OLLAMA_HOST = [string]$modelConfig.host
                Invoke-CheckedNative -FilePath "ollama" -ArgumentList @("pull", [string]$modelConfig.model)
            } finally { $env:OLLAMA_HOST = $previousOllamaHost }
        }
    } finally { Pop-Location }

    if ($Desktop) {
        Push-Location $DesktopRoot
        try {
            if (Test-Path "package-lock.json") { Invoke-CheckedNative -FilePath "npm.cmd" -ArgumentList @("ci") }
            else { Invoke-CheckedNative -FilePath "npm.cmd" -ArgumentList @("install") }
        } finally { Pop-Location }
    }
    Write-Host "Setup completed. Run .\start.ps1 (browser), or .\start.ps1 -Desktop (Electron)." -ForegroundColor Green
    if (-not ($InstallAI -or $DownloadModels)) {
        Write-Host "AI packages/models are not installed by core setup. For the full local AI pipeline rerun: .\setup.ps1 -InstallAI -DownloadModels -InitOnly"
    } elseif (-not $DownloadModels) {
        Write-Host "AI packages are installed. Download local models with: .\setup.ps1 -DownloadModels -InitOnly"
    }
} catch {
    Write-Host ("Setup stopped: " + $_.Exception.Message) -ForegroundColor Red
    exit 1
}
