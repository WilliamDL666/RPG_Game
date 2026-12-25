# Dot-source, then: Use-Engine { ... }. One Unreal at a time on this machine: every checkout that starts the game or a commandlet queues here.

# Other programs share this computer: start nothing heavy until there is room for it. Room means free memory and also what Windows may still
# promise (commit): big renders elsewhere have used that up while plenty looked free, and then every program that asks for more dies.
function Wait-Memory([double]$Need) {
  $until = (Get-Date).AddMinutes(45)
  while ($true) {
    $o = Get-CimInstance Win32_OperatingSystem
    $free = $o.FreePhysicalMemory / 1MB; $promise = $o.FreeVirtualMemory / 1MB
    if ($free -ge $Need -and $promise -ge $Need * 1.6) { return }
    if ((Get-Date) -gt $until) { throw ('Only {0:n1} GB of memory free ({1:n1} GB to promise) for 45 minutes, {2} needed. Close nothing; try again later.' -f $free, $promise, $Need) }
    Start-Sleep 10
  }
}

# Somebody is playing another game on this computer: it needs the graphics card, and frame times measured beside it are worth nothing.
# Share of the graphics card each process has taken since the last call (3D and computing), by process id. The first call only starts the clock.
$CardCounter = $null; $CardLast = @{}; $CardWhen = 0
function Read-Card {
  if (!$script:CardCounter) { $script:CardCounter = New-Object Diagnostics.PerformanceCounterCategory 'GPU Engine' }
  $all = $script:CardCounter.ReadCategory()['Utilization Percentage']; $use = @{}; $now = 0
  foreach ($k in $all.Keys) {
    $one = $all[$k].Sample; $now = $one.TimeStamp100nSec
    if ($k -notmatch 'pid_(\d+)_.*engtype_(3d|compute|cuda|graphics)') { continue }
    $id = [int]$Matches[1]
    if ($script:CardLast.ContainsKey($k) -and $now -gt $script:CardWhen) { $use[$id] += ($one.RawValue - $script:CardLast[$k]) / ($now - $script:CardWhen) * 100 }
    $script:CardLast[$k] = $one.RawValue
  }
  $script:CardWhen = $now
  $use
}
function Find-Game {
  [void](Read-Card); Start-Sleep 2; $load = Read-Card
  foreach ($id in $load.Keys) {
    if ($load[$id] -lt 30) { continue }
    $p = Get-Process -Id $id -ErrorAction SilentlyContinue
    if ($p -and $p.ProcessName -notmatch '^(dwm|UnrealEditor|HeroVerse|blender|explorer)') { return $p }
  }
}
function Wait-Game {
  $until = (Get-Date).AddHours(8)
  while ($game = Find-Game) {
    "waiting: $($game.ProcessName) is using the graphics card ($(Get-Date -Format HH:mm))"
    # Gone means closed, or out of sight for five minutes: a match is often left for a moment only.
    $quiet = 0
    while ($quiet -lt 5 -and !$game.HasExited) {
      if ((Get-Date) -gt $until) { throw "$($game.ProcessName) has been using the graphics card for 8 hours." }
      Start-Sleep 60
      $now = Find-Game
      if ($now -and $now.Id -eq $game.Id) { $quiet = 0 } else { $quiet++ }
    }
  }
}

# On 25 December the whole computer switched itself off twice while a test ran beside somebody's render (no blue screen, on mains: heat).
# So only one heavy thing at a time: wait for the other render to end, let the card cool down first, and never give the compiler all processor threads.
function Read-Heat { try { [double]((nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader) | Select-Object -First 1) } catch { 0 } }
function Find-Render {
  [void](Read-Card); Start-Sleep 4; $load = Read-Card; $sum = 0; $who = @()
  foreach ($id in $load.Keys) {
    if ($load[$id] -lt 5) { continue }
    $name = (Get-Process -Id $id -ErrorAction SilentlyContinue).ProcessName
    if ($name -and $name -ne 'dwm') { $sum += $load[$id]; $who += $name }
  }
  if ($sum -ge 35) { return "$($who -join ', ') on the graphics card" }
  $cpu = (Get-CimInstance Win32_Processor | Measure-Object LoadPercentage -Average).Average
  if ($cpu -ge 75) { return "processor at $cpu %" }
}
function Wait-Room([int]$Minutes = 40) {
  $env:HV_FPS = $null; $quiet = 0; $until = (Get-Date).AddMinutes($Minutes); $said = $false
  while ($quiet -lt 2) {
    $busy = Find-Render
    if (!$busy) { ++$quiet; continue }
    $quiet = 0
    if (!$said) { "waiting for another heavy program: $busy ($(Get-Date -Format HH:mm))"; $said = $true }
    if ((Get-Date) -gt $until) { "still busy after $Minutes minutes: going on slowly (20 pictures a second)"; $env:HV_FPS = '20'; break }
    Start-Sleep 20
  }
  $until = (Get-Date).AddMinutes(5)
  while ((Read-Heat) -gt 75 -and (Get-Date) -lt $until) { Start-Sleep 5 }
}
# Programs started from here inherit the threads: 4 of the fast cores and all 16 small ones. (The engine takes all of them back at its start; run.ps1 gives it -corelimit instead.)
$Threads = @{ Compiler = 0xFFFF0055L }
function Set-Threads([long]$Mask) {
  $me = Get-Process -Id $PID; $was = $me.ProcessorAffinity
  if ([Environment]::ProcessorCount -eq 32) { $me.ProcessorAffinity = [IntPtr]$Mask }
  $was
}

function Use-Engine([scriptblock]$Work) {
  $gate = New-Object Threading.Mutex($false, 'Global\HeroVerseEngine')
  while ($true) {
    Wait-Game
    try { $got = $gate.WaitOne(14400000) } catch [Threading.AbandonedMutexException] { $got = $true }
    if (!$got) { throw 'The engine queue did not move for 4 hours.' }
    if (!(Find-Game)) { break }
    $gate.ReleaseMutex()
  }
  try { Wait-Room; Wait-Memory 8; & $Work } finally { $gate.ReleaseMutex(); $gate.Dispose() }
}

# Two background Blenders at most: three of them and the game do not fit in memory together.
function Use-Blender([scriptblock]$Work) {
  $gate = New-Object Threading.Semaphore(2, 2, 'Global\HeroVerseBlender')
  Wait-Game
  if (!$gate.WaitOne(5400000)) { throw 'Blender queue is stuck.' }
  try { Wait-Memory 4; & $Work } finally { [void]$gate.Release(); $gate.Dispose() }
}
