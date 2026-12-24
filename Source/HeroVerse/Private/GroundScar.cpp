#include "GroundScar.h"

#include "Components/DecalComponent.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "Materials/MaterialInstanceDynamic.h"

namespace
{
	TArray<TWeakObjectPtr<AGroundScar>> LiveScars;
	constexpr int32 MaxScars = 14;
}

AGroundScar::AGroundScar()
{
	PrimaryActorTick.bCanEverTick = true;
	Mark = CreateDefaultSubobject<UDecalComponent>(TEXT("Mark"));
	SetRootComponent(Mark);
}

void AGroundScar::Leave(UWorld* World, const FVector& At, float Radius, float Seconds, const FLinearColor& Glow, bool bFrost, FVector Normal)
{
	UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/HeroVerse/Cinema/M_Scorch.M_Scorch"));
	if (!World || !Base) { return; }
	FHitResult Floor;
	Normal = Normal.GetSafeNormal(SMALL_NUMBER, FVector::UpVector);
	if (!World->LineTraceSingleByChannel(Floor, At + Normal * 90.f, At - Normal * 260.f, ECC_WorldStatic, FCollisionQueryParams(SCENE_QUERY_STAT(GroundScar), false))
		|| Cast<APawn>(Floor.GetActor()))
	{
		return;
	}
	LiveScars.RemoveAll([World](const TWeakObjectPtr<AGroundScar>& S) { return !S.IsValid() || S->GetWorld() != World; });
	if (LiveScars.Num() >= MaxScars)
	{
		LiveScars[0]->Destroy();
		LiveScars.RemoveAt(0);
	}
	const float Turn = FMath::FRandRange(0.f, 360.f);
	const FRotator Facing = FQuat(Floor.ImpactNormal, FMath::DegreesToRadians(Turn)).RotateVector(
		FVector::CrossProduct(Floor.ImpactNormal, FMath::Abs(Floor.ImpactNormal.Z) > 0.9f ? FVector::ForwardVector : FVector::UpVector)).Rotation();
	const FRotator Down = FRotationMatrix::MakeFromXY(-Floor.ImpactNormal, Facing.Vector()).Rotator();
	AGroundScar* Scar = World->SpawnActor<AGroundScar>(Floor.ImpactPoint, Down);
	if (!Scar) { return; }
	Scar->Life = Seconds;
	Scar->bIce = bFrost;
	Scar->Look = UMaterialInstanceDynamic::Create(Base, Scar);
	Scar->Look->SetVectorParameterValue(TEXT("Glow"), Glow);
	Scar->Look->SetScalarParameterValue(TEXT("Frost"), bFrost ? 1.f : 0.f);
	Scar->Look->SetScalarParameterValue(TEXT("Seed"), FMath::FRandRange(0.f, 60.f));
	Scar->Mark->DecalSize = FVector(70.f, Radius, Radius);
	Scar->Mark->SetFadeScreenSize(0.004f);
	Scar->Mark->SetDecalMaterial(Scar->Look);
	Scar->Mark->MarkRenderStateDirty();
	Scar->Tick(0.f);
	LiveScars.Add(Scar);
}

void AGroundScar::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	Age += DeltaSeconds;
	if (Age >= Life) { Destroy(); return; }
	if (!Look) { return; }
	Look->SetScalarParameterValue(TEXT("Heat"), bIce ? 0.f : FMath::Exp(-Age * 0.85f));
	Look->SetScalarParameterValue(TEXT("Fade"), FMath::SmoothStep(0.f, 0.08f, Age + 0.01f) * (1.f - FMath::SmoothStep(Life * 0.65f, Life, Age)));
}
