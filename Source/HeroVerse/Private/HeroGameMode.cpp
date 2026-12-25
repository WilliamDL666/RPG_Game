#include "HeroGameMode.h"

#include "HeroFX.h"

#include "CityBlocks.h"
#include "CityGenerator.h"
#include "CityInfo.h"
#include "CityLandmarks.h"
#include "GameFramework/PlayerStart.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMeshActor.h"
#include "CivilianCharacter.h"
#include "EnemyCharacter.h"
#include "HeroVisuals.h"
#include "Kismet/GameplayStatics.h"
#include "TimerManager.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "UObject/UObjectIterator.h"
#include "Hero_Prime.h"
#include "HeroHUD.h"
#include "HeroPlayerController.h"
#include "MissionDirector.h"
#include "SkyTraffic.h"
#include "StreetTraffic.h"
#include "Camera/PlayerCameraManager.h"
#include "CityAtmosphere.h"
#include "CityClock.h"

AHeroGameMode::AHeroGameMode()
{
	DefaultPawnClass = AHero_Prime::StaticClass();
	PlayerControllerClass = AHeroPlayerController::StaticClass();
	HUDClass = AHeroHUD::StaticClass();
}

void AHeroGameMode::StartPlay()
{
	EnsureWorldSetup();
	SpawnCrates();
	if (!TActorIterator<ACityLandmarks>(GetWorld()))
	{
		GetWorld()->SpawnActor<ACityLandmarks>();
	}
	if (!TActorIterator<ASkyTraffic>(GetWorld()))
	{
		GetWorld()->SpawnActor<ASkyTraffic>();
	}
	if (!TActorIterator<AMissionDirector>(GetWorld()))
	{
		GetWorld()->SpawnActor<AMissionDirector>();
		GetWorld()->SpawnActor<ACityAtmosphere>();
	}
	if (!TActorIterator<ACityClock>(GetWorld()))
	{
		GetWorld()->SpawnActor<ACityClock>();
	}
	Super::StartPlay();
	EffectAssets.Append(AHeroFX::Warm(GetWorld(), GetStartLocation() - FVector(0.f, 0.f, 3000.f)));

	EnemyRng.Initialize(7);
	for (int32 i = 0; i < StartingSquads; ++i)
	{
		SpawnSquad(PickGroundPoint(GetStartLocation(), 4500.f, 9000.f));
	}
	GetWorldTimerManager().SetTimer(ReinforceTimer, this, &AHeroGameMode::Reinforce, ReinforceInterval, true);

	CrowdRng.Initialize(11);
	GetWorldTimerManager().SetTimer(CrowdTimer, this, &AHeroGameMode::ManageCrowd, 1.f, true, 0.5f);
}

