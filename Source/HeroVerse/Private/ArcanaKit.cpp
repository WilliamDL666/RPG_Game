#include "ArcanaKit.h"

#include "CityClock.h"
#include "Components/DecalComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PostProcessComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Materials/Material.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "PowerCanvas.h"
#include "ProceduralMeshComponent.h"

namespace
{
	template <class T>
	T* Cinema(const TCHAR* Name) { return LoadObject<T>(nullptr, *FString::Printf(TEXT("/Game/HeroVerse/Cinema/%s.%s"), Name, Name)); }
}

void UArcanaKit::Begin()
{
	for (FPowerGeometry& Batch : Cloth) { Batch.Reset(); }
	Gain = 1.f;
}

void UArcanaKit::Flush()
{
	bool bAny = false;
	for (const FPowerGeometry& Batch : Cloth) { bAny |= !Batch.Vertices.IsEmpty(); }
	if (bAny && !Weave)
	{
		Weave = NewObject<UProceduralMeshComponent>(Home());
		Weave->SetupAttachment(Home()->GetRootComponent());
		Weave->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Weave->SetCanEverAffectNavigation(false);
		Weave->SetCastShadow(false);
		Weave->SetBoundsScale(1.7f);
		Weave->RegisterComponent();
		const TCHAR* Names[] = { TEXT("M_ArBolt"), TEXT("M_ArSweep"), TEXT("M_ArWisp") };
		for (int32 i = 0; i < NumCloths; ++i) { Weave->SetMaterial(i, i == Wisps ? Dye(Names[i]) : Cinema<UMaterialInterface>(Names[i])); }
		Sunlit(Cast<UMaterialInstanceDynamic>(Weave->GetMaterial(Wisps)));
	}
	if (Weave)
	{
		for (int32 i = 0; i < NumCloths; ++i) { Cloth[i].Flush(Weave, i); }
	}
	if (Gain < 0.995f && !Iris)
	{
		Iris = NewObject<UPostProcessComponent>(Home());
		Iris->SetupAttachment(Home()->GetRootComponent());
		Iris->bUnbound = true;
		Iris->Priority = 5.f;
		Iris->Settings.bOverride_ColorGain = true;
		Iris->RegisterComponent();
	}
	if (Iris)
	{
		Iris->bEnabled = Gain < 0.995f;
		Iris->Settings.ColorGain = FVector4(Gain, Gain, Gain, 1.f);
	}
}

void UArcanaKit::Mood(float InGain) { Gain = FMath::Min(Gain, InGain); }

UMaterialInstanceDynamic* UArcanaKit::Dye(const TCHAR* Material)
{
	UMaterialInterface* Base = Cinema<UMaterialInterface>(Material);
	if (!Base) { UE_LOG(LogTemp, Error, TEXT("HeroVerse: %s is missing. Run build_fx_arcana.py."), Material); }
	UMaterialInstanceDynamic* Look = UMaterialInstanceDynamic::Create(Base ? Base : UMaterial::GetDefaultMaterial(MD_Surface), this);
	Looks.Add(Look);
	return Look;
}

UStaticMeshComponent* UArcanaKit::AddPart(const TCHAR* Mesh, UMaterialInterface* Look, bool bShadow)
{
	UStaticMeshComponent* Part = NewObject<UStaticMeshComponent>(Home());
	Part->SetupAttachment(Home()->GetRootComponent());
	Part->SetUsingAbsoluteLocation(true);
	Part->SetUsingAbsoluteRotation(true);
	Part->SetUsingAbsoluteScale(true);
	Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Part->SetCanEverAffectNavigation(false);
	Part->SetCastShadow(bShadow);
	Part->SetReceivesDecals(false);
	Part->SetStaticMesh(Cinema<UStaticMesh>(Mesh));
	Part->SetMaterial(0, Look);
	Part->SetWorldTransform(FTransform(FQuat::Identity, Home()->GetActorLocation(), FVector(0.001f)));
	Part->RegisterComponent();
	Parts.Add(Part);
	return Part;
}

