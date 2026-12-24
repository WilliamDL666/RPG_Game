#include "HeroSettings.h"

#include "Misc/ConfigCacheIni.h"

FHeroSettings& FHeroSettings::Get()
{
	static FHeroSettings Settings;
	static bool bSettingsRead = false;
	if (!bSettingsRead)
	{
		bSettingsRead = true;
		const auto Read = [](const TCHAR* Key, int32& Value, int32 Low, int32 High)
		{
			if (GConfig->GetInt(TEXT("HeroVerse"), Key, Value, GGameUserSettingsIni)) { Value = FMath::Clamp(Value, Low, High); }
		};
		Read(TEXT("MasterVolume"), Settings.Master, 0, 10);
		Read(TEXT("MusicVolume"), Settings.Music, 0, 10);
		Read(TEXT("EffectsVolume"), Settings.Effects, 0, 10);
		Read(TEXT("LookSpeed"), Settings.Look, 1, 30);
		int32 Invert = 0, Sky = 0, Film = 1;
		Read(TEXT("CinematicCamera"), Film, 0, 1);
		Settings.bCinematic = Film != 0;
		Read(TEXT("InvertY"), Invert, 0, 1);
		Read(TEXT("Weather"), Sky, 0, 3);
		Settings.bInvertY = Invert != 0;
		Settings.Weather = static_cast<EWeather>(Sky);
	}
	return Settings;
}

void FHeroSettings::Save() const
{
	GConfig->SetInt(TEXT("HeroVerse"), TEXT("MasterVolume"), Master, GGameUserSettingsIni);
	GConfig->SetInt(TEXT("HeroVerse"), TEXT("MusicVolume"), Music, GGameUserSettingsIni);
	GConfig->SetInt(TEXT("HeroVerse"), TEXT("EffectsVolume"), Effects, GGameUserSettingsIni);
	GConfig->SetInt(TEXT("HeroVerse"), TEXT("LookSpeed"), Look, GGameUserSettingsIni);
	GConfig->SetInt(TEXT("HeroVerse"), TEXT("InvertY"), bInvertY ? 1 : 0, GGameUserSettingsIni);
	GConfig->SetInt(TEXT("HeroVerse"), TEXT("Weather"), static_cast<int32>(Weather), GGameUserSettingsIni);
	GConfig->SetInt(TEXT("HeroVerse"), TEXT("CinematicCamera"), bCinematic ? 1 : 0, GGameUserSettingsIni);
	GConfig->Flush(false, GGameUserSettingsIni);
}
