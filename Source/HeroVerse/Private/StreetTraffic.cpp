#include "StreetTraffic.h"

#include "Camera/PlayerCameraManager.h"
#include "CivilianCharacter.h"
#include "CombatCharacter.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/OverlapResult.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GroundScar.h"
#include "HAL/IConsoleManager.h"
#include "HeroCinema.h"
#include "HeroCombat.h"
#include "HeroFX.h"
#include "HeroSettings.h"
#include "HeroVisuals.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialParameterCollection.h"
#include "Misc/PackageName.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "PowerEffect.h"
#include "Sound/SoundWave.h"

namespace
{
	// Sizes from SourceArt/City/Cars/cars.json.
	const FCarModel Models[] = {
		//  name            length  width  height   axles          tracks        wheel  mass    health  pace   pull   moving
		{ TEXT("Taxi"),   { 474.f, 186.f, 170.f }, 150.f, -139.f, 79.f, 79.f,   34.5f, 1500.f,  150.f, 1.12f, 230.f, 30 },
		{ TEXT("Sedan"),  { 484.f, 185.f, 145.f }, 147.f, -138.f, 79.f, 79.f,   34.2f, 1450.f,  150.f, 1.00f, 210.f, 22 },
		{ TEXT("SUV"),    { 488.f, 196.f, 176.f }, 153.f, -140.f, 83.f, 83.f,   38.0f, 2100.f,  190.f, 0.98f, 200.f, 17 },
		{ TEXT("Van"),    { 598.f, 205.f, 268.f }, 203.f, -170.f, 86.f, 86.f,   36.0f, 2400.f,  200.f, 0.92f, 160.f,  8 },
		{ TEXT("Pickup"), { 578.f, 204.f, 194.f }, 190.f, -176.f, 86.f, 86.f,   41.0f, 2300.f,  200.f, 1.00f, 190.f,  6 },
		{ TEXT("Bus"),    { 1220.f, 256.f, 322.f }, 338.f, -268.f, 109.f, 109.f, 48.5f, 12000.f, 420.f, 0.80f, 110.f, 3 },
		{ TEXT("Truck"),  { 762.f, 244.f, 338.f }, 274.f, -158.f, 88.f, 103.f,  40.5f, 6500.f,  320.f, 0.85f, 120.f,  4 },
	};
	constexpr int32 ModelCount = UE_ARRAY_COUNT(Models);
	constexpr int32 PlaneModel = 1; // what a wrong index becomes

	// What New York drives: white, black, greys and silver, and now and then a colour. Taxis, buses and trucks have their own.
	struct FPaint { FLinearColor Tone; float Share; };
	const FPaint Paints[] = {
		{ { 0.70f, 0.70f, 0.69f }, 22.f }, { { 0.010f, 0.010f, 0.012f }, 22.f }, { { 0.42f, 0.43f, 0.45f }, 13.f }, { { 0.22f, 0.23f, 0.24f }, 13.f }, { { 0.075f, 0.080f, 0.088f }, 13.f },
		{ { 0.015f, 0.035f, 0.10f }, 6.f }, { { 0.17f, 0.010f, 0.012f }, 4.f }, { { 0.04f, 0.09f, 0.16f }, 3.f }, { { 0.025f, 0.045f, 0.035f }, 2.f }, { { 0.21f, 0.18f, 0.14f }, 2.f } };
	const FLinearColor TaxiYellow(0.82f, 0.40f, 0.012f);

	constexpr float LaneInner = 160.f, LaneOuter = 480.f;
	constexpr float WalkFrom = 60.f, WalkTo = 400.f;           // outside the kerb
	constexpr float StopBack = 520.f;                          // stop line, outside the kerb of the road it crosses: beyond the zebra
	constexpr float Radius = 18000.f;                          // cars live this close to the player
	constexpr float Limit = 1230.f;                            // 44 km/h
	constexpr float Green = 17.f, Amber = 3.f, AllRed = 1.6f;
	constexpr float CrossTime = 11.f;                          // what a crossing takes on foot
	constexpr float Phase = Green + Amber + AllRed, Cycle = 2.f * Phase;
	constexpr int32 WildMost = 14, SolidCount = 16, BeamCount = 8;
	constexpr float BeamPower = 17.f;                          // candela of a pair of headlights: a street lamp has 27 in this city
	const FVector2D ArmWay[4] = { { 1., 0. }, { 0., 1. }, { -1., 0. }, { 0., -1. } };

	FVector2D RightOf(const FVector2D& Way) { return FVector2D(-Way.Y, Way.X); }
	uint8 ArmOf(const FVector2D& Way) { return FMath::Abs(Way.X) > 0.5 ? (Way.X > 0. ? 0 : 2) : (Way.Y > 0. ? 1 : 3); }

	/** The intelligent driver model: how hard to press which pedal, given the car in front. */
	float Drives(float V, float Want, float Pull, float Gap, float LeadV)
	{
		const float Free = V <= Want ? 1.f - FMath::Pow(V / FMath::Max(Want, 1.f), 4.f) : -1.5f * (V / FMath::Max(Want, 1.f) - 1.f) * 2.f;
		const float Room = 210.f + FMath::Max(0.f, V * 1.05f + V * (V - LeadV) / (2.f * FMath::Sqrt(Pull * 240.f)));
		return Pull * (Free - FMath::Square(Room / FMath::Max(Gap, 15.f)));
	}

	/** A damped spring towards To. */
	void Spring(float& X, float& Speed, float To, float Rate, float Damping, float Dt)
	{
		Speed += ((To - X) * Rate * Rate - 2.f * Damping * Rate * Speed) * Dt;
		X += Speed * Dt;
	}

	FLinearColor AnyPaint(FRandomStream& Rng)
	{
		float Pick = Rng.FRand() * 100.f;
		for (const FPaint& One : Paints) { if ((Pick -= One.Share) <= 0.f) { return One.Tone; } }
		return Paints[0].Tone;
	}

	FLinearColor PaintFor(int32 Model, FRandomStream& Rng)
	{
		switch (Model)
		{
		case 0: return TaxiYellow;
		case 3: return Rng.FRand() < 0.6f ? FLinearColor(0.66f, 0.67f, 0.68f) : AnyPaint(Rng);
		case 5: return FLinearColor(0.55f, 0.58f, 0.62f);
		case 6: return Rng.FRand() < 0.5f ? FLinearColor(0.68f, 0.68f, 0.66f) : Rng.FRand() < 0.5f ? FLinearColor(0.02f, 0.07f, 0.2f) : FLinearColor(0.18f, 0.02f, 0.015f);
		default: return AnyPaint(Rng);
		}
	}

	template <class T>
	T* LoadIfThere(const FString& Path)
	{
		return FPackageName::DoesPackageExist(Path) ? LoadObject<T>(nullptr, *Path) : nullptr;
	}
}

// ---------------------------------------------------------------------------
// The city

int32 FSidewalk::ClearFile(float Along, int32 Wanted, float Until) const
{
	if (Clear.IsEmpty()) { return Wanted; }
	const auto At = [this](float X) { return FMath::Clamp(FMath::RoundToInt(X / Step), 0, Clear.Num() - 1); };
	uint8 Mask = Clear[At(Along)];
	if (Until >= 0.f)
	{
		// All the way there, or as far as somebody gets through.
		const int32 End = At(Until), Way = End < At(Along) ? -1 : 1;
		for (int32 i = At(Along); i != End; i += Way)
		{
			if (!(Mask & Clear[i + Way])) { break; }
			Mask &= Clear[i + Way];
		}
	}
	for (int32 Off = 0; Off < Files; ++Off)
	{
		if (Wanted + Off < Files && (Mask & (1 << (Wanted + Off)))) { return Wanted + Off; }
		if (Wanted - Off >= 0 && (Mask & (1 << (Wanted - Off)))) { return Wanted - Off; }
	}
	return INDEX_NONE;
}

float FSidewalk::HeightAt(float Along) const
{
	if (Height.IsEmpty()) { return 0.f; }
	const float X = FMath::Clamp(Along / Step, 0.f, float(Height.Num() - 1));
	const int32 I = FMath::Min(FMath::FloorToInt(X), Height.Num() - 1), J = FMath::Min(I + 1, Height.Num() - 1);
	return FMath::Lerp(Height[I], Height[J], X - I);
}

AStreetTraffic::AStreetTraffic()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PrePhysics;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent->SetMobility(EComponentMobility::Movable);
	Tags.Add(TEXT("StreetTraffic"));
}

AStreetTraffic* AStreetTraffic::Get(const UWorld* World)
{
	static TWeakObjectPtr<AStreetTraffic> Known;
	if (!World) { return nullptr; }
	if (Known.IsValid() && Known->GetWorld() == World) { return Known.Get(); }
	TActorIterator<AStreetTraffic> It(World);
	Known = It ? *It : nullptr;
	return Known.Get();
}

const FCarModel& AStreetTraffic::Table(int32 Model) { return Models[Model >= 0 && Model < ModelCount ? Model : PlaneModel]; }
int32 AStreetTraffic::TableNum() { return ModelCount; }

FVector AStreetTraffic::Hub(int32 Model, int32 Wheel)
{
	const FCarModel& M = Table(Model);
	const float Out = Wheel < 2 ? M.TrackFront : M.TrackRear;
	return FVector(Wheel < 2 ? M.AxleFront : M.AxleRear, Wheel & 1 ? Out : -Out, M.WheelRadius);
}

void AStreetTraffic::SetGrid(const TArray<float>& InAvenueX, const TArray<float>& InStreetY, float InHalfWidth)
{
	Modify();
	AvenueX = InAvenueX;
	StreetY = InStreetY;
	AvenueX.Sort();
	StreetY.Sort();
	HalfWidth = InHalfWidth;
	Closed.Reset();
	bStale = true;
}

void AStreetTraffic::CloseSegment(bool bAvenue, float Centre, float From, float To, bool bWalkable)
{
	Modify();
	FRoadGap& Shut = Closed.AddDefaulted_GetRef();
	Shut.bAvenue = bAvenue;
	Shut.Centre = Centre;
	Shut.From = FMath::Min(From, To);
	Shut.To = FMath::Max(From, To);
	Shut.bWalkable = bWalkable;
	bStale = true;
}

void AStreetTraffic::AddParked(const FTransform& Where, int32 Model, FLinearColor Paint)
{
	Modify();
	FParkedCar& One = Parked.AddDefaulted_GetRef();
	One.Where = Where;
	One.Model = FMath::Clamp(Model, 0, ModelCount - 1);
	One.Paint = Paint;
	if (HasActorBegunPlay()) { bFill = true; BuildMeshes(); }
}

void AStreetTraffic::ClearParked()
{
	Modify();
	Parked.Reset();
	if (HasActorBegunPlay()) { BuildMeshes(); }
}

void AStreetTraffic::AddFootpath(FVector A, FVector B, float PathHalfWidth)
{
	Modify();
	FFootpath& Path = Footpaths.AddDefaulted_GetRef();
	Path.A = A;
	Path.B = B;
	Path.HalfWidth = PathHalfWidth;
	bStale = true;
}

const FRoadGap* AStreetTraffic::Gap(bool bAvenue, float Centre, float From, float To) const
{
	// A stretch between two junctions is shut as soon as a closure reaches into it.
	for (const FRoadGap& Shut : Closed)
	{
		if (Shut.bAvenue == bAvenue && FMath::Abs(Shut.Centre - Centre) < HalfWidth && Shut.To > From + HalfWidth + 200.f && Shut.From < To - HalfWidth - 200.f) { return &Shut; }
	}
	return nullptr;
}

int32 AStreetTraffic::ParkAlong(float Fill, int32 Seed)
{
	Modify();
	FRandomStream Dice(Seed);
	static const int32 Usual[] = { 1, 1, 1, 1, 2, 2, 2, 2, 0, 3, 4, 4 };
	int32 Count = 0;
	const auto Kerb = [&](const FVector2D& A, const FVector2D& B)
	{
		// One kerb: cars on the right of the way they face, bumper to bumper with the odd hydrant or driveway between.
		const FVector2D Way = (B - A).GetSafeNormal(), Side = RightOf(Way);
		const float Length = FVector2D::Distance(A, B), Room = HalfWidth + StopBack + 620.f;
		for (float S = Room + Dice.FRandRange(0.f, 300.f); S < Length - Room; )
		{
			const int32 Model = Usual[Dice.RandRange(0, UE_ARRAY_COUNT(Usual) - 1)];
			const float Long = Table(Model).Size.X;
			if (S + Long > Length - Room) { break; }
			if (Dice.FRand() < Fill)
			{
				const FVector2D At = A + Way * (S + Long * 0.5f) + Side * (HalfWidth - 18.f - Table(Model).Size.Y * 0.5f - Dice.FRandRange(0.f, 22.f));
				FParkedCar& One = Parked.AddDefaulted_GetRef();
				One.Where = FTransform(FRotator(0.f, FMath::RadiansToDegrees(FMath::Atan2(Way.Y, Way.X)) + Dice.FRandRange(-1.3f, 1.3f), 0.f), FVector(At, RoadZ - Camber * 0.76f));
				One.Model = Model;
				One.Paint = PaintFor(Model, Dice);
				++Count;
			}
			S += Long + Dice.FRandRange(70.f, 190.f);
			if (Dice.FRand() < 0.07f) { S += Dice.FRandRange(500.f, 1100.f); }
		}
	};
	for (const float X : AvenueX)
	{
		for (int32 j = 0; j + 1 < StreetY.Num(); ++j)
		{
			if (Gap(true, X, StreetY[j], StreetY[j + 1])) { continue; }
			Kerb(FVector2D(X, StreetY[j]), FVector2D(X, StreetY[j + 1]));
			Kerb(FVector2D(X, StreetY[j + 1]), FVector2D(X, StreetY[j]));
		}
	}
	for (const float Y : StreetY)
	{
		for (int32 i = 0; i + 1 < AvenueX.Num(); ++i)
		{
			if (Gap(false, Y, AvenueX[i], AvenueX[i + 1])) { continue; }
			Kerb(FVector2D(AvenueX[i], Y), FVector2D(AvenueX[i + 1], Y));
			Kerb(FVector2D(AvenueX[i + 1], Y), FVector2D(AvenueX[i], Y));
		}
	}
	if (HasActorBegunPlay()) { BuildMeshes(); }
	return Count;
}

void AStreetTraffic::BeginPlay()
{
	Super::BeginPlay();
	Rng.Initialize(20);
	HornClip = LoadIfThere<USoundWave>(TEXT("/Game/Audio/Horn"));
	for (int32 i = 0; i < SolidCount; ++i)
	{
		UBoxComponent* Box = NewObject<UBoxComponent>(this);
		Box->SetupAttachment(RootComponent);
		Box->SetUsingAbsoluteLocation(true);
		Box->SetUsingAbsoluteRotation(true);
		Box->SetCollisionProfileName(TEXT("BlockAllDynamic"));
		Box->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
		Box->SetGenerateOverlapEvents(false);
		Box->SetCanEverAffectNavigation(false);
		Box->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Box->RegisterComponent();
		Boxes.Add(Box);
		Solids.AddDefaulted_GetRef().Box = Box;
	}
	bStale = true; // the first tick builds it: by then everything else stands in the streets
}

bool AStreetTraffic::HasRoad(const FVector2D& A, const FVector2D& B) const
{
	// Parts of the grid may be planned but not built.
	int32 Firm = 0;
	for (int32 i = 1; i <= 5; ++i)
	{
		const FVector2D P = FMath::Lerp(A, B, i / 6.) + RightOf((B - A).GetSafeNormal()) * 320.;
		FHitResult Hit;
		Firm += GetWorld()->LineTraceSingleByChannel(Hit, FVector(P, RoadZ + 190.f), FVector(P, RoadZ - 160.f), ECC_WorldStatic, FCollisionQueryParams(SCENE_QUERY_STAT(TrafficRoad), false, this));
	}
	return Firm >= 3;
}

void AStreetTraffic::Rebuild()
{
	Tracks.Reset();
	Nodes.Reset();
	Walks.Reset();
	Corners.Reset();
	const double Began = FPlatformTime::Seconds();
	for (FSolid& Solid : Solids) { Solid.Car = INDEX_NONE; Solid.Box->SetCollisionEnabled(ECollisionEnabled::NoCollision); }
	BuildTracks();
	BuildWalks();
	BuildSignals();
	Survey();
	Tail.Init(INDEX_NONE, Tracks.Num());
	Boxed.SetNum(Nodes.Num());
	SurveyRoads();
	for (FCar& Car : Cars) { Car.bLive = false; }
	BuildMeshes();
	bFill = true;
	bStale = false;
	NextNear = 0.f;
	UE_LOG(LogTemp, Log, TEXT("HeroVerse: traffic, %d junctions, %d lanes, %d pavements, %d parked, built in %.0f ms"), GridNodes, Lanes.Num(), Walks.Num(), Parked.Num(), (FPlatformTime::Seconds() - Began) * 1000.);
}