UInstancedStaticMeshComponent* UArcanaKit::AddHerd(const TCHAR* Mesh, UMaterialInterface* Look, bool bShadow)
{
	UInstancedStaticMeshComponent* Herd = NewObject<UInstancedStaticMeshComponent>(Home());
	Herd->SetupAttachment(Home()->GetRootComponent());
	Herd->SetMobility(EComponentMobility::Movable);
	Herd->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Herd->SetCanEverAffectNavigation(false);
	Herd->SetCastShadow(bShadow);
	Herd->SetReceivesDecals(false);
	Herd->SetStaticMesh(Cinema<UStaticMesh>(Mesh));
	Herd->SetMaterial(0, Look);
	Herd->RegisterComponent();
	Herds.Add(Herd);
	return Herd;
}

void UArcanaKit::Place(UInstancedStaticMeshComponent* Herd, const TArray<FTransform>& Where)
{
	if (!Herd) { return; }
	if (Herd->GetInstanceCount() != Where.Num())
	{
		Herd->ClearInstances();
		if (!Where.IsEmpty()) { Herd->AddInstances(Where, false, true); }
		return;
	}
	if (!Where.IsEmpty()) { Herd->BatchUpdateInstancesTransforms(0, Where, true, true, false); }
}

UDecalComponent* UArcanaKit::AddMark(UMaterialInterface* Look, const FVector& At, float Radius, float Depth, float Yaw)
{
	UDecalComponent* Mark = NewObject<UDecalComponent>(Home());
	Mark->SetupAttachment(Home()->GetRootComponent());
	Mark->SetUsingAbsoluteLocation(true);
	Mark->SetUsingAbsoluteRotation(true);
	Mark->DecalSize = FVector(Depth, Radius, Radius);
	Mark->SetFadeScreenSize(0.f);
	Mark->SetDecalMaterial(Look);
	Mark->SetWorldLocationAndRotation(At, FRotator(-90.f, Yaw, 0.f));
	Mark->RegisterComponent();
	Marks.Add(Mark);
	return Mark;
}

bool UArcanaKit::Ground(const FVector& At, float Above, float Below, FVector& Out) const
{
	// The street only: a trace that starts inside a robot must not take its capsule for the floor. Out is left alone when there is none.
	FHitResult Floor;
	const FVector Z = FVector::UpVector;
	if (!Home()->GetWorld()->LineTraceSingleByObjectType(Floor, At + Z * Above, At - Z * Below, FCollisionObjectQueryParams(ECC_WorldStatic), FCollisionQueryParams(SCENE_QUERY_STAT(ArcanaGround), false, Home()->GetOwner()))
		|| Floor.bStartPenetrating || Floor.ImpactNormal.Z <= 0.6f) { return false; }
	Out = Floor.ImpactPoint;
	return true;
}

float UArcanaKit::LowSun(const FVector& Toward) { return FMath::Lerp(0.4f, 1.f, FMath::SmoothStep(0.1f, 0.5f, float(Toward.Z))); }

TArray<UObject*> UArcanaKit::Stock()
{
	TArray<UObject*> All;
	for (const TCHAR* Name : { TEXT("M_ArAegis"), TEXT("M_ArBlade"), TEXT("M_ArSweep"), TEXT("M_ArBolt"), TEXT("M_ArWell"), TEXT("M_ArWisp"), TEXT("M_ArIce"), TEXT("M_ArSlab"),
		TEXT("M_ArFrost"), TEXT("M_ArCrater"), TEXT("M_ArShade"), TEXT("M_ArHull") }) { All.Add(Cinema<UMaterialInterface>(Name)); }
	for (const TCHAR* Name : { TEXT("SM_FxBlade"), TEXT("SM_FxDome"), TEXT("SM_FxShell"), TEXT("SM_FxIceA"), TEXT("SM_FxIceB"), TEXT("SM_FxIceC"), TEXT("SM_FxIceD"), TEXT("SM_FxIceE"),
		TEXT("SM_FxIceCase"), TEXT("SM_FxShardA"), TEXT("SM_FxShardB"), TEXT("SM_FxShardC"), TEXT("SM_FxShardD"), TEXT("SM_FxSlabA"), TEXT("SM_FxSlabB"), TEXT("SM_FxSlabC"), TEXT("SM_FxSlabD") }) { All.Add(Cinema<UStaticMesh>(Name)); }
	return All;
}

