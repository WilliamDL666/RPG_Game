# Compares settings within one run, turn about (base, one, two, base, one, two), so that a warm graphics card treats them alike. Shows the frame time and where it goes.
#   .\Scripts\test\ab.ps1 -Case noon_ave -Base 'r.Shadow.Virtual.MaxPhysicalPages 4096' -Sets 'small: r.Shadow.Virtual.MaxPhysicalPages 2048','...: cvar value; cvar value'
# A turn that another program disturbed is dropped, and the run is repeated (at most Rounds times) until every set has two good turns.
# Base must name every variable that a set changes, with its normal value. A set starts from Base each time. Shots: one picture per set, taken after the timing.
param([string[]]$Case = @('noon_ave'), [string]$Base = '', [string[]]$Sets = @(), [int]$Turns = 3, [double]$Settle = 2.5, [int]$Frames = 120, [int]$Scale = 85, [switch]$Shots, [string]$Extra = '-Lang=zh', [int]$Rows = 22, [int]$Rounds = 5)
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
Set-Location $Root
. (Join-Path $PSScriptRoot 'lock.ps1')
. (Join-Path $PSScriptRoot 'watch.ps1')
if (!$env:HV_MAP) { $env:HV_MAP = '/Game/Maps/NYC_Manhattan' }
$All = @{ noon_core = '12.5:0:core'; noon_ave = '12.5:0:ave'; gold_core = '17.7:0:core'; gold_ave = '17.7:0:ave'; dusk_core = '18.3:0:core'; dusk_ave = '18.3:0:ave'
  night_core = '22:0:core'; night_ave = '22:0:ave'; rainday_core = '12.5:2:core'; rainday_ave = '12.5:2:ave'; rainnight_core = '22:2:core'; rainnight_ave = '22:2:ave' }
$Places = @{ core = 'HvTp -9000 700 100 0 -6'; ave = 'HvTp 9200 -13000 100 90 -6' }
$Orders = [ordered]@{ base = '' }
foreach ($one in $Sets) { $name, $rest = $one -split ':', 2; $Orders[$name.Trim()] = $rest }
$steps = @('1=scalability 2', "1.2=sg.ResolutionQuality $Scale", '1.4=r.SetRes 1920x1080w', '1.5=r.GPUCsvStatsEnabled 1'); $t = 2.0; $plan = @()
foreach ($c in $Case) {
  $hour, $weather, $place = $All[$c] -split ':'
  $steps += "$t=HvWeather $weather", "$($t + .2)=HvTime $hour", "$($t + .4)=$($Places[$place])"; $t += 7
  for ($turn = 0; $turn -lt $Turns; ++$turn) {
    foreach ($name in $Orders.Keys) {
      foreach ($order in (($Base + ';' + $Orders[$name]) -split ';')) { if ($order.Trim()) { $steps += "$t=$($order.Trim())"; $t = [Math]::Round($t + .02, 2) } }
      $steps += "$t=$($Places[$place])"; $t = [Math]::Round($t + $Settle, 2)
      $label = "$($c)__$($name)__$turn"; $plan += $label
      $steps += "$([Math]::Round($t - .1, 2))=csvprofile stop", "$t=HvPerf $label $Frames", "$($t + .05)=csvprofile frames=$($Frames - 10)"; $t = [Math]::Round($t + $Frames / 40 + .8, 2)
      if ($Shots -and $turn -eq $Turns - 1) { $steps += "$t=HvShot ab_$($c)_$name"; $t += 1.5 }
    }
  }
}
$work = Join-Path $env:TEMP "hv_ab_$PID.json"; $runs = @()
for ($round = 1; $round -le $Rounds; ++$round) {
  $file = Join-Path $env:TEMP "hv_watch_$($PID)_$round.txt"
  Wait-Quiet
  $script:began = Get-Date
  Use-Engine {
    Remove-Item -LiteralPath $file -ErrorAction SilentlyContinue
    $script:began = Get-Date
    $job = Start-Job $Watch -ArgumentList (Join-Path $PSScriptRoot 'lock.ps1'), $file
    try { & "$PSScriptRoot\run.ps1" -Tail 6 -Script ($steps -join '|') -Extra "$Extra -csvGpuStats" | Out-Null } finally { Stop-Job $job; Remove-Job $job -Force }
  }
  $log = (Get-ChildItem Saved\Logs\HeroTest-*.log | Sort-Object LastWriteTime | Select-Object -Last 1).FullName
  $csv = @(Get-ChildItem Saved\Profiling\CSV\*.csv | Where-Object LastWriteTime -gt $began | Sort-Object Name | ForEach-Object FullName)
  $runs += @{ log = $log; csv = $csv; watch = $file }
  @{ runs = $runs; plan = $plan; rows = $Rows; last = ($round -eq $Rounds) } | ConvertTo-Json -Depth 5 | Out-File -LiteralPath $work -Encoding utf8
  python (Join-Path $PSScriptRoot 'ab_table.py') $work
  if ($LASTEXITCODE -ne 3) { break }
}
nvidia-smi --query-gpu=temperature.gpu,clocks.gr --format=csv,noheader
