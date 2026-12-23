#include "HeroGameMode.h"

#include "HeroFX.h"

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

	int32 Count = 0;
	for (TActorIterator<ACivilianCharacter> It(GetWorld()); It; ++It)
	{
		if (It->IsCaptive()) { continue; }
		++Count;
		const float Dist = FVector::Dist2D(It->GetActorLocation(), Center);
		const bool bFellOff = It->GetActorLocation().Z < Street.Z - 3000.f;
		if (bFellOff || (Dist > 7000.f && !It->WasRecentlyRendered(2.f)))
		{
			// Recycle: reappear somewhere around the player, out past the immediate street.
			const FVector Spot = City->PickGroundPoint(Street, 2500.f, 5500.f, CrowdRng);
			if (Spot != Street)
			{
				It->TeleportTo(Spot, FRotator(0.f, CrowdRng.FRandRange(0.f, 360.f), 0.f));
			}
		}
	}
	// Top up a few per second so the street fills in gradually.
	for (int32 i = Count; i < CivilianCount && i < Count + 4; ++i)
	{
		const FVector Spot = City->PickGroundPoint(Street, Count == 0 ? 600.f : 1500.f, 5500.f, CrowdRng);
		if (Spot == Street)
		{
			continue;
		}
		FActorSpawnParameters SpawnParams;
		SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButDontSpawnIfColliding;
		GetWorld()->SpawnActor<ACivilianCharacter>(Spot, FRotator(0.f, CrowdRng.FRandRange(0.f, 360.f), 0.f), SpawnParams);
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
	if (!TActorIterator<ACityGenerator>(World) && Meshes < 50)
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

	// Scattered on open ground around the start.
	FRandomStream Rng(42);
	UCityInfo* City = World->GetSubsystem<UCityInfo>();
	const FVector Start = GetStartLocation();
	for (int32 i = 0; i < CrateCount; ++i)
	{
		const float Size = Rng.FRandRange(0.7f, 1.4f);
		const FVector Location = City->PickGroundPoint(Start, 600.f, 6000.f, Rng) + FVector(0.f, 0.f, Rng.FRandRange(0.f, 150.f));

		AStaticMeshActor* Crate = World->SpawnActor<AStaticMeshActor>(Location, FRotator(0.f, Rng.FRandRange(0.f, 90.f), 0.f));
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
