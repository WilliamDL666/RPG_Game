# Runs a Scripts\*.py in a private background Blender (never the one on the user's screen):  .\Scripts\test\blender.ps1 blender_build_cars.py -- Taxi
param([Parameter(Mandatory)][string]$File, [Parameter(ValueFromRemainingArguments)][string[]]$Rest)
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
. (Join-Path $PSScriptRoot 'lock.ps1')
$t = Get-Date
Use-Blender {
  $log = Join-Path $env:TEMP ("hv_blender_{0}.log" -f [guid]::NewGuid())
  $line = "-b --factory-startup --python-exit-code 1 --python `"$Root\Scripts\$File`" -- $($Rest -join ' ')"
  $p = Start-Process 'E:\Steam\steamapps\common\Blender\blender.exe' -ArgumentList $line -PassThru -WindowStyle Hidden -RedirectStandardOutput $log -RedirectStandardError "$log.err"
  $null = $p.Handle; $p.WaitForExit()
  Get-Content $log, "$log.err" | Where-Object { $_ -match 'HV|Error|Traceback|File "|line \d+' } | Select-Object -Last 40
  Remove-Item $log, "$log.err"
  'blender exit {0}, {1:n0} s' -f $p.ExitCode, ((Get-Date) - $t).TotalSeconds
}
