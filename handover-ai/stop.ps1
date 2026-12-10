[CmdletBinding()]
param()
. (Join-Path $PSScriptRoot "scripts\common.ps1")

foreach ($name in @("desktop", "backend")) {
    $process = Get-OwnedProcess -Name $name
    $receipt = Join-Path $RuntimeRoot ($name + ".json")
    if ($null -ne $process) {
        if ($name -eq "desktop") {
            $null = $process.CloseMainWindow()
            $exited = $process.WaitForExit(3000)
            if (-not $exited) {
                # Only the recorded and identity-checked Electron tree is stopped.
                & taskkill.exe /PID $process.Id /T /F | Out-Null
            }
        } else { Stop-Process -Id $process.Id -ErrorAction Stop }
        Write-Host "Stopped this project's $name."
    } elseif (Test-Path $receipt) {
        Write-Host "No matching live $name process; removed its stale receipt."
    }
    if (Test-Path $receipt) { Remove-Item $receipt }
}
Write-Host "PostgreSQL, Ollama, and unrelated Python/Node processes were left running."
