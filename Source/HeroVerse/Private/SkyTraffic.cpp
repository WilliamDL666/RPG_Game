#include "SkyTraffic.h"

#include "CityInfo.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "HeroVisuals.h"
#include "UObject/ConstructorHelpers.h"

ASkyTraffic::ASkyTraffic()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CarMesh(TEXT("/Game/City/Vehicles/SM_AirCar"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> DroneMesh(TEXT("/Game/City/Vehicles/SM_Drone"));
	AirCar = CarMesh.Object;
	Drone = DroneMesh.Object;
}

bool ASkyTraffic::FindLane(FRandomStream& Rng, const FBox& City, float Height, float Clearance, FLane& Out) const
{
	// Lanes run along the street grid (world X or Y) and reach a little past the city on both ends.
	const bool bAlongX = Rng.FRand() < 0.5f;
	const FVector Size = City.GetSize();
	const float Margin = 6000.f;
	const float Across = bAlongX ? Rng.FRandRange(City.Min.Y, City.Max.Y) : Rng.FRandRange(City.Min.X, City.Max.X);
	const float Sign = Rng.FRand() < 0.5f ? 1.f : -1.f;
	FVector A = bAlongX ? FVector(City.Min.X - Margin, Across, Height) : FVector(Across, City.Min.Y - Margin, Height);
	FVector B = bAlongX ? FVector(City.Max.X + Margin, Across, Height) : FVector(Across, City.Max.Y + Margin, Height);
	if (Sign < 0.f)
	{
		Swap(A, B);
	}
	FCollisionQueryParams Params(SCENE_QUERY_STAT(SkyLane), true, this);
	FHitResult Hit;
	if (GetWorld()->SweepSingleByChannel(Hit, A, B, FQuat::Identity, ECC_Visibility, FCollisionShape::MakeSphere(Clearance), Params))
	{
		return false;
	}
	Out.Start = A;
	Out.Length = FVector::Dist(A, B);
	Out.Dir = (B - A) / Out.Length;
	return true;
}

UStaticMeshComponent* ASkyTraffic::MakeVehicle(UStaticMesh* Mesh, float Scale)
{
	UStaticMeshComponent* Body = NewObject<UStaticMeshComponent>(this);
	Body->SetStaticMesh(Mesh);
	Body->SetMobility(EComponentMobility::Movable);
	Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Body->SetCastShadow(false);
	Body->SetUsingAbsoluteLocation(true);
	Body->SetUsingAbsoluteRotation(true);
	Body->SetWorldScale3D(FVector(Scale));
	Body->SetupAttachment(RootComponent);
	Body->RegisterComponent();

	// Materials by slot name: painted panels, dark trim, glass, and running lights that bloom against the sky.
	FRandomStream Paint(Bodies.Num() * 31 + 7);
	const FLinearColor Liveries[] = { FLinearColor(0.82f, 0.84f, 0.88f), FLinearColor(0.05f, 0.06f, 0.08f), FLinearColor(0.55f, 0.06f, 0.05f),
		FLinearColor(0.08f, 0.2f, 0.45f), FLinearColor(0.85f, 0.55f, 0.08f) };
	const TArray<FName> Slots = Body->GetMaterialSlotNames();
	for (int32 i = 0; i < Slots.Num(); ++i)
	{
		const FString Slot = Slots[i].ToString();
		UMaterialInterface* Material = nullptr;
		if (Slot.Contains(TEXT("LightWhite")))      { Material = HeroVisuals::MakeGlow(this, FLinearColor(1.f, 0.93f, 0.8f), 40.f); }
		else if (Slot.Contains(TEXT("LightRed")))   { Material = HeroVisuals::MakeGlow(this, FLinearColor(1.f, 0.04f, 0.02f), 40.f); }
		else if (Slot.Contains(TEXT("LightCyan")))  { Material = HeroVisuals::MakeGlow(this, FLinearColor(0.2f, 0.75f, 1.f), 25.f); }
		else if (Slot.Contains(TEXT("Glass")))      { Material = HeroVisuals::MakeSolid(this, FLinearColor(0.01f, 0.015f, 0.025f), 0.9f, 0.05f); }
		else if (Slot.Contains(TEXT("Dark")))       { Material = HeroVisuals::MakeSolid(this, FLinearColor(0.025f, 0.028f, 0.035f), 0.8f, 0.35f); }
		else                                        { Material = HeroVisuals::MakeSolid(this, Liveries[Paint.RandRange(0, UE_ARRAY_COUNT(Liveries) - 1)], 0.6f, 0.25f); }
		Body->SetMaterial(i, Material);
	}
	Bodies.Add(Body);
	return Body;
}

void ASkyTraffic::BeginPlay()
{
	Super::BeginPlay();
	UCityInfo* CityInfo = GetWorld()->GetSubsystem<UCityInfo>();
	if (!AirCar || !Drone || !CityInfo)
	{
		return;
	}
	FBox City = CityInfo->GetCityBounds();
	if (!City.IsValid)
	{
		return;
	}
	float Roof = City.Max.Z;
	FVector Tallest;
	if (CityInfo->GetTallestRoof(Tallest))
	{
		Roof = Tallest.Z;
	}

	struct FBand { float Low, High, Clearance; bool bDrones; };
	const FBand Bands[] = {
		{ 380.f, 520.f, 170.f, false },                  // hover cars gliding just above the street
		{ 900.f, 1800.f, 260.f, true },                  // drones over the street, under the awnings' tops
		{ 2500.f, 4500.f, 450.f, true },                 // drones down between the buildings
		{ 4500.f, 8500.f, 650.f, false },                // air cars weaving through the towers
		{ Roof + 1500.f, Roof + 5000.f, 800.f, false },  // the high skyway over everything
	};
	FRandomStream Rng(2049);
	for (int32 Try = 0; Try < MaxLanes * 12 && Lanes.Num() < MaxLanes; ++Try)
	{
		// The street bands are tight (lamp posts, signs); they get more tries than the open sky.
		const int32 Pick = Try % (UE_ARRAY_COUNT(Bands) + 2);
		const FBand& Band = Bands[Pick < UE_ARRAY_COUNT(Bands) ? Pick : Pick - UE_ARRAY_COUNT(Bands)];
		FLane Lane;
		if (!FindLane(Rng, City, Rng.FRandRange(Band.Low, Band.High), Band.Clearance, Lane))
		{
			continue;
		}
		const int32 LaneIndex = Lanes.Add(Lane);
		const int32 Count = Rng.RandRange(2, 4);
		for (int32 k = 0; k < Count && Vehicles.Num() < MaxVehicles; ++k)
		{
			FVehicle Vehicle;
			const bool bDrone = Band.bDrones && Rng.FRand() < 0.7f;
			Vehicle.Body = MakeVehicle(bDrone ? Drone : AirCar, bDrone ? 1.f : Rng.FRandRange(0.95f, 1.15f));
			Vehicle.Lane = LaneIndex;
			Vehicle.Along = Lane.Length * (k + Rng.FRand() * 0.6f) / Count;
			const bool bStreet = Band.High < 600.f;
			Vehicle.Speed = bDrone ? Rng.FRandRange(900.f, 1500.f) : bStreet ? Rng.FRandRange(1300.f, 2200.f) : Rng.FRandRange(2200.f, 4200.f);
			Vehicle.Sway = bStreet ? 0.f : Rng.FRandRange(30.f, 120.f);
			Vehicle.Phase = Rng.FRand() * 10.f;
			Vehicles.Add(Vehicle);
		}
	}
	UE_LOG(LogTemp, Log, TEXT("HeroVerse: sky traffic, %d lanes, %d vehicles (roofline %.0f)"), Lanes.Num(), Vehicles.Num(), Roof);
}

void ASkyTraffic::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	Clock += DeltaSeconds;
	for (FVehicle& Vehicle : Vehicles)
	{
		const FLane& Lane = Lanes[Vehicle.Lane];
		Vehicle.Along = FMath::Fmod(Vehicle.Along + Vehicle.Speed * DeltaSeconds, Lane.Length);
		// A gentle float and sideways drift, banking into the drift, so the traffic reads as flying, not sliding.
		const float T = Clock + Vehicle.Phase;
		const FVector Side = FVector::CrossProduct(FVector::UpVector, Lane.Dir);
		const FVector Pos = Lane.Start + Lane.Dir * Vehicle.Along + Side * FMath::Sin(T * 0.35f) * Vehicle.Sway
			+ FVector::UpVector * FMath::Sin(T * 0.9f) * 25.f;
		FRotator Rot = Lane.Dir.Rotation();
		Rot.Roll = FMath::Cos(T * 0.35f) * 6.f;
		Rot.Pitch = FMath::Sin(T * 0.9f) * 1.5f;
		Vehicle.Body->SetWorldLocationAndRotation(Pos, Rot);
	}
}
