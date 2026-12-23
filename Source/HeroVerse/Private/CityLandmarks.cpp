#include "CityLandmarks.h"

#include "Animation/AnimSequence.h"
#include "CityInfo.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerStart.h"
#include "HeroVisuals.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	const TCHAR* const PieceNames[] = { TEXT("SM_TrainNose"), TEXT("SM_TrainCar"), TEXT("SM_Rail"), TEXT("SM_Pylon"), TEXT("SM_Station"), TEXT("SM_RoofPad"),
		TEXT("SM_RoofGarden"), TEXT("SM_RadarBase"), TEXT("SM_RadarDish"), TEXT("SM_Charger"), TEXT("SM_Planter"), TEXT("SM_Plinth") };
	constexpr float RailPiece = 2000.f;
	constexpr float CarLength = 1436.f;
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
	const FCollisionQueryParams Query(SCENE_QUERY_STAT(LandmarkRoom), true);
	const FVector Along = Rotation.GetForwardVector() * (HalfSize.X - 5.f);
	FHitResult Hit;
	return !GetWorld()->SweepSingleByChannel(Hit, Centre - Along, Centre + Along, Rotation, ECC_Visibility,
		FCollisionShape::MakeBox(FVector(5.f, HalfSize.Y, HalfSize.Z)), Query);
}

bool ACityLandmarks::Below(const FVector& From, float Depth, FVector& Out) const
{
	const FCollisionQueryParams Query(SCENE_QUERY_STAT(LandmarkGround), true);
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

void ACityLandmarks::BuildLine(const FLine& Line)
{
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
		for (const float Slide : { 0.f, 300.f, -300.f, 600.f, -600.f })
		{
			const FVector Top = Joint + Line.Dir * FMath::Clamp(Slide, -i * RailPiece + 80.f, (Pieces - i) * RailPiece - 80.f);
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

	// Two lines crossing at different levels.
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

	BuildRoofs(Buildings);
	BuildStreets();
	BuildStatue(Home);
	UE_LOG(LogTemp, Log, TEXT("HeroVerse: landmarks built in %.2f s, city %s"), FPlatformTime::Seconds() - Began, *City.ToString());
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
	for (UStaticMeshComponent* Dish : Dishes)
	{
		Dish->AddWorldRotation(FRotator(0.f, 32.f * DeltaSeconds, 0.f));
	}
}
