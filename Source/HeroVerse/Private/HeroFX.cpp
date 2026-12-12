#include "HeroFX.h"

#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "HeroVisuals.h"
#include "Materials/MaterialInstanceDynamic.h"

AHeroFX::AHeroFX()
{
	PrimaryActorTick.bCanEverTick = true;

	Mesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Mesh"));
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Mesh->SetCastShadow(false);
	RootComponent = Mesh;
}

void AHeroFX::SpawnBeam(UWorld* World, const FVector& Start, const FVector& End, const FLinearColor& Color, float Width, float Duration)
{
	const FVector Dir = End - Start;
	const float Length = Dir.Size();
	if (!World || Length < 1.f)
	{
		return;
	}

	// Engine cylinder: 100 cm tall along Z, 100 cm wide, pivot in the middle.
	const FTransform Transform(FRotationMatrix::MakeFromZ(Dir / Length).ToQuat(), (Start + End) * 0.5f, FVector(Width / 100.f, Width / 100.f, Length / 100.f));
	AHeroFX* FX = World->SpawnActor<AHeroFX>(AHeroFX::StaticClass(), Transform);
	if (FX)
	{
		FX->Mesh->SetStaticMesh(HeroVisuals::Cylinder());
		FX->Material = HeroVisuals::MakeGlowAdditive(FX, Color, FX->StartIntensity);
		FX->Mesh->SetMaterial(0, FX->Material);
		FX->Duration = Duration;
		FX->SetActorScale3D(Transform.GetScale3D());
	}
}

void AHeroFX::SpawnShockwave(UWorld* World, const FVector& Center, float Radius, const FLinearColor& Color, float Duration)
{
	if (!World)
	{
		return;
	}
	AHeroFX* FX = World->SpawnActor<AHeroFX>(AHeroFX::StaticClass(), FTransform(Center + FVector(0.f, 0.f, 20.f)));
	if (FX)
	{
		FX->Mesh->SetStaticMesh(HeroVisuals::Cylinder());
		FX->StartIntensity = 3.f;
		FX->Material = HeroVisuals::MakeGlowAdditive(FX, Color, FX->StartIntensity);
		FX->Mesh->SetMaterial(0, FX->Material);
		FX->Duration = Duration;
		FX->bShockwave = true;
		FX->ShockRadius = Radius;
		FX->SetActorScale3D(FVector(0.1f, 0.1f, 0.05f));
	}
}

void AHeroFX::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	Age += DeltaSeconds;
	const float Alpha = FMath::Clamp(Age / Duration, 0.f, 1.f);
	if (Material)
	{
		Material->SetScalarParameterValue(TEXT("Intensity"), StartIntensity * (1.f - Alpha));
	}
	if (bShockwave)
	{
		const float Diameter = FMath::Lerp(0.2f, ShockRadius * 2.f / 100.f, FMath::Sqrt(Alpha));
		SetActorScale3D(FVector(Diameter, Diameter, 0.05f));
	}
	if (Age >= Duration)
	{
		Destroy();
	}
}
