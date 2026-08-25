param(
    [string]$ServerTaskName = 'IT-Equipment-Manager',
    [string]$BackupTaskName = 'IT-Equipment-Manager-Daily-Backup'
)

$ErrorActionPreference = 'Stop'
foreach ($taskName in @($ServerTaskName, $BackupTaskName)) {
    $task = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
    if ($task) {
        if ($task.State -eq 'Running') {
            Stop-ScheduledTask -TaskName $taskName
        }
        Unregister-ScheduledTask -TaskName $taskName -Confirm:$false
        Write-Output "Unregistered scheduled task: $taskName"
    }
}
