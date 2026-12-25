#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "HeroGameMode.generated.h"

UCLASS()
class HEROVERSE_API AHeroGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AHeroGameMode();

	virtual void StartPlay() override;

private:
	/** Makes any map playable: adds a city and basic sky lighting if the level has none. */
	void EnsureWorldSetup();
	/** Scatters physics crates along the streets near the start so abilities have something to hit. */
	void SpawnCrates();

	UPROPERTY(EditDefaultsOnly, Category = "World")
	int32 CrateCount = 30;

	/** APEX squads placed around the start. */
	UPROPERTY(EditDefaultsOnly, Category = "Enemies")
	int32 StartingSquads = 5;

	/** A "robot attack" brings a new squad whenever fewer than this many enemies are alive. */
	UPROPERTY(EditDefaultsOnly, Category = "Enemies")
	int32 MinLiveEnemies = 14;

	UPROPERTY(EditDefaultsOnly, Category = "Enemies")
	float ReinforceInterval = 20.f;

	/** Pedestrians kept around the player; far, unseen ones are moved back near the player. */
	UPROPERTY(EditDefaultsOnly, Category = "World")
	int32 CivilianCount = 60;

	void ManageCrowd();
	FTimerHandle CrowdTimer;
	FVector CrowdCenter = FVector::ZeroVector;
	FRandomStream CrowdRng;

	void SpawnSquad(const FVector& Center);
	/** Ground near Around (see UCityInfo::PickGroundPoint). */
	FVector PickGroundPoint(const FVector& Around, float MinDist, float MaxDist);
	/** Where the player starts: the level's PlayerStart, or the origin. */
	FVector GetStartLocation() const;
	void Reinforce();

	FTimerHandle ReinforceTimer;
	FRandomStream EnemyRng;

	/** Effects and sounds that are played by name: held here so they stay loaded. */
	UPROPERTY()
	TArray<TObjectPtr<UObject>> EffectAssets;
};
