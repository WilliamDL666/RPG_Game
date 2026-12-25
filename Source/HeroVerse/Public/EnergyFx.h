#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "EnergyFx.generated.h"

class ACharacter;
class UDecalComponent;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UPointLightComponent;
class UProceduralMeshComponent;
class USkeletalMeshComponent;

/** Quads only, padded to a round number, so a section keeps its index buffer and never rebuilds its render proxy. */
struct FEnBatch
{
	TArray<FVector> V, N;
	TArray<FVector2D> UV, Kind, Gain;
	TArray<FColor> C;
	TArray<int32> I;
	int32 Cap = 0;
	void Reset();
	void Flush(UProceduralMeshComponent* Mesh, int32 Section);
};

/** A drop of hot metal: falls, bounces on the street, cools from white to red. */
struct FEnSpark { FVector P, V; float Age, Life, Size, Heat; };

/** A lump of street or slag. Bounces, tumbles and comes to rest. */
struct FEnRock { FVector P, V, Axis; FQuat Q; float Spin, Size, Heat, Pale, Delay; int32 Kind; bool bRest; };

/** One flag of asphalt thrown up by the shock wave and dropped again. */
struct FEnPlate { FVector Home; TArray<FVector2D> Rim; FVector Hinge; float When, Leap, Tilt, Rest, RestTilt, Thick, Seed; };

/** Dust pouring down a wall. */
struct FEnVeil { FVector Top, Side; float Width, Drop, When, Seed; };

/**
 * The physical side of the energy powers: repulsor, shockwave, blink, disc and telekinesis. Hot lines and sparks, air that bends the
 * picture, street dust as a real volume in the sun, asphalt that lifts in a wave, stones that bounce. One actor per event; it takes itself down.
 */
UCLASS(NotPlaceable, Transient)
class HEROVERSE_API AEnergyFx : public AActor
{
	GENERATED_BODY()
public:
	AEnergyFx();

	/** Light gathering in the palm for Seconds before a shot. */
	static AEnergyFx* Charge(AActor* Hero, float Seconds);
	/** The shot itself, held on the hand for as long as it burns. Struck may be null when it hits nothing. */
	static AEnergyFx* Beam(AActor* Hero, const FVector& End, const FVector& Normal, USceneComponent* Struck, bool bHit);
	/** The street jumps: plates, crack light, dust sheet, pressure front, stones, dust off the walls. Scale 1 is the Shockwave power. */
	static AEnergyFx* Quake(AActor* Causer, const FVector& Feet, float Scale);
	/** A pressure front with the dust it pushes along the ground; only bent air when there is no ground. Size in cm. */
	static AEnergyFx* Front(UWorld* World, const FVector& At, float Size);
	/** Only dust, kicked up by a landing or a blow and lit by the sun of the moment. Size is how far it runs out, in cm; Normal may be a wall's. */
	static AEnergyFx* Dust(UWorld* World, const FVector& At, float Size, const FVector& Normal = FVector::UpVector);
	/** The hero in slices of light from one place to the other. */
	static AEnergyFx* Blink(ACharacter* Hero, const FVector& From, const FVector& To);
	/** Space bent round a held object, with whatever was lying about lifted along. Runs until Finish. */
	static AEnergyFx* Lift(AActor* Hero, USceneComponent* Held, float Radius);
	/** The crack of air as the held object leaves, then its wake. Runs until Finish. */
	static AEnergyFx* Fling(AActor* Hero, USceneComponent* Thrown, const FVector& Way, float Radius);
	/** A thrown object arriving. */
	static AEnergyFx* Crash(AActor* Causer, const FVector& At, const FVector& Normal, float Range);
	/** The disc's wake: hot edge lines and shaken air along its real path. Runs until Finish. */
	static AEnergyFx* Wake(AActor* Disc);
	/** Hot metal struck off a surface. Power 1 is the disc glancing off a wall. */
	static AEnergyFx* Spray(UWorld* World, const FVector& At, const FVector& Way, const FVector& Normal, float Power);

	/** Everything the effects draw with, for loading and compiling before the first cast. */
	static TArray<UMaterialInterface*> Materials();
	/** Draws a speck of each right in front of the camera for the first seconds of the game. What is off screen gets no shaders, and then the
	 *  first cast shows the engine's stand-ins: white squares for decals, nothing at all for beams. */
	static void Warm(UWorld* World);

	void Finish(float Seconds = .25f);
	/** One more point of the disc's path; Side reaches from its middle to the edge across the way it flies. */
	void Trace(const FVector& P, const FVector& Side);
	virtual void Tick(float DeltaSeconds) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
	enum class EKind : uint8 { Charge, Beam, Quake, Front, Blink, Lift, Fling, Crash, Wake, Spray, Dust, Warm };
	enum ESection : int32 { S_Dust = 0, S_Veil = 4, S_Beam = 5, S_Air = 6 };
	static float Ramp(float A, float B, float X) { const float U = FMath::Clamp((X - A) / (B - A), 0.f, 1.f); return U * U * (3.f - 2.f * U); }
	static AEnergyFx* Make(EKind Kind, UWorld* World, const FVector& At, AActor* Causer, float Seconds);

