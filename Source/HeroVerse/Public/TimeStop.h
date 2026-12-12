#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "TimeStop.generated.h"

class UPrimitiveComponent;

/**
 * The time-stop power: everything except the hero (and what the hero owns) freezes for a few seconds.
 * Actors are frozen through CustomTimeDilation; loose physics props are parked and get their velocity back after.
 * Hits landed meanwhile still count, and their knockback goes off when time resumes.
 */
UCLASS()
class HEROVERSE_API UTimeStop : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	void Start(float Seconds, AActor* Instigator);
	void Stop();

	bool IsActive() const { return bActive; }
	float GetRemaining() const;
	/** What an actor's CustomTimeDilation should be when nothing else (hit-stop) is slowing it. */
	float GetBaseDilation(const AActor* Actor) const;

	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(UTimeStop, STATGROUP_Tickables); }

private:
	/** Near zero rather than zero, so nothing divides by a zero delta. */
	static constexpr float FrozenDilation = 0.002f;

	void Freeze(AActor* Actor);
	bool IsExempt(const AActor* Actor) const;

	struct FParkedBody
	{
		TWeakObjectPtr<UPrimitiveComponent> Body;
		FVector Linear;
		FVector Angular;
	};

	bool bActive = false;
	float EndTime = 0.f;
	float NextSweep = 0.f;
	TWeakObjectPtr<AActor> Owner;
	TSet<TWeakObjectPtr<AActor>> Frozen;
	TArray<FParkedBody> Parked;
};
