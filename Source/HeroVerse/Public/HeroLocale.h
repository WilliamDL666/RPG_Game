#pragma once

#include "CoreMinimal.h"

/**
 * English / Chinese switch for everything the HUD draws. Game code keeps writing English; the HUD passes
 * each string through Tr() on its way to the canvas. The choice is saved in GameUserSettings.ini
 * ([HeroVerse] Language=zh|en) and -Lang=en / -Lang=zh on the command line overrides it.
 */
namespace HeroLocale
{
	HEROVERSE_API bool IsChinese();
	HEROVERSE_API void SetChinese(bool bChinese);
	HEROVERSE_API void Toggle();

	/**
	 * The text in the current language. Whole strings are matched first (ignoring case); otherwise known
	 * phrases inside it are swapped, which covers lines with numbers in them ("ALT 12 m").
	 */
	HEROVERSE_API FString Tr(const FString& English);
}