void AStreetTraffic::BuildTracks()
{
	const int32 NX = AvenueX.Num(), NY = StreetY.Num();
	const float Stop = HalfWidth + StopBack;
	Lanes.Reset();
	for (int32 i = 0; i < NX; ++i)
	{
		for (int32 j = 0; j < NY; ++j)
		{
			FNode& Node = Nodes.AddDefaulted_GetRef();
			Node.At = FVector2D(AvenueX[i], StreetY[j]);
			// Neighbouring junctions run a few seconds apart, so the lights ripple down an avenue.
			Node.Offset = FMath::Fmod(j * 9.f + i * 14.f, Cycle);
		}
	}
	GridNodes = Nodes.Num();
	TArray<int32> Exit;
	Exit.Init(INDEX_NONE, (GridNodes + 2 * (NX + NY)) * 8); // lane leaving node by arm and place
	const auto Link = [&](int32 A, int32 B)
	{
		const FVector2D Way = (Nodes[B].At - Nodes[A].At).GetSafeNormal();
		const float Length = FVector2D::Distance(Nodes[A].At, Nodes[B].At) - 2.f * Stop;
		if (Length < 800.f) { return; }
		for (int32 Turn = 0; Turn < 2; ++Turn)
		{
			const int32 From = Turn ? B : A, To = Turn ? A : B;
			const FVector2D D = Turn ? -Way : Way;
			++Nodes[To].Arms;
			Nodes[To].Arm[ArmOf(-D)] = true;
			for (int32 k = 0; k < 2; ++k)
			{
				const int32 Index = Tracks.AddDefaulted();
				FTrack& Lane = Tracks[Index];
				Lane.From = Nodes[From].At + D * Stop + RightOf(D) * (k ? LaneOuter : LaneInner);
				Lane.Dir = Lane.Out = D;
				Lane.Length = Lane.Lead = Length;
				Lane.Node = To;
				Lane.Axis = FMath::Abs(D.X) > 0.5 ? 0 : 1;
				Lane.Beside = k ? Index - 1 : Index + 1;
				Nodes[To].In.Add(Index);
				Exit[From * 8 + ArmOf(D) * 2 + k] = Index;
				Lanes.Add(Index);
			}
		}
	};
	for (int32 i = 0; i < NX; ++i)
	{
		for (int32 j = 0; j < NY; ++j)
		{
			const int32 Here = i * NY + j;
			if (i + 1 < NX && !Gap(false, StreetY[j], AvenueX[i], AvenueX[i + 1]) && HasRoad(Nodes[Here].At, Nodes[Here + NY].At)) { Link(Here, Here + NY); }
			if (j + 1 < NY && !Gap(true, AvenueX[i], StreetY[j], StreetY[j + 1]) && HasRoad(Nodes[Here].At, Nodes[Here + 1].At)) { Link(Here, Here + 1); }
		}
	}
	// The roads go on out of town.
	const auto Leave = [&](int32 From, const FVector2D& Way)
	{
		const FVector2D End = Nodes[From].At + Way * Beyond;
		if (Beyond < 6000.f || !HasRoad(Nodes[From].At, End)) { return; }
		Nodes.AddDefaulted_GetRef().At = End;
		Link(From, Nodes.Num() - 1);
	};
	for (int32 i = 0; i < NX && NY; ++i) { Leave(i * NY, FVector2D(0., -1.)); Leave(i * NY + NY - 1, FVector2D(0., 1.)); }
	for (int32 j = 0; j < NY && NX; ++j) { Leave(j, FVector2D(-1., 0.)); Leave((NX - 1) * NY + j, FVector2D(1., 0.)); }
	// The ways across each junction: outside lane straight or right, inside lane straight or left, whatever is left if neither exists.
	const TArray<int32> Ways = Lanes;
	for (const int32 From : Ways)
	{
		const int32 Node = Tracks[From].Node, k = Tracks[From].Beside < From ? 1 : 0;
		const FVector2D D = Tracks[From].Dir, End = Tracks[From].From + D * Tracks[From].Length;
		const auto Cross = [&](int32 Turn)
		{
			const FVector2D Out = Turn == 0 ? D : Turn > 0 ? RightOf(D) : -RightOf(D);
			const int32 To = Exit[Node * 8 + ArmOf(Out) * 2 + k];
			if (To == INDEX_NONE) { return false; }
			FTrack Path;
			Path.From = End;
			Path.Dir = D;
			Path.Out = Out;
			Path.Node = Node;
			Path.Turn = Turn;
			Path.Axis = Tracks[From].Axis;
			Path.bLane = false;
			Path.Next.Add(To);
			if (Turn == 0) { Path.Length = Path.Lead = 2.f * Stop; }
			else
			{
				const float Reach = Stop - Turn * (k ? LaneOuter : LaneInner);
				Path.Radius = Turn > 0 ? (k ? 740.f : 900.f) : (k ? 1350.f : 1050.f);
				Path.Lead = Reach - Path.Radius;
				Path.Length = 2.f * Path.Lead + UE_HALF_PI * Path.Radius;
			}
			Tracks[From].Next.Add(Tracks.Add(Path));
			return true;
		};
		const bool bStraight = Cross(0), bUsual = Cross(k ? 1 : -1);
		if (!bStraight && !bUsual) { Cross(k ? -1 : 1); }
	}
}

int32 AStreetTraffic::AddWalk(int32 CornerA, int32 CornerB, float Half, int32 Node, int8 Across)
{
	FSidewalk Walk;
	Walk.A = Corners[CornerA].At;
	Walk.B = Corners[CornerB].At;
	Walk.CornerA = CornerA;
	Walk.CornerB = CornerB;
	Walk.Half = Half;
	Walk.Node = Node;
	Walk.Across = Across;
	return Walks.Add(Walk);
}

int32 AStreetTraffic::Join(const FVector2D& At)
{
	for (int32 i = 0; i < Corners.Num(); ++i)
	{
		if (FVector2D::DistSquared(Corners[i].At, At) < FMath::Square(300.)) { return i; }
	}
	const int32 Corner = Corners.AddDefaulted();
	Corners[Corner].At = At;
	for (int32 i = 0, Num = Walks.Num(); i < Num; ++i)
	{
		const FVector2D Way = Walks[i].Way();
		const float Along = (At - Walks[i].A) | Way;
		if (Along < 150.f || Along > Walks[i].Length() - 150.f || FMath::Abs((At - Walks[i].A) | RightOf(Way)) > Walks[i].Half + 180.f) { continue; }
		Corners[Corner].At = Walks[i].A + Way * Along;
		const int32 End = Walks[i].CornerB;
		Walks[i].CornerB = Corner;
		Walks[i].B = Corners[Corner].At;
		AddWalk(Corner, End, Walks[i].Half, Walks[i].Node, Walks[i].Across);
		break;
	}
	return Corner;
}

void AStreetTraffic::BuildWalks()
{
	const int32 NX = AvenueX.Num(), NY = StreetY.Num();
	const float Out = HalfWidth + (WalkFrom + WalkTo) * 0.5f, Half = (WalkTo - WalkFrom) * 0.5f;
	// Four corners to a junction, going round: +X+Y, -X+Y, -X-Y, +X-Y.
	for (int32 n = 0; n < GridNodes; ++n)
	{
		const FNode& Node = Nodes[n];
		for (int32 q = 0; q < 4; ++q) { Corners.AddDefaulted_GetRef().At = Node.At + FVector2D(q == 0 || q == 3 ? Out : -Out, q < 2 ? Out : -Out); }
	}
	TArray<FFootpath> Strip; // a street without cars is for walking on
	const auto Beside = [&](int32 A, int32 B, bool bAvenue, const FRoadGap* Shut)
	{
		if ((Shut && !Shut->bWalkable) || !HasRoad(Nodes[A].At, Nodes[B].At)) { return; }
		if (bAvenue) { AddWalk(A * 4 + 0, B * 4 + 3, Half); AddWalk(A * 4 + 1, B * 4 + 2, Half); }
		else { AddWalk(A * 4 + 0, B * 4 + 1, Half); AddWalk(A * 4 + 3, B * 4 + 2, Half); }
		if (Shut)
		{
			const FVector2D Way = (Nodes[B].At - Nodes[A].At).GetSafeNormal();
			for (const float Side : { -430.f, 430.f })
			{
				FFootpath& Path = Strip.AddDefaulted_GetRef();
				Path.A = FVector(Nodes[A].At + Way * Out + RightOf(Way) * Side, 0.);
				Path.B = FVector(Nodes[B].At - Way * Out + RightOf(Way) * Side, 0.);
				Path.HalfWidth = 330.f;
			}
		}
	};
	for (int32 i = 0; i < NX; ++i)
	{
		for (int32 j = 0; j < NY; ++j)
		{
			const int32 Here = i * NY + j;
			if (i + 1 < NX) { Beside(Here, Here + NY, false, Gap(false, StreetY[j], AvenueX[i], AvenueX[i + 1])); }
			if (j + 1 < NY) { Beside(Here, Here + 1, true, Gap(true, AvenueX[i], StreetY[j], StreetY[j + 1])); }
		}
	}
	for (int32 n = 0; n < GridNodes; ++n)
	{
		// Over the arm to +X from corner 0 to 3, over +Y from 0 to 1, over -X from 1 to 2, over -Y from 3 to 2.
		static const int32 Ends[4][2] = { { 0, 3 }, { 0, 1 }, { 1, 2 }, { 3, 2 } };
		for (int32 a = 0; a < 4; ++a)
		{
			const bool bCars = Nodes[n].Arm[a];
			AddWalk(n * 4 + Ends[a][0], n * 4 + Ends[a][1], 130.f, bCars ? n : INDEX_NONE, bCars ? a & 1 : -1);
		}
	}
	Strip.Append(Footpaths);
	for (const FFootpath& Path : Strip)
	{
		const int32 A = Join(FVector2D(Path.A)), B = Join(FVector2D(Path.B));
		if (A != B) { AddWalk(A, B, Path.HalfWidth); }
	}
}

void AStreetTraffic::Survey()
{
	// Lamp posts, benches, planters and walls are found once, so nobody has to feel their way along later.
	const UWorld* World = GetWorld();
	// Our own signal posts count (the car boxes are switched off by now); people do not, they will have moved on.
	const FCollisionQueryParams Query(SCENE_QUERY_STAT(TrafficSurvey), false);
	FCollisionResponseParams Lasting;
	Lasting.CollisionResponse.SetResponse(ECC_Pawn, ECR_Ignore);
	const FCollisionShape Person = FCollisionShape::MakeCapsule(30.f, 72.f);
	for (int32 i = Walks.Num() - 1; i >= 0; --i)
	{
		FSidewalk& Walk = Walks[i];
		const float Length = Walk.Length();
		const FVector2D Way = Walk.Way(), Side = RightOf(Way);
		Walk.Step = Walk.Across >= 0 ? 130.f : 200.f;
		const int32 Count = FMath::Max(2, FMath::CeilToInt(Length / Walk.Step) + 1);
		Walk.Step = Length / (Count - 1);
		Walk.Clear.SetNumZeroed(Count);
		Walk.Height.SetNumZeroed(Count);
		int32 Good = 0;
		const FQuat Along(FVector::UpVector, FMath::Atan2(Way.Y, Way.X));
		const FCollisionShape All = FCollisionShape::MakeBox(FVector(Walk.Step * 0.5f + 34.f, Walk.Half + 34.f, 70.f));
		for (int32 k = 0; k < Count; ++k)
		{
			// Mostly there is nothing at all over the whole width.
			const bool bBare = !World->OverlapBlockingTestByChannel(FVector(Walk.A + Way * (k * Walk.Step), PavementZ + 108.f), Along, ECC_Pawn, All, Query, Lasting);
			float Sum = 0.f;
			int32 Num = 0;
			for (int32 f = 0; f < FSidewalk::Files; ++f)
			{
				const FVector2D P = Walk.A + Way * (k * Walk.Step) + Side * Walk.FileAt(f);
				FHitResult Hit;
				if (!World->LineTraceSingleByChannel(Hit, FVector(P, RoadZ + 170.f), FVector(P, RoadZ - 160.f), ECC_WorldStatic, Query, Lasting) || Hit.bStartPenetrating
					|| FMath::Abs(Hit.ImpactPoint.Z - RoadZ) > 95.f || Hit.ImpactNormal.Z < 0.8f) { continue; }
				// From half way to the last place to half way to the next, or a parking meter would hide in between.
				const FVector Mid = Hit.ImpactPoint + FVector(0.f, 0.f, 112.f), Half(Way * (Walk.Step * 0.5f), 0.f);
				if (!bBare && World->SweepTestByChannel(Mid - Half, Mid + Half, FQuat::Identity, ECC_Pawn, Person, Query, Lasting)) { continue; }
				Walk.Clear[k] |= 1 << f;
				Sum += Hit.ImpactPoint.Z;
				++Num;
			}
			Walk.Height[k] = Num ? Sum / Num : k ? Walk.Height[k - 1] : PavementZ;
			Good += Num > 0;
		}
		if (Good < Count * 0.6f) { Walk.Half = 0.f; } // not built yet, or built over
	}
	for (int32 i = 0; i < Walks.Num(); ++i)
	{
		if (Walks[i].Half <= 0.f) { continue; }
		Corners[Walks[i].CornerA].Walks.Add(i);
		Corners[Walks[i].CornerB].Walks.Add(i);
	}
}

void AStreetTraffic::SurveyRoads()
{
	const UWorld* World = GetWorld();
	FCollisionObjectQueryParams Types(ECC_WorldStatic);
	Types.AddObjectTypesToQuery(ECC_WorldDynamic);
	const FCollisionQueryParams Query(SCENE_QUERY_STAT(TrafficSurvey), false, this);
	const FCollisionShape Car = FCollisionShape::MakeBox(FVector(130.f, 104.f, 60.f));
	TArray<FOverlapResult> Found;
	const auto Stands = [&](const FTrack& Track, float S)
	{
		FVector2D P, Way;
		Follow(Track, S, P, Way);
		const FVector At(P, RoadZ + 110.f);
		const FQuat Turn(FVector::UpVector, FMath::Atan2(Way.Y, Way.X));
		if (!World->OverlapAnyTestByObjectType(At, Turn, Types, Car, Query)) { return false; }
		Found.Reset(); // the engine adds to what is there
		World->OverlapMultiByObjectType(Found, At, Turn, Types, Car, Query);
		for (const FOverlapResult& One : Found)
		{
			// What stops people and wheels alike: the unseen wall round the city only holds the hero.
			if (One.Component.IsValid() && One.Component->GetCollisionResponseToChannel(ECC_Pawn) == ECR_Block && One.Component->GetCollisionResponseToChannel(ECC_Vehicle) == ECR_Block) { return true; }
		}
		return false;
	};
	int32 Pillars = 0, Shut = 0;
	for (const int32 Lane : Lanes)
	{
		FTrack& Track = Tracks[Lane];
		const int32 Count = FMath::Max(1, FMath::CeilToInt(Track.Length / 240.f));
		for (int32 i = 0; i <= Count; ++i)
		{
			const float S = Track.Length * i / Count;
			if (!Stands(Track, S)) { continue; }
			if (Track.Blocked.Num() && Track.Blocked.Last().Y > S - 300.f) { Track.Blocked.Last().Y = S + 130.f; }
			else { Track.Blocked.Add(FVector2f(S - 130.f, S + 130.f)); ++Pillars; }
		}
	}
	for (const int32 Lane : Lanes)
	{
		for (const FVector2f& Mine : Tracks[Lane].Blocked)
		{
			for (const FVector2f& Theirs : Tracks[Tracks[Lane].Beside].Blocked) { Tracks[Lane].bShut |= Mine.X < Theirs.Y + 1500.f && Theirs.X < Mine.Y + 1500.f; }
		}
		Shut += Tracks[Lane].bShut;
	}
	// No turning into a wall, nor into a road that is closed further on, as long as there is another way.
	for (bool bFirst = true, bAgain = true; bAgain; bFirst = false)
	{
		bAgain = false;
		for (const int32 Lane : Lanes)
		{
			FTrack& Track = Tracks[Lane];
			if (Track.Next.IsEmpty()) { continue; }
			TArray<int32, TInlineAllocator<3>> Good;
			for (const int32 Way : Track.Next)
			{
				const FTrack& Out = Tracks[Tracks[Way].Next[0]];
				bool bFree = !Out.bShut && NextBlock(Out, 0.f) > 2600.f; // room to see it and move over
				for (float S = 0.f; bFirst && S <= Tracks[Way].Length && bFree; S += 220.f) { bFree = !Stands(Tracks[Way], S); }
				if (bFree) { Good.Add(Way); }
			}
			Track.Next = Good;
			if (Good.Num()) { continue; }
			// Nothing left to turn into: the lane ends at a wall, and whoever drives there moves over in good time.
			FTrack& Beside = Tracks[Track.Beside];
			Track.bShut |= Beside.Blocked.Num() && Beside.Blocked.Last().Y > Beside.Length - 1700.f;
			Beside.bShut |= Track.bShut;
			Track.Blocked.Add(FVector2f(Track.Length - 130.f, Track.Length + 130.f));
			bAgain = true;
		}
	}
	// Buses and trucks sweep out too far to turn beside other cars: they stay on roads that lead straight out of town.
	for (bool bAgain = true; bAgain; )
	{
		bAgain = false;
		for (const int32 Lane : Lanes)
		{
			FTrack& Track = Tracks[Lane];
			if (!Track.bThrough || Nodes[Track.Node].Arms < 2) { continue; }
			const int32* Way = Track.Next.FindByPredicate([this](int32 One) { return Tracks[One].Turn == 0; });
			if (!Way || !Tracks[Tracks[*Way].Next[0]].bThrough) { Track.bThrough = false; bAgain = true; }
		}
	}
	if (Pillars) { UE_LOG(LogTemp, Log, TEXT("HeroVerse: traffic, %d places built over in the lanes, %d lanes shut"), Pillars, Shut); }
}

UStaticMesh* AStreetTraffic::BodyMesh(int32 Model) const { return BodyMeshes.IsValidIndex(Model) ? BodyMeshes[Model] : nullptr; }
UStaticMesh* AStreetTraffic::WheelMesh(int32 Model) const { return WheelMeshes.IsValidIndex(Model) ? WheelMeshes[Model] : nullptr; }
bool AStreetTraffic::IsStandIn(int32 Model) const { return !BodyMesh(Model) || !BodyMesh(Model)->GetName().StartsWith(TEXT("SM_Car_")); }

