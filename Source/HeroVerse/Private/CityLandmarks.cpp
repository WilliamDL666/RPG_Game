#include "CityLandmarks.h"

#include "Animation/AnimSequence.h"
#include "CityBlocks.h"
#include "CityInfo.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerStart.h"
#include "HeroVisuals.h"
#include "Misc/PackageName.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	const TCHAR* const PieceNames[] = { TEXT("SM_TrainNose"), TEXT("SM_TrainCar"), TEXT("SM_Rail"), TEXT("SM_Pylon"), TEXT("SM_Station"), TEXT("SM_RoofPad"),
		TEXT("SM_RoofGarden"), TEXT("SM_RadarBase"), TEXT("SM_RadarDish"), TEXT("SM_Charger"), TEXT("SM_Planter"), TEXT("SM_Plinth") };
	/** The steel elevated line of a planned city; glass comes apart because Nanite cannot draw it. */
	const TCHAR* const ElevatedNames[] = { TEXT("SM_El_Rail"), TEXT("SM_El_Beam"), TEXT("SM_El_Leg"), TEXT("SM_El_LegTall"), TEXT("SM_El_Station"), TEXT("SM_El_Station_Glass"),
		TEXT("SM_El_Lift"), TEXT("SM_El_Lift_Glass"), TEXT("SM_El_LiftTall"), TEXT("SM_El_LiftTall_Glass"), TEXT("SM_El_TrainNose"), TEXT("SM_El_TrainNose_Glass"),
		TEXT("SM_El_TrainCar"), TEXT("SM_El_TrainCar_Glass"),
		TEXT("SM_El_End"), TEXT("SM_El_Brace"), TEXT("SM_El_Cabin"), TEXT("SM_El_Cabin_Glass"), TEXT("SM_El_LiftDoor"), TEXT("SM_El_LiftDoor_Glass") };
	/** From the running surface down to the underside of the girders, and from there to the head of the legs. */
	constexpr float GirderDeep = 125.f;
	constexpr float BeamEnd = 120.f;
	constexpr float PlatformHigh = 85.f;
	constexpr float RailPiece = 2000.f;
	constexpr float CarLength = 1436.f;
	/** The floor of the lift's cabin over the pavement. */
	constexpr float LiftSill = 3.6f;
}

ACityLandmarks::ACityLandmarks()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Tags.Add(TEXT("HiTech")); // keeps UCityInfo from counting any of this as a building
	for (const TCHAR* Name : PieceNames)
	{
		ConstructorHelpers::FObjectFinder<UStaticMesh> Found(*FString::Printf(TEXT("/Game/City/Landmarks/%s"), Name));
		Meshes.Add(Found.Object);
	}
	for (const TCHAR* Name : ElevatedNames)
	{
		const FString Path = FString::Printf(TEXT("/Game/City/Elevated/%s"), Name);
		if (!FPackageName::DoesPackageExist(Path)) { continue; }
		ConstructorHelpers::FObjectFinder<UStaticMesh> Found(*Path);
		Meshes.Add(Found.Object);
	}
	for (const TCHAR* Name : { TEXT("SM_St_RooftopAC"), TEXT("SM_St_RooftopDucts"), TEXT("SM_St_RooftopTank") })
	{
		const FString Path = FString::Printf(TEXT("/Game/City/Street/%s"), Name);
		if (!FPackageName::DoesPackageExist(Path)) { continue; }
		ConstructorHelpers::FObjectFinder<UStaticMesh> Found(*Path);
		Meshes.Add(Found.Object);
	}
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Car(TEXT("/Game/City/Vehicles/SM_AirCar"));
	Meshes.Add(Car.Object);
}

UStaticMesh* ACityLandmarks::Mesh(const TCHAR* Name) const
{
	const TObjectPtr<UStaticMesh>* Found = Meshes.FindByPredicate([Name](const TObjectPtr<UStaticMesh>& M) { return M && M->GetName() == Name; });
	return Found ? Found->Get() : nullptr;
}

void ACityLandmarks::Paint(UStaticMeshComponent* Component)
{
	// The railway and the street kit bring their own materials.
	if (Component->GetStaticMesh() && Component->GetStaticMesh()->GetName().StartsWith(TEXT("SM_El_")) || Component->GetStaticMesh()->GetName().StartsWith(TEXT("SM_St_"))) { return; }
	const TArray<FName> Slots = Component->GetMaterialSlotNames();
	for (int32 i = 0; i < Slots.Num(); ++i)
	{
		TObjectPtr<UMaterialInterface>& Material = Paints.FindOrAdd(Slots[i]);
		if (!Material)
		{
			const FString Slot = Slots[i].ToString();
			auto Solid = [this](float R, float G, float B, float Metal, float Rough) { return HeroVisuals::MakeSolid(this, FLinearColor(R, G, B), Metal, Rough); };
			if (Slot.Contains(TEXT("LightCyan")))      { Material = HeroVisuals::MakeGlow(this, FLinearColor(0.16f, 0.7f, 1.f), 7.f); }
			else if (Slot.Contains(TEXT("LightWarm")) || Slot.Contains(TEXT("LightWhite"))) { Material = HeroVisuals::MakeGlow(this, FLinearColor(1.f, 0.7f, 0.38f), 6.f); }
			else if (Slot.Contains(TEXT("LightRed")))  { Material = HeroVisuals::MakeGlow(this, FLinearColor(1.f, 0.05f, 0.03f), 14.f); }
			else if (Slot.Contains(TEXT("Glass")))     { Material = Solid(0.012f, 0.02f, 0.03f, 0.9f, 0.06f); }
			else if (Slot.Contains(TEXT("Dark")))      { Material = Solid(0.025f, 0.028f, 0.034f, 0.6f, 0.42f); }
			else if (Slot.Contains(TEXT("Concrete")))  { Material = Solid(0.27f, 0.28f, 0.29f, 0.f, 0.82f); }
			else if (Slot.Contains(TEXT("LeafSun")))   { Material = Solid(0.09f, 0.19f, 0.035f, 0.f, 0.7f); }
			else if (Slot.Contains(TEXT("Leaf")))      { Material = Solid(0.035f, 0.11f, 0.025f, 0.f, 0.75f); }
			else if (Slot.Contains(TEXT("Bark")))      { Material = Solid(0.075f, 0.046f, 0.026f, 0.f, 0.9f); }
			else if (Slot.Contains(TEXT("Accent")))    { Material = Solid(0.03f, 0.12f, 0.36f, 0.5f, 0.3f); }
			else                                       { Material = Solid(0.62f, 0.65f, 0.7f, 0.65f, 0.3f); }
		}
		Component->SetMaterial(i, Material);
	}
}

