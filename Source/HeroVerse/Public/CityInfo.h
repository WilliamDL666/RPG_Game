#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "CityInfo.generated.h"

class ACityGenerator;

/**
 * What the game needs to know about whatever city is loaded: building footprints (minimap), the tallest
 * roof (free-roam waypoint), district names, and safe ground spots to spawn things on.
 * Works for the procedural grey-box city (reads ACityGenerator) and for authored maps like NYC_HeroCity
 * (scans the level's large static meshes once).
 */
UCLASS()
class HEROVERSE_API UCityInfo : public UWorldSubsystem
{
	GENERATED_BODY()

public:
	const TArray<FBox>& GetBuildings();
	bool GetTallestRoof(FVector& Out);
	FString GetDistrictName(const FVector& Location);
	/** Bounds of the whole playable area. */
	FBox GetCityBounds();

	/**
	 * A walkable spot on the ground MinDist..MaxDist from Around, at roughly the same height
	 * (so not a rooftop or inside a building). Falls back to Around if nothing suitable is found.
	 */
	FVector PickGroundPoint(const FVector& Around, float MinDist, float MaxDist, FRandomStream& Rng);

	/** True on the procedural grey-box map (which also has its own district names and street grid). */
	bool IsProceduralCity();

private:
	void Scan();

	bool bScanned = false;
	TWeakObjectPtr<ACityGenerator> Generator;
	TArray<FBox> Buildings;
	FVector TallestRoof = FVector::ZeroVector;
	FBox Bounds = FBox(ForceInit);
};
