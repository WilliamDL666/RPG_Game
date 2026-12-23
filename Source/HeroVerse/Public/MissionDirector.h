#pragma once

#include "CoreMinimal.h"
#include "CombatCharacter.h"
#include "GameFramework/Actor.h"
#include "MissionDirector.generated.h"

class ACivilianCharacter;
class AEnemyCharacter;
class UStaticMeshComponent;

enum class EMissionKind : uint8 { Rescue, Chase, Hold, Boss, Count };
enum class EMissionStage : uint8 { Quiet, Offered, Active };

/** APEX courier craft: flees along the streets until it is shot down. */
UCLASS(NotPlaceable)
class HEROVERSE_API AApexCourier : public ACombatCharacter
{
	GENERATED_BODY()

public:
	AApexCourier();
	virtual void Tick(float DeltaSeconds) override;
	virtual bool IsMassive() const override { return true; }
	bool bFleeing = false;

protected:
	virtual void BeginPlay() override;
	virtual void OnDied(AActor* Killer) override;

private:
	void PickLeg();
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Body;
	FVector Heading = FVector::ForwardVector;
	FVector Goal = FVector::ZeroVector;
	float Speed = 0.f;
	float NextSpark = 0.f;
	float LaneZ = 0.f;
};

/**
 * Runs one mission at a time: offers it at a spot in the city, starts it when the hero arrives, tracks it, pays XP,
 * then offers the next kind. The HUD reads the public fields.
 */
UCLASS(NotPlaceable)
class HEROVERSE_API AMissionDirector : public AActor
{
	GENERATED_BODY()

public:
	AMissionDirector();
	static AMissionDirector* Get(const UWorld* World);
	virtual void Tick(float DeltaSeconds) override;

	/** Debug: start this kind right in front of the player. */
	void Force(EMissionKind What);

	EMissionStage GetStage() const { return Stage; }
	FString Title() const;
	FString Detail() const;
	/** 0..1, or below zero when there is nothing to measure. */
	float Progress() const;
	/** Seconds left, or below zero when there is no limit. */
	float TimeLeft() const { return Limit > 0.f ? Limit - Clock : -1.f; }
	bool GetWaypoint(FVector& Out) const;
	AEnemyCharacter* GetBoss() const;

	/** Result line shown for a few seconds after a mission ends. */
	FString Result;
	bool bWon = false;
	float ResultTime = -100.f;

private:
	struct FCaptive
	{
		TWeakObjectPtr<ACivilianCharacter> Who;
		TObjectPtr<UStaticMeshComponent> Cage;
		float Held = 0.f;
	};

	void Offer();
	void Begin();
	void Finish(bool bSuccess);
	void Guard(const FVector& Around, int32 Soldiers, int32 Gunners, int32 Heavies, bool bHunting);
	UStaticMeshComponent* AddProp(const TCHAR* Name, const FVector& At, float Scale);
	void ClearProps();
	FVector GroundAt(const FVector& Around, float Min, float Max);

	EMissionStage Stage = EMissionStage::Quiet;
	EMissionKind Kind = EMissionKind::Rescue;
	int32 Next = 0;
	int32 Round = 0;
	FVector Site = FVector::ZeroVector;
	float Clock = 0.f;
	float Limit = 0.f;
	float Charge = 0.f;
	float NextWave = 0.f;
	bool bInside = false;
	int32 Freed = 0;
	int32 KillsSeen = 0;
	TArray<FCaptive> Captives;
	TWeakObjectPtr<AApexCourier> Courier;
	TWeakObjectPtr<AEnemyCharacter> Boss;
	FRandomStream Rng;
	UPROPERTY() TArray<TObjectPtr<UStaticMesh>> Meshes;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Props;
};
