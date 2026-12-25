#pragma once

#include "CoreMinimal.h"
#include "PowerEffect.h"
#include "ArcanaKit.generated.h"

class UDecalComponent;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UPostProcessComponent;
class UProceduralMeshComponent;
class UStaticMeshComponent;

/** One solid piece an effect keeps track of: a column of ice, a shard, a plate of street. */
struct FArcanaPiece
{
	FVector At = FVector::ZeroVector, Speed = FVector::ZeroVector;
	FRotator Turn = FRotator::ZeroRotator, Spin = FRotator::ZeroRotator;
	float Size = 1.f, Start = 0.f, Floor = 0.f;
	int32 Kind = 0;
};

/** Something that touched an effect: where, from which side, and when. */
struct FArcanaBlow
{
	FVector At, Way;
	float Start;
	int32 Slot;
	bool bDone;
};

/**
 * What the later powers are built from besides sprites: real meshes, instanced pieces, decals, three more kinds of ribbon
 * and a hold on the brightness of the picture. An effect makes one the first time it needs it; it goes when the effect goes.
 */
UCLASS(Transient)
class UArcanaKit : public UObject
{
	GENERATED_BODY()
public:
	/** Bolts: lightning. Sweeps: the arc behind an edge (U back in time, V to the bright rim). Wisps: dust and vapour in the sun. */
	enum ECloth { Bolts, Sweeps, Wisps, NumCloths };

	void Begin();
	void Flush();
	/** A material of its own for this effect, from /Game/HeroVerse/Cinema. */
	UMaterialInstanceDynamic* Dye(const TCHAR* Material);
	UStaticMeshComponent* AddPart(const TCHAR* Mesh, UMaterialInterface* Look, bool bShadow = false);
	UInstancedStaticMeshComponent* AddHerd(const TCHAR* Mesh, UMaterialInterface* Look, bool bShadow = false);
	UDecalComponent* AddMark(UMaterialInterface* Look, const FVector& At, float Radius, float Depth, float Yaw = 0.f);
	/** Moves every instance; world space. A piece that is not there yet has almost no size. */
	static void Place(UInstancedStaticMeshComponent* Herd, const TArray<FTransform>& Where);
	/** Brightness of the whole picture this frame, 1 = as it is. Like stopping the lens down. */
	void Mood(float Gain);
	/** A flat ring round Axis between two radii, in the sweep material. Late 0..1 is how far it has faded. */
	void Ring(const struct FPowerCanvas& C, const FVector& At, const FVector& Axis, float Inner, float Outer, float Late, const FLinearColor& Tint, float Strength);
	/** A cloud of dust standing on the street at Foot. Its picture has a flat sole, so it must never be turned or lifted. */
	static void Roll(const struct FPowerCanvas& C, const FVector& Foot, float Radius, float Life, float Density, float Tone, int32 Seed);
	/** Smoke or vapour in the air, round on every side. */
	static void Cloud(const struct FPowerCanvas& C, const FVector& At, float Radius, float Life, float Density, float Tone, float Angle, bool bFlip);
	/** Where the street is under a point; false if there is none. */
	bool Ground(const FVector& At, float Above, float Below, FVector& Out) const;
	/** Tells a material where the sun stands and how bright it is here. */
	void Sunlit(UMaterialInstanceDynamic* Look);
	/** 1 by day and by moonlight, down to 0.4 for a sun low between the towers: the street is dark then and the lens wide open. */
	static float LowSun(const FVector& Toward);
	/** Everything the effects load, so that no cast has to fetch it from the disk again. */
	static TArray<UObject*> Stock();

	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Parts;
	UPROPERTY() TArray<TObjectPtr<UInstancedStaticMeshComponent>> Herds;
	UPROPERTY() TArray<TObjectPtr<UDecalComponent>> Marks;
	UPROPERTY() TArray<TObjectPtr<UMaterialInstanceDynamic>> Looks;
	UPROPERTY() TArray<TObjectPtr<UMaterialInterface>> Worn; // what a borrowed mesh was wearing
	FPowerGeometry Cloth[NumCloths];
	TArray<FArcanaPiece> Pieces, Bits;
	TArray<FArcanaBlow> Blows;
	TArray<FVector> Spots;
	TArray<FTransform> Scratch[6];
	float Settled = -1.f;

private:
	AActor* Home() const { return GetTypedOuter<AActor>(); }
	UPROPERTY() TObjectPtr<UProceduralMeshComponent> Weave;
	UPROPERTY() TObjectPtr<UPostProcessComponent> Iris;
	float Gain = 1.f;
	bool bKnowSun = false;
	FLinearColor SunDir, SunCol, SkyCol;
};
