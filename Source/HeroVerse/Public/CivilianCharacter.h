#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "Subsystems/WorldSubsystem.h"
#include "CivilianCharacter.generated.h"

class ACivilianCharacter;
class AStreetTraffic;

/** One pedestrian as the others see it. */
struct FCrowdMember
{
	TWeakObjectPtr<ACivilianCharacter> Who;
	FVector2D At = FVector2D::ZeroVector;
	FVector2D Speed = FVector2D::ZeroVector;
};

/** What the crowd knows together, so that each one need not look for itself: where the others are and what is frightening. */
UCLASS()
class HEROVERSE_API UCrowdField : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(UCrowdField, STATGROUP_Tickables); }
	/** Something frightening at a point; everybody within Range runs. */
	void Fright(const FVector& At, float Range);
	/** The nearest thing to run from. */
	bool FindThreat(const FVector& From, FVector& Out) const;

	TArray<FCrowdMember> Members;
	/** The player: walked around like anybody else, and close enough to see how well one walks. */
	FVector Hero = FVector::ZeroVector;
	float HeroWide = 45.f;

private:
	struct FThreat { FVector At; float Range; float Until; };
	TArray<FThreat> Threats;
	float NextLook = 0.f;
};

/**
 * A pedestrian: walks along the pavements, waits at crossings and runs from fights.
 * Not a combat character, so heroes and APEX ignore them; the game mode recycles them around the player.
 * Moves itself: the streets are surveyed (AStreetTraffic), so there is no floor or wall to feel for.
 */
UCLASS()
class HEROVERSE_API ACivilianCharacter : public ACharacter
{
	GENERATED_BODY()

public:
	ACivilianCharacter();

	virtual void Tick(float DeltaSeconds) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

	/** Held in an APEX cage: stands still until freed. */
	void SetCaptive(bool bHeld);
	bool IsCaptive() const { return bCaptive; }
	bool bCaptive = false;
	bool IsPanicking() const;
	/** Puts it on a pavement (an index into AStreetTraffic::GetSidewalks), or on open ground. */
	void PlaceOn(int32 InWalk, const FVector& Ground);

protected:
	virtual void BeginPlay() override;

	/** A friendly robot shell (the APEX shell repainted in light colours with warm eyes): no humans in the city. */
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USkeletalMeshComponent> Shell;

	UPROPERTY()
	TObjectPtr<class UBlendSpace> Strides;

private:
	void PickNewTarget();
	/** Which way to go this moment along the pavements, and how fast. */
	FVector2D Stroll(const AStreetTraffic& City, float Dt, float& Pace);
	/** The same on open ground. */
	FVector2D Wander(float Dt, float& Pace);
	/** Sidestep for whoever is in the way. */
	FVector2D GiveWay(const FVector2D& Way, float& Pace);
	/** At the end of a pavement: which one next. */
	void TurnCorner(const AStreetTraffic& City);

	FVector Target = FVector::ZeroVector;
	FVector FleeFrom = FVector::ZeroVector;
	float PanicUntil = 0.f;
	float NextThreatCheck = 0.f;
	float PauseUntil = 0.f;
	float NextProbe = 0.f, NextFloor = 0.f, NextPass = 0.f;
	float WalkSpeed = 160.f, RunSpeed = 540.f;
	FVector2D Speed = FVector2D::ZeroVector;
	FVector2D Swerve = FVector2D::ZeroVector;
	float Floor = 0.f, FloorNow = 0.f;
	float Facing = 0.f, Tall = 92.f;
	float Skipped = 0.f;
	int32 Walk = INDEX_NONE;   // the pavement it is on
	int32 File = 2;            // which of the files side by side
	float Slack = 0.f;         // how far short of the corner it stops
	bool bAlong = true;        // from A to B
	int32 Seat = INDEX_NONE;   // its place in UCrowdField::Members
	int32 Beat = 0;
	int32 SpeedAxis = 1;

	FRandomStream Rng;
};