void ACityLandmarks::Place(const TCHAR* Name, const FTransform& Where)
{
	TObjectPtr<UInstancedStaticMeshComponent>& Batch = Batches.FindOrAdd(Name);
	if (!Batch)
	{
		UStaticMesh* Piece = Mesh(Name);
		if (!Piece) { return; }
		Batch = NewObject<UInstancedStaticMeshComponent>(this);
		Batch->SetMobility(EComponentMobility::Movable);
		Batch->SetStaticMesh(Piece);
		Batch->SetCollisionProfileName(TEXT("BlockAll"));
		Batch->SetCanEverAffectNavigation(false);
		Batch->SetupAttachment(RootComponent);
		Batch->RegisterComponent();
		Paint(Batch);
	}
	Batch->AddInstance(Where, true);
}

UStaticMeshComponent* ACityLandmarks::AddMoving(const TCHAR* Name, const FTransform& Where, bool bSolid)
{
	UStaticMeshComponent* Body = NewObject<UStaticMeshComponent>(this);
	Body->SetMobility(EComponentMobility::Movable);
	Body->SetStaticMesh(Mesh(Name));
	if (bSolid) { Body->SetCollisionProfileName(TEXT("BlockAllDynamic")); }
	else { Body->SetCollisionEnabled(ECollisionEnabled::NoCollision); }
	Body->SetCanEverAffectNavigation(false);
	Body->SetupAttachment(RootComponent);
	Body->SetWorldTransform(Where);
	Body->RegisterComponent();
	Paint(Body);
	Moving.Add(Body);
	return Body;
}

// ---------------------------------------------------------------------------
// Probing the city

bool ACityLandmarks::IsClear(const FVector& Centre, const FVector& HalfSize, const FQuat& Rotation) const
{
	// A short sweep rather than an overlap: only sweeps look at the full-detail collision the city meshes carry.
	FCollisionQueryParams Query(SCENE_QUERY_STAT(LandmarkRoom), true);
	for (const UInstancedStaticMeshComponent* Leaves : Foliage) { Query.AddIgnoredComponent(Leaves); }
	const FVector Along = Rotation.GetForwardVector() * (HalfSize.X - 5.f);
	FHitResult Hit;
	return !GetWorld()->SweepSingleByChannel(Hit, Centre - Along, Centre + Along, Rotation, ECC_Visibility,
		FCollisionShape::MakeBox(FVector(5.f, HalfSize.Y, HalfSize.Z)), Query);
}

bool ACityLandmarks::Below(const FVector& From, float Depth, FVector& Out) const
{
	FCollisionQueryParams Query(SCENE_QUERY_STAT(LandmarkGround), true);
	for (const UInstancedStaticMeshComponent* Leaves : Foliage) { Query.AddIgnoredComponent(Leaves); }
	FHitResult Hit;
	if (!GetWorld()->LineTraceSingleByChannel(Hit, From, From - FVector(0.f, 0.f, Depth), ECC_Visibility, Query) || Hit.ImpactNormal.Z < 0.96f)
	{
		return false;
	}
	Out = Hit.ImpactPoint;
	return true;
}

bool ACityLandmarks::IsFlat(const FVector& Centre, const FVector2D& Half, float Yaw, float Tolerance, FVector& Out) const
{
	const FQuat Turn = FRotator(0.f, Yaw, 0.f).Quaternion();
	float Low = UE_BIG_NUMBER, High = -UE_BIG_NUMBER;
	for (int32 X = -2; X <= 2; ++X)
	{
		for (int32 Y = -2; Y <= 2; ++Y)
		{
			FVector P;
			if (!Below(Centre + Turn.RotateVector(FVector(Half.X * X * 0.5f, Half.Y * Y * 0.5f, 0.f)), 6000.f, P)) { return false; }
			Low = FMath::Min<float>(Low, P.Z);
			High = FMath::Max<float>(High, P.Z);
			if (High - Low > Tolerance) { return false; }
		}
	}
	Out = FVector(Centre.X, Centre.Y, High);
	return true;
}

ACityLandmarks::FLine ACityLandmarks::FindLine(const FBox& City, bool bAlongX, float Height) const
{
	// Slide a train-sized box down every possible street and keep the longest unbroken run.
	const FVector Dir = bAlongX ? FVector::ForwardVector : FVector::RightVector;
	const FVector Side = bAlongX ? FVector::RightVector : FVector::ForwardVector;
	const float Long = bAlongX ? City.GetSize().X : City.GetSize().Y, Wide = bAlongX ? City.GetSize().Y : City.GetSize().X;
	const FVector Corner(City.Min.X, City.Min.Y, Height + 150.f);
	const FCollisionShape Box = FCollisionShape::MakeBox(bAlongX ? FVector(10.f, 205.f, 270.f) : FVector(205.f, 10.f, 270.f));
	const FCollisionQueryParams Query(SCENE_QUERY_STAT(LandmarkLine), true);
	FLine Best;
	float BestScore = 6000.f;
	for (float Across = 400.f; Across < Wide - 400.f; Across += 350.f)
	{
		const FVector Row = Corner + Side * Across;
		// A line through the middle of town beats a longer one round the edge.
		const float Central = 1.f - 0.6f * FMath::Square(FMath::Abs(2.f * Across / Wide - 1.f));
		float At = 300.f;
		while ((Long - At) * Central > BestScore)
		{
			FHitResult Hit;
			const bool bHit = GetWorld()->SweepSingleByChannel(Hit, Row + Dir * At, Row + Dir * (Long - 300.f), FQuat::Identity, ECC_Visibility, Box, Query);
			const float Run = bHit ? (Hit.bStartPenetrating ? 0.f : Hit.Distance) : Long - 300.f - At;
			// The run has to be over a street, not across a low roof.
			FVector Floor;
			if (Run > 9000.f && Run * Central > BestScore && Below(Row + Dir * (At + Run * 0.5f), 4000.f, Floor) && Height - Floor.Z > 550.f)
			{
				BestScore = Run * Central;
				Best = { Row + Dir * At - FVector(0.f, 0.f, 150.f), Dir, Run };
			}
			if (!bHit) { break; }
			At += Run + 600.f;
		}
	}
	return Best;
}

