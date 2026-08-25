param(
    [int]$Port = 5055,
    [string]$ServerTaskName = 'IT-Equipment-Manager',
    [string]$BackupTaskName = 'IT-Equipment-Manager-Daily-Backup',
    [string]$BackupTime = '02:00',
    [string]$BackupDestination = ''
)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$pythonExe = Join-Path $projectRoot '.venv\Scripts\python.exe'
$startScript = Join-Path $PSScriptRoot 'start_server.ps1'
$backupScript = Join-Path $PSScriptRoot 'backup_database.py'

$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principalCheck = New-Object Security.Principal.WindowsPrincipal($identity)
if (-not $principalCheck.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Run PowerShell as Administrator before executing this script.'
}
if (-not (Test-Path -LiteralPath $pythonExe)) {
    throw "Virtual environment was not found: $pythonExe"
}
if (-not $BackupDestination) {
    $BackupDestination = Join-Path (Split-Path -Parent $projectRoot) "$(Split-Path -Leaf $projectRoot)_backups"
}
New-Item -ItemType Directory -Force -Path $BackupDestination | Out-Null

$serviceUser = $identity.Name
$principal = New-ScheduledTaskPrincipal -UserId $serviceUser -LogonType S4U -RunLevel Limited
$serverAction = New-ScheduledTaskAction `
    -Execute 'powershell.exe' `
    -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$startScript`" -Port $Port" `
    -WorkingDirectory $projectRoot
$serverTrigger = New-ScheduledTaskTrigger -AtStartup
$serverSettings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -RestartCount 3 `
    -RestartInterval (New-TimeSpan -Minutes 1) `
    -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -MultipleInstances IgnoreNew

Register-ScheduledTask `
    -TaskName $ServerTaskName `
    -Action $serverAction `
    -Trigger $serverTrigger `
    -Settings $serverSettings `
    -Principal $principal `
    -Description 'Start the IT Equipment Manager Waitress service at Windows startup.' `
    -Force | Out-Null

$backupAt = [DateTime]::Today.Add([TimeSpan]::Parse($BackupTime))
$backupAction = New-ScheduledTaskAction `
    -Execute $pythonExe `
    -Argument "`"$backupScript`" --destination `"$BackupDestination`" --keep 14" `
    -WorkingDirectory $projectRoot
$backupTrigger = New-ScheduledTaskTrigger -Daily -At $backupAt
$backupSettings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew

Register-ScheduledTask `
    -TaskName $BackupTaskName `
    -Action $backupAction `
    -Trigger $backupTrigger `
    -Settings $backupSettings `
    -Principal $principal `
    -Description 'Back up the IT Equipment Manager SQLite database daily and keep the latest 14 backups.' `
    -Force | Out-Null

if (-not (Get-NetFirewallRule -DisplayName 'IT Equipment Manager 5055' -ErrorAction SilentlyContinue)) {
    New-NetFirewallRule `
        -DisplayName 'IT Equipment Manager 5055' `
        -Direction Inbound `
        -Protocol TCP `
        -LocalPort $Port `
        -Action Allow `
        -Profile Private,Domain `
        -RemoteAddress LocalSubnet | Out-Null
}

Write-Output "Registered: $ServerTaskName (at startup)"
Write-Output "Registered: $BackupTaskName (daily at $BackupTime)"
Write-Output "Backup destination: $BackupDestination"
Write-Output "Service identity: $serviceUser (S4U; no stored password and no network-share access)"
