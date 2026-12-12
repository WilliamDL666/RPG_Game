#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "CityGenerator.generated.h"

class UInstancedStaticMeshComponent;
class UStaticMeshComponent;

/**
 * Grey-box city: a street grid with random-height buildings, all as instanced cubes.
 * Streets run through the origin, so (0,0) is always an open intersection.
 * Change the properties in the Details panel and it rebuilds immediately.
 */
UCLASS()
class HEROVERSE_API ACityGenerator : public AActor
{
	GENERATED_BODY()

public:
	ACityGenerator();

	virtual void OnConstruction(const FTransform& Transform) override;

	/** Blocks along each side. 12 blocks at the default sizes is roughly 1 km across. */
	UPROPERTY(EditAnywhere, Category = "City", meta = (ClampMin = "1", ClampMax = "40"))
	int32 BlocksPerSide = 12;

	UPROPERTY(EditAnywhere, Category = "City", meta = (ClampMin = "1000"))
	float BlockSize = 6000.f;

	UPROPERTY(EditAnywhere, Category = "City", meta = (ClampMin = "500"))
	float StreetWidth = 2200.f;

	/** Each block is split into LotsPerSide x LotsPerSide buildings. */
	UPROPERTY(EditAnywhere, Category = "City", meta = (ClampMin = "1", ClampMax = "4"))
	int32 LotsPerSide = 2;

	UPROPERTY(EditAnywhere, Category = "City")
	float LotGap = 400.f;

	UPROPERTY(EditAnywhere, Category = "City")
	float MinHeight = 1500.f;

	UPROPERTY(EditAnywhere, Category = "City")
	float MaxHeight = 9000.f;

	/** Chance a lot becomes a skyscraper up to SkyscraperHeight. */
	UPROPERTY(EditAnywhere, Category = "City", meta = (ClampMin = "0", ClampMax = "1"))
	float SkyscraperChance = 0.12f;

	UPROPERTY(EditAnywhere, Category = "City")
	float SkyscraperHeight = 22000.f;

	/** Chance a lot is left empty as a plaza. */
	UPROPERTY(EditAnywhere, Category = "City", meta = (ClampMin = "0", ClampMax = "1"))
	float PlazaChance = 0.08f;

	UPROPERTY(EditAnywhere, Category = "City")
	int32 Seed = 1337;

	UFUNCTION(CallInEditor, Category = "City")
	void Rebuild();

	// Queries used by the HUD (minimap, waypoint, location banner).
	bool HasBuildings() const { return BuildingBounds.Num() > 0; }
	const TArray<FBox>& GetBuildingBounds() const { return BuildingBounds; }
	FVector GetTallestRoof() const { return TallestRoof; }
	float GetCityHalfSize() const;
	FString GetDistrictName(const FVector& Location) const;

protected:
	virtual void BeginPlay() override;

	UPROPERTY(VisibleAnywhere, Category = "City")
	TObjectPtr<UStaticMeshComponent> Ground;

	UPROPERTY(VisibleAnywhere, Category = "City")
	TObjectPtr<UInstancedStaticMeshComponent> Buildings;

private:
	/** Reads building boxes back from the instances; level actors don't rerun construction at play time. */
	void CacheBuildingData();

	TArray<FBox> BuildingBounds;
	FVector TallestRoof = FVector::ZeroVector;
};