// ---------------------------------------------------------------------------
// Building

bool ACityLandmarks::BuildPortal(const FVector& Top, const FQuat& Turn, float Reach)
{
	// Two legs on the kerbs and a cross beam under the guideway. Both feet have to find room, or the portal moves on.
	constexpr float BeamDeep = 89.f;
	FVector Feet[2];
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FVector Head = Top + Turn.RotateVector(FVector(0.f, Side ? Reach : -Reach, -BeamDeep * 2.f));
		FVector Floor;
		// A lamp arm or a tree under the beam is no ground to stand on.
		if (!Below(Head, 6000.f, Floor) || Floor.Z > StreetLevel + 60.f || Head.Z - Floor.Z < 450.f
			|| !IsClear(FVector(Head.X, Head.Y, (Head.Z + Floor.Z + 60.f) * 0.5f), FVector(70.f, 70.f, (Head.Z - Floor.Z - 60.f) * 0.5f), Turn))
		{
			return false;
		}
		Feet[Side] = Floor;
	}
	for (const FVector& Foot : Feet)
	{
		const float Head = Top.Z - BeamDeep;
		Place(TEXT("SM_Pylon"), FTransform(Turn, FVector(Foot.X, Foot.Y, Head), FVector(1.f, 1.f, (Head - Foot.Z + 12.f) / 1200.f)));
	}
	Place(TEXT("SM_Rail"), FTransform(Turn * FQuat(FVector::UpVector, HALF_PI), Top - FVector(0.f, 0.f, BeamDeep), FVector((Reach * 2.f + 190.f) / RailPiece, 1.f, 1.f)));
	return true;
}

bool ACityLandmarks::FrameFeet(const FVector& Top, const FQuat& Turn, float Reach, FVector (&Feet)[2]) const
{
	// The road under the middle says how high the pavement has to be: a leg must never stand in a crossing street.
	FVector Road;
	if (!Below(Top - FVector(0.f, 0.f, GirderDeep + BeamEnd + 80.f), 6000.f, Road)) { return false; }
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FVector Head = Top + Turn.RotateVector(FVector(0.f, Side ? Reach : -Reach, -GirderDeep - BeamEnd));
		FVector Floor;
		if (!Below(Head, 6000.f, Floor) || Floor.Z < Road.Z + 6.f || Floor.Z > Road.Z + 45.f
			|| !IsClear(FVector(Head.X, Head.Y, (Head.Z + Floor.Z + 40.f) * 0.5f), FVector(68.f, 68.f, (Head.Z - Floor.Z - 40.f) * 0.5f), Turn))
		{
			return false;
		}
		Feet[Side] = Floor;
	}
	return true;
}

void ACityLandmarks::PlaceFrame(const FVector& Top, const FQuat& Turn, const FVector (&Feet)[2])
{
	const float Head = Top.Z - GirderDeep - BeamEnd;
	bool bTall = false;
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const FVector& Foot = Feet[Side];
		bTall = Head - Foot.Z > 1100.f;
		// Every second leg stands the other way round, so that the same rust does not look down the whole street.
		const FQuat Stand = Turn * FQuat(FVector::UpVector, Side ? PI : 0.f);
		FellTrees(FVector(Foot.X, Foot.Y, (Head + Foot.Z) * 0.5f), 70.f, (Head - Foot.Z) * 0.5f);
		Place(bTall ? TEXT("SM_El_LegTall") : TEXT("SM_El_Leg"), FTransform(Stand, Foot, FVector(1.f, 1.f, (Head - Foot.Z) / (bTall ? 1670.f : 670.f))));
	}
	const FVector Middle(Top.X, Top.Y, Head);
	if (bTall && IsClear(Middle - FVector(0.f, 0.f, 756.f), FVector(20.f, 880.f, 120.f), Turn)) { Place(TEXT("SM_El_Brace"), FTransform(Turn, Middle)); }
	Place(TEXT("SM_El_Beam"), FTransform(Turn, Top - FVector(0.f, 0.f, GirderDeep)));
}

void ACityLandmarks::FellTrees(const FVector& Centre, float Reach, float HalfHigh)
{
	for (UInstancedStaticMeshComponent* Leaves : Foliage)
	{
		const FBoxSphereBounds Tree = Leaves->GetStaticMesh()->GetBounds();
		TArray<int32> Gone;
		for (int32 i = 0; i < Leaves->GetInstanceCount(); ++i)
		{
			FTransform Where;
			Leaves->GetInstanceTransform(i, Where, true);
			const FBoxSphereBounds Crown = Tree.TransformBy(Where);
			// A crown is round, its box is not: the last quarter towards the corners is air.
			if (FVector::Dist2D(Crown.Origin, Centre) < Reach + 0.75f * FMath::Max(Crown.BoxExtent.X, Crown.BoxExtent.Y) && FMath::Abs(Crown.Origin.Z - Centre.Z) < HalfHigh + Crown.BoxExtent.Z) { Gone.Add(i); }
		}
		if (Gone.Num()) { Leaves->RemoveInstances(Gone); }
		Felled += Gone.Num();
	}
}

void ACityLandmarks::AddLift(const FVector& Foot, const FQuat& Stand, float Rise)
{
	if (!Mesh(TEXT("SM_El_Cabin")) || !Mesh(TEXT("SM_El_LiftDoor"))) { return; }
	const auto Add = [this](const TCHAR* Name, const TCHAR* Panes, const FTransform& Where)
	{
		UStaticMeshComponent* Body = AddMoving(Name, Where, true);
		if (Mesh(Panes)) { AddMoving(Panes, Where, false)->AttachToComponent(Body, FAttachmentTransformRules::SnapToTargetNotIncludingScale); }
		return Body;
	};
	FLift& Lift = Lifts.AddDefaulted_GetRef();
	Lift.Foot = FTransform(Stand, Foot + FVector(0.f, 0.f, LiftSill));
	Lift.Rise = Rise - LiftSill;
	Lift.Cabin = Add(TEXT("SM_El_Cabin"), TEXT("SM_El_Cabin_Glass"), Lift.Foot);
	for (int32 i = 0; i < 4; ++i) { Lift.Doors.Add(Add(TEXT("SM_El_LiftDoor"), TEXT("SM_El_LiftDoor_Glass"), Lift.Foot)); }
	Lift.Wait = 3.f + 2.f * Lifts.Num();
}