void AStreetTraffic::BuildMeshes()
{
	const auto Batch = [this](UStaticMesh* Mesh, bool bShadow)
	{
		UInstancedStaticMeshComponent* Part = NewObject<UInstancedStaticMeshComponent>(this);
		Part->SetStaticMesh(Mesh);
		Part->SetMobility(EComponentMobility::Movable);
		Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Part->SetGenerateOverlapEvents(false);
		Part->SetCanEverAffectNavigation(false);
		Part->SetCastShadow(bShadow);
		Part->bAffectDistanceFieldLighting = false;
		Part->bAffectDynamicIndirectLighting = false;
		Part->SetReceivesDecals(false); // cracks and scorch marks belong to the road below
		Part->SetNumCustomDataFloats(4);
		Part->SetupAttachment(RootComponent);
		return Part;
	};
	if (BodyMeshes.IsEmpty())
	{
		for (int32 m = 0; m < ModelCount; ++m)
		{
			UStaticMesh* Body = LoadIfThere<UStaticMesh>(FString::Printf(TEXT("/Game/City/Cars/SM_Car_%s"), Models[m].Name));
			UStaticMesh* Wheel = Body ? LoadIfThere<UStaticMesh>(FString::Printf(TEXT("/Game/City/Cars/SM_Car_Wheel_%s"), Models[m].Name)) : nullptr;
			if (!Body)
			{
				Body = LoadIfThere<UStaticMesh>(TEXT("/Game/City/Vehicles/SM_AirCar"));
				UE_LOG(LogTemp, Log, TEXT("HeroVerse: no model for %s yet, the air car stands in"), Models[m].Name);
			}
			BodyMeshes.Add(Body ? Body : HeroVisuals::Cube());
			WheelMeshes.Add(Wheel);
		}
		Members.SetNum(ModelCount);
		for (int32 m = 0; m < ModelCount; ++m)
		{
			UInstancedStaticMeshComponent* Body = Batch(BodyMeshes[m], true);
			Body->SetHasPerInstancePrevTransforms(true);
			if (IsStandIn(m))
			{
				for (int32 s = 0; s < Body->GetNumMaterials(); ++s) { Body->SetMaterial(s, HeroVisuals::MakeSolid(this, m == 0 ? TaxiYellow : Paints[m % UE_ARRAY_COUNT(Paints)].Tone, 0.4f, 0.3f)); }
			}
			Moving.Add(Body);
			UInstancedStaticMeshComponent* Rims = Batch(WheelMeshes[m], false);
			Rims->SetHasPerInstancePrevTransforms(true);
			MovingWheels.Add(Rims);
			for (int32 k = 0; k < Models[m].Moving; ++k)
			{
				FCar Car;
				Car.Model = m;
				Car.Slot = k;
				Members[m].Add(Cars.Add(Car));
				Body->AddInstance(FTransform(FQuat::Identity, FVector(0., 0., -500.), FVector(0.001)));
				for (int32 w = 0; w < 4 && Rims->GetStaticMesh(); ++w) { Rims->AddInstance(FTransform(FQuat::Identity, FVector(0., 0., -500.), FVector(0.001))); }
			}
			Body->RegisterComponent();
			if (Rims->GetStaticMesh()) { Rims->RegisterComponent(); }
		}
	}

	if (!Glow)
	{
		CityParams = LoadIfThere<UMaterialParameterCollection>(TEXT("/Game/City/MPC_City"));
		UMaterialInterface* Light = LoadIfThere<UMaterialInterface>(TEXT("/Game/City/Cars/M_CarGlow"));
		if (Light && Cars.Num())
		{
			Glow = Batch(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane")), false);
			Glow->SetMaterial(0, Light);
			Glow->SetNumCustomDataFloats(2);
			for (int32 i = 0; i < Cars.Num() * 2; ++i)
			{
				Glow->AddInstance(FTransform(FQuat::Identity, FVector(0., 0., -500.), FVector(0.001)));
				Glow->SetCustomDataValue(i, 0, float(i & 1));
				Glow->SetCustomDataValue(i, 1, i & 1 ? 0.f : 1.f);
			}
			Glow->SetVisibility(false);
			Glow->RegisterComponent();
			for (int32 b = 0; b < BeamCount; ++b)
			{
				USpotLightComponent* Beam = NewObject<USpotLightComponent>(this);
				Beam->SetupAttachment(RootComponent);
				Beam->SetMobility(EComponentMobility::Movable);
				Beam->SetUsingAbsoluteLocation(true);
				Beam->SetUsingAbsoluteRotation(true);
				Beam->SetCastShadows(false);
				Beam->SetIntensityUnits(ELightUnits::Candelas);
				Beam->SetInnerConeAngle(13.f);
				Beam->SetOuterConeAngle(34.f);
				Beam->SetAttenuationRadius(2200.f);
				Beam->SetSourceRadius(9.f);
				Beam->SetLightColor(FLinearColor(0.90f, 0.95f, 1.f));
				Beam->SetVisibility(false);
				Beam->RegisterComponent();
				Beams.Add(Beam);
			}
			BeamCar.Init(INDEX_NONE, BeamCount);
			BeamOn.Init(0.f, BeamCount);
			BeamWant.Init(0.f, BeamCount);
		}
	}

	// The parked ones never move, so they never have to be sent again.
	for (UInstancedStaticMeshComponent* Old : Standing) { if (Old) { Old->DestroyComponent(); } }
	for (UInstancedStaticMeshComponent* Old : StandingWheels) { if (Old) { Old->DestroyComponent(); } }
	Standing.Init(nullptr, ModelCount);
	StandingWheels.Init(nullptr, ModelCount);
	Still.Reset();
	for (FSolid& Solid : Solids) { Solid.Car = INDEX_NONE; Solid.Box->SetCollisionEnabled(ECollisionEnabled::NoCollision); }
	for (const FParkedCar& One : Parked)
	{
		const int32 m = FMath::Clamp(One.Model, 0, ModelCount - 1);
		FStill& State = Still.AddDefaulted_GetRef();
		State.Pose = One.Where;
		State.Health = Models[m].Health;
		if (!Standing[m])
		{
			Standing[m] = Batch(BodyMeshes[m], true);
			if (IsStandIn(m)) { for (int32 s = 0; s < Standing[m]->GetNumMaterials(); ++s) { Standing[m]->SetMaterial(s, Moving[m]->GetMaterial(s)); } }
			else
			{
				// Nobody inside, no lights on.
				for (int32 s = 0; s < Standing[m]->GetNumMaterials(); ++s)
				{
					const UMaterialInterface* Coat = BodyMeshes[m]->GetMaterial(s);
					const FString Name = Coat ? Coat->GetName() : FString();
					if (!Name.StartsWith(TEXT("M_CarLight")) && !Name.StartsWith(TEXT("M_CarSign"))) { continue; }
					UMaterialInstanceDynamic* Dark = Standing[m]->CreateDynamicMaterialInstance(s);
					for (const TCHAR* Lamp : { TEXT("Beam"), TEXT("Strip"), TEXT("DayStrip"), TEXT("Running"), TEXT("Lamp"), TEXT("Board") }) { Dark->SetScalarParameterValue(Lamp, 0.f); }
				}
			}
			if (WheelMeshes[m]) { StandingWheels[m] = Batch(WheelMeshes[m], false); }
		}
		State.Slot = Standing[m]->AddInstance(One.Where, true);
		const float Data[] = { One.Paint.R, One.Paint.G, One.Paint.B, 0.f };
		Standing[m]->SetCustomData(State.Slot, Data);
		for (int32 w = 0; w < 4 && StandingWheels[m]; ++w)
		{
			StandingWheels[m]->AddInstance(FTransform(FRotator(0.f, w & 1 ? 0.f : 180.f, 0.f), Hub(m, w)) * One.Where, true);
		}
	}
	for (int32 m = 0; m < ModelCount; ++m)
	{
		if (Standing[m]) { Standing[m]->RegisterComponent(); }
		if (StandingWheels[m]) { StandingWheels[m]->RegisterComponent(); }
	}
}

// ---------------------------------------------------------------------------
// Signals

float AStreetTraffic::UntilGreen(const FNode& Node, int32 Axis) const
{
	const float T = FMath::Fmod(Clock + Node.Offset, Cycle);
	return FMath::Fmod((Axis ? Phase : 0.f) - T + Cycle, Cycle);
}

void AStreetTraffic::BuildSignals()
{
	for (TObjectPtr<UInstancedStaticMeshComponent>* Old : { &Masts, &Heads, &Hands })
	{
		if (*Old) { (*Old)->DestroyComponent(); }
		*Old = nullptr;
	}
	UStaticMesh* Mast = LoadIfThere<UStaticMesh>(TEXT("/Game/City/Street/SM_St_MastArm"));
	UStaticMesh* Head = LoadIfThere<UStaticMesh>(TEXT("/Game/City/Street/SM_St_SignalHead"));
	UStaticMesh* Hand = LoadIfThere<UStaticMesh>(TEXT("/Game/City/Street/SM_St_PedSignal"));
	const auto Batch = [this](UStaticMesh* Mesh, bool bSolid) -> UInstancedStaticMeshComponent*
	{
		if (!Mesh) { return nullptr; }
		UInstancedStaticMeshComponent* Part = NewObject<UInstancedStaticMeshComponent>(this);
		Part->SetStaticMesh(Mesh);
		Part->SetMobility(EComponentMobility::Movable);
		Part->SetNumCustomDataFloats(1);
		Part->SetCanEverAffectNavigation(false);
		if (bSolid) { Part->SetCollisionProfileName(TEXT("BlockAllDynamic")); }
		else { Part->SetCollisionEnabled(ECollisionEnabled::NoCollision); }
		Part->SetupAttachment(RootComponent);
		return Part;
	};
	if (Mast && Head) { Masts = Batch(Mast, true); Heads = Batch(Head, false); }
	Hands = Batch(Hand, true);
	const auto Face = [](const FVector2D& Way) { return FRotator(0.f, FMath::RadiansToDegrees(FMath::Atan2(Way.Y, Way.X)), 0.f); };
	for (FNode& Node : Nodes)
	{
		for (int32 Axis = 0; Axis < 2; ++Axis) { Node.Heads[Axis].Reset(); Node.Walkers[Axis].Reset(); Node.Light[Axis] = Node.Walk[Axis] = 9; }
		if (Node.Arms < 3) { continue; }
		for (int32 a = 0; a < 4; ++a)
		{
			// Cars from this arm drive D. The mast on their near right is also the far left one of the cars from the opposite arm.
			const FVector2D D = -ArmWay[a], R = RightOf(D);
			if (Masts && (Node.Arm[a] || Node.Arm[(a + 2) % 4]))
			{
				const FVector2D Foot = Node.At - D * (HalfWidth + 420.f) + R * (HalfWidth + 45.f);
				Masts->AddInstance(FTransform(Face(-R), FVector(Foot, PavementZ)));
				// Heads hang from the arm of SM_St_MastArm, which rises a little outwards: two at its hangers, one beside for the other way.
				const auto Hang = [&](float Out, const FVector2D& Way) { Node.Heads[a & 1].Add(Heads->AddInstance(FTransform(Face(Way), FVector(Foot - R * Out, PavementZ + 533.9f + 0.055f * Out)))); };
				if (Node.Arm[(a + 2) % 4]) { Hang(330.f, D); Hang(585.f, D); }
				if (Node.Arm[a]) { Hang(543.f, -D); Hang(288.f, -D); }
			}
			if (!Node.Arm[a]) { continue; }
			// Walkers look across the road at the post on the other side.
			for (const float Side : { -1.f, 1.f })
			{
				if (Hands) { Node.Walkers[a & 1].Add(Hands->AddInstance(FTransform(Face(R * -Side), FVector(Node.At - D * (HalfWidth + 425.f) + R * (Side * (HalfWidth + 150.f)), PavementZ)))); }
			}
		}
	}
	for (UInstancedStaticMeshComponent* Part : { Masts.Get(), Heads.Get(), Hands.Get() }) { if (Part) { Part->RegisterComponent(); } }
}

void AStreetTraffic::TickSignals()
{
	bool bHeads = false, bHands = false;
	for (FNode& Node : Nodes)
	{
		if (Node.Arms < 3) { Node.Light[0] = Node.Light[1] = 2; continue; }
		const float T = FMath::Fmod(Clock + Node.Offset, Cycle);
		for (int32 Axis = 0; Axis < 2; ++Axis)
		{
			const float Own = Axis ? FMath::Fmod(T - Phase + Cycle, Cycle) : T;
			const uint8 Light = Own < Green ? 2 : Own < Green + Amber ? 1 : 0;
			if (Light != Node.Light[Axis])
			{
				Node.Light[Axis] = Light;
				for (const int32 Head : Node.Heads[Axis]) { Heads->SetCustomDataValue(Head, 0, Light); bHeads = true; }
			}
			const uint8 Hand = Light ? 0 : Cycle - Own > CrossTime ? 2 : Cycle - Own > 2.f ? 1 : 0;
			if (Hand != Node.Walk[Axis])
			{
				Node.Walk[Axis] = Hand;
				for (const int32 Post : Node.Walkers[Axis]) { Hands->SetCustomDataValue(Post, 0, Hand); bHands = true; }
			}
		}
	}
	if (bHeads) { Heads->MarkRenderInstancesDirty(); }
	if (bHands) { Hands->MarkRenderInstancesDirty(); }
}

float AStreetTraffic::TimeToCross(const FSidewalk& Walk) const
{
	if (Walk.Across < 0 || !Nodes.IsValidIndex(Walk.Node) || Nodes[Walk.Node].Arms < 3) { return BIG_NUMBER; }
	return Nodes[Walk.Node].Light[Walk.Across] == 0 ? UntilGreen(Nodes[Walk.Node], Walk.Across) : 0.f;
}

bool AStreetTraffic::MayCross(const FSidewalk& Walk) const
{
	if (Walk.Across < 0 || !Nodes.IsValidIndex(Walk.Node)) { return true; }
	const FNode& Node = Nodes[Walk.Node];
	// A crossing takes about eleven seconds. Junctions without lights are crossed whenever.
	return Node.Arms < 3 || (Node.Light[Walk.Across] == 0 && UntilGreen(Node, Walk.Across) > CrossTime);
}

int32 AStreetTraffic::NextSidewalk(int32 From, int32 Corner, FRandomStream& Dice) const
{
	if (!Corners.IsValidIndex(Corner)) { return INDEX_NONE; }
	float Total = 0.f;
	TArray<TPair<int32, float>, TInlineAllocator<6>> Choice;
	bool bRed = false;
	for (const int32 Walk : Corners[Corner].Walks)
	{
		if (Walk == From) { continue; }
		const bool bCrossing = Walks[Walk].Across >= 0;
		if (bCrossing && !MayCross(Walks[Walk])) { bRed = true; continue; }
		// From one crossing straight into the next is rarer than walking on.
		const float Weight = bCrossing ? 1.6f : Walks[Walk].Length() < 2600.f ? 0.7f : 1.f;
		Choice.Emplace(Walk, Weight);
		Total += Weight;
	}
	// Half of those who could go round the block wait for the light instead.
	if (Choice.IsEmpty()) { return bRed ? INDEX_NONE : From; }
	if (bRed && Dice.FRand() < 0.55f) { return INDEX_NONE; }
	float Pick = Dice.FRand() * Total;
	for (const auto& One : Choice)
	{
		Pick -= One.Value;
		if (Pick <= 0.f) { return One.Key; }
	}
	return Choice.Last().Key;
}

int32 AStreetTraffic::FindSidewalk(const FVector& At, float Range) const
{
	int32 Best = INDEX_NONE;
	float Nearest = Range;
	for (int32 i = 0; i < Walks.Num(); ++i)
	{
		if (Walks[i].Half <= 0.f || Walks[i].Across >= 0) { continue; }
		const float Away = FMath::Max(0.f, FMath::PointDistToSegment(FVector(FVector2D(At), 0.), FVector(Walks[i].A, 0.), FVector(Walks[i].B, 0.)) - Walks[i].Half);
		if (Away < Nearest) { Nearest = Away; Best = i; }
	}
	return Best;
}

bool AStreetTraffic::PickSidewalk(const FVector& Around, float MinDist, float MaxDist, FRandomStream& Dice, int32& OutWalk, FVector& Out) const
{
	struct FPart { int32 Walk; float From, To; };
	TArray<FPart, TInlineAllocator<32>> Parts;
	float Total = 0.f;
	const FVector2D C(Around);
	for (int32 i = 0; i < Walks.Num(); ++i)
	{
		const FSidewalk& Walk = Walks[i];
		if (Walk.Half <= 0.f || Walk.Across >= 0) { continue; }
		const FVector2D Way = Walk.Way();
		const float Foot = (C - Walk.A) | Way, Off = (C - Walk.A) | RightOf(Way);
		if (FMath::Abs(Off) >= MaxDist) { continue; }
		const float Reach = FMath::Sqrt(MaxDist * MaxDist - Off * Off);
		const float A = FMath::Max(0.f, Foot - Reach), B = FMath::Min(Walk.Length(), Foot + Reach);
		if (B - A < 100.f) { continue; }
		Parts.Add({ i, A, B });
		Total += B - A;
	}
	for (int32 Try = 0; Try < 12 && Parts.Num(); ++Try)
	{
		float Pick = Dice.FRand() * Total;
		for (const FPart& Part : Parts)
		{
			if (Pick > Part.To - Part.From) { Pick -= Part.To - Part.From; continue; }
			const FSidewalk& Walk = Walks[Part.Walk];
			const float Along = Part.From + Pick;
			const int32 File = Walk.ClearFile(Along, Dice.RandRange(0, FSidewalk::Files - 1));
			const FVector2D P = Walk.A + Walk.Way() * Along + RightOf(Walk.Way()) * (File == INDEX_NONE ? 0.f : Walk.FileAt(File));
			if (File == INDEX_NONE || FVector2D::DistSquared(P, C) < MinDist * MinDist) { break; }
			OutWalk = Part.Walk;
			Out = FVector(P, Walk.HeightAt(Along));
			return true;
		}
	}
	return false;
}

bool AStreetTraffic::OnRoad(const FVector& At, float Margin) const
{
	const FVector2D P(At);
	for (int32 i = 0; i < Lanes.Num(); i += 4) // four lanes to a road
	{
		const FTrack& Lane = Tracks[Lanes[i]];
		const FVector2D Side = RightOf(Lane.Dir), Rel = P - (Lane.From - Side * LaneInner);
		const float Along = Rel | Lane.Dir;
		if (FMath::Abs(Rel | Side) < HalfWidth + Margin && Along > -2.f * (HalfWidth + StopBack) && Along < Lane.Length + 2.f * (HalfWidth + StopBack)) { return true; }
	}
	return false;
}

// ---------------------------------------------------------------------------
// Driving

void AStreetTraffic::Follow(const FTrack& Track, float S, FVector2D& At, FVector2D& Way) const
{
	const float Arc = UE_HALF_PI * Track.Radius;
	if (S <= Track.Lead || Track.Turn == 0) { At = Track.From + Track.Dir * S; Way = Track.Dir; return; }
	if (S < Track.Lead + Arc)
	{
		float Sin, Cos;
		FMath::SinCos(&Sin, &Cos, (S - Track.Lead) / Track.Radius);
		At = Track.From + Track.Dir * (Track.Lead + Track.Radius * Sin) + Track.Out * (Track.Radius * (1.f - Cos));
		Way = Track.Dir * Cos + Track.Out * Sin;
		return;
	}
	At = Track.From + Track.Dir * (Track.Lead + Track.Radius) + Track.Out * (Track.Radius + S - Track.Lead - Arc);
	Way = Track.Out;
}

void AStreetTraffic::Locate(const FCar& Car, float Offset, FVector2D& At, FVector2D& Way) const
{
	float S = Car.S + Offset;
	int32 Track = Car.Track;
	if (S < 0.f && Car.Prev != INDEX_NONE)
	{
		Track = Car.Prev;
		S += Tracks[Track].Length;
	}
	else if (S > Tracks[Track].Length && Car.Next != INDEX_NONE)
	{
		S -= Tracks[Track].Length;
		Track = Car.Next;
		if (S > Tracks[Track].Length && !Tracks[Track].bLane)
		{
			S -= Tracks[Track].Length;
			Track = Tracks[Track].Next[0];
		}
	}
	Follow(Tracks[Track], S, At, Way);
}

float AStreetTraffic::SharpestShift(int32 Model)
{
	const FCarModel& M = Table(Model);
	return 1050.f * FMath::Clamp(M.AxleFront - M.AxleRear, 290.f, 480.f) / 290.f * (Model >= 5 ? 1.6f : 1.f);
}

float AStreetTraffic::ShiftAt(const FCar& Car, float Ahead)
{
	if (Car.ShiftAge >= 1.f) { return 0.f; }
	const float U = FMath::Clamp(Car.ShiftAge + Ahead / Car.ShiftLength, 0.f, 1.f);
	return Car.ShiftFrom * (1.f - U * U * U * (10.f - 15.f * U + 6.f * U * U));
}

float AStreetTraffic::NextBlock(const FTrack& Lane, float S)
{
	for (const FVector2f& One : Lane.Blocked) { if (One.Y > S) { return One.X; } }
	return BIG_NUMBER;
}

int32 AStreetTraffic::ChooseTurn(int32 Lane, int32 Model)
{
	const FTrack& From = Tracks[Lane];
	if (From.Next.IsEmpty()) { return INDEX_NONE; }
	int32 Straight = INDEX_NONE;
	for (const int32 Way : From.Next) { if (Tracks[Way].Turn == 0) { Straight = Way; } }
	// Buses and trucks keep straight on where they can.
	if (Straight != INDEX_NONE && (From.Next.Num() == 1 || Model >= 5 || Rng.FRand() < (From.Beside < Lane ? 0.66f : 0.8f))) { return Straight; }
	for (const int32 Way : From.Next) { if (Way != Straight) { return Way; } }
	return Straight;
}

bool AStreetTraffic::InView(const FVector& At, float Size) const
{
	const FVector To = At - Eye;
	const float Dist = To.Size();
	return Dist < Size || FMath::Acos(FMath::Clamp(float(To | Look) / Dist, -1.f, 1.f)) < HalfView + Size / Dist;
}

void AStreetTraffic::LookAround()
{
	const APawn* Player = UGameplayStatics::GetPlayerPawn(this, 0);
	const APlayerCameraManager* Camera = UGameplayStatics::GetPlayerCameraManager(this, 0);
	if (Camera)
	{
		Eye = Camera->GetCameraLocation();
		Look = Camera->GetCameraRotation().Vector();
		HalfView = FMath::DegreesToRadians(Camera->GetFOVAngle() * 0.5f + 7.f);
	}
	const FVector Here = Player ? Player->GetActorLocation() : Eye;
	if (FVector::DistSquared2D(Here, Middle) > FMath::Square(7000.)) { bFill = true; NextNear = 0.f; } // teleported, or just arrived
	Middle = Here;

	if (Clock >= NextLook)
	{
		// Who stands in the road is looked up a few times a second; where they are, every frame.
		NextLook = Clock + 0.2f;
		Things.Reset();
		const auto Add = [this](AActor* Who, float Size, const FVector2D& Half, bool bPerson, UPrimitiveComponent* Part = nullptr)
		{
			FThing& Thing = Things.AddDefaulted_GetRef();
			Thing.Who = Who;
			Thing.Part = Part;
			Thing.Radius = Size;
			Thing.Half = Half;
			Thing.bPerson = bPerson;
		};
		for (TActorIterator<ACombatCharacter> It(GetWorld()); It; ++It)
		{
			const FVector At = It->GetActorLocation();
			const UCapsuleComponent* Body = It->GetCapsuleComponent();
			if (It->IsDead() || !It->GetActorEnableCollision() || At.Z - Body->GetScaledCapsuleHalfHeight() > RoadZ + 110.f || FVector::DistSquared2D(At, Middle) > FMath::Square(Radius) || !OnRoad(At, -60.f)) { continue; }
			Add(*It, Body->GetScaledCapsuleRadius(), FVector2D::ZeroVector, true);
		}
		if (const UCrowdField* Crowd = GetWorld()->GetSubsystem<UCrowdField>())
		{
			for (const FCrowdMember& One : Crowd->Members)
			{
				if (One.Who.IsValid() && OnRoad(FVector(One.At, 0.), -60.f)) { Add(One.Who.Get(), 40.f, FVector2D::ZeroVector, true); }
			}
		}
		for (const TWeakObjectPtr<AStreetCar>& Loose : Wild)
		{
			if (!Loose.IsValid() || Loose->GetActorLocation().Z > RoadZ + 400.f) { continue; }
			const FCarModel& M = Table(Loose->GetModel());
			const FVector2D Way(Loose->GetActorForwardVector());
			Add(Loose.Get(), M.Size.Y * 0.5f, Way * FMath::Max(0.f, (M.Size.X - M.Size.Y) * 0.5f), false);
		}
		// Crates and the bigger pieces of a wrecked robot.
		TArray<FOverlapResult> Found;
		GetWorld()->OverlapMultiByObjectType(Found, Middle, FQuat::Identity, FCollisionObjectQueryParams(ECC_PhysicsBody), FCollisionShape::MakeSphere(9000.f), FCollisionQueryParams(SCENE_QUERY_STAT(TrafficCrates), false, this));
		for (const FOverlapResult& One : Found)
		{
			UPrimitiveComponent* Body = One.GetComponent();
			AActor* Holder = Body ? Body->GetOwner() : nullptr;
			if (!Holder || !Body->IsSimulatingPhysics() || Holder->IsA<AStreetCar>() || Holder->IsA<APawn>() || Things.Num() > 90) { continue; }
			const FBoxSphereBounds Size = Body->Bounds;
			const float Wide = Size.BoxExtent.Size2D() * 0.75f;
			if (Wide < 26.f || Size.Origin.Z - Size.BoxExtent.Z > RoadZ + 150.f || !OnRoad(Size.Origin, -60.f)) { continue; }
			Add(Holder, Wide, FVector2D::ZeroVector, false, Body);
		}
	}
	for (int32 i = Things.Num() - 1; i >= 0; --i)
	{
		FThing& Thing = Things[i];
		if (!Thing.Who.IsValid() || Thing.Part.IsStale()) { Things.RemoveAtSwap(i, 1, EAllowShrinking::No); continue; }
		Thing.At = FVector2D(Thing.Part.IsValid() ? Thing.Part->Bounds.Origin : Thing.Who->GetActorLocation());
		Thing.Speed = FVector2D(Thing.Part.IsValid() ? Thing.Part->GetComponentVelocity() : Thing.Who->GetVelocity());
	}

	if (Clock >= NextNear)
	{
		NextNear = Clock + 0.5f;
		Mend();
		Near.Reset();
		NearLength = 0.f;
		for (const int32 Lane : Lanes)
		{
			const FTrack& Track = Tracks[Lane];
			if (!Track.bShut && FMath::PointDistToSegment(FVector(FVector2D(Middle), 0.), FVector(Track.From, 0.), FVector(Track.From + Track.Dir * Track.Length, 0.)) < Radius)
			{
				Near.Add(Lane);
				const float Foot = (FVector2D(Middle) - Track.From) | Track.Dir, Off = (FVector2D(Middle) - Track.From) | RightOf(Track.Dir);
				const float Reach = FMath::Sqrt(FMath::Max(0.f, Radius * Radius - Off * Off));
				NearLength += FMath::Max(0.f, FMath::Min(Track.Length, Foot + Reach) - FMath::Max(0.f, Foot - Reach));
			}
		}
	}
}

bool AStreetTraffic::Place(FCar& Car, bool bAnywhere)
{
	const FCarModel& M = Table(Car.Model);
	for (int32 Try = 0; Try < (bAnywhere ? 14 : 6); ++Try)
	{
		const int32 Lane = Near[Rng.RandRange(0, Near.Num() - 1)];
		if (Car.Model >= 5 && (Tracks[Lane].Beside > Lane || !Tracks[Lane].bThrough)) { continue; } // buses and trucks keep to the right
		const float S = Rng.FRandRange(300.f, Tracks[Lane].Length - 300.f);
		if (NextBlock(Tracks[Lane], S - M.Size.X) < S + M.Size.X + 2600.f) { continue; }
		const FVector2D P = Tracks[Lane].From + Tracks[Lane].Dir * S;
		const FVector At(P, RoadZ + 80.f);
		const float Away = FVector::Dist2D(At, Middle);
		if (Away > Radius || (!bAnywhere && Away < 2500.f)) { continue; }
		bool bRoom = true;
		for (const FCar& Other : Cars)
		{
			// Whoever is just changing lanes needs both.
			if (Other.bLive && FVector2D::DistSquared(FVector2D(Other.At), P) < FMath::Square((M.Size.X + Table(Other.Model).Size.X) * 0.5f + (bAnywhere ? 330.f : 1100.f))
				&& FMath::Abs((FVector2D(Other.At) - P) | RightOf(Tracks[Lane].Dir)) < (Other.ShiftAge < 1.f ? 460. : 200.)) { bRoom = false; break; }
		}
		for (const FThing& Thing : Things) { bRoom &= FVector2D::DistSquared(Thing.At, P) > FMath::Square(M.Size.X * 0.5f + 700.f); }
		if (!bRoom) { continue; }
		if (!bAnywhere && InView(At, 400.f))
		{
			// In front of the camera only behind a building, or as a dot at the end of the avenue.
			if (Traces <= 0) { return false; }
			--Traces;
			if (!GetWorld()->LineTraceTestByChannel(Eye, At + FVector(0.f, 0.f, 120.f), ECC_WorldStatic, FCollisionQueryParams(SCENE_QUERY_STAT(TrafficSight), false, this)) && Away < 16500.f) { continue; }
		}
		Car.Track = Lane;
		Car.Prev = INDEX_NONE;
		Car.Next = ChooseTurn(Lane, Car.Model);
		Car.S = S;
		Car.Pace = M.Pace * Rng.FRandRange(0.86f, 1.12f);
		// Never faster than it can still stop at the line.
		Car.V = FMath::Min(Limit * Car.Pace * (bAnywhere ? Rng.FRandRange(0.35f, 0.9f) : 0.85f), FMath::Sqrt(500.f * FMath::Max(0.f, Tracks[Lane].Length - S - M.Size.X * 0.5f - 100.f)));
		Car.A = Car.Shift = Car.ShiftFrom = Car.Wait = Car.Pitch = Car.PitchV = Car.Roll = Car.RollV = Car.Bounce = Car.BounceV = Car.Steer = Car.Brake = Car.Stood = 0.f;
		Car.ShiftAge = 1.f;
		Car.Health = M.Health;
		Car.Paint = PaintFor(Car.Model, Rng);
		Car.At = FVector(P, RoadZ);
		Car.NextThink = Clock + Rng.FRandRange(0.5f, 2.f);
		Car.bLive = Car.bFresh = true;
		Car.bPainted = false;
		return true;
	}
	return false;
}

void AStreetTraffic::Populate()
{
	// As dense as a busy avenue, never more than the pool.
	int32 Want = Near.IsEmpty() ? 0 : FMath::Min(Cars.Num(), FMath::RoundToInt(NearLength / 1900.f)), Live = 0;
	Traces = 1;
	for (FCar& Car : Cars)
	{
		if (!Car.bLive) { continue; }
		const float Away = FVector::Dist2D(Car.At, Middle);
		if (bFill || Away > Radius * 1.3f || (Away > Radius * 1.04f && !InView(Car.At, 400.f)) || ((Car.Wait > 25.f || Car.Stood > 60.f) && !InView(Car.At, 400.f))) { Car.bLive = false; }
		else if (Car.Stood > 60.f && Traces > 0 && Away > 2500.f)
		{
			// Stuck for good: it goes as soon as a house stands between.
			--Traces;
			if (GetWorld()->LineTraceTestByChannel(Eye, Car.At + FVector(0.f, 0.f, 120.f), ECC_WorldStatic, FCollisionQueryParams(SCENE_QUERY_STAT(TrafficSight), false, this))) { Car.bLive = false; }
			else { ++Live; }
		}
		else { ++Live; }
	}
	if (bFill)
	{
		// Shuffled, so a half-full street still has every kind of car.
		TArray<int32> Turn;
		for (int32 i = 0; i < Cars.Num(); ++i) { Turn.Add(i); }
		for (int32 i = Turn.Num() - 1; i > 0; --i) { Turn.Swap(i, Rng.RandRange(0, i)); }
		for (const int32 i : Turn)
		{
			if (Live >= Want) { break; }
			Live += Place(Cars[i], true);
		}
		bFill = Clock < 0.5f && Live == 0;
		return;
	}
	const int32 First = Cars.Num() ? Rng.RandRange(0, Cars.Num() - 1) : 0;
	for (int32 k = 0, Tries = 0; k < Cars.Num() && Live < Want && Tries < 2; ++k)
	{
		FCar& Car = Cars[(First + k) % Cars.Num()];
		if (Car.bLive) { continue; }
		++Tries;
		Live += Place(Car, false);
	}
}

float AStreetTraffic::Ahead(const FCar& Car, float Reach, FVector2D& OutSpeed, bool& bPerson) const
{
	struct FBlock { FVector2D At, Half, Speed; float Radius; bool bPerson; int32 Driver; float Until; };
	TArray<FBlock, TInlineAllocator<12>> Close;
	const FCarModel& M = Table(Car.Model);
	const float Front = M.Size.X * 0.5f, Wide = M.Size.Y * 0.5f;
	FVector2D Way;
	FMath::SinCos(&Way.Y, &Way.X, double(FMath::DegreesToRadians(Car.Yaw)));
	const FVector2D Mid(Car.At);
	const FTrack& On = Tracks[Car.Track];
	const auto Consider = [&](const FVector2D& At, const FVector2D& Half, float Size, const FVector2D& Speed, bool bSoul, int32 Driver = INDEX_NONE, float Until = BIG_NUMBER)
	{
		const FVector2D Rel = At - Mid;
		const double Fore = Rel | Way, Side = Rel | RightOf(Way), Span = Half.Size() + Size;
		if (Fore < -Span || Fore > Front + Reach + Span || FMath::Abs(Side) > (On.bLane && On.Length - Car.S > Reach && Car.ShiftAge >= 1.f ? Wide + Span + 60. : 1500.)) { return; }
		Close.Add({ At, Half, Speed, Size, bSoul, Driver, Until });
	};
	for (const FThing& Thing : Things) { Consider(Thing.At, Thing.Half, Thing.Radius, Thing.Speed, Thing.bPerson); }
	// Other cars inside the junction this one is in, or about to enter. Whoever drove in first goes first.
	const bool bEntering = On.bLane && On.Length - Car.S - Front < 900.f && Car.Next != INDEX_NONE;
	if (!On.bLane || bEntering)
	{
		const int32 Mine = On.bLane ? Car.Next : Car.Track;
		for (const int32 i : Boxed[On.Node])
		{
			const FCar& Other = Cars[i];
			if (&Other == &Car || Other.Track == Mine) { continue; }
			// Who came later has to wait, unless he is right in front of the bonnet already.
			const bool bLater = !On.bLane && (Other.Entered > Car.Entered || (Other.Entered == Car.Entered && &Other > &Car));
			if (bLater && Car.Stood > 12.f) { continue; }
			const FCarModel& O = Table(Other.Model);
			FVector2D Along;
			FMath::SinCos(&Along.Y, &Along.X, double(FMath::DegreesToRadians(Other.Yaw)));
			Consider(FVector2D(Other.At), Along * ((O.Size.X - O.Size.Y) * 0.5f), O.Size.Y * 0.5f, Along * Other.V, false, Other.V > 60.f && !bLater ? i : INDEX_NONE, bLater ? Front + 260.f : BIG_NUMBER);
		}
	}
	if (Close.IsEmpty()) { return BIG_NUMBER; }
	for (float D = Front * 0.6f; D <= Front + Reach; D += 110.f)
	{
		FVector2D P, W;
		Locate(Car, D, P, W);
		P += RightOf(W) * ShiftAt(Car, D);
		for (const FBlock& Block : Close)
		{
			if (D > Block.Until) { continue; }
			const auto Near2 = [&](const FVector2D& Where, const FVector2D& Half)
			{
				const FVector2D On2 = Where + Half * (Half.IsNearlyZero() ? 0. : FMath::Clamp(((P - Where) | Half) / Half.SizeSquared(), -1., 1.));
				return FVector2D::DistSquared(P, On2) < FMath::Square(Wide + Block.Radius + (Block.bPerson ? 30.f : 45.f));
			};
			bool bMeets = Near2(Block.At, Block.Half);
			if (!bMeets && Block.Driver != INDEX_NONE && D > Front)
			{
				// Where the other one will be when this one gets there.
				FVector2D There, Its;
				Locate(Cars[Block.Driver], Cars[Block.Driver].V * FMath::Min(2.5f, (D - Front) / FMath::Max(Car.V, 350.f)), There, Its);
				bMeets = Near2(There, Its * Block.Half.Size());
			}
			if (bMeets)
			{
				OutSpeed = Block.Speed;
				bPerson = Block.bPerson;
				return FMath::Max(0.f, D - Front - 30.f);
			}
		}
	}
	return BIG_NUMBER;
}

void AStreetTraffic::Think(FCar& Car)
{
	// Something slow or solid ahead and room beside: go round it.
	Car.NextThink = Clock + Rng.FRandRange(0.35f, 0.7f);
	const FTrack& On = Tracks[Car.Track];
	const FCarModel& M = Table(Car.Model);
	if (!On.bLane || On.Beside == INDEX_NONE || Car.ShiftAge < 1.f || (Car.V < 30.f && Car.Wait < 0.8f && !Car.bHeld)) { return; }
	const FTrack& There = Tracks[On.Beside];
	const float Built = NextBlock(On, Car.S) - Car.S;
	const bool bMust = Built < 6000.f, bStuck = Car.Wait > 0.8f || Car.bHeld;
	if (!bMust && (Car.S < 600.f || On.Length - Car.S < 2300.f || Car.V > Limit * Car.Pace * 0.62f)) { return; }
	if (!bMust && !bStuck && (Car.V < 120.f || Rng.FRand() < 0.6f)) { return; }
	// Three seconds to slide across; from a standstill as sharp as the wheels allow.
	const float Way = FMath::Max(SharpestShift(Car.Model), Car.V * 2.7f);
	if (bMust && Built - M.Size.X * 0.5f < Way * 0.85f) { return; } // first slower
	if (On.Length - Car.S < Way + 250.f || NextBlock(There, Car.S - M.Size.X) < Car.S + Way + 4000.f) { return; }
	for (const FCar& Other : Cars)
	{
		if (!Other.bLive) { continue; }
		const float Room = (M.Size.X + Table(Other.Model).Size.X) * 0.5f;
		if (Other.Track == Car.Track && Other.S > Car.S)
		{
			// Pulling out from behind somebody takes most of the way across before reaching his tail, unless he drives off meanwhile.
			const float Gap = Other.S - Car.S - Room;
			if (Gap < (Other.V < 250.f || Other.V < Car.V * 0.8f ? Way * 0.72f + 40.f : 260.f)) { return; }
			continue;
		}
		if (Other.Next == On.Beside && Other.Track != Car.Track)
		{
			// Still in the junction, and about to come up from behind.
			if (Tracks[Other.Track].Length - Other.S + Car.S < Room + 260.f + FMath::Max(0.f, Other.V - Car.V) * 1.6f) { return; }
			continue;
		}
		if (Other.Track != On.Beside) { continue; }
		const float Away = Other.S - Car.S;
		if (Away > 0.f ? Away < Room + 700.f : -Away < Room + (Other.V < 30.f ? 110.f : 260.f) + FMath::Max(0.f, Other.V - Car.V) * 1.6f) { return; } // who stands lets it in
	}
	for (const FThing& Thing : Things)
	{
		const FVector2D Rel = Thing.At - There.From;
		const float Away = float(Rel | On.Dir) - Car.S;
		if (Away > -500.f && Away < Way + 800.f && FMath::Abs(Rel | RightOf(On.Dir)) < 150.f + Thing.Radius + Thing.Half.Size()) { return; }
	}
	const FCar Before = Car;
	Car.Shift = Car.ShiftFrom = -float((There.From - On.From) | RightOf(On.Dir));
	Car.ShiftAge = 0.f;
	Car.ShiftLength = Way;
	Car.Track = On.Beside;
	Car.Next = ChooseTurn(Car.Track, Car.Model);
	Car.Prev = INDEX_NONE;
	Car.Wait = 0.f;
	FVector2D Moves;
	bool bPerson;
	if (Ahead(Car, Way, Moves, bPerson) < BIG_NUMBER) { Car = Before; } // too close to get round it
}

void AStreetTraffic::Drive(float Dt)
{
	Order.Reset();
	Sliding.Reset();
	Begging.Reset();
	for (TArray<int32>& Box : Boxed) { Box.Reset(); }
	for (int32 i = 0; i < Cars.Num(); ++i)
	{
		if (!Cars[i].bLive) { continue; }
		Order.Add(i);
		if (Cars[i].ShiftAge < 1.f && FMath::Abs(Cars[i].Shift) > 30.f) { Sliding.Add(i); }
		if (Cars[i].bHeld && Cars[i].Wait > 1.5f && Tracks[Cars[i].Track].bLane && Tracks[Cars[i].Track].Blocked.Num() && Tracks[Cars[i].Track].Length - Cars[i].S > SharpestShift(Cars[i].Model) + 250.f) { Begging.Add(i); }
		if (!Tracks[Cars[i].Track].bLane) { Boxed[Tracks[Cars[i].Track].Node].Add(i); }
	}
	// By track, the first in line first: whoever is one place up the list is the car in front.
	Order.Sort([this](int32 A, int32 B) { const FCar& X = Cars[A]; const FCar& Y = Cars[B]; return X.Track != Y.Track ? X.Track < Y.Track : X.S > Y.S; });
	FMemory::Memset(Tail.GetData(), 0xFF, Tail.Num() * sizeof(int32));
	for (const int32 i : Order) { Tail[Cars[i].Track] = i; }

	for (int32 k = 0; k < Order.Num(); ++k)
	{
		FCar& Car = Cars[Order[k]];
		const FCarModel& M = Table(Car.Model);
		const FTrack& On = Tracks[Car.Track];
		const FTrack* Then = Car.Next != INDEX_NONE ? &Tracks[Car.Next] : nullptr;
		const float Front = M.Size.X * 0.5f, V = Car.V, Left = On.Length - Car.S;
		float Want = Limit * Car.Pace;
		const auto Slow = [&](const FTrack& Turn, float Until)
		{
			if (Turn.Turn != 0) { Want = FMath::Min(Want, FMath::Sqrt(270.f * Turn.Radius + 2.f * 190.f * FMath::Max(0.f, Until))); }
		};
		if (On.bLane) { if (Then) { Slow(*Then, Left + Then->Lead - 120.f); } }
		else if (Car.S < On.Length - On.Lead) { Slow(On, On.Lead - Car.S - 120.f); }

		float A = Drives(V, Want, M.Pull, BIG_NUMBER, 0.f);
		const auto Keep = [&](float Gap, float LeadV) { A = FMath::Min(A, Drives(V, Want, M.Pull, Gap, LeadV)); };

		if (k && Cars[Order[k - 1]].Track == Car.Track)
		{
			const FCar& Lead = Cars[Order[k - 1]];
			Keep(Lead.S - Car.S - Front - Table(Lead.Model).Size.X * 0.5f, Lead.V);
		}
		else if (Then)
		{
			float Along = Left;
			for (int32 Track = Car.Next, Hop = 0; Track != INDEX_NONE && Hop < 2 && Along < 5000.f; ++Hop)
			{
				if (Tail[Track] != INDEX_NONE)
				{
					const FCar& Lead = Cars[Tail[Track]];
					Keep(Along + Lead.S - Front - Table(Lead.Model).Size.X * 0.5f, Lead.V);
					break;
				}
				Along += Tracks[Track].Length;
				Track = Tracks[Track].bLane ? INDEX_NONE : Tracks[Track].Next[0];
			}
			// Someone ahead who turns off is in the way until his tail is out of the lane.
			for (const int32 Way : On.Next)
			{
				if (!On.bLane || Way == Car.Next || Tail[Way] == INDEX_NONE) { continue; }
				const FCar& Lead = Cars[Tail[Way]];
				const float Rear = Lead.S - Table(Lead.Model).Size.X * 0.5f;
				if (Rear < Tracks[Way].Lead + 250.f) { Keep(Left + Rear - Front, Lead.V); }
			}
		}

		Car.bHeld = false;
		if (On.bLane)
		{
			// Whoever moves over is still in the way with his tail; and nobody drives into a pillar.
			for (const int32 i : Sliding)
			{
				const FCar& Other = Cars[i];
				if (Other.Track == On.Beside && Other.S > Car.S && Other.bLive) { Keep(Other.S - Car.S - Front - Table(Other.Model).Size.X * 0.5f, Other.V); }
			}
			// One at a time is let in where the other lane ends.
			for (const int32 i : Begging)
			{
				const FCar& Other = Cars[i];
				const float Gap = Other.S - Car.S - Front - Table(Other.Model).Size.X * 0.5f;
				if (Other.Track == On.Beside && Gap > 150.f && Gap < 2500.f && Car.ShiftAge >= 1.f) { Keep(Gap, 0.f); }
			}
			// And whoever moves over must be clear of the one he is overtaking by the time he gets there.
			if (Car.ShiftAge < 1.f && On.Beside != INDEX_NONE)
			{
				for (const int32 i : Order)
				{
					const FCar& Other = Cars[i];
					if (Other.Track != On.Beside || Other.S < Car.S || !Other.bLive) { continue; }
					const FCarModel& O = Table(Other.Model);
					const float Gap = Other.S - Car.S - Front - O.Size.X * 0.5f;
					if (Gap > -80.f && Gap < 1500.f && FMath::Abs(ShiftAt(Car, FMath::Max(0.f, Gap - 40.f))) > LaneOuter - LaneInner - (M.Size.Y + O.Size.Y) * 0.5f - 25.f) { Keep(FMath::Max(10.f, Gap), Other.V); }
				}
			}
			if (On.Blocked.Num())
			{
				const float Built = NextBlock(On, Car.S) - Car.S - Front;
				if (Built < 5000.f && Car.ShiftAge >= 1.f)
				{
					// Far enough off to pull out from a standstill.
					const float Stop = Built - SharpestShift(Car.Model) * 0.9f;
					Keep(FMath::Max(10.f, Stop), 0.f);
					Car.bHeld = Stop < 500.f;
					if (Car.bHeld && V < 60.f) { Car.Wait += Dt; }
				}
			}
		}

		const FNode& Node = Nodes[On.Node];
		if (On.bLane && Then && Left - Front < 3500.f && Left - Front > -30.f)
		{
			const float ToLine = Left - Front;
			const uint8 Light = Node.Light[On.Axis];
			bool bGo = Light == 2 || (Light == 1 && ToLine < V * V / 620.f);
			if (bGo && ToLine < 900.f && Node.Arms > 2)
			{
				// Never drive into a junction that cannot be left again.
				const int32 Last = Tail[Then->Next[0]];
				bGo = Last == INDEX_NONE || Cars[Last].V > 160.f || Cars[Last].S - Table(Cars[Last].Model).Size.X * 0.5f > M.Size.X + 260.f;
			}
			if (!bGo) { Keep(ToLine + 150.f, 0.f); }
		}
		if (!On.bLane && On.Turn < 0 && Node.Arms > 2 && Car.S + Front < On.Lead + 260.f)
		{
			// Turning left: wait in the middle for a gap in the traffic coming the other way.
			bool bWait = false;
			for (const int32 Lane : Node.In)
			{
				if ((Tracks[Lane].Dir | On.Dir) > -0.5 || Tail[Lane] == INDEX_NONE) { continue; }
				for (const int32 i : Order)
				{
					const FCar& Other = Cars[i];
					if (Other.Track != Lane || Other.Next == INDEX_NONE || Tracks[Other.Next].Turn < 0) { continue; }
					const float Away = Tracks[Lane].Length - Other.S;
					bWait |= Away < 500.f ? Node.Light[On.Axis] == 2 || (Node.Light[On.Axis] == 1 && Other.V > 200.f) : Other.V > 200.f && Away < Other.V * 4.f + 300.f && Node.Light[On.Axis] > 0;
				}
			}
			for (const int32 i : Boxed[On.Node])
			{
				const FTrack& Path = Tracks[Cars[i].Track];
				bWait |= (Path.Dir | On.Dir) < -0.5 && Path.Turn >= 0 && Cars[i].S < Path.Length * 0.62f;
			}
			if (bWait) { Keep(FMath::Max(20.f, On.Lead + 220.f - Car.S - Front + 210.f), 0.f); }
		}

		FVector2D Moves = FVector2D::ZeroVector;
		bool bPerson = false;
		const float Free = Ahead(Car, FMath::Min(3600.f, 350.f + V * 1.1f + V * V / 520.f), Moves, bPerson);
		if (Free < BIG_NUMBER)
		{
			FVector2D P, W;
			Locate(Car, 0.f, P, W);
			const float Same = FMath::Max(0.f, float(Moves | W));
			// People at a crossing get a couple of metres; whatever stands in the open road so much that one can steer round it.
			const bool bSolid = Same < 60.f && On.bLane && Left > 1500.f && Car.ShiftAge >= 1.f;
			Keep(bSolid ? FMath::Max(10.f, Free - 260.f) : Free + (bPerson ? 60.f : 0.f), Same);
			if (Free < 90.f) { A = -950.f; }
			if (V < 60.f) { Car.Wait += Dt; }
			Car.bHeld |= bSolid && Free < 900.f;
		}
		if (Free > 1200.f && !Car.bHeld) { Car.Wait = FMath::Max(0.f, Car.Wait - 3.f * Dt); }
		if (Car.Wait > 1.6f && Clock > Car.NextHorn) { Horn(Car, Car.Wait > 6.f); }
		if (Clock > Car.NextThink) { Think(Car); }

		A = FMath::Clamp(A, -950.f, M.Pull);
		const float Before = Car.V;
		Car.V = FMath::Max(0.f, Car.V + A * Dt);
		if (Car.V < 6.f && A < 12.f) { Car.V = 0.f; }
		Car.Stood = Car.V < 20.f ? Car.Stood + Dt : 0.f;
		Car.A = FMath::Lerp(Car.A, Dt > 1e-4f ? (Car.V - Before) / Dt : 0.f, FMath::Min(1.f, Dt * 9.f));
		Car.S += 0.5f * (Before + Car.V) * Dt;
		Car.Brake = FMath::FInterpConstantTo(Car.Brake, A < -70.f || Car.V < 25.f ? 1.f : 0.f, Dt, 9.f);
		while (Car.S > Tracks[Car.Track].Length)
		{
			if (Car.Next == INDEX_NONE) { Car.bLive = false; break; } // the road ends here
			Car.S -= Tracks[Car.Track].Length;
			Car.Prev = Car.Track;
			Car.Track = Car.Next;
			if (Tracks[Car.Track].bLane) { Car.Next = ChooseTurn(Car.Track, Car.Model); }
			else { Car.Next = Tracks[Car.Track].Next[0]; Car.Entered = Clock; }
		}
		if (Car.bLive) { Move(Car, Dt); }
	}
}

void AStreetTraffic::Move(FCar& Car, float Dt)
{
	const FCarModel& M = Table(Car.Model);
	FVector2D F, FWay, R, RWay;
	Locate(Car, M.AxleFront, F, FWay);
	Locate(Car, M.AxleRear, R, RWay);
	const FVector2D Way = (F - R).GetSafeNormal();
	const float Heading = FMath::RadiansToDegrees(FMath::Atan2(Way.Y, Way.X));
	float Lean = 0.f;
	if (Car.ShiftAge < 1.f)
	{
		Car.ShiftAge = FMath::Min(1.f, Car.ShiftAge + Dt * Car.V / Car.ShiftLength);
		Car.Shift = ShiftAt(Car, 0.f);
		Lean = FMath::RadiansToDegrees(FMath::Atan2(ShiftAt(Car, 40.f) - Car.Shift, 40.f));
	}
	const FVector2D Mid = R - Way * M.AxleRear + RightOf(Way) * Car.Shift;
	const float Yaw = Heading + Lean, Turned = Car.bFresh || Dt < 1e-4f ? 0.f : FMath::FindDeltaAngleDegrees(Car.Yaw, Yaw) / Dt;
	Car.Yaw = Yaw;
	const float Bend = Lean == 0.f ? 0.f : FMath::RadiansToDegrees(FMath::Atan2(ShiftAt(Car, M.AxleFront - M.AxleRear) - Car.Shift, M.AxleFront - M.AxleRear)) - Lean;
	const float Point = FMath::RadiansToDegrees(FMath::Atan2(FVector2D::CrossProduct(Way, FWay), FVector2D::DotProduct(Way, FWay))) + Bend * 2.f;
	Car.Steer = FMath::FInterpTo(Car.Steer, FMath::Clamp(Point * 1.25f, -36.f, 36.f), Dt, 9.f);

	// Weight: the nose goes down on the brakes and rocks back when it stops, the body leans out of a bend.
	const float Soft = Car.Model >= 5 ? 0.6f : Car.Model == 1 ? 0.85f : 1.f;
	const float Step = FMath::Min(Dt, 0.05f);
	Spring(Car.Pitch, Car.PitchV, FMath::Clamp(Car.A * 0.0042f * Soft, -3.2f, 1.6f), 8.5f, 0.34f, Step);
	Spring(Car.Roll, Car.RollV, FMath::Clamp(-Car.V * Turned * 0.000085f * Soft, -3.4f, 3.4f), 7.5f, 0.4f, Step);
	Spring(Car.Bounce, Car.BounceV, 0.9f * FMath::Sin(Car.S * 0.0062f + Car.Slot * 2.1f) * FMath::Min(1.f, Car.V / 700.f), 11.f, 0.3f, Step);
	Car.Spin = FMath::Fmod(Car.Spin + Car.V * Dt / M.WheelRadius, UE_TWO_PI);
	// The road falls towards its kerbs; across a junction the two slopes run into each other.
	const FVector2D Off = (Mid - Nodes[Tracks[Car.Track].Node].At) / HalfWidth;
	Car.At = FVector(Mid, RoadZ - Camber * FMath::Min(1., Off.X * Off.X) * FMath::Min(1., Off.Y * Off.Y));
	Car.Old = Car.Pose;
	const FQuat Turn = FRotator(Car.Pitch, Yaw, Car.Roll).Quaternion();
	const FVector Pivot(0.f, 0.f, 42.f);
	Car.Pose = FTransform(Turn, Car.At + Pivot - Turn.RotateVector(Pivot) + FVector(0.f, 0.f, Car.Bounce));
	if (Car.bFresh) { Car.Old = Car.Pose; }
}

void AStreetTraffic::Draw(float Dt)
{
	const FTransform Away(FQuat::Identity, FVector(FVector2D(Middle), RoadZ - 400.f), FVector(0.001f));
	for (int32 m = 0; m < Members.Num(); ++m)
	{
		const FCarModel& M = Models[m];
		UInstancedStaticMeshComponent* Body = Moving[m];
		UInstancedStaticMeshComponent* Rims = WheelMeshes[m] ? MovingWheels[m].Get() : nullptr;
		Now.Reset();
		Was.Reset();
		WheelNow.Reset();
		WheelWas.Reset();
		const FVector StandScale = IsStandIn(m) ? FVector(M.Size.X / 460.f, M.Size.Y / 210.f, M.Size.Z / 150.f) : FVector::OneVector;
		for (const int32 i : Members[m])
		{
			FCar& Car = Cars[i];
			if (!Car.bLive)
			{
				Now.Add(Away);
				Was.Add(Away);
				for (int32 w = 0; w < 4 && Rims; ++w) { WheelNow.Add(Away); WheelWas.Add(Away); }
				continue;
			}
			Now.Add(FTransform(Car.Pose.GetRotation(), Car.Pose.GetLocation(), StandScale));
			Was.Add(FTransform(Car.Old.GetRotation(), Car.Old.GetLocation(), StandScale));
			if (!Car.bPainted || FMath::Abs(Car.Brake - Car.Shown) > 0.04f || (Car.Brake != Car.Shown && (Car.Brake == 0.f || Car.Brake == 1.f)))
			{
				const float Data[] = { Car.Paint.R, Car.Paint.G, Car.Paint.B, Car.Brake };
				Body->SetCustomData(Car.Slot, Data);
				if (!Car.bPainted && Rims) { Rims->SetCustomData(Car.Slot * 4, Car.Slot * 4 + 3, TArray<float>{ Data[0], Data[1], Data[2], 0.f, Data[0], Data[1], Data[2], 0.f, Data[0], Data[1], Data[2], 0.f, Data[0], Data[1], Data[2], 0.f }); }
				Car.Shown = Car.Brake;
				Car.bPainted = true;
			}
			if (Rims)
			{
				// Wheels stay on the road while the body moves on its springs.
				const FQuat Flat(FVector::UpVector, FMath::DegreesToRadians(Car.Yaw));
				const FVector Back = Car.Old.GetLocation() - Car.Pose.GetLocation();
				const FQuat Roll(FVector::RightVector, Car.Spin), Rolled(FVector::RightVector, Car.Spin - Car.V * Dt / M.WheelRadius);
				const FQuat Steer = Flat * FQuat(FVector::UpVector, FMath::DegreesToRadians(Car.Steer));
				for (int32 w = 0; w < 4; ++w)
				{
					const bool bRight = w & 1, bFront = w < 2;
					const FVector At = Car.At + Flat.RotateVector(Hub(m, w));
					// The outside of the wheel is modelled towards +Y; on the left it is turned round and so rolls the other way.
					const FQuat Hand = bRight ? FQuat::Identity : FQuat(FVector::UpVector, UE_PI);
					const FQuat Axle = bFront ? Steer : Flat;
					WheelNow.Add(FTransform(Axle * Roll * Hand, At));
					WheelWas.Add(FTransform(Axle * Rolled * Hand, Car.bFresh ? At : At + FVector(Back.X, Back.Y, 0.)));
				}
			}
			Car.bFresh = false;
		}
		if (Now.Num()) { Body->BatchUpdateInstancesTransforms(0, Now, Was, true, false, true); }
		if (WheelNow.Num()) { Rims->BatchUpdateInstancesTransforms(0, WheelNow, WheelWas, true, false, true); }
	}
	// Parked cars that were bumped rock on their springs until they settle.
	for (int32 i = 0; i < Still.Num(); ++i)
	{
		FStill& One = Still[i];
		if (!One.bRocking) { continue; }
		Spring(One.Rock, One.RockV, 0.f, 10.f, 0.13f, FMath::Min(Dt, 0.05f));
		if (FMath::Abs(One.Rock) < 0.03f && FMath::Abs(One.RockV) < 0.4f) { One.Rock = 0.f; One.bRocking = false; }
		const FQuat Turn = One.Pose.GetRotation() * FRotator(One.Rock * 0.35f, 0.f, One.Rock * One.Side).Quaternion();
		if (UInstancedStaticMeshComponent* Body = Standing[ModelOf(Cars.Num() + i)]) { Body->UpdateInstanceTransform(One.Slot, FTransform(Turn, One.Pose.GetLocation() + FVector(0.f, 0.f, FMath::Abs(One.Rock) * 0.6f), One.Pose.GetScale3D()), true, false, true); }
	}
}

void AStreetTraffic::Shine(float Dt)
{
	// After dark: a card of light on the road before and behind every car, and real lamps on the few closest to the camera.
	const float Night = CityParams ? UKismetMaterialLibrary::GetScalarParameterValue(this, CityParams, TEXT("Night")) : 0.f;
	const bool bDark = Night > 0.02f && Glow;
	if (Glow && Glow->IsVisible() != bDark) { Glow->SetVisibility(bDark); }
	if (!bDark)
	{
		for (USpotLightComponent* Beam : Beams) { if (Beam->IsVisible()) { Beam->SetVisibility(false); } }
		return;
	}
	if (Clock >= NextBeams)
	{
		NextBeams = Clock + 0.25f;
		TArray<TPair<float, int32>, TInlineAllocator<96>> Close;
		for (const int32 i : Order)
		{
			const float Away = FVector::Dist(Cars[i].At, Eye);
			if (Cars[i].bLive && Away < 5500.f) { Close.Emplace(InView(Cars[i].At, 700.f) ? Away : Away + 3000.f, i); }
		}
		Close.Sort([](const TPair<float, int32>& A, const TPair<float, int32>& B) { return A.Key < B.Key; });
		if (Close.Num() > BeamCount) { Close.SetNum(BeamCount); }
		TArray<int32, TInlineAllocator<BeamCount>> Free;
		for (int32 b = 0; b < Beams.Num(); ++b)
		{
			const int32 Found = BeamCar[b] == INDEX_NONE ? INDEX_NONE : Close.IndexOfByPredicate([&](const TPair<float, int32>& One) { return One.Value == BeamCar[b]; });
			if (Found != INDEX_NONE) { Close.RemoveAt(Found); BeamWant[b] = 1.f; }
			else { BeamWant[b] = 0.f; if (BeamOn[b] <= 0.f) { Free.Add(b); } }
		}
		for (int32 k = 0; k < Free.Num(); ++k)
		{
			BeamCar[Free[k]] = k < Close.Num() ? Close[k].Value : INDEX_NONE;
			BeamWant[Free[k]] = k < Close.Num() ? 1.f : 0.f;
		}
	}
	GlowNow.Reset();
	const FTransform Away(FQuat::Identity, FVector(FVector2D(Middle), RoadZ - 400.f), FVector(0.001f));
	for (int32 b = 0; b < Beams.Num(); ++b)
	{
		FCar* Car = Cars.IsValidIndex(BeamCar[b]) && Cars[BeamCar[b]].bLive ? &Cars[BeamCar[b]] : nullptr;
		BeamOn[b] = Car ? FMath::FInterpConstantTo(BeamOn[b], BeamWant[b], Dt, 3.f) : 0.f;
		if (!Car) { BeamCar[b] = INDEX_NONE; }
		const bool bOn = BeamOn[b] > 0.f;
		if (Beams[b]->IsVisible() != bOn) { Beams[b]->SetVisibility(bOn); }
		if (!bOn) { continue; }
		const FVector Size = Table(Car->Model).Size;
		Beams[b]->SetWorldLocationAndRotation(Car->Pose.TransformPosition(FVector(Size.X * 0.5 + 8., 0., 76.)), Car->Pose.GetRotation() * FRotator(-5.5f, 0.f, 0.f).Quaternion());
		Beams[b]->SetIntensity(BeamPower * Night * BeamOn[b]);
	}
	bool bLit = false;
	for (int32 i = 0; i < Cars.Num(); ++i)
	{
		FCar& Car = Cars[i];
		if (!Car.bLive || FVector::DistSquared2D(Car.At, Eye) > FMath::Square(13000.f)) { GlowNow.Add(Away); GlowNow.Add(Away); continue; }
		const FVector Size = Table(Car.Model).Size, Way = Car.Pose.GetRotation().GetAxisX().GetSafeNormal2D();
		const FQuat Flat(FVector::UpVector, FMath::DegreesToRadians(Car.Yaw)), Back(FVector::UpVector, FMath::DegreesToRadians(Car.Yaw + 180.f));
		GlowNow.Add(FTransform(Flat, Car.At + Way * (Size.X * 0.5 + 750.) + FVector(0., 0., 3.), FVector(15., 8.4, 1.)));
		GlowNow.Add(FTransform(Back, Car.At - Way * (Size.X * 0.5 + 205.) + FVector(0., 0., 3.), FVector(4.2, 4.2, 1.)));
		const float Rear = 0.22f + 0.78f * Car.Brake;
		if (FMath::Abs(Rear - Car.GlowRear) > 0.02f) { Car.GlowRear = Rear; Glow->SetCustomDataValue(i * 2 + 1, 1, Rear); bLit = true; }
	}
	Glow->BatchUpdateInstancesTransforms(0, GlowNow, true, bLit, true);
}

void AStreetTraffic::Horn(FCar& Car, bool bLong)
{
	Car.NextHorn = Clock + Rng.FRandRange(3.f, 9.f);
	if (!HornClip || Clock < NextHonk || FVector::DistSquared(Car.At, Eye) > FMath::Square(9000.)) { return; }
	NextHonk = Clock + 0.7f;
	UGameplayStatics::PlaySoundAtLocation(this, HornClip, Car.At + FVector(0.f, 0.f, 90.f), 0.55f * FHeroSettings::Get().EffectsVolume(), (Car.Model >= 5 ? 0.72f : 1.f) * (bLong ? 0.96f : 1.04f) * Rng.FRandRange(0.92f, 1.1f));
}

// ---------------------------------------------------------------------------
// Being hit

const FTransform& AStreetTraffic::PoseOf(int32 Any) const { return Any < Cars.Num() ? Cars[Any].Pose : Still[Any - Cars.Num()].Pose; }
int32 AStreetTraffic::ModelOf(int32 Any) const { return Any < Cars.Num() ? Cars[Any].Model : FMath::Clamp(Parked[Any - Cars.Num()].Model, 0, ModelCount - 1); }
bool AStreetTraffic::Exists(int32 Any) const { return Any < Cars.Num() ? Cars[Any].bLive : Still.IsValidIndex(Any - Cars.Num()) && !Still[Any - Cars.Num()].bGone; }

float AStreetTraffic::Reach(const FTransform& Pose, int32 Model, const FVector& At)
{
	const FVector Size = Table(Model).Size, Local = Pose.InverseTransformPositionNoScale(At);
	const FVector Inside(FMath::Clamp(Local.X, -Size.X * 0.5, Size.X * 0.5), FMath::Clamp(Local.Y, -Size.Y * 0.5, Size.Y * 0.5), FMath::Clamp(Local.Z, 0., Size.Z));
	return FVector::Dist(Local, Inside);
}

template <class T>
void AStreetTraffic::Each(const FVector& At, float Range, T Visit)
{
	for (int32 i = 0, Num = Cars.Num() + Still.Num(); i < Num; ++i)
	{
		if (!Exists(i) || FVector::DistSquared(PoseOf(i).GetLocation(), At) > FMath::Square(Range + 750.f)) { continue; }
		const float Away = Reach(PoseOf(i), ModelOf(i), At);
		if (Away < Range) { Visit(i, Away); }
	}
}

void AStreetTraffic::Hide(int32 Any)
{
	if (Any < Cars.Num()) { Cars[Any].bLive = false; }
	else
	{
		const int32 i = Any - Cars.Num(), m = ModelOf(Any);
		Still[i].bGone = true;
		Still[i].bRocking = false;
		const FTransform Gone(FQuat::Identity, Still[i].Pose.GetLocation() - FVector(0.f, 0.f, 400.f), FVector(0.001f));
		if (Standing[m]) { Standing[m]->UpdateInstanceTransform(Still[i].Slot, Gone, true, false, true); }
		for (int32 w = 0; w < 4 && StandingWheels[m]; ++w) { StandingWheels[m]->UpdateInstanceTransform(Still[i].Slot * 4 + w, Gone, true, false, true); }
	}
	for (FSolid& Solid : Solids)
	{
		if (Solid.Car == Any) { Solid.Car = INDEX_NONE; Solid.Box->SetCollisionEnabled(ECollisionEnabled::NoCollision); }
	}
}

void AStreetTraffic::Mend()
{
	// Whoever comes back to a street where he threw the parked cars about finds new ones there.
	for (int32 i = 0; i < Still.Num(); ++i)
	{
		FStill& One = Still[i];
		if (!One.bGone || FVector::DistSquared2D(One.Pose.GetLocation(), Middle) < FMath::Square(16000.)) { continue; }
		const FVector At = One.Pose.GetLocation();
		if (Wild.ContainsByPredicate([&](const TWeakObjectPtr<AStreetCar>& Car) { return Car.IsValid() && FVector::DistSquared2D(Car->GetActorLocation(), At) < FMath::Square(900.); })) { continue; }
		const int32 m = ModelOf(Cars.Num() + i);
		One.bGone = false;
		One.Health = Models[m].Health;
		One.Rock = One.RockV = 0.f;
		if (Standing[m]) { Standing[m]->UpdateInstanceTransform(One.Slot, One.Pose, true, false, true); }
		for (int32 w = 0; w < 4 && StandingWheels[m]; ++w) { StandingWheels[m]->UpdateInstanceTransform(One.Slot * 4 + w, FTransform(FRotator(0.f, w & 1 ? 0.f : 180.f, 0.f), Hub(m, w)) * One.Pose, true, false, true); }
	}
}

AStreetCar* AStreetTraffic::TearLoose(int32 Any)
{
	Wild.RemoveAll([](const TWeakObjectPtr<AStreetCar>& Car) { return !Car.IsValid() || Car->IsActorBeingDestroyed(); });
	if (Wild.Num() >= WildMost)
	{
		// The burnt-out one nobody is looking at gives way, then the one that has lain longest.
		AStreetCar* Spare = nullptr;
		float Best = 4.f;
		for (const TWeakObjectPtr<AStreetCar>& Car : Wild)
		{
			const float Score = Car->GetIdle() * (Car->IsWreck() ? 2.f : 1.f) + (Car->WasRecentlyRendered(0.5f) ? 0.f : 60.f);
			if (Score > Best) { Best = Score; Spare = Car.Get(); }
		}
		if (!Spare) { return nullptr; }
		Wild.Remove(Spare);
		Spare->Destroy();
	}
	const FTransform Pose = PoseOf(Any);
	const int32 Model = ModelOf(Any);
	const bool bMoving = Any < Cars.Num();
	const float Speed = bMoving ? Cars[Any].V : 0.f, Health = bMoving ? Cars[Any].Health : Still[Any - Cars.Num()].Health;
	const FLinearColor Paint = bMoving ? Cars[Any].Paint : Parked[Any - Cars.Num()].Paint;
	Hide(Any);
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AStreetCar* Car = GetWorld()->SpawnActor<AStreetCar>(Pose.GetLocation(), Pose.Rotator(), Params);
	if (!Car) { return nullptr; }
	Car->Dress(Model, Paint, Health, Pose, Speed);
	Wild.Add(Car);
	return Car;
}

void AStreetTraffic::Rock(int32 Any, const FVector& From, float Speed)
{
	const float Side = (PoseOf(Any).GetLocation() - From | PoseOf(Any).GetRotation().GetAxisY()) > 0. ? 1.f : -1.f;
	if (Any < Cars.Num()) { Cars[Any].RollV += Side * Speed * 0.05f; Cars[Any].BounceV += Speed * 0.04f; return; }
	FStill& One = Still[Any - Cars.Num()];
	One.Side = 1.f;
	One.RockV += Side * FMath::Min(Speed * 0.055f, 55.f);
	One.bRocking = true;
}

bool AStreetTraffic::Strike(const FVector& At, float Range, const FVector& Impulse, float Damage)
{
	const bool bOutwards = Impulse.SizeSquared2D() < 1.f;
	TArray<TPair<float, int32>> Hit;
	Each(At, Range, [&](int32 i, float Away) { Hit.Emplace(Away, i); });
	Hit.Sort([](const TPair<float, int32>& A, const TPair<float, int32>& B) { return A.Key < B.Key; });
	bool bAny = false;
	const auto Blow = [&](AStreetCar* Car, const FVector& Mid, float Away)
	{
		const float Fade = 1.f - 0.6f * FMath::Clamp(Away / FMath::Max(Range, 1.f), 0.f, 1.f);
		const FVector Kick = bOutwards ? ((Mid - At).GetSafeNormal2D() + FVector(0.f, 0.f, 0.55f)).GetSafeNormal() * Impulse.Size() : Impulse;
		Car->Take(At, Kick * Fade, Damage * Fade);
		bAny = true;
	};
	for (const TWeakObjectPtr<AStreetCar>& Loose : TArray<TWeakObjectPtr<AStreetCar>>(Wild))
	{
		if (!Loose.IsValid()) { continue; }
		const FVector Mid = Loose->GetBody()->Bounds.Origin;
		const float Away = Reach(Loose->GetPose(), Loose->GetModel(), At);
		if (Away < Range) { Blow(Loose.Get(), Mid, Away); }
	}
	for (const TPair<float, int32>& One : Hit)
	{
		if (AStreetCar* Car = TearLoose(One.Value)) { Blow(Car, Car->GetActorLocation(), One.Key); }
	}
	return bAny;
}

int32 AStreetTraffic::Shove(const FVector& Center, float Range, float Speed, float UpBias)
{
	int32 Count = 0;
	const float Time = GetWorld()->GetTimeSeconds();
	const auto Push = [&](const FVector& Mid, float Away) { return ((Mid - Center).GetSafeNormal2D() + FVector(0.f, 0.f, UpBias)).GetSafeNormal() * (Speed * (1.f - FMath::Clamp(Away / Range, 0.f, 0.7f))); };
	for (const TWeakObjectPtr<AStreetCar>& Loose : TArray<TWeakObjectPtr<AStreetCar>>(Wild))
	{
		if (!Loose.IsValid()) { continue; }
		const FVector Mid = Loose->GetBody()->Bounds.Origin;
		const float Away = Reach(Loose->GetPose(), Loose->GetModel(), Center);
		if (Away < Range) { const FVector Kick = Push(Mid, Away); Loose->Take(Center, Kick * 0.62f, Kick.Size() * 0.035f); ++Count; }
	}
	Each(Center, Range, [&](int32 i, float Away)
	{
		float& Next = i < Cars.Num() ? Cars[i].NextBlow : Still[i - Cars.Num()].NextBlow;
		if (Time < Next) { return; }
		Next = Time + 0.2f;
		++Count;
		const FVector Kick = Push(PoseOf(i).GetLocation(), Away);
		const float Force = Kick.Size(), Heavy = Table(ModelOf(i)).Mass / 1500.f;
		float& Health = i < Cars.Num() ? Cars[i].Health : Still[i - Cars.Num()].Health;
		if (Force < 760.f * FMath::Pow(Heavy, 0.3f) && Health > 40.f) { Health -= Force * 0.02f; Rock(i, Center, Force); return; }
		if (AStreetCar* Car = TearLoose(i)) { Car->Take(Center, Kick * 0.62f, Force * 0.035f); }
		else { Rock(i, Center, Force); }
	});
	return Count;
}

int32 AStreetTraffic::Loosen(const FVector& At, float Range)
{
	int32 Count = 0;
	Each(At, Range, [&](int32 i, float) { Count += TearLoose(i) != nullptr; });
	return Count;
}

UPrimitiveComponent* AStreetTraffic::Lift(const FVector& From, const FVector& Way, float Range, float Best, const AActor* Hero)
{
	int32 Pick = INDEX_NONE;
	Each(From, Range, [&](int32 i, float)
	{
		const FVector Mid = PoseOf(i).GetLocation() + FVector(0.f, 0.f, Table(ModelOf(i)).Size.Z * 0.5f), To = Mid - From;
		const float Score = float(Way | To.GetSafeNormal()) - 0.000035f * To.Size();
		if (Score <= Best) { return; }
		FHitResult Wall;
		FCollisionQueryParams Query(SCENE_QUERY_STAT(CarSight), false, Hero);
		Query.AddIgnoredActor(this);
		if (GetWorld()->LineTraceSingleByChannel(Wall, From, Mid, ECC_Visibility, Query)) { return; }
		Best = Score;
		Pick = i;
	});
	AStreetCar* Car = Pick == INDEX_NONE ? nullptr : TearLoose(Pick);
	return Car ? Car->GetBody() : nullptr;
}

void AStreetTraffic::TickSolids()
{
	const float Time = GetWorld()->GetTimeSeconds(); // not Clock: the hero walks on while time stands still for the cars
	if (Time >= NextSolids)
	{
		// The nearest cars are solid; whoever is still near keeps the box it has, so one can ride on a roof.
		NextSolids = Time + 0.15f;
		TArray<TPair<float, int32>, TInlineAllocator<64>> Close;
		for (int32 i = 0, Num = Cars.Num() + Still.Num(); i < Num; ++i)
		{
			const float Away = Exists(i) ? FVector::DistSquared(PoseOf(i).GetLocation(), Middle) : BIG_NUMBER;
			if (Away < FMath::Square(3500.f)) { Close.Emplace(Away, i); }
		}
		Close.Sort([](const TPair<float, int32>& A, const TPair<float, int32>& B) { return A.Key < B.Key; });
		if (Close.Num() > SolidCount) { Close.SetNum(SolidCount); }
		for (FSolid& Solid : Solids)
		{
			const int32 Found = Solid.Car == INDEX_NONE ? INDEX_NONE : Close.IndexOfByPredicate([&](const TPair<float, int32>& One) { return One.Value == Solid.Car; });
			if (Found != INDEX_NONE) { Close.RemoveAtSwap(Found); }
			else if (Solid.Car != INDEX_NONE) { Solid.Car = INDEX_NONE; Solid.Box->SetCollisionEnabled(ECollisionEnabled::NoCollision); }
		}
		for (FSolid& Solid : Solids)
		{
			if (Close.IsEmpty()) { break; }
			if (Solid.Car != INDEX_NONE) { continue; }
			Solid.Car = Close.Pop(EAllowShrinking::No).Value;
			const FVector Size = Table(ModelOf(Solid.Car)).Size;
			Solid.Box->SetBoxExtent(FVector(Size.X * 0.49, Size.Y * 0.47, Size.Z * 0.47), false);
			Solid.Box->SetWorldLocationAndRotation(PoseOf(Solid.Car).TransformPosition(FVector(0., 0., Size.Z * 0.49)), PoseOf(Solid.Car).GetRotation(), false, nullptr, ETeleportType::TeleportPhysics);
			Solid.Box->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
		}
	}
	for (const FSolid& Solid : Solids)
	{
		if (Solid.Car == INDEX_NONE || Solid.Car >= Cars.Num() || (Cars[Solid.Car].V < 1.f && Cars[Solid.Car].Old.Equals(Cars[Solid.Car].Pose, 0.05))) { continue; }
		const FTransform& Pose = Cars[Solid.Car].Pose;
		Solid.Box->SetWorldLocationAndRotation(Pose.TransformPosition(FVector(0., 0., Table(Cars[Solid.Car].Model).Size.Z * 0.49)), Pose.GetRotation());
	}
}

void AStreetTraffic::Trample()
{
	// The titan and the mech walk through cars, not round them; so does anyone who drops on one from the sky.
	ACharacter* Hero = Cast<ACharacter>(UGameplayStatics::GetPlayerPawn(this, 0));
	if (!Hero || !Hero->GetActorEnableCollision()) { return; }
	const UCapsuleComponent* Body = Hero->GetCapsuleComponent();
	const float Wide = Body->GetScaledCapsuleRadius(), High = Body->GetScaledCapsuleHalfHeight();
	const FVector Feet = Hero->GetActorLocation() - FVector(0.f, 0.f, High), Speed = Hero->GetVelocity();
	const UCharacterMovementComponent* Legs = Hero->GetCharacterMovement();
	const float Fall = LastFall;
	LastFall = Legs->IsMovingOnGround() ? 0.f : -Speed.Z;
	if (Wide < 65.f)
	{
		const UPrimitiveComponent* Floor = Legs->IsMovingOnGround() ? Legs->CurrentFloor.HitResult.GetComponent() : nullptr;
		if (Fall < 1500.f || !Floor || Floor->GetOwner() != this) { return; }
		for (const FSolid& Solid : Solids)
		{
			if (Solid.Box != Floor || Solid.Car == INDEX_NONE) { continue; }
			if (AStreetCar* Car = TearLoose(Solid.Car)) { Car->Take(Feet, FVector(0.f, 0.f, -260.f), 90.f); }
			return;
		}
		return;
	}
	const FVector Kick = Speed.GetSafeNormal2D() * FMath::Clamp(float(Speed.Size2D()) * 0.9f, 260.f, 1500.f) + FVector(0.f, 0.f, 190.f);
	for (int32 i = 0; i < Solids.Num(); ++i)
	{
		const int32 Any = Solids[i].Car;
		if (Any == INDEX_NONE || !Exists(Any)) { continue; }
		const FVector Low = Feet + FVector(0.f, 0.f, FMath::Clamp(PoseOf(Any).GetLocation().Z + 60.f - Feet.Z, 0.f, High));
		if (Reach(PoseOf(Any), ModelOf(Any), Low) > Wide + 25.f || (Speed.Size() < 60.f && Fall < 300.f)) { continue; }
		if (AStreetCar* Car = TearLoose(Any)) { Car->Take(Low, Kick, Fall > 900.f ? 150.f : 55.f); }
	}
}

// ---------------------------------------------------------------------------

void AStreetTraffic::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (bStale) { Rebuild(); }
	if (Tracks.IsEmpty()) { return; }
	const double Began = FPlatformTime::Seconds();
	const float Dt = FMath::Min(DeltaSeconds, 0.1f);
	Clock += Dt;
	TickSignals();
	LookAround();
	Populate();
	Drive(Dt);
	TickSolids();
	Trample();
	Draw(Dt);
	Shine(Dt);
	Cost += FPlatformTime::Seconds() - Began;
	++CostFrames;
}