void AHeroGameMode::ManageCrowd()
{
	const APawn* Player = UGameplayStatics::GetPlayerPawn(this, 0);
	const FVector Center = Player ? Player->GetActorLocation() : GetStartLocation();
	UCityInfo* City = GetWorld()->GetSubsystem<UCityInfo>();
	// Pedestrians live on the street; while the player is up on the rooftops, keep the crowd below them.
	FHitResult Ground;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(CrowdGround), false, Player);
	const FVector Street = GetWorld()->LineTraceSingleByChannel(Ground, Center, Center - FVector(0.f, 0.f, 20000.f), ECC_Visibility, Params)
		? Ground.ImpactPoint : Center;

	// On the pavements of the street grid; anywhere on the ground in a city without one.
	const AStreetTraffic* Traffic = AStreetTraffic::Get(GetWorld());
	const APlayerCameraManager* Camera = UGameplayStatics::GetPlayerCameraManager(this, 0);
	const auto Find = [&](float MinDist, int32& Walk, FVector& Spot)
	{
		Walk = INDEX_NONE;
		for (int32 Try = 0; Try < 5; ++Try)
		{
			if (!Traffic || !Traffic->PickSidewalk(Street, MinDist, 6000.f, CrowdRng, Walk, Spot))
			{
				Spot = City->PickGroundPoint(Street, MinDist, 5500.f, CrowdRng) - FVector(0.f, 0.f, 120.f);
				// The picker takes any flat top within five metres: nobody strolls about on a parasol or an awning.
				if (FVector::DistSquared2D(Spot, Street) < 100.f || FMath::Abs(Spot.Z - Street.Z) > 150.f || (Traffic && Traffic->OnRoad(Spot, 40.f))) { continue; }
			}
			// Not out of thin air in front of the camera, except when the street is filled for the first time.
			if (MinDist < 1000.f || !Camera) { return true; }
			const FVector To = Spot + FVector(0.f, 0.f, 90.f) - Camera->GetCameraLocation();
			if (FVector::DotProduct(To.GetSafeNormal(), Camera->GetCameraRotation().Vector()) < 0.62f
				|| GetWorld()->LineTraceTestByChannel(Camera->GetCameraLocation(), Spot + FVector(0.f, 0.f, 90.f), ECC_Visibility, Params)) { return true; }
		}
		return false;
	};

	int32 Count = 0, Walk = INDEX_NONE;
	FVector Spot;
	const bool bJumped = FVector::DistSquared2D(Center, CrowdCenter) > FMath::Square(5000.f);
	CrowdCenter = Center;
	for (TActorIterator<ACivilianCharacter> It(GetWorld()); It; ++It)
	{
		if (It->IsCaptive()) { continue; }
		++Count;
		const float Dist = FVector::Dist2D(It->GetActorLocation(), Center);
		const bool bFellOff = It->GetActorLocation().Z < Street.Z - 3000.f;
		if (bFellOff || (Dist > 7000.f && !It->WasRecentlyRendered(2.f)))
		{
			// Recycle: reappear somewhere around the player, out past the immediate street.
			if (Find(bJumped ? 500.f : 2000.f, Walk, Spot)) { It->PlaceOn(Walk, Spot); }
		}
	}
	// Top up a few per second so the street fills in gradually.
	const bool bFirst = Count == 0;
	for (int32 i = Count; i < CivilianCount && i < Count + (bFirst ? 24 : 5); ++i)
	{
		if (!Find(bFirst ? 500.f : 1800.f, Walk, Spot)) { continue; }
		FActorSpawnParameters SpawnParams;
		SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		if (ACivilianCharacter* Who = GetWorld()->SpawnActor<ACivilianCharacter>(Spot + FVector(0.f, 0.f, 92.f), FRotator(0.f, CrowdRng.FRandRange(0.f, 360.f), 0.f), SpawnParams))
		{
			Who->PlaceOn(Walk, Spot);
		}
	}
}

void AHeroGameMode::EnsureWorldSetup()
{
	UWorld* World = GetWorld();

	// Only an empty map gets the grey-box city; authored maps (NYC_HeroCity) bring their own.
	int32 Meshes = 0;
	for (TActorIterator<AStaticMeshActor> It(World); It && Meshes < 50; ++It)
	{
		++Meshes;
	}
	if (!TActorIterator<ACityGenerator>(World) && !ACityBlocks::Get(World) && Meshes < 50)
	{
		World->SpawnActor<ACityGenerator>(FVector::ZeroVector, FRotator::ZeroRotator);
	}

	// Authored levels can hide extra suns inside Blueprints or sublevels; keep only the atmosphere sun.
	UDirectionalLightComponent* MainSun = nullptr;
	for (TObjectIterator<UDirectionalLightComponent> It; It; ++It)
	{
		if (It->GetWorld() == World && It->IsVisible() && It->IsUsedAsAtmosphereSunLight() && !MainSun)
		{
			MainSun = *It;
		}
	}
	if (MainSun)
	{
		for (TObjectIterator<UDirectionalLightComponent> It; It; ++It)
		{
			if (It->GetWorld() == World && *It != MainSun && It->IsVisible())
			{
				UE_LOG(LogTemp, Log, TEXT("HeroVerse: disabling extra sun on %s"), *GetNameSafe(It->GetOwner()));
				It->SetVisibility(false);
			}
		}
	}

	if (!TActorIterator<ADirectionalLight>(World))
	{
		ADirectionalLight* Sun = World->SpawnActor<ADirectionalLight>(FVector(0.f, 0.f, 5000.f), FRotator(-40.f, 30.f, 0.f));
		if (Sun)
		{
			UDirectionalLightComponent* SunLight = Cast<UDirectionalLightComponent>(Sun->GetLightComponent());
			SunLight->SetMobility(EComponentMobility::Movable);
			SunLight->SetAtmosphereSunLight(true);
		}

		AActor* Sky = World->SpawnActor<AActor>(AActor::StaticClass(), FTransform::Identity);
		USkyAtmosphereComponent* Atmosphere = NewObject<USkyAtmosphereComponent>(Sky);
		Sky->SetRootComponent(Atmosphere);
		Atmosphere->RegisterComponent();

		ASkyLight* SkyLight = World->SpawnActor<ASkyLight>(FVector::ZeroVector, FRotator::ZeroRotator);
		if (SkyLight)
		{
			USkyLightComponent* SkyComp = SkyLight->GetLightComponent();
			SkyComp->SetMobility(EComponentMobility::Movable);
			SkyComp->bRealTimeCapture = true;
			SkyComp->MarkRenderStateDirty();
			SkyComp->RecaptureSky();
		}
	}
}

