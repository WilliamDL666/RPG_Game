#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GroundScar.generated.h"

/** What a power leaves behind: cracks that glow and cool, soot, or a sheet of frost, projected on whatever was hit. */
UCLASS(NotPlaceable, Transient)
class HEROVERSE_API AGroundScar : public AActor
{
	GENERATED_BODY()
public:
	AGroundScar();
	/** Looks for a surface under At (against Normal) and marks it. Old marks make room for new ones. */
	static void Leave(UWorld* World, const FVector& At, float Radius, float Seconds, const FLinearColor& Glow,
		bool bFrost = false, FVector Normal = FVector::UpVector);
	virtual void Tick(float DeltaSeconds) override;

private:
	UPROPERTY() TObjectPtr<class UDecalComponent> Mark;
	UPROPERTY() TObjectPtr<class UMaterialInstanceDynamic> Look;
	float Age = 0.f, Life = 8.f;
	bool bIce = false;
};
