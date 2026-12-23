#pragma once

#include "CoreMinimal.h"
#include "GameFramework/SaveGame.h"
#include "HeroSave.generated.h"

/** What carries over between sessions (Saved/SaveGames/HeroVerse.sav). Loadout and suit live in the user settings. */
UCLASS()
class HEROVERSE_API UHeroSave : public USaveGame
{
	GENERATED_BODY()

public:
	UPROPERTY() int32 Version = 1;
	UPROPERTY() int32 XP = 0;
	UPROPERTY() int32 MissionsDone = 0;
	UPROPERTY() int32 RobotsDown = 0;
	UPROPERTY() int32 PowersUsedMask = 0;
	UPROPERTY() float Distance = 0.f;
	UPROPERTY() bool bReachedTower = false;
	/** Where the player last stood on solid ground, and on which map. */
	UPROPERTY() FString Map;
	UPROPERTY() FVector Location = FVector::ZeroVector;
	UPROPERTY() float Yaw = 0.f;
	UPROPERTY() float Hour = -1.f;
};
