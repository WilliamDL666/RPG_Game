#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "RobotWreck.generated.h"

class UPointLightComponent;
class USkeletalMeshComponent;
class UStaticMesh;
class UStaticMeshComponent;

/** A destroyed APEX robot: its armour bursts into physical pieces that spit sparks, settle and shrink away. */
UCLASS(NotPlaceable, Transient)
class HEROVERSE_API ARobotWreck : public AActor
{
	GENERATED_BODY()

public:
	ARobotWreck();

	/** Replaces Body (which the caller hides) with pieces in the same pose. Push is the velocity the robot died with. */
	static ARobotWreck* Burst(USkeletalMeshComponent* Body, const FVector& Push, float Power, const FLinearColor& Eye);

	virtual void Tick(float DeltaSeconds) override;

private:
	UPROPERTY()
	TArray<TObjectPtr<UStaticMesh>> PieceMeshes;

	UPROPERTY()
	TArray<TObjectPtr<UStaticMeshComponent>> Pieces;

	UPROPERTY()
	TObjectPtr<UPointLightComponent> Flash;

	float Age = 0.f;
	float NextSpark = 0.25f;
	float FlashPeak = 0.f;
	float PieceScale = 1.f;
};
