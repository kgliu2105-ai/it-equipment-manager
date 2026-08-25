param(
    [int]$Port = 5055
)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$waitressExe = Join-Path $projectRoot '.venv\Scripts\waitress-serve.exe'
$instanceDir = Join-Path $projectRoot 'instance'
$logDir = Join-Path $projectRoot 'logs'
$pidFile = Join-Path $instanceDir 'server.pid'
$stdoutLog = Join-Path $logDir 'server-output.log'
$stderrLog = Join-Path $logDir 'server-error.log'

if (-not (Test-Path -LiteralPath $waitressExe)) {
    throw "Waitress was not found: $waitressExe. Create .venv and install requirements.txt first."
}

$listener = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($listener) {
    throw "Port $Port is already used by PID $($listener.OwningProcess -join ', '). Startup cancelled to prevent duplicate instances."
}

New-Item -ItemType Directory -Force -Path $instanceDir, $logDir | Out-Null
Set-Location -LiteralPath $projectRoot

$arguments = @('--host=0.0.0.0', "--port=$Port", 'run:app')
$process = Start-Process `
    -FilePath $waitressExe `
    -ArgumentList $arguments `
    -WorkingDirectory $projectRoot `
    -PassThru `
    -WindowStyle Hidden `
    -RedirectStandardOutput $stdoutLog `
    -RedirectStandardError $stderrLog

$listener = $null
$deadline = (Get-Date).AddSeconds(15)
do {
    Start-Sleep -Milliseconds 250
    $listener = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
} while (-not $listener -and (Get-Date) -lt $deadline -and -not $process.HasExited)

if (-not $listener) {
    if (-not $process.HasExited) {
        Stop-Process -Id $process.Id -Force
    }
    throw "Waitress did not open port $Port. Check $stderrLog."
}

$pidInfo = [ordered]@{
    LauncherPid = $process.Id
    ListenerPid = $listener.OwningProcess
    Port = $Port
    StartedAt = (Get-Date).ToString('o')
} | ConvertTo-Json -Compress
[System.IO.File]::WriteAllText($pidFile, $pidInfo)
Write-Output "IT Equipment Manager started. LauncherPID=$($process.Id), ListenerPID=$($listener.OwningProcess), URL=http://127.0.0.1:$Port"

try {
    $process.WaitForExit()
    exit $process.ExitCode
}
finally {
    if (Test-Path -LiteralPath $pidFile) {
        $savedInfo = Get-Content -LiteralPath $pidFile -Raw | ConvertFrom-Json -ErrorAction SilentlyContinue
        $hasLauncherPid = $savedInfo -and ($savedInfo.PSObject.Properties.Name -contains 'LauncherPid')
        if ($hasLauncherPid -and $savedInfo.LauncherPid -eq $process.Id) {
            Remove-Item -LiteralPath $pidFile -Force
        }
    }
}
