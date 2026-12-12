# Automated in-game check: launches the game, runs console commands at set times, screenshots after each.
#
#   powershell -File Scripts/test/run.ps1 -Script "15=HvPower 3|20=HvAct attack" -Shots "HvPower 3:2:mech","HvAct attack:0.4:punch"
#
# -Script  "<seconds>=<console command>|..." passed to the game as -HvScript (see AHeroPlayerController::RunDebugScript).
# -Shots   "<command>:<seconds after that command first ran>:<file name>", in the order they happen.
# Screenshots go to Saved/Shots. The map takes 15-90 s to load; commands count from game start.
#
# WARNING: this closes any running game or editor first and closes the game again at the end.
# Never run it while the user is playing.
param([string]$Script, [string[]]$Shots, [string]$Extra = "", [int]$Tail = 3, [switch]$KeepOpen)
$Root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$Out = Join-Path $Root "Saved\Shots"
New-Item -ItemType Directory -Force $Out | Out-Null
$log = Join-Path $Root "Saved\Logs\HeroVerse.log"
$editor = "F:\Epic Games\UE_5.6\Engine\Binaries\Win64\UnrealEditor.exe"
Get-Process UnrealEditor* -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep 2
Remove-Item $log -ErrorAction SilentlyContinue
Start-Process $editor -ArgumentList "`"$Root\HeroVerse.uproject`" -game -windowed -ResX=1600 -ResY=900 -nosplash -HvScript=`"$Script`" $Extra"
$seenAt = @{}
$deadline = (Get-Date).AddMinutes(8)
foreach ($shot in $Shots) {
  $parts = $shot.Split(":")
  $cmd = $parts[0]; $delay = [double]$parts[1]; $name = $parts[2]
  while (-not $seenAt.ContainsKey($cmd) -and (Get-Date) -lt $deadline) {
    if ((Test-Path $log) -and (Select-String -Path $log -Pattern ("HeroVerse: script " + [regex]::Escape($cmd) + "\s*$") -Quiet -ErrorAction SilentlyContinue)) { $seenAt[$cmd] = Get-Date; break }
    Start-Sleep -Milliseconds 120
  }
  if (-not $seenAt.ContainsKey($cmd)) { Write-Output "timeout waiting for $cmd"; break }
  $wait = ($seenAt[$cmd].AddSeconds($delay) - (Get-Date)).TotalMilliseconds
  if ($wait -gt 0) { Start-Sleep -Milliseconds ([int]$wait) }
  & (Join-Path $PSScriptRoot "cap.ps1") -Out (Join-Path $Out "$name.png")
  Write-Output "shot $Out\$name.png"
}
Start-Sleep $Tail
if (-not $KeepOpen) { Get-Process UnrealEditor* -ErrorAction SilentlyContinue | Stop-Process -Force }
