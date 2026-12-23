#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "CivilianCharacter.generated.h"

/**
 * A pedestrian: strolls between nearby ground points and runs from fights.
 * Not a combat character, so heroes and APEX ignore them; the game mode recycles them around the player.
 */
UCLASS()
class HEROVERSE_API ACivilianCharacter : public ACharacter
{
	GENERATED_BODY()

public:
	ACivilianCharacter();

	virtual void Tick(float DeltaSeconds) override;

	/** Held in an APEX cage: stands still until freed. */
	void SetCaptive(bool bHeld);
	bool IsCaptive() const { return bCaptive; }
	bool bCaptive = false;
	bool IsPanicking() const;

protected:
	virtual void BeginPlay() override;

	/** A friendly robot shell (the APEX shell repainted in light colours with warm eyes): no humans in the city. */
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USkeletalMeshComponent> Shell;

private:
	void PickNewTarget();
	/** A fight nearby: aggro enemies or fresh damage numbers. Returns its location. */
	bool FindThreat(FVector& Out) const;

	FVector Target = FVector::ZeroVector;
	FVector FleeFrom = FVector::ZeroVector;
	float PanicUntil = 0.f;
	float StuckTime = 0.f;
	float NextThreatCheck = 0.f;
	float PauseUntil = 0.f;
	float WalkSpeed = 160.f;

	FRandomStream Rng;
};