double AStreetTraffic::TakeCost()
{
	const double Average = CostFrames ? Cost * 1000. / CostFrames : 0.;
	Cost = 0.;
	CostFrames = 0;
	return Average;
}

FString AStreetTraffic::Report() const
{
	int32 Live = 0, Slow = 0, Waiting = 0, Inside = 0;
	float Speed = 0.f;
	for (const FCar& Car : Cars)
	{
		if (!Car.bLive) { continue; }
		++Live;
		Slow += Car.V < 30.f;
		Waiting += Car.Wait > 0.5f;
		Inside += !Tracks[Car.Track].bLane;
		Speed += Car.V;
	}
	int32 Loose = 0, Wrecks = 0;
	for (const TWeakObjectPtr<AStreetCar>& Car : Wild) { Loose += Car.IsValid(); Wrecks += Car.IsValid() && Car->IsWreck(); }
	return FString::Printf(TEXT("%d cars, %d standing, %d held up by someone, %d in junctions, mean %.0f cm/s, %d things in the road, %d loose, %d wrecks"), Live, Slow, Waiting, Inside, Live ? Speed / Live : 0.f, Things.Num(), Loose, Wrecks);
}

// ---------------------------------------------------------------------------
// A car on the loose

AStreetCar::AStreetCar()
{
	PrimaryActorTick.bCanEverTick = true;
	// The boxes are sized and switched on in Dress.
	Body = CreateDefaultSubobject<UBoxComponent>(TEXT("Body"));
	Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	RootComponent = Body;
	Cabin = CreateDefaultSubobject<UBoxComponent>(TEXT("Cabin"));
	Cabin->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Cabin->SetupAttachment(Body);
	Shell = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Shell"));
	Wheels = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Wheels"));
	for (UInstancedStaticMeshComponent* Part : { Shell.Get(), Wheels.Get() })
	{
		Part->SetupAttachment(Body);
		Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Part->SetNumCustomDataFloats(4);
		Part->bAffectDistanceFieldLighting = false;
		Part->SetReceivesDecals(false);
		Part->SetCanEverAffectNavigation(false);
	}
	Tags.Add(TEXT("StreetCar"));
}

