#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "PowerEffect.generated.h"

class UProceduralMeshComponent;
class UMaterialInstanceDynamic;
class UAnimSequence;
class UPointLightComponent;

enum class EPowerEffect : uint8
{
	Pull, Dash, Bind, Cocoon, WebField, Contact, Disc, Beam, Quake, Gravity,
	Clock, Blink, Growth, Landing, Lift, Flight,
	Swipe, Strike, KineticTrail, KineticImpact, Charge, Implode,
	Bolt, Meteor, Blades, Aegis, Frost, SuitUp, Blast, Sparks, Billow, Burn
};

/** Colour of the simulated fire. */
enum class EBlastHue : uint8 { Fire, Blue, Violet, Jade, Cyan };

/** Which simulation a sprite plays. */
enum class EFireBook : uint8 { Blast, Flame, Dust };

/** One flat piece of fire or smoke. They are sorted back to front before drawing. */
struct FPowerSprite
{
	FVector At;
	float Radius, Frame, Heat, Density, Dust, Angle, Depth;
	int32 Hue;
	bool bFlip;
	EFireBook Book = EFireBook::Blast;
};

/** Buffer storage is retained for the lifetime of an effect. The two sections
 * carry filaments and translucent matter respectively. No collision or physics. */
struct FPowerGeometry
{
	TArray<FVector> Vertices;
	TArray<FVector2D> UV;
	TArray<FVector2D> Turn, Extra; // sprites only
	TArray<int32> Indices;
	TArray<FColor> Colors;
	TArray<FVector> Normals; // solid pieces only
	void Reset();
	void Flush(UProceduralMeshComponent* Mesh, int32 Section);
};