void ACityLandmarks::MoveLift(FLift& Lift, float DeltaSeconds)
{
	// Where the hero stands, seen from the lift: x along the street, +y towards the lower doorway.
	const APawn* Hero = GetWorld()->GetFirstPlayerController() ? GetWorld()->GetFirstPlayerController()->GetPawn() : nullptr;
	const FVector Spot = Hero ? Lift.Foot.InverseTransformPosition(Hero->GetActorLocation()) : FVector(1e6f);
	const float Goal = Lift.bUp ? Lift.Rise : 0.f;
	if (Lift.At != Goal)
	{
		const float Left = FMath::Abs(Goal - Lift.At);
		Lift.Speed = FMath::Min3(Lift.Speed + 110.f * DeltaSeconds, FMath::Sqrt(2.f * 130.f * Left) + 4.f, 260.f);
		Lift.At = FMath::FInterpConstantTo(Lift.At, Goal, DeltaSeconds, Lift.Speed);
		if (Lift.At == Goal) { Lift.Speed = 0.f; Lift.Wait = 7.f; }
	}
	else
	{
		// The doors stay open while somebody is between them; a hero who waits at the other landing calls the cabin.
		const float Here = Spot.Z - Lift.At;
		const float Door = Lift.bUp ? -98.f : 98.f;
		const bool bBetween = Here > -20.f && Here < 260.f && FMath::Abs(Spot.X) < 90.f && FMath::Abs(Spot.Y - Door) < 52.f;
		const float Other = Spot.Z - (Lift.Rise - Lift.At);
		const bool bCalled = Other > -20.f && Other < 260.f && FMath::Abs(Spot.X) < 220.f && FMath::Abs(Spot.Y + Door) < 260.f;
		Lift.Wait = bBetween ? FMath::Max(Lift.Wait, 2.5f) : bCalled ? FMath::Min(Lift.Wait, 1.5f) : Lift.Wait;
		Lift.Wait -= DeltaSeconds;
		Lift.Open = FMath::FInterpConstantTo(Lift.Open, Lift.Wait > 1.4f ? 1.f : 0.f, DeltaSeconds, 0.9f);
		if (Lift.Wait <= 0.f && Lift.Open <= 0.f) { Lift.bUp = !Lift.bUp; }
	}
	const FQuat Turn = Lift.Foot.GetRotation(), Back = Turn * FQuat(FVector::UpVector, PI);
	Lift.Cabin->SetWorldLocation(Lift.Foot.TransformPosition(FVector(0.f, 0.f, Lift.At)));
	const float Slide = 46.f * FMath::SmoothStep(0.f, 1.f, Lift.Open);
	for (int32 i = 0; i < 4; ++i)
	{
		const bool bUpper = i > 1, bLeft = i % 2 == 1;
		const float Gap = bUpper == Lift.bUp && Lift.At == Goal ? Slide : 0.f;
		Lift.Doors[i]->SetWorldLocationAndRotation(Lift.Foot.TransformPosition(FVector(bLeft ? -Gap : Gap, bUpper ? -97.6f : 97.6f, bUpper ? Lift.Rise : 0.f)), bLeft ? Back : Turn);
	}
}

