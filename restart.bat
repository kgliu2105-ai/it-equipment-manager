@echo off
setlocal
set "PROJECT_ROOT=%~dp0"

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%PROJECT_ROOT%ops\stop_server.ps1"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%PROJECT_ROOT%ops\register_tasks.ps1"
powershell.exe -NoProfile -Command "Start-ScheduledTask -TaskName 'IT-Equipment-Manager'; Start-Sleep -Seconds 5"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%PROJECT_ROOT%ops\status_server.ps1"

endlocal