UPrimitiveComponent* AStreetCar::GetBody() const { return Body; }

FTransform AStreetCar::GetPose() const
{
	return FTransform(Body->GetComponentQuat(), Body->GetComponentLocation() - Body->GetUpVector() * (AStreetTraffic::Table(Model).Size.Z * 0.3f));
}

void AStreetCar::Dress(int32 InModel, const FLinearColor& InPaint, float InHealth, const FTransform& Pose, float Speed)
{
	Model = InModel;
	Paint = InPaint;
	Health = InHealth;
	const FCarModel& M = AStreetTraffic::Table(Model);
	const AStreetTraffic* City = AStreetTraffic::Get(GetWorld());
	if (!City) { return; }
	const FVector Size = M.Size;
	const bool bTall = Size.Z > 200.f;
	const FTransform Mid(Pose.GetRotation(), Pose.TransformPosition(FVector(0., 0., Size.Z * 0.3 + 2.)));
	SetActorTransform(FTransform(Mid.GetRotation(), Mid.GetLocation()), false, nullptr, ETeleportType::ResetPhysics);
	Body->SetBoxExtent(FVector(Size.X * 0.485, Size.Y * 0.47, Size.Z * 0.28), false);
	Cabin->SetBoxExtent(FVector(Size.X * (bTall ? 0.47 : 0.27), Size.Y * 0.40, Size.Z * 0.2), false);
	Cabin->SetRelativeLocation(FVector(bTall ? 0. : -Size.X * 0.05, 0., Size.Z * 0.47));

	UStaticMesh* Mesh = City->BodyMesh(Model);
	const bool bStandIn = City->IsStandIn(Model);
	Shell->SetStaticMesh(Mesh);
	Shell->SetRelativeLocation(FVector(0., 0., -Size.Z * 0.3));
	Shell->AddInstance(FTransform(FQuat::Identity, FVector::ZeroVector, bStandIn ? FVector(Size.X / 460., Size.Y / 210., Size.Z / 150.) : FVector::OneVector));
	const float Data[] = { Paint.R, Paint.G, Paint.B, 0.f };
	Shell->SetCustomData(0, Data);
	if (bStandIn) { for (int32 i = 0; i < Shell->GetNumMaterials(); ++i) { Shell->SetMaterial(i, HeroVisuals::MakeSolid(this, Paint, 0.4f, 0.3f)); } }
	if (UStaticMesh* Wheel = City->WheelMesh(Model))
	{
		Wheels->SetStaticMesh(Wheel);
		Wheels->SetRelativeLocation(Shell->GetRelativeLocation());
		for (int32 w = 0; w < 4; ++w) { Wheels->AddInstance(FTransform::Identity); Wheels->SetCustomData(w, Data); }
		PlaceWheels();
	}

	static TWeakObjectPtr<UPhysicalMaterial> Steel;
	if (!Steel.IsValid())
	{
		Steel = NewObject<UPhysicalMaterial>();
		Steel->Friction = 0.42f;
		Steel->Restitution = 0.22f;
		Steel->AddToRoot();
	}
	for (UBoxComponent* Box : { Body.Get(), Cabin.Get() })
	{
		Box->SetPhysMaterialOverride(Steel.Get());
		Box->SetNotifyRigidBodyCollision(true);
		Box->SetCanEverAffectNavigation(false);
		Box->OnComponentHit.AddDynamic(this, &AStreetCar::OnBump);
	}
	Body->SetSimulatePhysics(true);
	Body->SetCollisionProfileName(TEXT("PhysicsActor"));
	Body->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	Cabin->SetCollisionProfileName(TEXT("PhysicsActor"));
	Cabin->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	Body->SetMassOverrideInKg(NAME_None, M.Mass);
	Body->SetCenterOfMass(FVector(Size.X * 0.04, 0., -Size.Z * 0.1));
	Body->SetAngularDamping(0.35f);
	Body->SetLinearDamping(0.03f);
	Body->SetPhysicsMaxAngularVelocityInDegrees(420.f);
	RollSpeed = Speed / M.WheelRadius;
	LastVelocity = Pose.GetRotation().GetAxisX() * Speed;
	Body->SetPhysicsLinearVelocity(LastVelocity);
}

