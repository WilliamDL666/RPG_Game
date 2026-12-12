#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "HeroFX.generated.h"

class UStaticMeshComponent;
class UMaterialInstanceDynamic;

/** Short-lived additive effect: a beam between two points or an expanding shockwave ring. */
UCLASS(NotPlaceable)
class HEROVERSE_API AHeroFX : public AActor
{
	GENERATED_BODY()

public:
	AHeroFX();

	static void SpawnBeam(UWorld* World, const FVector& Start, const FVector& End, const FLinearColor& Color, float Width, float Duration);
	static void SpawnShockwave(UWorld* World, const FVector& Center, float Radius, const FLinearColor& Color, float Duration);

	virtual void Tick(float DeltaSeconds) override;

private:
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<UStaticMeshComponent> Mesh;

	UPROPERTY()
	TObjectPtr<UMaterialInstanceDynamic> Material;

	float Duration = 0.2f;
	float Age = 0.f;
	float StartIntensity = 8.f;
	bool bShockwave = false;
	float ShockRadius = 0.f;
};
