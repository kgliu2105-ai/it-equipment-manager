param(
    [int]$Port = 5055,
    [string]$TaskName = 'IT-Equipment-Manager'
)

$projectRoot = Split-Path -Parent $PSScriptRoot
$pidFile = Join-Path $projectRoot 'instance\server.pid'
$task = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
$listener = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
$httpStatus = 'Unavailable'
$pidSummary = 'None'

if (Test-Path -LiteralPath $pidFile) {
    $rawPidInfo = (Get-Content -LiteralPath $pidFile -Raw).Trim()
    $pidInfo = $rawPidInfo | ConvertFrom-Json -ErrorAction SilentlyContinue
    $hasStructuredPids = $pidInfo -and `
        ($pidInfo.PSObject.Properties.Name -contains 'LauncherPid') -and `
        ($pidInfo.PSObject.Properties.Name -contains 'ListenerPid')
    if ($hasStructuredPids) {
        $pidSummary = "Launcher=$($pidInfo.LauncherPid), Listener=$($pidInfo.ListenerPid)"
    }
    else {
        $pidSummary = $rawPidInfo
    }
}

try {
    $response = Invoke-WebRequest -UseBasicParsing "http://127.0.0.1:$Port/login" -TimeoutSec 5
    $httpStatus = [string]$response.StatusCode
}
catch {
    $httpStatus = $_.Exception.Message
}

[pscustomobject]@{
    ProjectRoot = $projectRoot
    ScheduledTask = if ($task) { [string]$task.State } else { 'Not registered' }
    PidFile = $pidSummary
    ListenerPid = if ($listener) { ($listener.OwningProcess -join ', ') } else { 'None' }
    Port = $Port
    HttpStatus = $httpStatus
} | Format-List
