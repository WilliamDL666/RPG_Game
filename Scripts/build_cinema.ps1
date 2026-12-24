# Rebuilds the film-look materials (Scripts/build_cinema.py) and reports any failure.
$env:HV_BATCH = 'build_cinema.py'
& 'F:\Epic Games\UE_5.6\Engine\Binaries\Win64\UnrealEditor-Cmd.exe' E:\RPG\HeroVerse.uproject -run=pythonscript -script="E:/RPG/Scripts/import_batch.py" -unattended -nosplash *> $null
$env:HV_BATCH = $null
Select-String -Path E:\RPG\Saved\Logs\HeroVerse.log -Pattern 'HeroVerse: batch|Assertion|error X|LogPython: Error' | ForEach-Object Line
