#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "CrowdPace.generated.h"

/**
 * Walking is the dearest thing the robots do: every step sweeps a capsule through the street.
 * Nobody sees the difference sixty metres away or behind the camera, so there they take fewer, longer steps.
 */
UCLASS()
class UCrowdPace : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(UCrowdPace, STATGROUP_Tickables); }
	virtual bool DoesSupportWorldType(const EWorldType::Type Type) const override { return Type == EWorldType::Game || Type == EWorldType::PIE; }

private:
	float Wait = 0.f;
};
