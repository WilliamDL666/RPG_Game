# Runs a python script in the full editor (off screen), for jobs the commandlet cannot do because they need the editor's windows: retargeting, for one.
# .\Scripts\test\editor_script.ps1 retarget_more.py
param([Parameter(Mandatory)][string]$Name, [string]$Find = 'HeroVerse: ', [int]$Minutes = 10)
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
. (Join-Path $PSScriptRoot 'lock.ps1')
Use-Engine {
  $run = Join-Path $Root 'Saved\editor_script.py'
  $log = "$Root\Saved\Logs\EditorScript.log"
  @"
import traceback, unreal
path = r'$Root\Scripts\$Name'
try:
    exec(compile(open(path, encoding='utf-8').read(), path, 'exec'), {'__name__': '__main__', '__file__': path})
    unreal.log('HeroVerse: editor script done')
except Exception:
    unreal.log_error('HeroVerse: editor script FAILED ' + traceback.format_exc())
unreal.SystemLibrary.quit_editor()
"@ | Set-Content $run -Encoding ascii
  $p = Start-Process 'F:\Epic Games\UE_5.6\Engine\Binaries\Win64\UnrealEditor.exe' -PassThru -WindowStyle Hidden -ArgumentList "`"$Root\HeroVerse.uproject`" /Engine/Maps/Entry -ExecutePythonScript=`"$run`" -unattended -nosplash -RenderOffscreen -corelimit=8 -abslog=`"$log`""
  if (!$p.WaitForExit($Minutes * 60000)) { $p.Kill(); 'editor script timed out' }
  Select-String -Path $log -Pattern $Find | Select-Object -Last 20 | ForEach-Object { $_.Line.Substring(0, [Math]::Min(240, $_.Line.Length)) }
}