void AHeroGameMode::SpawnCrates()
{
	UWorld* World = GetWorld();
	UStaticMesh* Model = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/City/Landmarks/SM_Crate.SM_Crate"));
	if (!Model) { return; }
	// Four liveries: blue, orange, green and white panels.
	const FLinearColor Colors[] = { FLinearColor(0.03f, 0.12f, 0.36f), FLinearColor(0.55f, 0.16f, 0.015f), FLinearColor(0.04f, 0.17f, 0.09f), FLinearColor(0.4f, 0.42f, 0.45f) };
	TMap<FString, UMaterialInterface*> Paint;
	const auto Dress = [&Paint, World, &Colors](const FString& Slot, int32 Livery) -> UMaterialInterface*
	{
		UMaterialInterface*& Material = Paint.FindOrAdd(Slot.Contains(TEXT("Accent")) ? FString::Printf(TEXT("Accent%d"), Livery) : Slot);
		if (!Material)
		{
			Material = Slot.Contains(TEXT("Light")) ? HeroVisuals::MakeGlow(World, FLinearColor(0.16f, 0.7f, 1.f), 6.f)
				: Slot.Contains(TEXT("Accent")) ? HeroVisuals::MakeSolid(World, Colors[Livery], 0.4f, 0.38f)
				: Slot.Contains(TEXT("Dark")) ? HeroVisuals::MakeSolid(World, FLinearColor(0.025f, 0.028f, 0.034f), 0.6f, 0.45f)
				: HeroVisuals::MakeSolid(World, FLinearColor(0.2f, 0.21f, 0.23f), 0.7f, 0.36f);
		}
		return Material;
	};

	// Stacked against the house walls round the start: up to three in a pile, square to the wall and out of everybody's way.
	FRandomStream Rng(42);
	const FBox Shape = Model->GetBoundingBox();
	const float Wide = FMath::Max(Shape.GetSize().X, Shape.GetSize().Y);
	const FCollisionQueryParams Query(SCENE_QUERY_STAT(CrateSpot), true);
	TArray<FTransform> Spots;
	UCityInfo* City = World->GetSubsystem<UCityInfo>();
	const FVector Start = GetStartLocation();
	for (int32 Try = 0; Try < 400 && Spots.Num() < CrateCount; ++Try)
	{
		const FVector Ground = City->PickGroundPoint(Start, 700.f, 7000.f, Rng) - FVector(0.f, 0.f, 120.f);
		const FVector Way = FRotator(0.f, Rng.RandRange(0, 3) * 90.f, 0.f).Vector();
		FHitResult Wall, Floor;
		if (!World->LineTraceSingleByChannel(Wall, Ground + FVector(0.f, 0.f, 90.f), Ground + FVector(0.f, 0.f, 90.f) + Way * 700.f, ECC_Visibility, Query)
			|| FVector::DotProduct(Wall.ImpactNormal, Way) > -0.98f || !Wall.GetComponent() || Wall.GetComponent()->GetClass()->IsChildOf(USkeletalMeshComponent::StaticClass())) { continue; }
		const float Size = Rng.FRandRange(0.8f, 1.1f), Half = Wide * Size * 0.5f;
		const FVector Side = FVector::CrossProduct(FVector::UpVector, Way), At = Wall.ImpactPoint - Way * (Half + 14.f);
		// The wall must go on behind the whole pile, and the pile must have room.
		FHitResult Edge;
		bool bGood = World->LineTraceSingleByChannel(Floor, At, At - FVector(0.f, 0.f, 260.f), ECC_Visibility, Query) && Floor.ImpactNormal.Z > 0.98f;
		for (const float Off : { -1.f, 1.f })
		{
			const FVector From = At + Side * Off * Half;
			bGood = bGood && World->LineTraceSingleByChannel(Edge, From, From + Way * (Half + 60.f), ECC_Visibility, Query) && FMath::Abs(Edge.Distance - Half - 14.f) < 12.f;
		}
		const FVector Base = Floor.ImpactPoint;
		bGood = bGood && !World->OverlapBlockingTestByChannel(Base + FVector(0.f, 0.f, Half + 25.f) - Way * 20.f, FQuat::Identity, ECC_Visibility, FCollisionShape::MakeBox(FVector(Half, Half, Half)), Query)
			&& !Spots.ContainsByPredicate([&](const FTransform& Other) { return FVector::Dist2D(Other.GetLocation(), Base) < 900.f; });
		if (!bGood) { continue; }
		float Height = 2.f, Scale = Size;
		for (int32 Layer = Rng.RandRange(1, 3); Layer > 0 && Spots.Num() < CrateCount; --Layer)
		{
			Spots.Add(FTransform(FRotator(0.f, Way.Rotation().Yaw + 90.f * Rng.RandRange(0, 3) + Rng.FRandRange(-3.f, 3.f), 0.f), Base + FVector(0.f, 0.f, Height - Shape.Min.Z * Scale), FVector(Scale)));
			Height += Shape.GetSize().Z * Scale + 1.f;
			Scale *= Rng.FRandRange(0.82f, 0.98f);
		}
	}
	for (const FTransform& Spot : Spots)
	{
		const float Size = Spot.GetScale3D().X;
		AStaticMeshActor* Crate = World->SpawnActor<AStaticMeshActor>(Spot.GetLocation(), Spot.Rotator());
		if (!Crate)
		{
			continue;
		}
		UStaticMeshComponent* Mesh = Crate->GetStaticMeshComponent();
		Mesh->SetMobility(EComponentMobility::Movable);
		Mesh->SetStaticMesh(Model);
		const int32 Livery = Rng.RandRange(0, UE_ARRAY_COUNT(Colors) - 1);
		const TArray<FName> Slots = Mesh->GetMaterialSlotNames();
		for (int32 k = 0; k < Slots.Num(); ++k) { Mesh->SetMaterial(k, Dress(Slots[k].ToString(), Livery)); }
		Crate->SetActorScale3D(FVector(Size));
		Mesh->SetCollisionProfileName(UCollisionProfile::PhysicsActor_ProfileName);
		Mesh->SetSimulatePhysics(true);
	}
}