void ACityLandmarks::BuildElevated(const FLine& Line)
{
	// The trees of the planned city stand clear of the feet with their trunks but not with their crowns: they do not count as an obstacle, and what a frame or a lift touches goes.
	Foliage.Reset();
	Felled = 0;
	for (TActorIterator<ACityBlocks> It(GetWorld()); It; ++It)
	{
		TInlineComponentArray<UInstancedStaticMeshComponent*> Parts(*It);
		for (UInstancedStaticMeshComponent* Part : Parts)
		{
			if (Part->GetStaticMesh() && Part->GetStaticMesh()->GetPathName().Contains(TEXT("/Foliage/"))) { Foliage.Add(Part); }
		}
	}
	const FQuat Turn = Line.Dir.Rotation().Quaternion();
	const int32 Pieces = FMath::FloorToInt(Line.Length / RailPiece);
	const float Length = Pieces * RailPiece;
	FTrain Train;
	Train.Line = Line;
	TArray<float> Frames;
	auto At = [&Line](float Along) { return Line.Start + Line.Dir * Along; };
	// Where the plan has kept the kerb free, as distances along this line; the search below only has to help out.
	const ACityBlocks* Blocks = ACityBlocks::Get(GetWorld());
	auto Planned = [&Line, Length](const TArray<FVector>& Spots)
	{
		TArray<float> Out;
		for (const FVector& Spot : Spots)
		{
			const float Along = FVector::DotProduct(Spot - Line.Start, Line.Dir);
			if (Along > 0.f && Along < Length && FVector::DistSquared(Spot, Line.Start + Line.Dir * Along) < 2500.f) { Out.Add(Along); }
		}
		Out.Sort();
		return Out;
	};
	const TArray<float> PlannedStops = Blocks ? Planned(Blocks->RailStops) : TArray<float>();
	TArray<float> Wanted = Blocks ? Planned(Blocks->RailFrames) : TArray<float>();
	if (Wanted.IsEmpty()) { for (float Along = 150.f; Along < Length; Along += 4000.f) { Wanted.Add(Along); } }

	// Stations first: they need two frames exactly under their ends and room for the lift on the pavement.
	const float Reach = CarLength * 1.5f + 120.f;
	float Stops[2] = { Reach, Length - Reach };
	for (int32 End = 0; End < 2; ++End)
	{
		bool bPlaced = false;
		for (int32 Try = 0; Try < 60 && !bPlaced; ++Try)
		{
			const float Along = PlannedStops.Num() == 2 && Try == 0 ? PlannedStops[End] : End ? Length - Reach - Try * 100.f : Reach + Try * 100.f;
			FVector Near[2], Far[2];
			if (!FrameFeet(At(Along - 1000.f), Turn, Line.Portal, Near) || !FrameFeet(At(Along + 1000.f), Turn, Line.Portal, Far)) { continue; }
			for (int32 Flip = 0; Flip < 2 && !bPlaced; ++Flip)
			{
				const FQuat Stand = Turn * FQuat(FVector::UpVector, Flip ? PI : 0.f);
				const FVector Shaft = At(Along) + Stand.RotateVector(FVector(0.f, 1110.f, PlatformHigh));
				FVector Foot;
				if (!Below(Shaft, 6000.f, Foot) || Foot.Z < Near[0].Z - 6.f || Foot.Z > Near[0].Z + 30.f
					|| !IsClear(FVector(Shaft.X, Shaft.Y, (Shaft.Z + Foot.Z + 40.f) * 0.5f), FVector(112.f, 112.f, (Shaft.Z - Foot.Z - 40.f) * 0.5f), Stand))
				{
					continue;
				}
				PlaceFrame(At(Along - 1000.f), Turn, Near);
				PlaceFrame(At(Along + 1000.f), Turn, Far);
				Frames.Append({ Along - 1000.f, Along + 1000.f });
				Place(TEXT("SM_El_Station"), FTransform(Stand, At(Along)));
				Place(TEXT("SM_El_Station_Glass"), FTransform(Stand, At(Along)));
				const float Rise = Shaft.Z - Foot.Z;
				const bool bTall = Rise > 1450.f;
				const FTransform Lift(Stand, FVector(Shaft.X, Shaft.Y, Foot.Z), FVector(1.f, 1.f, Rise / (bTall ? 2000.f : 1000.f)));
				Place(bTall ? TEXT("SM_El_LiftTall") : TEXT("SM_El_Lift"), Lift);
				Place(bTall ? TEXT("SM_El_LiftTall_Glass") : TEXT("SM_El_Lift_Glass"), Lift);
				AddLift(Foot, Stand, Rise);
				FellTrees(FVector(Shaft.X, Shaft.Y, (Shaft.Z + Foot.Z) * 0.5f), 150.f, Rise * 0.5f + 200.f);
				for (int32 i = 0; i < 6; ++i) { FellTrees(At(Along) + Stand.RotateVector(FVector(-1250.f + 500.f * i, 360.f, 200.f)), 250.f, 330.f); }
				Stops[End] = Along;
				bPlaced = true;
			}
		}
		UE_LOG(LogTemp, Log, TEXT("HeroVerse: elevated station %d %s at %s"), End, bPlaced ? TEXT("stands") : TEXT("found no room"), *At(Stops[End]).ToCompactString());
	}

	for (int32 i = 0; i < Pieces; ++i) { Place(TEXT("SM_El_Rail"), FTransform(Turn, At((i + 0.5f) * RailPiece))); }

	// Buffer stops behind both terminals, each with a frame as close under it as the kerb allows.
	for (int32 End = 0; End < 2; ++End)
	{
		Place(TEXT("SM_El_End"), FTransform(Turn * FQuat(FVector::UpVector, End ? 0.f : PI), At(End ? Length : 0.f)));
		for (float In = -160.f; In < 700.f; In += 60.f)
		{
			FVector Feet[2];
			const float Spot = End ? Length - In : In;
			if (!FrameFeet(At(Spot), Turn, Line.Portal, Feet)) { continue; }
			PlaceFrame(At(Spot), Turn, Feet);
			Frames.Add(Spot);
			break;
		}
	}

	// Frames every forty metres or so, each at the nearest place where both feet find free pavement.
	for (const float Along : Wanted)
	{
		if (Frames.ContainsByPredicate([Along](float F) { return FMath::Abs(F - Along) < 1900.f; })) { continue; }
		for (int32 Slide = 0; Slide < 33; ++Slide)
		{
			const float Spot = FMath::Clamp(Along + (Slide % 2 ? 1.f : -1.f) * ((Slide + 1) / 2) * 100.f, 100.f, Length - 100.f);
			FVector Feet[2];
			if (!FrameFeet(At(Spot), Turn, Line.Portal, Feet)) { continue; }
			PlaceFrame(At(Spot), Turn, Feet);
			Frames.Add(Spot);
			break;
		}
	}
	Frames.Sort();
	float Widest = 0.f;
	for (int32 i = 1; i < Frames.Num(); ++i) { Widest = FMath::Max(Widest, Frames[i] - Frames[i - 1]); }

	Train.From = Stops[0];
	Train.To = Stops[1];
	Train.At = FMath::Lerp(Stops[0], Stops[1], 0.35f);
	for (int32 i = 0; i < 3; ++i)
	{
		const bool bCar = i == 1;
		UStaticMeshComponent* Body = AddMoving(bCar ? TEXT("SM_El_TrainCar") : TEXT("SM_El_TrainNose"), FTransform::Identity, true);
		const TCHAR* Panes = bCar ? TEXT("SM_El_TrainCar_Glass") : TEXT("SM_El_TrainNose_Glass");
		if (Mesh(Panes)) { AddMoving(Panes, FTransform::Identity, false)->AttachToComponent(Body, FAttachmentTransformRules::KeepRelativeTransform); }
		Train.Cars.Add(Body);
	}
	Trains.Add(Train);
	Foliage.Reset();
	UE_LOG(LogTemp, Log, TEXT("HeroVerse: elevated line from %s along %s, %.0f m, %d frames (first %.1f m, last %.1f m from the end), widest span %.0f m, %d trees felled"), *Line.Start.ToCompactString(),
		*Line.Dir.ToCompactString(), Length / 100.f, Frames.Num(), Frames.Num() ? Frames[0] / 100.f : 0.f, Frames.Num() ? (Length - Frames.Last()) / 100.f : 0.f, Widest / 100.f, Felled);
}

