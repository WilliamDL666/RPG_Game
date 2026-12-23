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
	Bolt, Meteor, Blades, Aegis, Frost, SuitUp
};

/** Buffer storage is retained for the lifetime of an effect. The two sections
 * carry filaments and translucent matter respectively. No collision or physics. */
struct FPowerGeometry
{
	TArray<FVector> Vertices;
	TArray<FVector2D> UV;
	TArray<int32> Indices;
	TArray<FColor> Colors;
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
	void Finish(float Seconds = .17f);
	/** Seconds from a meteor appearing in the sky to it hitting the ground. */
	static constexpr float MeteorFall = .62f;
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
	void Setup(UAnimSequence* Pose);
	void Echoes(UAnimSequence* Pose);
	void Glow(const FVector& At, FLinearColor Color, float Power, float Radius);
	FVector Socket(FName Joint) const;
	void Trail(struct FPowerCanvas& Canvas, int32 Index, FVector At, FVector Back, float Width, float Life, FLinearColor Tint);
	void DrawWeb(struct FPowerCanvas& Canvas);
	void DrawEnergy(struct FPowerCanvas& Canvas);
	void DrawForms(struct FPowerCanvas& Canvas);
	void DrawMotion(struct FPowerCanvas& Canvas);
	void DrawArcana(struct FPowerCanvas& Canvas);
	void DrawStrike(struct FPowerCanvas& Canvas);
	FName ActiveJoint;
	FLinearColor AuraHue=FLinearColor(.21f,.87f,1.f);
};