	// ---- shared tools (EnergyFx.cpp)
	/** A strip facing the camera. Kind as in M_EnBeam; U0..U1 runs along it. */
	void Line(const FVector& A, const FVector& B, float Half, const FLinearColor& Tint, float Bright, int32 Look, float Seed = 0.f,
		float FadeA = 1.f, float FadeB = 1.f, float U0 = 0.f, float U1 = 1.f);
	void Glint(const FVector& At, float Radius, const FLinearColor& Tint, float Bright);
	void Air(const FVector& A, const FVector& B, float HalfA, float HalfB, float Strength, float FadeA, float FadeB, float U0, float U1);
	/** Half a doughnut of squeezed air about Axis. */
	void AirRing(const FVector& At, const FVector& Axis, float Radius, float Thick, float Strength, float From = 0.f);
	/** Reach is how far out it will ever get. Lean (length 0..1) sends it mostly one way. */
	int32 AddDust(const FVector& At, const FVector& Normal, bool bPlume, float Reach, const FLinearColor& Tone, const FVector& Lean = FVector::ZeroVector);
	void SetDust(int32 Index, float R, float W, float H, float Time, float Density, float Erode);
	void Sparks(const FVector& At, const FVector& Way, const FVector& Normal, int32 Count, float Slow, float Fast, float Life, float Size, float Spread);
	void Rock(const FVector& At, const FVector& Speed, float Size, float Heat, float Pale, float Delay = 0.f);
	/** Power 1 lights white paper next to it to just white on screen, by day and by night. */
	void Lamp(int32 Index, const FVector& At, const FLinearColor& Tint, float Power, float Radius, bool bShadow = false, const FVector& Along = FVector::ZeroVector);
	UDecalComponent* Mark(const TCHAR* Look, const FVector& At, const FVector& Normal, float Radius, float Depth, USceneComponent* On, TObjectPtr<UMaterialInstanceDynamic>& Glass);
	void StepSparks(float Dt);
	void StepRocks(float Dt);
	void DrawPapers(float Dt);
	bool Ground(const FVector& Near, float Up, float Down, FVector& Out, FVector& Normal) const;
	FVector Hand() const;
	float Rand(float Low, float High) { return Dice.FRandRange(Low, High); }
	FVector RandDir() { return Dice.VRand(); }

	// ---- the powers (EnergyPowers.cpp, EnergyQuake.cpp)
	void TickCharge();
	void TickBeam(float Dt);
	void TickFront();
	void TickBlink(float Dt);
	void TickLift(float Dt);
	void TickFling(float Dt);
	void TickCrash();
	void TickWake();
	void TickSpray();
	void TickDust();
	void TickWarm(const FVector& Ahead);
	void StartQuake();
	void TickQuake();
	void Break(float Reach);
	void DrawPlates();
	void FindWalls(float Reach, float Lowest, float Highest, int32 Count);
	void DrawVeils();
	void TraceTube(float Radius, float Strength);
	void Tumble(float Dt, float Speed);
	void Straighten();

	UPROPERTY() TObjectPtr<UProceduralMeshComponent> Skin;
	UPROPERTY() TObjectPtr<UProceduralMeshComponent> Slabs;
	UPROPERTY() TArray<TObjectPtr<UInstancedStaticMeshComponent>> Piles;
	UPROPERTY() TArray<TObjectPtr<UPointLightComponent>> Lamps;
	UPROPERTY() TArray<TObjectPtr<UMaterialInstanceDynamic>> Clouds;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> PlateLook;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> MarkLook;
	UPROPERTY() TArray<TObjectPtr<UMaterialInstanceDynamic>> PhaseLooks; // leaving, arriving
	UPROPERTY() TArray<TObjectPtr<class USkinnedMeshComponent>> Left;
	UPROPERTY() TArray<TObjectPtr<class USkinnedMeshComponent>> Come;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Shell;
	UPROPERTY() TObjectPtr<UDecalComponent> Stain;
	UPROPERTY() TObjectPtr<class USceneCaptureComponent2D> Street;
	UPROPERTY() TObjectPtr<class UTextureRenderTarget2D> StreetMap;

	FEnBatch Beams, Airs, VeilQuads, Tops;
	TArray<FVector> DustAt, DustUp;
	TArray<bool> DustPlume;
	TArray<FEnSpark> Hot;
	TArray<FEnRock> Rocks;
	TArray<FEnPlate> Plates;
	TArray<FEnVeil> Falls;
	struct FPaper { FVector P, V; FQuat Q; FVector Axis; float Spin, Size, Shade; };
	TArray<FPaper> Papers;
	struct FSliver { FVector Off; float Tall, Wide, Delay, Side, Seed; };
	TArray<FSliver> Slivers;
	struct FTrace { FVector P, Side; float Time; };
	TArray<FTrace> Path;

	EKind Mode = EKind::Spray;
	TWeakObjectPtr<AActor> Source;
	TWeakObjectPtr<USceneComponent> Target;
	TWeakObjectPtr<ACharacter> Rag;
	FRandomStream Dice;
	FVector Start = FVector::ZeroVector, Goal = FVector::ZeroVector, Facing = FVector::UpVector, Eye = FVector::ZeroVector, ViewRight = FVector::RightVector, ViewUp = FVector::UpVector;
	FVector Drift = FVector::ZeroVector, SpinAxis = FVector::RightVector;
	FQuat Turn = FQuat::Identity;
	float Age = 0.f, Life = 1.f, EndAge = -1.f, EndTime = .25f, Scale = 1.f, Range = 100.f, FloorZ = -BIG_NUMBER;
	float Whirl = 0.f;
	bool bHit = false, bVanished = false, bGrounded = false, bRocksMoved = true, bPlatesMoved = true;
	int32 Stage = 0;
};