void ACityLandmarks::BuildLine(const FLine& Line)
{
	if (Line.Portal > 0.f && Mesh(TEXT("SM_El_Rail"))) { BuildElevated(Line); return; }
	const FRotator Facing = Line.Dir.Rotation();
	const FQuat Turn = Facing.Quaternion();
	const int32 Pieces = FMath::FloorToInt(Line.Length / RailPiece);
	const float Length = Pieces * RailPiece;
	FTrain Train;
	Train.Line = Line;

	// Stops first, while the street is still empty: as near each end as there is room, on whichever side fits.
	const float Reach = CarLength * 1.5f + 120.f;
	float Stops[2] = { Reach, Length - Reach };
	for (int32 End = 0; End < 2; ++End)
	{
		bool bPlaced = false;
		for (int32 Try = 0; Try < 14 && !bPlaced; ++Try)
		{
			const float At = End ? Length - Reach - Try * 350.f : Reach + Try * 350.f;
			for (int32 Flip = 0; Flip < 2 && !bPlaced; ++Flip)
			{
				const FQuat Stand = Turn * FQuat(FVector::UpVector, Flip ? PI : 0.f);
				const FVector Middle = Line.Start + Line.Dir * At;
				if (IsClear(Middle + Stand.RotateVector(FVector(0.f, 400.f, 235.f)), FVector(1520.f, 195.f, 265.f), Stand))
				{
					FVector Floor;
					const bool bFloor = Below(Middle + Stand.RotateVector(FVector(0.f, 420.f, -80.f)), 5000.f, Floor);
					Place(TEXT("SM_Station"), FTransform(Stand, Middle, FVector(1.f, 1.f, 1.f)));
					UE_LOG(LogTemp, Log, TEXT("HeroVerse: station at %s, %.0f over the street"), *Middle.ToCompactString(), bFloor ? Middle.Z - Floor.Z : -1.f);
					Stops[End] = At;
					bPlaced = true;
				}
			}
		}
	}

	int32 Columns = 0;
	for (int32 i = 0; i <= Pieces; ++i)
	{
		const FVector Joint = Line.Start + Line.Dir * (i * RailPiece);
		if (i < Pieces) { Place(TEXT("SM_Rail"), FTransform(Turn, Joint + Line.Dir * RailPiece * 0.5f)); }
		// The column goes down to the road; where something is in its way (a crossing, an awning) the beam spans further.
		FVector Floor;
		for (const float Slide : { 0.f, 150.f, -150.f, 300.f, -300.f, 450.f, -450.f, 600.f, -600.f, 800.f, -800.f })
		{
			const FVector Top = Joint + Line.Dir * FMath::Clamp(Slide, -i * RailPiece + 80.f, (Pieces - i) * RailPiece - 80.f);
			if (Line.Portal > 0.f)
			{
				if (BuildPortal(Top, Turn, Line.Portal)) { ++Columns; break; }
				continue;
			}
			if (Below(Top - FVector(0.f, 0.f, 100.f), 5000.f, Floor) && Top.Z - Floor.Z > 550.f
				&& IsClear(FVector(Top.X, Top.Y, (Top.Z - 100.f + Floor.Z + 60.f) * 0.5f), FVector(75.f, 75.f, (Top.Z - Floor.Z - 160.f) * 0.5f), Turn))
			{
				Place(TEXT("SM_Pylon"), FTransform(Turn, Top, FVector(1.f, 1.f, (Top.Z - Floor.Z + 12.f) / 1200.f)));
				++Columns;
				break;
			}
		}
	}

	Train.From = Stops[0];
	Train.To = Stops[1];
	Train.At = FMath::Lerp(Stops[0], Stops[1], 0.35f);
	for (int32 i = 0; i < 3; ++i)
	{
		Train.Cars.Add(AddMoving(i == 1 ? TEXT("SM_TrainCar") : TEXT("SM_TrainNose"), FTransform::Identity, true));
	}
	Trains.Add(Train);
	UE_LOG(LogTemp, Log, TEXT("HeroVerse: maglev from %s along %s, %.0f m, %d columns"), *Line.Start.ToCompactString(), *Line.Dir.ToCompactString(), Length / 100.f, Columns);
}

void ACityLandmarks::BuildRoofs(const TArray<FBox>& Buildings)
{
	struct FPiece { const TCHAR* Name; FVector2D Half; float Tall; int32 Left; };
	FPiece Pieces[] = { { TEXT("SM_RoofPad"), FVector2D(700.f, 700.f), 260.f, 12 }, { TEXT("SM_RoofGarden"), FVector2D(655.f, 460.f), 480.f, 16 },
		{ TEXT("SM_RadarBase"), FVector2D(300.f, 300.f), 850.f, 8 } };
	FRandomStream Rng(77);
	TArray<int32> Order;
	for (int32 i = 0; i < Buildings.Num(); ++i) { Order.Add(i); }
	for (int32 i = Order.Num() - 1; i > 0; --i) { Order.Swap(i, Rng.RandRange(0, i)); }

	int32 Turn = 0;
	FString Where;
	for (const int32 Index : Order)
	{
		const FBox& Building = Buildings[Index];
		const FVector Size = Building.GetSize();
		if (FMath::Min(Size.X, Size.Y) < 900.f || Size.Z < 1200.f) { continue; }
		bool bDone = false;
		for (int32 Kind = 0; Kind < 3 && !bDone; ++Kind)
		{
			FPiece& Piece = Pieces[(Turn + Kind) % 3];
			if (Piece.Left <= 0) { continue; }
			const FVector2D Room(Size.X * 0.5f - Piece.Half.X - 60.f, Size.Y * 0.5f - Piece.Half.Y - 60.f);
			for (int32 Try = 0; Try < 10 && !bDone; ++Try)
			{
				const float Yaw = Rng.RandRange(0, 1) * 180.f;
				if (Room.X < 0.f || Room.Y < 0.f) { break; }
				const FVector Probe = FVector(Building.GetCenter().X, Building.GetCenter().Y, Building.Max.Z + 300.f)
					+ (Try ? FVector(Rng.FRandRange(-Room.X, Room.X), Rng.FRandRange(-Room.Y, Room.Y), 0.f) : FVector::ZeroVector);
				FVector Roof;
				if (!IsFlat(Probe, Piece.Half, Yaw, 25.f, Roof) || Roof.Z < Building.Min.Z + 1000.f
					|| !IsClear(Roof + FVector(0.f, 0.f, Piece.Tall * 0.5f + 40.f), FVector(Piece.Half.X, Piece.Half.Y, Piece.Tall * 0.5f), FRotator(0.f, Yaw, 0.f).Quaternion()))
				{
					continue;
				}
				Place(Piece.Name, FTransform(FRotator(0.f, Yaw, 0.f), Roof));
				if (Piece.Tall > 800.f)
				{
					Dishes.Add(AddMoving(TEXT("SM_RadarDish"), FTransform(FRotator(0.f, Rng.FRandRange(0.f, 360.f), 0.f), Roof + FVector(0.f, 0.f, 466.f)), false));
				}
				else if (Piece.Tall < 300.f && Rng.FRand() < 0.6f)
				{
					Place(TEXT("SM_AirCar"), FTransform(FRotator(0.f, Rng.FRandRange(0.f, 360.f), 0.f), Roof + FVector(0.f, 0.f, 165.f)));
				}
				--Piece.Left;
				Where += FString::Printf(TEXT(" %s(%.0f %.0f %.0f)"), Piece.Name + 3, Roof.X, Roof.Y, Roof.Z);
				bDone = true;
			}
		}
		Turn += bDone;
	}
	UE_LOG(LogTemp, Log, TEXT("HeroVerse: rooftops of %d buildings:%s"), Buildings.Num(), *Where);

	// The plant every roof carries: water tank on the older houses, air conditioning and ducts wherever a level patch is free.
	if (!Mesh(TEXT("SM_St_RooftopAC"))) { return; }
	const double Began = FPlatformTime::Seconds();
	int32 Tanks = 0, Units = 0;
	const auto Set = [&](const TCHAR* Name, const FBox& Building, const FVector2D& Half, float Tall, bool bTop)
	{
		const FVector Size = Building.GetSize();
		const FVector2D Room(Size.X * 0.5f - 180.f - Half.X, Size.Y * 0.5f - 180.f - Half.Y);
		if (Room.X < 0.f || Room.Y < 0.f) { return false; }
		for (int32 Try = 0; Try < 5; ++Try)
		{
			const float Yaw = Rng.RandRange(0, 3) * 90.f;
			const FVector Probe(Building.GetCenter().X + Rng.FRandRange(-Room.X, Room.X), Building.GetCenter().Y + Rng.FRandRange(-Room.Y, Room.Y), Building.Max.Z + 300.f);
			FVector Roof;
			// Square room, so that it does not matter which way it is turned.
			if (!IsFlat(Probe, Half, 0.f, 14.f, Roof) || Roof.Z < Building.Min.Z + 900.f || (bTop && Roof.Z < Building.Max.Z - 700.f)
				|| !IsClear(Roof + FVector(0.f, 0.f, Tall * 0.5f + 30.f), FVector(Half.X + 30.f, Half.Y + 30.f, Tall * 0.5f), FQuat::Identity)) { continue; }
			Place(Name, FTransform(FRotator(0.f, Yaw, 0.f), Roof));
			return true;
		}
		return false;
	};
	for (const int32 Index : Order)
	{
		const FBox& Building = Buildings[Index];
		const FVector Size = Building.GetSize();
		if (Size.Z < 900.f || FMath::Min(Size.X, Size.Y) < 700.f) { continue; }
		if (Size.Z > 1500.f && Size.Z < 6000.f && Rng.FRand() < 0.4f) { Tanks += Set(TEXT("SM_St_RooftopTank"), Building, FVector2D(225.f, 225.f), 900.f, true); }
		const int32 Want = FMath::Clamp(FMath::RoundToInt(Size.X * Size.Y / 750000.f), 1, 7);
		for (int32 i = 0; i < Want; ++i)
		{
			Units += Set(Rng.FRand() < 0.6f ? TEXT("SM_St_RooftopAC") : TEXT("SM_St_RooftopDucts"), Building, FVector2D(260.f, 260.f), 280.f, false);
		}
	}
	UE_LOG(LogTemp, Log, TEXT("HeroVerse: %d tanks and %d units on the roofs in %.2f s"), Tanks, Units, FPlatformTime::Seconds() - Began);
}

