#pragma once

#include "CoreMinimal.h"

/** One wearable armour suit. Meshes and paint come from Scripts/suit_catalog.py; the bonuses live here. */
struct FHeroSuit
{
	const TCHAR* Name;
	const TCHAR* Perk;
	const TCHAR* Mesh;
	/** Menu swatches, and the colour of the hero's own effects. */
	FLinearColor Paint;
	FLinearColor Trim;
	FLinearColor Glow;
	/** Multipliers, except Defense which is added. */
	float Health = 1.f;
	float Defense = 0.f;
	float Attack = 1.f;
	float Cooldown = 1.f;
	float Regen = 1.f;
	float Speed = 1.f;
};

namespace HeroSuits
{
	HEROVERSE_API const TArray<FHeroSuit>& All();
}
