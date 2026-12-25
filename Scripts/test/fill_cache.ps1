# Computes everything the levels need (Nanite, distance fields, shaders) into the engine's cache, so that no test run has to do it.
# Needed once after the cache was lost: a level that then takes ten minutes to open is the sign. .\Scripts\test\fill_cache.ps1 NYC_Manhattan,NYC_Modern
param([string[]]$Maps = @('NYC_Manhattan', 'NYC_Modern'), [int]$Cores = 16)
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
. (Join-Path $PSScriptRoot 'lock.ps1')
Use-Engine {
  $t = Get-Date
  & 'F:\Epic Games\UE_5.6\Engine\Binaries\Win64\UnrealEditor-Cmd.exe' "$Root\HeroVerse.uproject" -run=DerivedDataCache -fill "-Map=$($Maps -join '+')" -TargetPlatform=WindowsEditor "-corelimit=$Cores" -unattended -nosplash -abslog="$Root\Saved\Logs\FillCache.log" *> $null
  'cache filled in {0:n0} s, exit code {1}' -f ((Get-Date) - $t).TotalSeconds, $LASTEXITCODE
  '{0} meshes built' -f @(Select-String -Path "$Root\Saved\Logs\FillCache.log" -Pattern 'Building static mesh').Count
}