void ACityLandmarks::BuildStreets()
{
	// The map's info kiosks already stand on good pavement: group chargers and planters round them.
	int32 Chargers = 0, Planters = 0;
	TArray<FVector> Kiosks;
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
	{
		if (It->ActorHasTag(TEXT("Kiosk"))) { Kiosks.Add(It->GetActorLocation()); }
	}
	for (const FVector& Kiosk : Kiosks)
	{
		FVector Base;
		if (!Below(Kiosk + FVector(170.f, 0.f, 60.f), 600.f, Base)) { continue; }
		int32 Here = 0;
		for (int32 i = 0; i < 12 && Here < 4; ++i)
		{
			const float Angle = i * PI / 6.f;
			const bool bCharger = Here % 2 == 0;
			const FVector Spot = Kiosk + FVector(FMath::Cos(Angle), FMath::Sin(Angle), 0.f) * (bCharger ? 420.f : 560.f);
			const FVector2D Half = bCharger ? FVector2D(70.f, 80.f) : FVector2D(115.f, 115.f);
			const float Yaw = FMath::RadiansToDegrees(Angle) + 180.f;
			FVector Floor;
			if (IsFlat(FVector(Spot.X, Spot.Y, Base.Z + 150.f), Half, Yaw, 6.f, Floor) && FMath::Abs(Floor.Z - Base.Z) < 12.f
				&& IsClear(Floor + FVector(0.f, 0.f, 135.f), FVector(Half.X + 30.f, Half.Y + 30.f, 120.f), FRotator(0.f, Yaw, 0.f).Quaternion()))
			{
				Place(bCharger ? TEXT("SM_Charger") : TEXT("SM_Planter"), FTransform(FRotator(0.f, Yaw, 0.f), Floor));
				++(bCharger ? Chargers : Planters);
				++Here;
			}
		}
	}
	UE_LOG(LogTemp, Log, TEXT("HeroVerse: %d chargers and %d planters round %d kiosks"), Chargers, Planters, Kiosks.Num());
}

