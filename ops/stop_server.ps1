param(
    [string]$TaskName = 'IT-Equipment-Manager'
)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$pidFile = Join-Path $projectRoot 'instance\server.pid'

$task = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
if ($task -and $task.State -eq 'Running') {
    Stop-ScheduledTask -TaskName $TaskName
    Start-Sleep -Seconds 2
}

if (Test-Path -LiteralPath $pidFile) {
    $rawPidInfo = (Get-Content -LiteralPath $pidFile -Raw).Trim()
    $pidInfo = $rawPidInfo | ConvertFrom-Json -ErrorAction SilentlyContinue
    $targetPids = @()
    $hasStructuredPids = $pidInfo -and `
        ($pidInfo.PSObject.Properties.Name -contains 'LauncherPid') -and `
        ($pidInfo.PSObject.Properties.Name -contains 'ListenerPid')
    if ($hasStructuredPids) {
        $targetPids += [int]$pidInfo.ListenerPid
        $targetPids += [int]$pidInfo.LauncherPid
    }
    elseif ($rawPidInfo -match '^\d+$') {
        $targetPids += [int]$rawPidInfo
    }
    foreach ($targetPid in ($targetPids | Where-Object { $_ -gt 0 } | Select-Object -Unique)) {
        $process = Get-Process -Id $targetPid -ErrorAction SilentlyContinue
        if ($process) {
            Stop-Process -Id $process.Id -Force
            Write-Output "Service process stopped. PID=$targetPid."
        }
    }
    Remove-Item -LiteralPath $pidFile -Force -ErrorAction SilentlyContinue
}
else {
    Write-Output 'PID file was not found. Run status_server.ps1 to inspect the listener.'
}