void AStreetCar::PlaceWheels()
{
	if (!Wheels->GetStaticMesh()) { return; }
	for (int32 w = 0; w < 4; ++w)
	{
		const bool bRight = w & 1;
		const FQuat Turn = FQuat(FVector::RightVector, Roll) * (bRight ? FQuat::Identity : FQuat(FVector::UpVector, UE_PI));
		Wheels->UpdateInstanceTransform(w, FTransform(Turn, AStreetTraffic::Hub(Model, w), FVector(WheelsLeft & (1 << w) ? 1.f : 0.001f)), false, w == 3, true);
	}
}

void AStreetCar::Take(const FVector& At, const FVector& Kick, float Damage)
{
	Idle = 0.f;
	const float Force = Kick.Size(), Time = GetWorld()->GetTimeSeconds();
	const FCarModel& M = AStreetTraffic::Table(Model);
	// A bus is harder to throw than a taxi, but not by as much as its weight.
	const FVector Push = Kick * FMath::Pow(1500.f / M.Mass, 0.35f);
	Body->WakeAllRigidBodies();
	Body->AddImpulse(Push, NAME_None, true);
	const FVector Arm = (At - Body->GetCenterOfMass()).GetClampedToMaxSize(M.Size.X * 0.5f);
	const FVector Twist = (Arm ^ Push) * (0.00042f * FMath::Square(480.f / M.Size.X)) + Body->GetForwardVector() * (((Push | Body->GetRightVector()) > 0. ? 0.05f : -0.05f) * FMath::Min(Force, 1600.f));
	Body->AddAngularImpulseInDegrees(Twist.GetClampedToMaxSize(210.), NAME_None, true);
	if (bWreck) { return; }
	Health -= Damage;
	if (Damage > 6.f && Force > 250.f && Time > NextSpark)
	{
		NextSpark = Time + 0.16f;
		const FVector Mid = Body->GetComponentLocation();
		const FVector Side = (At - Mid).GetSafeNormal(SMALL_NUMBER, FVector::UpVector);
		APowerEffect::Shower(GetWorld(), Mid + Side * FMath::Min(FVector::Dist(At, Mid), M.Size.Y * 0.6), Side + FVector(0., 0., 0.5), FMath::GetMappedRangeValueClamped(FVector2f(300.f, 1800.f), FVector2f(0.6f, 1.7f), Force));
		AHeroFX::Sound(GetWorld(), At, Force > 900.f ? EHeroCue::Breaker : EHeroCue::Strike, 0.72f);
	}
	if (Health <= 0.f) { Ignite(FMath::FRandRange(0.25f, 0.7f)); }
	else if (Health < M.Health * 0.38f) { Ignite(FMath::FRandRange(4.5f, 7.5f)); }
}