UCLASS(NotPlaceable,Transient)
class HEROVERSE_API APowerEffect : public AActor
{
	GENERATED_BODY()
public:
	APowerEffect();
	static APowerEffect* Play(EPowerEffect Kind, AActor* Caster, FVector Center, float Seconds,
		USceneComponent* Endpoint = nullptr, FVector End = FVector::ZeroVector, float Size = 1.f,
		UAnimSequence* ResidualPose = nullptr);
	/** An explosion on its own: simulated fire and smoke, embers, rock and light. Size is the fireball's radius in cm. */
	static APowerEffect* Blast(UWorld* World, const FVector& At, float Size, EBlastHue Hue = EBlastHue::Fire, bool bGround = true);
	/** A shower of hot metal along Dir, with a puff of smoke. Size 1 is a heavy hit. */
	static APowerEffect* Shower(UWorld* World, const FVector& At, const FVector& Dir, float Size);
	/** Street dust thrown outwards from a point; hangs in the air long after the blow. Size is how far it gets, in cm. */
	static APowerEffect* Billow(UWorld* World, const FVector& At, float Size, const FVector& Normal = FVector::UpVector);
	/** Something burning: flames at Spot on Body (in its own space) that follow it, and a column of smoke left behind. Size is the flames' height in cm. */
	static APowerEffect* Ablaze(AActor* What, USceneComponent* Body, const FVector& Spot, float Size, float Seconds);
	/** The materials every effect needs, for loading them before the first cast. */
	static TArray<UMaterialInterface*> Materials();
	void Finish(float Seconds = .17f);
	/** Lights up the dome where something struck it, or sends the nearest blade at it. */
	void Struck(const FVector& From);
	/** Seconds from a meteor appearing in the sky to it hitting the ground. */
	static constexpr float MeteorFall = .62f;
	/** The mech's arrival, in seconds from the call: how long it falls, when it hits, when it gets up; and how high it starts, in cm. */
	static constexpr float MechFall = .58f;
	static constexpr float MechHit = 1.05f;
	static constexpr float MechRise = 2.35f;
	static constexpr float MechSky = 9000.f;
	void SetHue(const FLinearColor& Color) { AuraHue=Color; }
	void TrackJoint(FName Joint) { ActiveJoint=Joint; }
	virtual void Tick(float DeltaSeconds) override;
private:
	UPROPERTY() TObjectPtr<UProceduralMeshComponent> Surface;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Core;
	UPROPERTY() TObjectPtr<UPointLightComponent> Light;
	UPROPERTY() TArray<TObjectPtr<UMaterialInstanceDynamic>> EchoMats;
	TWeakObjectPtr<AActor> Source;
	TWeakObjectPtr<USceneComponent> Target;
	EPowerEffect Mode = EPowerEffect::Pull;
	float Age = 0, Lifetime = 1, Scale = 1, FadeTime = .16f;
	bool bEnding = false;
	FVector EndPoint = FVector::ZeroVector;
	FVector Direction = FVector::ForwardVector;
	struct FSample { FVector Position; float Time; };
	TArray<FSample> History[4];
	FPowerGeometry Lines;
	FPowerGeometry Particles;
	FPowerGeometry Gas;
	FPowerGeometry Fire;
	FPowerGeometry Solid;
	FPowerGeometry Frozen;
	TArray<int32> IceOrder;
	FVector IceEye = FVector::ZeroVector;
	TArray<FPowerSprite> Sprites;
	EBlastHue BlastHue = EBlastHue::Fire;
	bool bGrounded = true, bMarked = false;
	int32 Variant = 0;
	float StruckAge = 9.f;
	FVector StruckDir = FVector::UpVector;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> CoreLook;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> FireLook;
	bool bLit = false, bShadows = false;
	float LampPower = 0.f; // as seen on screen, before it is dimmed for the hour
	static APowerEffect* Loose(UWorld* World, const FVector& At, EPowerEffect Kind, float Seconds, float Size);
	/** Hands the smoke this moment's sun, sky and the effect's own light. */
	void LightSmoke();
	void DrawBillow(struct FPowerCanvas& Canvas);
	void DrawBurn(struct FPowerCanvas& Canvas);
	void Burst(struct FPowerCanvas& Canvas, const FVector& At, float Size, float Q, EBlastHue Hue, bool bGround, int32 Seed);
	void DrawSparks(struct FPowerCanvas& Canvas);
	void DrawBlast(struct FPowerCanvas& Canvas);
	void BuildFire(const struct FPowerCanvas& Canvas);
	void Setup(UAnimSequence* Pose);
	void Echoes(UAnimSequence* Pose);
	void Glow(const FVector& At, FLinearColor Color, float Power, float Radius);
	FVector Socket(FName Joint) const;
	void Trail(struct FPowerCanvas& Canvas, int32 Index, FVector At, FVector Back, float Width, float Life, FLinearColor Tint);
	void DrawWeb(struct FPowerCanvas& Canvas);
	void DrawFiber(struct FPowerCanvas& Canvas); // PowerFiber.cpp
	void DrawEnergy(struct FPowerCanvas& Canvas);
	void DrawForms(struct FPowerCanvas& Canvas);
	void DrawMotion(struct FPowerCanvas& Canvas);
	void DrawArcana(struct FPowerCanvas& Canvas);
	void DrawStrike(struct FPowerCanvas& Canvas);
	/** Meshes, decals and extra ribbons for the powers in Arcana*.cpp; made on first use. */
	UPROPERTY() TObjectPtr<class UArcanaKit> Kit;
	class UArcanaKit& Tools();
	void DrawAegis(struct FPowerCanvas& Canvas);
	void DrawBlades(struct FPowerCanvas& Canvas);
	void DrawBolt(struct FPowerCanvas& Canvas);
	void DrawFrost(struct FPowerCanvas& Canvas);
	void DrawWell(struct FPowerCanvas& Canvas);
	void DrawRupture(struct FPowerCanvas& Canvas);
	void DrawArrival(struct FPowerCanvas& Canvas);
	FVector WellAxis(const struct FPowerCanvas& Canvas);
	FName ActiveJoint;
	FLinearColor AuraHue=FLinearColor(.21f,.87f,1.f);
};
