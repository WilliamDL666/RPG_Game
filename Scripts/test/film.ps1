# Films powers frame by frame: six exact moments after each cast, enemies ahead, then a strip per power in Saved\Shots.
#   .\Scripts\test\film.ps1 -Powers 10:repulsor,9:blink -Code         (index:name; -Hour 11 noon, 17.6 dusk, 22 night)
param([string[]]$Powers, [double]$Hour = 17.2, [switch]$Code, [string]$Mats, [string]$At = '-5250 2150 100 -40 -8', [double[]]$When = @(0.25, 0.42, 0.7, 1.1, 1.8, 2.8), [string]$Out = 'film.jpg', [string]$Extra = '')
$steps = @("2=HvTime $Hour"); $T = 5.0; $names = @()
foreach ($p in $Powers) {
  $id, $name = $p -split ':'; $names += $name
  $steps += "$T=HvTp $At"; $steps += "$($T+0.1)=HvAssign 0 $id"; $steps += "$($T+0.4)=HvAct partner"; $steps += "$($T+0.5)=HvAct targets"
  if ($id -eq '3') { $steps += "$($T+0.6)=HvAct charge" }
  $c = $T + 1.4; $steps += "$c=HvPower 0"; $k = 0
  foreach ($d in $When) { $steps += "$([Math]::Round($c+$d,2))=HvShot p_${name}_$k"; $k++ }
  $steps += "$($c+$When[-1]+0.3)=HvAct kill"; $T = $c + $When[-1] + 2.8
}
& "$PSScriptRoot\go.ps1" -Code:$Code -Mats $Mats -Script ($steps -join '|') -Extra "-Lang=zh -HvCapture24 -Loadout=0,1,2,4 $Extra" -Strips "$Out $($names -join ' ')"