void UArcanaKit::Sunlit(UMaterialInstanceDynamic* Look)
{
	if (!Look) { return; }
	if (!bKnowSun)
	{
		bKnowSun = true;
		FVector Toward(0.3, 0.4, 0.85);
		FLinearColor Shine(3.f, 2.8f, 2.5f), Air(0.5f, 0.6f, 0.8f);
		if (const ACityClock* Clock = ACityClock::Get(Home()->GetWorld())) { Clock->GetSun(Toward, Shine, Air); }
		// In the shade of a tower there is only the sky.
		FHitResult Wall;
		const FVector From = Home()->GetActorLocation() + FVector(0, 0, 180);
		const bool bShade = Home()->GetWorld()->LineTraceSingleByChannel(Wall, From, From + Toward * 60000., ECC_Visibility, FCollisionQueryParams(SCENE_QUERY_STAT(ArcanaSun), false));
		SunDir = FLinearColor(Toward);
		SunCol = Shine * (bShade ? 0.06f : LowSun(Toward));
		SkyCol = Air;
	}
	Look->SetVectorParameterValue(TEXT("SunDir"), SunDir);
	Look->SetVectorParameterValue(TEXT("SunCol"), SunCol);
	Look->SetVectorParameterValue(TEXT("SkyCol"), SkyCol);
}

void UArcanaKit::Ring(const FPowerCanvas& C, const FVector& At, const FVector& Axis, float Inner, float Outer, float Late, const FLinearColor& Tint, float Strength)
{
	if (Strength < 0.004f || Outer < 1.f) { return; }
	FVector X, Y;
	Axis.FindBestAxisVectors(X, Y);
	FPowerGeometry& Batch = Cloth[Sweeps];
	const FColor Data = FPowerCanvas::Color(Tint, Strength * C.Fade);
	constexpr int32 Count = 72;
	for (int32 i = 0; i <= Count; ++i)
	{
		const FVector Way = PowerArt::Plane(i * 2.f * PI / Count, X, Y);
		const int32 N = Batch.Vertices.Num();
		Batch.Vertices.Append({ At + Way * Inner - C.Origin, At + Way * Outer - C.Origin });
		Batch.UV.Append({ FVector2D(0.06 + 0.92 * Late, 0.), FVector2D(0.06 + 0.92 * Late, 1.) });
		// Never a band of light across the lens.
		FColor Here = Data;
		Here.A = uint8(Data.A * PowerArt::Ease((float(FVector::Dist(At + Way * Outer, C.Eye)) - 320.f) / 600.f));
		Batch.Colors.Append({ Here, Here });
		if (i) { Batch.Indices.Append({ N - 2, N, N + 1, N - 2, N + 1, N - 1 }); }
	}
}

void UArcanaKit::Roll(const FPowerCanvas& C, const FVector& Foot, float Radius, float Life, float Density, float Tone, int32 Seed)
{
	C.Puff(Foot + FVector::UpVector * (Radius * .60f), Radius, Life, Density, Tone, .16f * (PowerArt::Rnd(Seed) - .5f), Seed & 1);
}

void UArcanaKit::Cloud(const FPowerCanvas& C, const FVector& At, float Radius, float Life, float Density, float Tone, float Angle, bool bFlip)
{
	C.Blaze(At, Radius, .10f + .30f * Life, 0.f, Density, Tone, Angle, 0, bFlip);
}
