# Register only this checkout, using the current user's interactive session.
$ErrorActionPreference = 'Stop'
$name = 'TT CEO Dashboard - Forinvest'
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$launcher = Join-Path $PSScriptRoot 'run.bat'
if (-not (Test-Path -LiteralPath $launcher -PathType Leaf)) { throw 'run.bat missing' }
Push-Location -LiteralPath $PSScriptRoot
try {
    $minutes = & $python -B -X utf8 -c "from pathlib import Path; from forinvest.config import read_ini,load_settings,load_output_paths; root=Path.cwd(); cfg=read_ini(root/'config.txt'); print(load_settings(cfg,root,load_output_paths(cfg,root)).interval_minutes)"
    if ($LASTEXITCODE -ne 0) { throw 'Invalid config.txt' }
} finally {
    Pop-Location
}
$minutes = [int]$minutes
$account = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$original = '/d /c ""{0}""' -f $launcher
$arguments = '/d /c ""{0}" --scheduled"' -f $launcher
$existing = Get-ScheduledTask -TaskPath '\' | Where-Object TaskName -eq $name
if ($existing -and ($existing.Actions.Count -ne 1 -or $existing.Actions.Arguments -notin @($original, $arguments) -or
    $existing.Actions.WorkingDirectory -ne $PSScriptRoot -or $existing.Actions.Execute -ne $env:ComSpec)) {
    throw 'Task name already used by another action. No change made.'
}
$action = New-ScheduledTaskAction -Execute $env:ComSpec -Argument $arguments -WorkingDirectory $PSScriptRoot
$principal = New-ScheduledTaskPrincipal -UserId $account -LogonType Interactive -RunLevel Limited
$timer = $existing.Triggers | Where-Object { $_.CimClass.CimClassName -eq 'MSFT_TaskTimeTrigger' } | Select-Object -First 1
$start = (Get-Date).AddMinutes($minutes)
if ($timer.StartBoundary -and $timer.Repetition.Interval -eq "PT${minutes}M") {
    $start = [datetime]$timer.StartBoundary
}
$periodic = New-ScheduledTaskTrigger -Once -At $start -RepetitionInterval (New-TimeSpan -Minutes $minutes)
$logon = New-ScheduledTaskTrigger -AtLogOn -User $account
$options = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Seconds 285) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName $name -TaskPath '\' -Principal $principal -Action $action -Trigger @($periodic, $logon) -Settings $options -Force |
    Select-Object TaskName, State
