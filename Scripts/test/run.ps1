# Runs a private HeroVerse test session. Screenshots come from its own rendered frames, including the HUD.
# .\Scripts\test\run.ps1 -Script '3=HvPower 3|7=HvApproach|8=HvBoard' -Shots 'HvPower 3:2:mech','HvBoard:0.7:hatch'
param([string]$Script, [string[]]$Shots, [string]$Extra = "", [int]$Tail = 3, [switch]$KeepOpen, [switch]$Prototype)
$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$Out = Join-Path $Root 'Saved\Shots'
$editor = 'F:\Epic Games\UE_5.6\Engine\Binaries\Win64\UnrealEditor.exe'
$filter = "Name LIKE 'UnrealEditor%' OR Name LIKE 'HeroVerse%'"
# A process that is shutting down has no command line any more: give the last run up to three minutes to disappear.
for ($i = 0; $i -lt 90 -and @(Get-CimInstance Win32_Process -Filter $filter | Where-Object { !$_.CommandLine }).Count; ++$i) { Start-Sleep 2 }
$active = Get-CimInstance -ClassName Win32_Process -Filter $filter
foreach ($proc in $active) {
  if ($proc.Name -like 'HeroVerse*' -or !$proc.CommandLine -or $proc.CommandLine -match 'HeroVerse(\.uproject)?\b') {
    throw "A game or editor may be in use (PID $($proc.ProcessId)). No processes were closed."
  }
}
New-Item -ItemType Directory -Force -Path $Out | Out-Null
$timeline = @()
$first = @{}
$clock = [Globalization.CultureInfo]::InvariantCulture
foreach ($step in ($Script -split '\|')) {
  if (!$step) {continue}
  $time, $action = $step -split '=',2
  if (!$action) {throw "Bad script step $step"}
  $at = [double]::Parse($time, $clock)
  if (!$first.ContainsKey($action)) { $first[$action]=$at }
  $timeline += [pscustomobject]@{Time=$at; Action=$action; Order=$timeline.Count}
}
$names = @()
foreach ($shot in $Shots) {
  $key,$delay,$name = $shot -split ':',3
  if (!$first.ContainsKey($key) -or $name -notmatch '^[a-zA-Z0-9_-]+$' -or $names -contains $name) {throw "Bad shot $shot"}
  $names += $name
  $at = $first[$key]+[double]::Parse($delay,$clock)
  $timeline += [pscustomobject]@{Time=$at; Action="HvShot $name"; Order=$timeline.Count}
}
# Pictures do not need the graphics card at full power; only a measurement (or a script with its own limit) runs free.
if ($env:HV_FPS -or $Script -notmatch 'HvPerf|csvprofile|ProfileGPU|MaxFPS') {
  $limit = if ($env:HV_FPS) { $env:HV_FPS } else { '50' }
  $timeline += [pscustomobject]@{Time=0.3; Action="t.MaxFPS $limit"; Order=-1}
}
$timeline = @($timeline | Sort-Object -Property Time,Order)
$commands = ($timeline | ForEach-Object { $_.Time.ToString('0.###',$clock)+'='+$_.Action }) -join '|'
if (!$KeepOpen) {
  $commands += '|'+([double]$timeline[-1].Time + [Math]::Max(1,$Tail)).ToString('0.###',$clock)+'=quit'
}
$logName = 'HeroTest-'+(Get-Date -Format yyyyMMdd-HHmmss-fff)+'.log'
$log = Join-Path $Root "Saved\Logs\$logName"
$map = if ($Prototype) { '/Game/Maps/CityPrototype' } elseif ($env:HV_MAP) { $env:HV_MAP } else { '' }   # HV_MAP=/Game/Maps/NYC_Manhattan tries another level
$argsLine = "`"$Root\HeroVerse.uproject`" $map -game -corelimit=6 -windowed -ResX=1600 -ResY=900 -ForceRes -nosplash -log=$logName -HvTestClock -HvScript=`"$commands`" $Extra"
$start = [DateTime]::UtcNow
if ($KeepOpen) {
  $game = Start-Process -FilePath $editor -ArgumentList $argsLine -PassThru
} else {
  $game = Start-Process -FilePath $editor -ArgumentList "$argsLine -RenderOffscreen -unattended" -PassThru -WindowStyle Hidden
}
Write-Output "HeroVerse test PID $($game.Id), log $log"
$until = (Get-Date).AddMinutes(20)
try {
  while (!$game.HasExited -and (Get-Date) -lt $until) {
    if ($KeepOpen -and (Test-Path -LiteralPath $log) -and (Select-String -LiteralPath $log -SimpleMatch -Pattern "HeroVerse: script $($timeline[-1].Action)" -Quiet)) {
      Start-Sleep -Seconds ([Math]::Max(1,$Tail))
      break
    }
    Start-Sleep -Milliseconds 500
  }
  if ((Get-Date) -ge $until) {throw "Timed out. See $log"}
  if ($game.HasExited -and $game.ExitCode -ne 0) {throw "Test exited with $($game.ExitCode). See $log"}
  foreach ($name in $names) {
    $png = Get-Item -LiteralPath (Join-Path $Out "$name.png")
    if ($png.LastWriteTimeUtc -lt $start -or $png.Length -le 0) { throw "No fresh shot $name" }
    Write-Output "shot $($png.FullName)"
  }
} finally {
  # Keep the exact process handle. Never terminate by name, or touch another editor.
  if (!$KeepOpen -and !$game.HasExited) { $game.Kill(); $game.WaitForExit() }
  # Windows lists the finished process for a moment longer, which would make the next run refuse to start.
  for ($i = 0; !$KeepOpen -and $i -lt 40 -and (Get-CimInstance Win32_Process -Filter "ProcessId=$($game.Id)"); ++$i) { Start-Sleep -Milliseconds 500 }
}
