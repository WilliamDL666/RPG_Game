# Builds the editor target of the checkout this script sits in, and prints only errors and the result.
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$env:UE_SDKS_ROOT = 'E:\RPG\Saved\AutoSDK'
& 'F:\Epic Games\UE_5.6\Engine\Build\BatchFiles\Build.bat' HeroVerseEditor Win64 Development -Project="$Root\HeroVerse.uproject" -WaitMutex 2>&1 | Select-String 'error C|error LNK|error :|Result:' | ForEach-Object Line
