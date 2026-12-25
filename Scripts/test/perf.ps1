# Frame times that can be trusted: waits until nobody else uses the graphics card, watches it while the game runs, and measures again what was disturbed.
#   .\Scripts\test\perf.ps1                         all cases at High, 85 % render scale, 1920x1080
#   .\Scripts\test\perf.ps1 -Only gold_core,night_ave -Scale 100 -Extra '...'
# A case is name:hour:weather:place. Other renders and games on this computer are never stopped, only waited for.
param([string[]]$Only, [int]$Scale = 85, [int]$Rounds = 3, [string]$Extra = '-Lang=zh', [string[]]$Before,
  [string[]]$Cases = @('noon_core:12.5:0:core','noon_ave:12.5:0:ave','gold_core:17.7:0:core','gold_ave:17.7:0:ave','dusk_core:18.3:0:core','dusk_ave:18.3:0:ave',
    'night_core:22:0:core','night_ave:22:0:ave','rainday_core:12.5:2:core','rainday_ave:12.5:2:ave','rainnight_core:22:2:core','rainnight_ave:22:2:ave'))
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
Set-Location $Root
. (Join-Path $PSScriptRoot 'lock.ps1')
if (!$env:HV_MAP) { $env:HV_MAP = '/Game/Maps/NYC_Manhattan' }
$Places = @{ core = 'HvTp -9000 700 100 0 -6'; ave = 'HvTp 9200 -13000 100 90 -6'; roof = 'HvEye -35000 1500 9500 8 -12 70' }
$Watch = {
  # Share of the card that programs other than the game take, twice a second: time, percent, name.
  param($Lib, $File)
  . $Lib
  $names = @{}
  [void](Read-Card)
  while ($true) {
    Start-Sleep -Milliseconds 500
    $use = Read-Card; $load = 0; $who = ''
    foreach ($id in $use.Keys) {
      if ($use[$id] -lt 1) { continue }
      if (!$names[$id]) { $names[$id] = (Get-Process -Id $id -ErrorAction SilentlyContinue).ProcessName }
      if ($names[$id] -match '^(UnrealEditor|HeroVerse|dwm)') { continue }
      $load += $use[$id]; if ($use[$id] -gt 5) { $who += $names[$id] + ' ' }
    }
    [IO.File]::AppendAllText($File, ('{0:o}|{1}|{2}' -f [DateTime]::UtcNow, [int]$load, $who.Trim()) + "`n")
  }
}
function Wait-Quiet {
  $names = @{}; $until = (Get-Date).AddHours(6); $said = $false; $quiet = 0
  [void](Read-Card)
  while ($quiet -lt 15) {
    Start-Sleep 1
    $use = Read-Card; $load = 0; $who = ''
    foreach ($id in $use.Keys) {
      if (!$names[$id]) { $names[$id] = (Get-Process -Id $id -ErrorAction SilentlyContinue).ProcessName }
      if ($names[$id] -eq 'dwm') { continue }
      $load += $use[$id]; if ($use[$id] -gt 5) { $who += $names[$id] + ' ' }
    }
    if ($load -le 12) { ++$quiet } else {
      $quiet = 0
      if (!$said) { "waiting for the graphics card: $who($(Get-Date -Format HH:mm))"; $said = $true }
    }
    if ((Get-Date) -gt $until) { throw 'The graphics card was never free for 6 hours.' }
  }
}
$left = @($Cases | Where-Object { !$Only -or $Only -contains ($_ -split ':')[0] }); $done = [ordered]@{}
for ($round = 1; $round -le $Rounds -and $left.Count; ++$round) {
  $steps = @('1=scalability 2', "1.2=sg.ResolutionQuality $Scale", '1.4=r.SetRes 1920x1080w') + @($Before | Where-Object { $_ } | ForEach-Object { "1.6=$_" }); $t = 2
  foreach ($case in $left) {
    $name, $hour, $weather, $place = $case -split ':'
    $steps += "$t=HvWeather $weather", "$($t + .2)=HvTime $hour", "$($t + .4)=$($Places[$place])", "$($t + 8.6)=$($Places[$place])", "$($t + 9)=HvPerf $name 240"; $t += 15
  }
  $file = Join-Path $env:TEMP "hv_watch_$PID.txt"
  Wait-Quiet
  Use-Engine {
    Remove-Item -LiteralPath $file -ErrorAction SilentlyContinue
    $job = Start-Job $Watch -ArgumentList (Join-Path $PSScriptRoot 'lock.ps1'), $file
    try { & "$PSScriptRoot\run.ps1" -Tail 8 -Script ($steps -join '|') -Extra $Extra | Out-Null } finally { Stop-Job $job; Remove-Job $job -Force }
  }
  $log = (Get-ChildItem Saved\Logs\HeroTest-*.log | Sort-Object LastWriteTime | Select-Object -Last 1).FullName
  $seen = @(Get-Content -LiteralPath $file | ForEach-Object { $a = $_ -split '\|'; [pscustomobject]@{ At = [DateTime]::Parse($a[0], $null, 'RoundtripKind'); Load = [int]($a[1] -replace '\D'); Who = $a[2] } })
  $start = @{}; $ok = @()
  foreach ($line in Get-Content -LiteralPath $log) {
    if ($line -notmatch '^\[([\d.]+-[\d.]+):(\d+)\]') { continue }
    $at = [DateTime]::SpecifyKind([DateTime]::ParseExact($Matches[1], 'yyyy.MM.dd-HH.mm.ss', $null), 'Utc')
    if ($line -match 'script HvPerf (\w+)') { $start[$Matches[1]] = $at }
    elseif ($line -match 'perf (\w+): (.*)$' -and $start[$Matches[1]]) {
      $name = $Matches[1]; $text = $Matches[2]
      $here = @($seen | Where-Object { $_.At -ge $start[$name].AddSeconds(-1) -and $_.At -le $at.AddSeconds(1) })
      $load = ($here | Measure-Object Load -Maximum).Maximum
      if ($here.Count -and $load -le 12) { $done[$name] = $text; $ok += $name } else { "round ${round}: $name disturbed ($load % by $(($here | Sort-Object Load | Select-Object -Last 1).Who))" }
    }
    elseif ($line -match 'Fatal error|Ensure condition|Failed to compile') { $line.Substring(30) }
  }
  foreach ($name in $start.Keys) { if ($ok -notcontains $name -and !(Select-String -LiteralPath $log -SimpleMatch "perf ${name}:" -Quiet)) { "round ${round}: $name not finished" } }
  $left = @($left | Where-Object { $ok -notcontains ($_ -split ':')[0] })
}
foreach ($name in $done.Keys) { '{0,-15} {1}' -f $name, $done[$name] }
if ($left.Count) { 'NOT MEASURED: ' + (($left | ForEach-Object { ($_ -split ':')[0] }) -join ', ') }
nvidia-smi --query-gpu=temperature.gpu,clocks.gr --format=csv,noheader
