# Shared by perf.ps1 and ab.ps1: who else is using the graphics card, and since when. Needs lock.ps1 loaded first (Read-Card).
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
function Read-Watch($File) {
  @(Get-Content -LiteralPath $File | ForEach-Object { $a = $_ -split '\|'; [pscustomobject]@{ At = [DateTime]::Parse($a[0], $null, 'RoundtripKind'); Load = [int]($a[1] -replace '\D'); Who = $a[2] } })
}
# Time (UTC) at the start of a line of the game's log.
function Read-LogTime([string]$Line) {
  if ($Line -match '^\[([\d.]+-[\d.]+):(\d+)\]') { [DateTime]::SpecifyKind([DateTime]::ParseExact($Matches[1], 'yyyy.MM.dd-HH.mm.ss', $null), 'Utc').AddMilliseconds([int]$Matches[2]) }
}
