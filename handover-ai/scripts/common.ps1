# Shared helpers. Run the public setup/start/stop scripts from any directory.
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$BackendRoot = Join-Path $ProjectRoot "backend"
$FrontendRoot = Join-Path $ProjectRoot "frontend"
$DesktopRoot = Join-Path $ProjectRoot "desktop"
$RuntimeRoot = Join-Path $ProjectRoot ".runtime"
$BackendPython = Join-Path $BackendRoot ".venv\Scripts\python.exe"

function Invoke-CheckedNative {
    param([Parameter(Mandatory=$true)][string]$FilePath, [string[]]$ArgumentList = @())
    & $FilePath @ArgumentList
    if ($LASTEXITCODE -ne 0) { throw "$FilePath failed with exit code $LASTEXITCODE. Read the error above." }
}

function Find-SupportedPython {
    $candidates = @(
        [PSCustomObject]@{ Command = "py"; Prefix = @("-3.12") },
        [PSCustomObject]@{ Command = "py"; Prefix = @("-3.11") },
        [PSCustomObject]@{ Command = "python"; Prefix = @() }
    )
    foreach ($candidate in $candidates) {
        if (-not (Get-Command $candidate.Command -ErrorAction SilentlyContinue)) { continue }
        $arguments = @($candidate.Prefix) + @("-c", "import struct,sys; print(sys.version.split()[0]); sys.exit(0 if sys.version_info[:2] in ((3,11),(3,12)) and struct.calcsize('P') == 8 else 1)")
        $previousPreference = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        try { $output = & $candidate.Command @arguments 2>&1; $result = $LASTEXITCODE }
        finally { $ErrorActionPreference = $previousPreference }
        if ($result -eq 0) {
            Write-Host ("Using Python " + ($output | Select-Object -Last 1))
            return $candidate
        }
    }
    throw "Install 64-bit Python 3.11 or 3.12 from python.org, include the Python launcher, then open a new terminal."
}

function Assert-BackendPython {
    & $BackendPython -c "import struct,sys; sys.exit(0 if sys.version_info[:2] in ((3,11),(3,12)) and struct.calcsize('P') == 8 else 1)"
    if ($LASTEXITCODE -ne 0) {
        throw "The existing backend/.venv needs 64-bit Python 3.11 or 3.12. Rename only that .venv folder and rerun setup; keep .env and data."
    }
}

function Assert-Node {
    if (-not (Get-Command node -ErrorAction SilentlyContinue)) { throw "Install Node.js 22 or 24 LTS from nodejs.org, then open a new terminal." }
    & node -e "const [a,b]=process.versions.node.split('.').map(Number); process.exit((a===22 && b>=12)||a>=24 ? 0 : 1)"
    if ($LASTEXITCODE -ne 0) { throw "Node.js 22.12+ or Node.js 24+ is required. Install a supported LTS release." }
    if (-not (Get-Command npm.cmd -ErrorAction SilentlyContinue)) { throw "npm.cmd is missing. Reinstall Node.js with npm included." }
}

function Write-ProcessReceipt {
    param([System.Diagnostics.Process]$Process, [string]$Name, [int]$Port = 0)
    $Process.Refresh()
    $record = [ordered]@{
        name = $Name
        pid = $Process.Id
        started_at_utc = $Process.StartTime.ToUniversalTime().ToString("o")
        executable = $Process.Path
        project_root = $ProjectRoot
        port = $Port
    }
    $record | ConvertTo-Json | Set-Content -Path (Join-Path $RuntimeRoot ($Name + ".json")) -Encoding UTF8
}

function Get-OwnedProcess {
    param([string]$Name)
    $receipt = Join-Path $RuntimeRoot ($Name + ".json")
    if (-not (Test-Path $receipt)) { return $null }
    try {
        $record = Get-Content $receipt -Raw | ConvertFrom-Json
        if (-not [string]::Equals([string]$record.project_root, $ProjectRoot, [StringComparison]::OrdinalIgnoreCase)) { return $null }
        $process = Get-Process -Id ([int]$record.pid) -ErrorAction SilentlyContinue
        if ($null -eq $process) { return $null }
        if ($process.StartTime.ToUniversalTime().ToString("o") -ne $record.started_at_utc) { return $null }
        if (-not [string]::Equals($process.Path, [string]$record.executable, [StringComparison]::OrdinalIgnoreCase)) { return $null }
        return $process
    } catch { return $null }
}
