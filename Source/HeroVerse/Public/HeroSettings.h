#pragma once

#include "CoreMinimal.h"

enum class EWeather : int32 { Auto, Clear, Rain, Fog };

/** What the pause menu can change, kept in GameUserSettings.ini next to the language and the loadout. */
struct HEROVERSE_API FHeroSettings
{
	int32 Master = 8, Music = 6, Effects = 8; // 0..10
	int32 Look = 10;                          // tenths: 10 is the normal mouse speed
	bool bInvertY = false;
	bool bCinematic = true;                   // framed shots and slow motion on the big moments
	EWeather Weather = EWeather::Auto;

	static FHeroSettings& Get();
	void Save() const;
	float MusicVolume() const { return Master * Music / 100.f; }
	float EffectsVolume() const { return Master * Effects / 100.f; }
};
