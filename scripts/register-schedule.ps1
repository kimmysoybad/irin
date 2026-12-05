<#
Register two Windows scheduled tasks for Irin (current user, no admin, no stored password):

  "Irin MongoDB"       At logon: start MongoDB hidden, logging to logs\mongod.log.
  "Irin Morning Brief" Daily at -Time: make today's brief. If the PC was off at that
                       time, it runs at the next logon instead (StartWhenAvailable).
                       It waits up to 3 minutes for MongoDB and Ollama, skips the run
                       if today's brief already exists, and logs to logs\brief.log.

Both tasks run only while you are logged on. Remove them with:
  .\scripts\register-schedule.ps1 -Unregister

Example:
  .\scripts\register-schedule.ps1 -MongoHome E:\tools\mongodb-win32-x86_64-windows-9.0.8 -DataDir E:\tools\mongo-data -Time 07:00
#>
param(
    [string]$MongoHome,
    [string]$DataDir,
    [string]$Time = "07:00",
    [switch]$Unregister
)

$ErrorActionPreference = 'Stop'
$names = 'Irin MongoDB', 'Irin Morning Brief'

if ($Unregister) {
    foreach ($n in $names) {
        Unregister-ScheduledTask -TaskName $n -Confirm:$false -ErrorAction SilentlyContinue
        Write-Output "Removed: $n"
    }
    exit 0
}
if (-not $MongoHome -or -not $DataDir) {
    Write-Error "Give -MongoHome and -DataDir (or -Unregister)."
    exit 1
}

$repo = Split-Path $PSScriptRoot -Parent
$pythonw = Join-Path $repo '.venv\Scripts\pythonw.exe'
if (-not (Test-Path $pythonw)) {
    Write-Error "Virtual environment not found at $pythonw. Create it first (see README)."
    exit 1
}
$user = "$env:USERDOMAIN\$env:USERNAME"
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited

# 1) MongoDB at logon, hidden window.
$mongoScript = Join-Path $repo 'scripts\start-mongodb.ps1'
$mongoLog = Join-Path $repo 'logs\mongod.log'
$mongoAction = New-ScheduledTaskAction -Execute 'powershell.exe' -WorkingDirectory $repo -Argument (
    "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$mongoScript`" " +
    "-MongoHome `"$MongoHome`" -DataDir `"$DataDir`" -LogPath `"$mongoLog`"")
$mongoSettings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName $names[0] -Force -Principal $principal `
    -Trigger (New-ScheduledTaskTrigger -AtLogOn -User $user) -Action $mongoAction -Settings $mongoSettings `
    -Description 'Starts the local MongoDB for Irin (127.0.0.1 only).' | Out-Null

# 2) Morning brief daily; catches up at the next logon if the PC was off.
$briefAction = New-ScheduledTaskAction -Execute $pythonw -WorkingDirectory $repo `
    -Argument '-m irin brief --if-missing --wait 180 --log'
$briefSettings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 15) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName $names[1] -Force -Principal $principal `
    -Trigger (New-ScheduledTaskTrigger -Daily -At $Time) -Action $briefAction -Settings $briefSettings `
    -Description 'Makes Irin''s morning brief.' | Out-Null

foreach ($n in $names) {
    $t = Get-ScheduledTask -TaskName $n
    Write-Output ("Registered: {0} ({1})" -f $n, ($t.Triggers | ForEach-Object { $_.CimClass.CimClassName -replace 'MSFT_Task|Trigger' }) -join ', ')
}
