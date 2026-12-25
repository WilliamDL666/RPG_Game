#pragma once

#include "CoreMinimal.h"
#include "Camera/PlayerCameraManager.h"
#include "HeroCinema.generated.h"

class UMaterialInstanceDynamic;

/** Ways to frame the hero for a moment. */
enum class EHeroShot : uint8
{
	Rise,   // low in front, looking up: big casts and transformations
	Sky,    // low behind, looking past the hero at what is coming down
	Side,   // three-quarter profile, drifting past
	Strike, // over the shoulder and tight: the blow that ends a fight
	Arrival // from the kerb behind the hero, up at what is coming down (Other), and down with it
};

/**
 * The film side of the camera: the grade and lens, smooth trauma-based shake, shock waves that bend the picture,
 * slow motion, and short framed shots with letterbox bars. Everything is laid over the normal follow camera, so
 * aiming and control never change. The "Cinematic camera" setting turns the shots and slow motion off.
 */
UCLASS()
class HEROVERSE_API AHeroCinema : public APlayerCameraManager
{
	GENERATED_BODY()
public:
	static AHeroCinema* Get(const UObject* World);

	/** A blow landing at a place: bends the picture round it, smears and shakes by how near it is. Power 1 is a big hit. */
	static void Impact(const UObject* World, const FVector& At, float Power);
	/** 0..1; shake grows with the square, so small hits stay small. */
	void AddTrauma(float Amount) { Trauma = FMath::Min(1.f, Trauma + Amount); }
	/** Frames Subject for Seconds of real time. Quietly does nothing if the last one was too recent or the view is blocked. */
	bool Shoot(EHeroShot Shot, AActor* Subject, float Seconds, float Speed = 0.35f, AActor* Other = nullptr);
	/** Slow motion for Seconds of real time, easing back to normal at the end. bReward: part of play (a perfect dodge), whatever the setting. */
	void Slow(float Speed, float Seconds, bool bReward = false);
	float GetTrauma() const { return Trauma; }
	/** Holds the motion blur down for this frame, 0..1: for something fast that has to stay readable. */
	void Still(float Amount) { Calm = FMath::Max(Calm, Amount); }
	/** Bends light round a place for this frame, like a lens: call it every tick while it lasts. */
	void Warp(const FVector& At, float Radius, float Strength) { WarpAt = At; WarpSize = FVector2D(Radius, Strength); WarpFrame = GFrameCounter; }
	/** Air shaking over a fire this frame. The strongest one in view wins. Strength 1 is a burning crater. */
	void Heat(const FVector& At, float Radius, float Strength);
	void EndShot();
	/** 0..1: how far the black bars are in. The HUD steps aside with it. */
	float GetBars() const { return Bars; }
	virtual void BeginPlay() override;
	virtual void ApplyCameraModifiers(float DeltaTime, FMinimalViewInfo& InOutPOV) override;

private:
	struct FShock { FVector At; float Age, Life, Power; };
	bool Frame(EHeroShot Shot, const AActor* Subject, const AActor* Other, float Side, float T, FVector& Eye, FRotator& Look, float& Lens) const;
	void Grade(const FMinimalViewInfo& View);
	void Lens(float Real, const FMinimalViewInfo& View);
	void RunClock(float Real);
	/** Draws every effect material once, speck-sized, behind the opening curtain, so no first cast shows a half-loaded one. */
	void Rehearse(const FMinimalViewInfo& View);

	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> LensGlass;
	/** Two lamps that come up for a framed shot: a warm key in front and a cool rim behind. */
	UPROPERTY() TArray<TObjectPtr<class UPointLightComponent>> Lamps;
	void Light(const FVector& Subject, const FVector& Eye, float Size, float Amount);
	UPROPERTY() TArray<TObjectPtr<class UStaticMeshComponent>> Specks;
	UPROPERTY() TObjectPtr<class UDecalComponent> Stain;
	UPROPERTY() TArray<TObjectPtr<UObject>> Kept; // effect assets: without a reference they go after a minute, and the next cast starts with the grey default material
	double Opened = 0.;
	bool bRehearsing = true;
	float Glide = 0.f, Calm = 0.f;
	TArray<FShock> Shocks;
	float Trauma = 0.f, ShakeTime = 0.f;
	float Smear = 0.f;
	FVector WarpAt = FVector::ZeroVector;
	FVector2D WarpSize = FVector2D::ZeroVector;
	uint64 WarpFrame = 0, HeatFrame = 0;
	double HeatSeen = -10.;
	FVector HeatAt = FVector::ZeroVector;
	FVector2D HeatSize = FVector2D::ZeroVector;
	FVector SmearAt = FVector::ZeroVector;

	EHeroShot Shot = EHeroShot::Rise;
	TWeakObjectPtr<AActor> Star, Foe;
	float ShotTime = 0.f, ShotLength = 0.f, ShotSide = 1.f, Bars = 0.f;
	double NextShot = 0.;
	float SlowTo = 1.f, SlowLeft = 0.f;
	bool bSlowing = false;
};
