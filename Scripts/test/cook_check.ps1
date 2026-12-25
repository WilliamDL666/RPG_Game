# Compiles materials the way the package needs them: every kind of mesh, not only Nanite, whose shaders are more tolerant than the rest. The editor shows none of these errors.
#   .\Scripts\test\cook_check.ps1 /Game/City/Shops/M_ShopInterior,/Game/City/Cars/M_CarDoorway
param([Parameter(Mandatory)][string[]]$Packages)
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
. (Join-Path $PSScriptRoot 'lock.ps1')
Use-Engine {
  $log = "$Root\Saved\Logs\CookCheck.log"
  & 'F:\Epic Games\UE_5.6\Engine\Binaries\Win64\UnrealEditor-Cmd.exe' "$Root\HeroVerse.uproject" -run=Cook -TargetPlatform=Windows "-Package=$($Packages -join '+')" -CookSinglePackage "-OutputDir=$Root\Saved\CookCheck" -unattended -nosplash -abslog="$log" *> $null
  $bad = @(Select-String -Path $log -Pattern 'Failed to compile|: error: |LogCook: Error' | ForEach-Object Line | Select-Object -Unique)
  $bad | Select-Object -First 25 | ForEach-Object { $_.Substring(0, [Math]::Min(300, $_.Length)) }
  Select-String -Path $log -Pattern 'Success - |Failure - ' | Select-Object -Last 1 | ForEach-Object Line
  "$($Packages.Count) checked, $(@($bad -match 'Failed to compile').Count) with errors"
}
