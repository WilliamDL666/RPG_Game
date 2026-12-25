# One round of work in one command: build, rebuild materials, play a script, make contact sheets, search the log.
#   .\Scripts\test\go.ps1 -Code -Mats build_cinema.py -Script '4=HvTp -5250 2150 100 -40 -8|8=HvPower 0' -Shots 'HvPower 0:0.4:a','HvPower 0:0.9:b' -Sheets 'out.jpg a b' -Find 'perf '
# -Code builds this checkout first; -Mats runs one editor script from Scripts\ in the commandlet. Queues for the engine (see lock.ps1).
param([switch]$Code, [string]$Mats, [string]$Script, [string[]]$Shots, [string[]]$Sheets, [string[]]$Strips, [string]$Extra = '-Lang=zh', [string]$Find = 'HeroVerse: perf')
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
. (Join-Path $PSScriptRoot 'lock.ps1')
Set-Location $Root
$t = Get-Date
if ($Code) { $b = & "$PSScriptRoot\build.ps1"; $b; if (!($b -match 'Result: Succeeded')) { return }; 'build {0:n0} s' -f ((Get-Date) - $t).TotalSeconds }
Use-Engine {
  'engine free after {0:n0} s' -f ((Get-Date) - $t).TotalSeconds
  if ($Mats) {
    $env:HV_BATCH = $Mats
    # Short of memory because of other programs the editor dies in the middle: wait for room and go again, the scripts can be repeated.
    foreach ($try in 1..3) {
      & 'F:\Epic Games\UE_5.6\Engine\Binaries\Win64\UnrealEditor-Cmd.exe' "$Root\HeroVerse.uproject" -run=pythonscript -script="$($Root.Replace('\','/'))/Scripts/import_batch.py" -unattended -nosplash -abslog="$Root\Saved\Logs\Batch.log" *> $null
      if (@(Select-String -Path "$Root\Saved\Logs\Batch.log" -Pattern 'LogPython.*HeroVerse: batch (done|FAILED)').Count -ge @($Mats -split ',').Count) { break }
      "editor script run $try died; waiting for memory"; Start-Sleep 20; Wait-Memory 8
    }
    $env:HV_BATCH = $null
    Select-String -Path "$Root\Saved\Logs\Batch.log" -Pattern 'HeroVerse: |Assertion|error X|LogPython: Error' | Select-Object -First 20 | ForEach-Object { $_.Line.Substring(0, [Math]::Min(300, $_.Line.Length)) }
  }
  if ($Script) {
    & "$PSScriptRoot\run.ps1" -Tail 1 -Extra $Extra -Script $Script -Shots $Shots | Select-Object -Last 1
    $log = (Get-ChildItem Saved\Logs\HeroTest-*.log | Sort-Object LastWriteTime | Select-Object -Last 1).FullName
    Select-String -Path $log -Pattern $Find, 'Fatal error|Ensure condition' | Select-Object -First 40 | ForEach-Object { $_.Line.Substring(30, [Math]::Min(400, $_.Line.Length - 30)) }
  }
}
foreach ($s in $Sheets) { python Scripts\test\sheet.py @($s -split ' ') }
foreach ($s in $Strips) { python Scripts\test\strip.py @($s -split ' ') }
'total {0:n0} s, {1:n1} GB free' -f ((Get-Date) - $t).TotalSeconds, ((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1MB)