void ACityLandmarks::BuildStatue(const FVector& Around)
{
	UCityInfo* City = GetWorld()->GetSubsystem<UCityInfo>();
	FRandomStream Rng(5);
	FVector Best = FVector::ZeroVector;
	float Nearest = UE_BIG_NUMBER;
	for (int32 i = 0; i < 90; ++i)
	{
		const FVector Spot = City->PickGroundPoint(Around, 1500.f, 9000.f, Rng);
		const float Away = FVector::Dist2D(Spot, Around);
		FVector Floor;
		if (Away > 1200.f && Away < Nearest && IsFlat(Spot + FVector(0.f, 0.f, 200.f), FVector2D(430.f, 430.f), 0.f, 22.f, Floor)
			&& IsClear(Floor + FVector(0.f, 0.f, 520.f), FVector(520.f, 520.f, 480.f), FQuat::Identity))
		{
			Nearest = Away;
			Best = Floor;
		}
	}
	if (Nearest > 1e6f)
	{
		UE_LOG(LogTemp, Log, TEXT("HeroVerse: no room for the statue"));
		return;
	}
	const FRotator Facing(0.f, (Around - Best).Rotation().Yaw, 0.f);
	Place(TEXT("SM_Plinth"), FTransform(Facing, Best));

	auto MakeFigure = [this](const TCHAR* Path)
	{
		USkeletalMeshComponent* Part = NewObject<USkeletalMeshComponent>(this);
		Part->SetSkeletalMesh(LoadObject<USkeletalMesh>(nullptr, Path));
		Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Part->SetupAttachment(RootComponent);
		Part->RegisterComponent();
		UMaterialInterface* Bronze = HeroVisuals::MakeSolid(this, FLinearColor(0.3f, 0.17f, 0.07f), 1.f, 0.34f);
		UMaterialInterface* Light = HeroVisuals::MakeGlow(this, FLinearColor(0.16f, 0.7f, 1.f), 9.f);
		const TArray<FName> Slots = Part->GetMaterialSlotNames();
		for (int32 i = 0; i < Part->GetNumMaterials(); ++i)
		{
			Part->SetMaterial(i, Slots.IsValidIndex(i) && Slots[i].ToString().Contains(TEXT("Glow")) ? Light : Bronze);
		}
		return Part;
	};
	Figure = MakeFigure(TEXT("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple.SKM_Manny_Simple"));
	FigureArmor = MakeFigure(TEXT("/Game/Characters/Hero/SKM_Suit_Paragon.SKM_Suit_Paragon"));
	Figure->SetWorldLocationAndRotation(Best + FVector(0.f, 0.f, 248.f), Facing + FRotator(0.f, -90.f, 0.f));
	Figure->SetWorldScale3D(FVector(3.2f));
	FigureArmor->AttachToComponent(Figure, FAttachmentTransformRules::SnapToTargetIncludingScale);
	if (UAnimSequence* Pose = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Characters/Vanguard/Cast_Repulsor.Cast_Repulsor")))
	{
		Figure->PlayAnimation(Pose, false);
		Figure->SetPosition(Pose->GetPlayLength() * 0.45f, false);
		Figure->SetPlayRate(0.f);
	}
	FigureArmor->SetLeaderPoseComponent(Figure);
	UE_LOG(LogTemp, Log, TEXT("HeroVerse: statue at %s facing %.0f"), *Best.ToCompactString(), Facing.Yaw);
}

void ACityLandmarks::BeginPlay()
{
	Super::BeginPlay();
	UCityInfo* CityInfo = GetWorld()->GetSubsystem<UCityInfo>();
	if (!CityInfo || Meshes.Contains(nullptr))
	{
		return;
	}
	const TArray<FBox> Buildings = CityInfo->GetBuildings();
	const FBox City = CityInfo->GetCityBounds();
	if (!City.IsValid)
	{
		return;
	}
	const double Began = FPlatformTime::Seconds();
	const APlayerStart* Start = nullptr;
	for (TActorIterator<APlayerStart> It(GetWorld()); It && !Start; ++It) { Start = *It; }
	const FVector Home = Start ? Start->GetActorLocation() : City.GetCenter();
	const float Street = Start ? Home.Z - 100.f : City.Min.Z;

	StreetLevel = Street;
	// A planned city says itself where its railways run; anywhere else two free lines are looked for, crossing at different levels.
	const ACityBlocks* Blocks = ACityBlocks::Get(GetWorld());
	const bool bPlanned = Blocks && Blocks->Rails.Num() > 1;
	for (int32 i = 0; bPlanned && i + 1 < Blocks->Rails.Num(); i += 2)
	{
		const FVector Way = Blocks->Rails[i + 1] - Blocks->Rails[i];
		BuildLine({ Blocks->Rails[i], Way.GetSafeNormal(), static_cast<float>(Way.Size()), Blocks->RailLegs });
	}
	if (!bPlanned) { FindLines(City, Street); }

	BuildRoofs(Buildings);
	BuildStreets();
	BuildStatue(Home);
	UE_LOG(LogTemp, Log, TEXT("HeroVerse: landmarks built in %.2f s, city %s"), FPlatformTime::Seconds() - Began, *City.ToString());
}

void ACityLandmarks::FindLines(const FBox& City, float Street)
{
	const FLine First = FindLine(City, true, Street + 900.f), Second = FindLine(City, false, Street + 900.f);
	const bool bFirst = First.Length > Second.Length;
	const FLine Low = bFirst ? First : Second;
	if (Low.Length > 9000.f) { BuildLine(Low); }
	// The upper line climbs over whatever hangs across the inner streets.
	FLine High;
	float HighScore = 0.f;
	for (const float Height : { 1750.f, 2300.f, 2900.f })
	{
		for (const bool bAlongX : { true, false })
		{
			const FLine Try = FindLine(City, bAlongX, Street + Height);
			const FVector Off = Try.Start + Try.Dir * Try.Length * 0.5f - City.GetCenter();
			const float Edge = bAlongX ? FMath::Abs(Off.Y) / City.GetExtent().Y : FMath::Abs(Off.X) / City.GetExtent().X;
			const float Score = Try.Length * (1.f - 0.6f * Edge * Edge);
			if (Score > HighScore * 1.1f)
			{
				HighScore = Score;
				High = Try;
			}
		}
	}
	if (High.Length > 9000.f) { BuildLine(High); }
}

void ACityLandmarks::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	Clock += DeltaSeconds;
	for (FTrain& Train : Trains)
	{
		if (Train.Wait > 0.f)
		{
			Train.Wait -= DeltaSeconds;
		}
		else
		{
			// Pull away gently, cruise, and brake so it stops exactly at the platform.
			const float Left = Train.bForward ? Train.To - Train.At : Train.At - Train.From;
			const float Brake = FMath::Sqrt(2.f * 420.f * FMath::Max(Left, 0.f));
			Train.Speed = FMath::Min3(Train.Speed + 380.f * DeltaSeconds, Brake + 12.f, 2600.f);
			Train.At += (Train.bForward ? 1.f : -1.f) * FMath::Min(Train.Speed * DeltaSeconds, Left);
			if (Left < 2.f)
			{
				Train.bForward = !Train.bForward;
				Train.Speed = 0.f;
				Train.Wait = 7.f;
			}
		}
		const FRotator Facing = Train.Line.Dir.Rotation();
		const FVector Middle = Train.Line.Start + Train.Line.Dir * Train.At + FVector(0.f, 0.f, 11.f + 1.2f * FMath::Sin(Clock * 5.f));
		for (int32 i = 0; i < Train.Cars.Num(); ++i)
		{
			Train.Cars[i]->SetWorldLocationAndRotation(Middle + Train.Line.Dir * ((1 - i) * CarLength), i == 2 ? Facing + FRotator(0.f, 180.f, 0.f) : Facing);
		}
	}
	for (FLift& Lift : Lifts) { MoveLift(Lift, DeltaSeconds); }
	for (UStaticMeshComponent* Dish : Dishes)
	{
		Dish->AddWorldRotation(FRotator(0.f, 32.f * DeltaSeconds, 0.f));
	}
}
