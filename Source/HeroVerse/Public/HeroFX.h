#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "HeroFX.generated.h"

class UProceduralMeshComponent;
enum class EPowerShape : uint8 { Wave, Halo, Spiral, Chrono, Web, Wake, Flare, Beam, Exhaust, Snare, Barrier };
enum class ESpark : uint8 { Vent, Burst, Explosion };
enum class EHeroCue : uint8 { Hatch, Fold, Drop, Cast, Well, Swipe, Strike, Breaker, Fling, Rupture };


/** Spatial effects. Each transient actor batches its trails, arcs and particles in one mesh. */
UCLASS(NotPlaceable)
class HEROVERSE_API AHeroFX : public AActor
{
	GENERATED_BODY()

public:
	AHeroFX();

	static void SpawnBeam(UWorld* World, const FVector& Start, const FVector& End, const FLinearColor& Color, float Width, float Duration);
	static void SpawnShockwave(UWorld* World, const FVector& Center, float Radius, const FLinearColor& Color, float Duration);

	virtual void Tick(float DeltaSeconds) override;

	static AHeroFX* Pattern(UWorld* World, const FVector& Point, float Size, FLinearColor Color, float Seconds,
		EPowerShape Shape, FVector Normal = FVector::UpVector);
	static void Sparks(UWorld* World, FVector At, ESpark Type, float Scale, FVector Dir = FVector::UpVector);
	/** Loads every effect and sound up front and plays each particle system once out of sight, so the first
	 *  explosion does not stall the game. The caller keeps the returned assets alive. */
	static TArray<UObject*> Warm(UWorld* World, const FVector& Hidden);
	static void Sound(UWorld* World, FVector At, EHeroCue Cue, float Pitch = 1.f);
private:
	UPROPERTY()
	TObjectPtr<UProceduralMeshComponent> Ribbon;
	void Rebuild();
	float Duration = 0.2f;
	float Age = 0.f;
	float Radius = 1.f;
	EPowerShape Shape = EPowerShape::Wave;
	FLinearColor Hue;
};