void AStreetCar::Ignite(float Seconds)
{
	if (bWreck) { return; }
	Fuse = bBurning ? FMath::Min(Fuse, Seconds) : Seconds;
	if (bBurning) { return; }
	bBurning = true;
	Fire = APowerEffect::Ablaze(this, Body, FVector(AStreetTraffic::Table(Model).Size.X * 0.3f, 0.f, AStreetTraffic::Table(Model).Size.Z * 0.22f), 120.f, 60.f);
}

void AStreetCar::Explode()
{
	if (bWreck) { return; }
	bWreck = true;
	bBurning = false;
	Idle = 0.f;
	const FCarModel& M = AStreetTraffic::Table(Model);
	const FVector Mid = Body->GetComponentLocation();
	UWorld* World = GetWorld();
	AStreetTraffic* City = AStreetTraffic::Get(World);
	const float Size = 215.f * FMath::Pow(M.Mass / 1500.f, 0.22f), Ground = City ? City->RoadZ : 0.f;
	const bool bLow = Mid.Z - Ground < 260.f;
	APowerEffect::Blast(World, bLow ? FVector(Mid.X, Mid.Y, Ground + 12.f) : Mid, Size, EBlastHue::Fire, bLow);
	AHeroFX::Sound(World, Mid, EHeroCue::Rupture, FMath::FRandRange(0.78f, 0.92f));
	AHeroCinema::Impact(this, Mid, 0.85f);
	if (bLow) { AGroundScar::Leave(World, FVector(Mid.X, Mid.Y, Ground + 60.f), Size * 1.35f, 26.f, FLinearColor(1.f, 0.3f, 0.06f)); }
	if (Fire.IsValid()) { Fire->Finish(0.4f); }
	Fire = APowerEffect::Ablaze(this, Body, FVector(0.f, 0.f, M.Size.Z * 0.1f), 165.f, 15.f);

	// What is left: a black shell, a little flatter, without some of its wheels.
	const FVector Squash = Shell->GetStaticMesh() == HeroVisuals::Cube() ? FVector::OneVector : FVector(1., 1., 0.9);
	FTransform Was;
	Shell->GetInstanceTransform(0, Was, false);
	Shell->UpdateInstanceTransform(0, FTransform(Was.GetRotation(), Was.GetLocation(), Was.GetScale3D() * Squash), false, true, true);
	static TWeakObjectPtr<UMaterialInterface> Burnt;
	if (!Burnt.IsValid()) { Burnt = LoadIfThere<UMaterialInterface>(TEXT("/Game/City/Cars/M_CarBurnt")); }
	for (UInstancedStaticMeshComponent* Part : { Shell.Get(), Wheels.Get() })
	{
		if (!Part->GetStaticMesh()) { continue; }
		const TArray<FName> Slots = Part->GetMaterialSlotNames();
		for (int32 i = 0; i < Part->GetNumMaterials(); ++i)
		{
			const FString Slot = Slots.IsValidIndex(i) ? Slots[i].ToString() : FString();
			// As a metal the soot loses the four per cent of the sky that every dull surface throws back: in the sun that made it grey.
			UMaterialInterface* Soot = Slot.Contains(TEXT("Glass")) || !Burnt.IsValid() ? HeroVisuals::MakeSolid(this, FLinearColor(0.004f, 0.004f, 0.004f), 1.f, 0.95f) : Burnt.Get();
			Part->SetMaterial(i, Soot);
		}
	}
	if (Wheels->GetStaticMesh())
	{
		for (int32 w = 0; w < 4; ++w)
		{
			if (FMath::FRand() > 0.45f) { continue; }
			WheelsLeft &= ~(1 << w);
			FTransform At;
			Wheels->GetInstanceTransform(w, At, true);
			UStaticMeshComponent* Part = NewObject<UStaticMeshComponent>(this);
			Part->SetStaticMesh(Wheels->GetStaticMesh());
			for (int32 i = 0; i < Wheels->GetNumMaterials(); ++i) { Part->SetMaterial(i, Wheels->GetMaterial(i)); }
			Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Part->SetReceivesDecals(false);
			Part->SetUsingAbsoluteLocation(true);
			Part->SetUsingAbsoluteRotation(true);
			Part->SetUsingAbsoluteScale(true);
			Part->SetupAttachment(Body);
			Part->RegisterComponent();
			Part->SetWorldLocationAndRotation(At.GetLocation(), At.GetRotation());
			const FVector Out = (At.GetLocation() - Mid).GetSafeNormal2D();
			Flung.Add({ Part, Out * FMath::FRandRange(380.f, 900.f) + FVector(0.f, 0.f, FMath::FRandRange(500.f, 950.f)), FRotator(FMath::FRandRange(-500.f, -200.f), FMath::FRandRange(-160.f, 160.f), 0.f), 0 });
		}
		PlaceWheels();
	}

	Body->WakeAllRigidBodies();
	Body->AddImpulse(FVector(FMath::FRandRange(-110.f, 110.f), FMath::FRandRange(-110.f, 110.f), 560.f * FMath::Pow(1500.f / M.Mass, 0.4f)), NAME_None, true);
	Body->AddAngularImpulseInDegrees(Body->GetForwardVector() * FMath::FRandRange(-150.f, 150.f) + Body->GetRightVector() * FMath::FRandRange(-75.f, 75.f), NAME_None, true);

	// The hero gets the credit for whatever stood beside it.
	if (ACombatCharacter* Hero = Cast<ACombatCharacter>(UGameplayStatics::GetPlayerPawn(this, 0)))
	{
		FCombatHit Hit;
		Hit.Damage = 42.f;
		Hit.StunTime = 0.7f;
		HeroCombat::HitSphere(Hero, Mid, Size * 2.4f, Hit, 950.f, 420.f);
	}
	if (UCrowdField* Crowd = World->GetSubsystem<UCrowdField>()) { Crowd->Fright(Mid, 2600.f); }
	if (City) { City->Strike(Mid, Size * 1.9f, FVector(0.f, 0.f, 430.f), 62.f); }
}

