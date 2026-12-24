# Builds the editor target and prints only errors and the result.
$env:UE_SDKS_ROOT = 'E:\RPG\Saved\AutoSDK'
& 'F:\Epic Games\UE_5.6\Engine\Build\BatchFiles\Build.bat' HeroVerseEditor Win64 Development -Project="E:/RPG/HeroVerse.uproject" -WaitMutex 2>&1 | Select-String 'error C|error LNK|Result:' | ForEach-Object Line