FVector AHeroGameMode::PickGroundPoint(const FVector& Around, float MinDist, float MaxDist)
{
	return GetWorld()->GetSubsystem<UCityInfo>()->PickGroundPoint(Around, MinDist, MaxDist, EnemyRng);
}

FVector AHeroGameMode::GetStartLocation() const
{
	for (TActorIterator<APlayerStart> It(GetWorld()); It; ++It)
	{
		return It->GetActorLocation();
	}
	return FVector(0.f, 0.f, 100.f);
}

void AHeroGameMode::SpawnSquad(const FVector& Center)
{
	// 2-3 soldiers, a gunner, and sometimes a heavy.
	const int32 Soldiers = EnemyRng.RandRange(2, 3);
	TArray<EEnemyKind> Kinds;
	for (int32 i = 0; i < Soldiers; ++i)
	{
		Kinds.Add(EEnemyKind::Soldier);
	}
	Kinds.Add(EEnemyKind::Gunner);
	if (EnemyRng.FRand() < 0.5f)
	{
		Kinds.Add(EEnemyKind::Heavy);
	}
	for (int32 i = 0; i < Kinds.Num(); ++i)
	{
		const float A = 2.f * PI * i / Kinds.Num();
		AEnemyCharacter::Spawn(GetWorld(), Kinds[i], Center + FVector(FMath::Cos(A), FMath::Sin(A), 0.f) * 250.f);
	}
}

void AHeroGameMode::Reinforce()
{
	int32 Alive = 0;
	for (TActorIterator<AEnemyCharacter> It(GetWorld()); It; ++It)
	{
		Alive += It->IsDead() ? 0 : 1;
	}
	if (Alive >= MinLiveEnemies)
	{
		return;
	}
	const APawn* Player = UGameplayStatics::GetPlayerPawn(this, 0);
	SpawnSquad(PickGroundPoint(Player ? Player->GetActorLocation() : GetStartLocation(), 4000.f, 9000.f));
}