void AStreetCar::Carry()
{
	Carried = GetWorld()->GetTimeSeconds() + 0.12f;
	Idle = 0.f;
}

void AStreetCar::OnBump(UPrimitiveComponent*, AActor* Other, UPrimitiveComponent*, FVector NormalImpulse, const FHitResult& Hit)
{
	const float Time = GetWorld()->GetTimeSeconds(), Mass = AStreetTraffic::Table(Model).Mass;
	const float Blow = NormalImpulse.Size() / Mass, Speed = LastVelocity.Size();
	const FVector Off = Hit.ImpactNormal.GetSafeNormal(SMALL_NUMBER, FVector::UpVector);
	if (Blow > 240.f && Speed > 140.f && Time > NextSpark)
	{
		NextSpark = Time + 0.14f;
		Idle = 0.f;
		APowerEffect::Shower(GetWorld(), Hit.ImpactPoint, Off + LastVelocity.GetSafeNormal() * 0.8 + FVector(0., 0., 0.25), FMath::GetMappedRangeValueClamped(FVector2f(240.f, 1500.f), FVector2f(0.5f, 1.7f), Blow));
		AHeroFX::Sound(GetWorld(), Hit.ImpactPoint, Blow > 700.f ? EHeroCue::Breaker : EHeroCue::Strike, FMath::FRandRange(0.6f, 0.75f));
		AHeroCinema::Impact(this, Hit.ImpactPoint, FMath::Min(0.7f, Blow / 2000.f));
		if (!bWreck && Time > Carried)
		{
			// By its energy: a punched car hits the wall and burns, one thrown the length of the street is finished.
			Health -= FMath::Square(Blow) * 2.8e-5f;
			if (Health <= 0.f) { Ignite(FMath::FRandRange(0.12f, 0.5f)); }
			else if (Health < AStreetTraffic::Table(Model).Health * 0.38f) { Ignite(FMath::FRandRange(3.5f, 6.5f)); }
		}
	}
	else if (Speed > 420.f && Time > NextScrape && (bWreck || Body->GetUpVector().Z < 0.75f))
	{
		// Steel on asphalt.
		NextScrape = Time + 0.1f;
		APowerEffect::Shower(GetWorld(), Hit.ImpactPoint, Off * 0.4 - LastVelocity.GetSafeNormal() * 0.4 + FVector(0., 0., 0.3), FMath::Clamp(Speed / 2200.f, 0.25f, 0.6f));
	}
	if (Speed > 520.f && Time > NextHurt)
	{
		// Whatever it lands on or runs into: a pile-up, or a robot.
		if (Other && Other->IsA<AStreetTraffic>())
		{
			NextHurt = Time + 0.1f;
			static_cast<AStreetTraffic*>(Other)->Strike(Hit.ImpactPoint, 45.f, LastVelocity * 0.5f + FVector(0.f, 0.f, 90.f), Speed * (Time > Carried ? 0.045f : 0.012f));
		}
		else if (ACombatCharacter* Victim = Cast<ACombatCharacter>(Other))
		{
			ACombatCharacter* Hero = Cast<ACombatCharacter>(UGameplayStatics::GetPlayerPawn(this, 0));
			if (Hero && Victim->Team != Hero->Team)
			{
				NextHurt = Time + 0.25f;
				FCombatHit Dent;
				Dent.Damage = FMath::Min(70.f, Speed * 0.03f);
				Dent.StunTime = 0.6f;
				Dent.Knockback = LastVelocity.GetClampedToMaxSize(1200.) * 0.7 + FVector(0., 0., 260.);
				Victim->ReceiveHit(Dent, Hero);
			}
		}
	}
}

void AStreetCar::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const FVector Speed = Body->GetPhysicsLinearVelocity();
	const float Quick = Speed.Size();
	LastVelocity = Speed;
	Idle = Quick > 45.f || bBurning ? 0.f : Idle + DeltaSeconds;
	// Wedged between two others it would tremble for ever: whatever has not got anywhere for a while lies still until it is touched.
	Calm = FVector::DistSquared(Body->GetComponentLocation(), Spot) > FMath::Square(35.f) ? 0.f : Calm + DeltaSeconds;
	if (Calm <= 0.f) { Spot = Body->GetComponentLocation(); }
	else if (Calm > 2.5f) { Calm = 0.01f; Body->PutAllRigidBodiesToSleep(); }

	if (bBurning)
	{
		Fuse -= DeltaSeconds;
		if (Fuse <= 0.f) { Explode(); }
	}
	if (Wheels->GetStaticMesh() && !bWreck)
	{
		// On the road the wheels go with it, in the air they run down.
		const bool bDown = Body->GetUpVector().Z > 0.8f && GetPose().GetLocation().Z < 45.f;
		RollSpeed = bDown ? float(Speed | Body->GetForwardVector()) / AStreetTraffic::Table(Model).WheelRadius : RollSpeed * FMath::Exp(-0.35f * DeltaSeconds);
		if (FMath::Abs(RollSpeed) > 0.05f)
		{
			Roll = FMath::Fmod(Roll + RollSpeed * DeltaSeconds, UE_TWO_PI);
			PlaceWheels();
		}
	}
	for (FFlung& One : Flung)
	{
		if (!One.Part.IsValid() || One.Hops > 6) { continue; }
		const float Rest = AStreetTraffic::Table(Model).WheelRadius * (One.Hops > 2 ? FMath::Lerp(1.f, 0.35f, (One.Hops - 2) / 4.f) : 1.f);
		One.Speed.Z -= 980.f * DeltaSeconds;
		FVector At = One.Part->GetComponentLocation() + One.Speed * DeltaSeconds;
		FRotator Turn = One.Part->GetComponentRotation();
		if (At.Z < Rest)
		{
			At.Z = Rest;
			One.Speed = FVector(One.Speed.X * 0.72f, One.Speed.Y * 0.72f, FMath::Abs(One.Speed.Z) * 0.45f);
			One.Spin *= 0.7f;
			if (++One.Hops > 6) { Turn = FRotator(0.f, Turn.Yaw, 90.f); At.Z = 13.f; }
		}
		if (One.Hops <= 6) { Turn = (FQuat(One.Spin * DeltaSeconds) * Turn.Quaternion()).Rotator(); }
		One.Part->SetWorldLocationAndRotation(At, Turn);
	}

	// Gone when nobody is looking, or when it fell off the world.
	const APawn* Player = UGameplayStatics::GetPlayerPawn(this, 0);
	const float Away = Player ? FVector::Dist2D(Player->GetActorLocation(), GetActorLocation()) : 0.f;
	if (GetActorLocation().Z < -4000.f || Away > 19000.f || (Idle > (bWreck ? 16.f : 25.f) && Away > 3000.f && !WasRecentlyRendered(1.5f))) { Destroy(); }
}

void AStreetCar::EndPlay(const EEndPlayReason::Type Reason)
{
	if (Fire.IsValid()) { Fire->Finish(0.5f); }
	if (Reason == EEndPlayReason::Destroyed) { if (AStreetTraffic* City = AStreetTraffic::Get(GetWorld())) { City->Forget(this); } }
	Super::EndPlay(Reason);
}

// ---------------------------------------------------------------------------
// Trying it out

AStreetTraffic* AStreetTraffic::SpawnDefault(UWorld* World, bool bParked, bool bMainStreet)
{
	AStreetTraffic* City = World->SpawnActorDeferred<AStreetTraffic>(AStreetTraffic::StaticClass(), FTransform::Identity);
	if (!City) { return nullptr; }
	// The plan of the city: Scripts/plan_manhattan.py. Where there is no road the traffic leaves a gap by itself.
	City->SetGrid({ -36500.f, -19500.f, 8400.f, 25400.f }, { -17500.f, -10000.f, 267.f, 12000.f, 21500.f }, 900.f);
	if (!bMainStreet) { City->CloseSegment(false, 267.f, -18150.f, 7050.f, true); }
	if (bParked) { City->ParkAlong(0.72f, 3); }
	City->FinishSpawning(FTransform::Identity);
	return City;
}

static FAutoConsoleCommandWithWorldAndArgs TrafficCommand(TEXT("HvTraffic"), TEXT("HvTraffic 1 fills the streets as planned, 2 without parked cars, 3 with cars on the main street too, 0 clears them."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		if (AStreetTraffic* Old = AStreetTraffic::Get(World)) { Old->Destroy(); }
		for (TActorIterator<AStreetCar> It(World); It; ++It) { It->Destroy(); }
		const int32 How = Args.Num() ? FCString::Atoi(*Args[0]) : 1;
		if (How > 0) { AStreetTraffic::SpawnDefault(World, How != 2, How == 3); }
	}));

static FAutoConsoleCommandWithWorldAndArgs TrafficReport(TEXT("HvTrafficReport"), TEXT("What the traffic is doing and what it cost since the last report."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		if (AStreetTraffic* City = AStreetTraffic::Get(World))
		{
			const double Cost = City->TakeCost();
			UE_LOG(LogTemp, Log, TEXT("HeroVerse: traffic %s: %.3f ms a frame, %s"), Args.Num() ? *Args[0] : TEXT("now"), Cost, *City->Report());
		}
	}));

static FAutoConsoleCommandWithWorldAndArgs TrafficCar(TEXT("HvCar"), TEXT("HvCar distance [side] [model] [yaw] parks a car ahead of the hero."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		AStreetTraffic* City = AStreetTraffic::Get(World);
		const APawn* Hero = UGameplayStatics::GetPlayerPawn(World, 0);
		if (!City || !Hero) { return; }
		const auto Arg = [&](int32 i, float Else) { return Args.IsValidIndex(i) ? FCString::Atof(*Args[i]) : Else; };
		const FRotator Way(0.f, Hero->GetControlRotation().Yaw, 0.f);
		FVector At = Hero->GetActorLocation() + Way.RotateVector(FVector(Arg(0, 700.f), Arg(1, 0.f), 0.f));
		At.Z = City->RoadZ;
		const int32 Model = int32(Arg(2, 1.f));
		static FRandomStream Dice(5);
		City->AddParked(FTransform(FRotator(0.f, Way.Yaw + Arg(3, 90.f), 0.f), At), Model, PaintFor(Model, Dice));
	}));

static FAutoConsoleCommandWithWorldAndArgs TrafficStrike(TEXT("HvStrike"), TEXT("HvStrike distance radius speed up damage: a blow ahead of the hero."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		AStreetTraffic* City = AStreetTraffic::Get(World);
		const APawn* Hero = UGameplayStatics::GetPlayerPawn(World, 0);
		if (!City || !Hero) { return; }
		const auto Arg = [&](int32 i, float Else) { return Args.IsValidIndex(i) ? FCString::Atof(*Args[i]) : Else; };
		const FVector Way = FRotator(0.f, Hero->GetControlRotation().Yaw, 0.f).Vector();
		const bool bHit = City->Strike(Hero->GetActorLocation() + Way * Arg(0, 700.f), Arg(1, 300.f), Way * Arg(2, 900.f) + FVector(0.f, 0.f, Arg(3, 400.f)), Arg(4, 60.f));
		UE_LOG(LogTemp, Log, TEXT("HeroVerse: struck %s"), bHit ? TEXT("a car") : TEXT("nothing"));
	}));
