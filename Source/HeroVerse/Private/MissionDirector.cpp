#include "MissionDirector.h"
#include "HeroCinema.h"
#include "PowerEffect.h"

#include "CityInfo.h"
#include "CivilianCharacter.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "EnemyCharacter.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "HeroCharacter.h"
#include "HeroCombat.h"
#include "HeroFX.h"
#include "HeroPlayerController.h"
#include "HeroVisuals.h"
#include "Kismet/GameplayStatics.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	constexpr float HoldRadius = 1300.f;
	constexpr float HoldSeconds = 45.f;
	constexpr float FreeSeconds = 1.2f;

	AHeroPlayerController* Player(const AActor* From)
	{
		return Cast<AHeroPlayerController>(UGameplayStatics::GetPlayerController(From, 0));
	}

	void PaintProp(UStaticMeshComponent* Part, const FLinearColor& Light)
	{
		const TArray<FName> Slots = Part->GetMaterialSlotNames();
		for (int32 i = 0; i < Slots.Num(); ++i)
		{
			const FString Slot = Slots[i].ToString();
			UMaterialInterface* Paint = Slot.Contains(TEXT("Glow")) ? HeroVisuals::MakeGlow(Part, FLinearColor(1.f, 0.12f, 0.03f), 9.f)
				: Slot.Contains(TEXT("Light")) ? HeroVisuals::MakeGlow(Part, Light, 9.f)
				: Slot.Contains(TEXT("Hazard")) ? HeroVisuals::MakeSolid(Part, FLinearColor(0.75f, 0.26f, 0.03f), 0.3f, 0.45f)
				: Slot.Contains(TEXT("Metal")) ? HeroVisuals::MakeSolid(Part, FLinearColor(0.3f, 0.31f, 0.33f), 0.85f, 0.32f)
				: Slot.Contains(TEXT("Glass")) ? HeroVisuals::MakeSolid(Part, FLinearColor(0.01f, 0.01f, 0.02f), 0.9f, 0.05f)
				: HeroVisuals::MakeSolid(Part, FLinearColor(0.022f, 0.022f, 0.027f), 0.7f, 0.4f);
			Part->SetMaterial(i, Paint);
		}
	}
}

// ---------------------------------------------------------------------------
// Courier

AApexCourier::AApexCourier()
{
	PrimaryActorTick.bCanEverTick = true;
	Team = ECombatTeam::Enemies;
	MaxHealth = 260.f;
	GetCapsuleComponent()->InitCapsuleSize(190.f, 190.f);
	GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	GetCharacterMovement()->DefaultLandMovementMode = MOVE_None;
	GetCharacterMovement()->GravityScale = 0.f;
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Craft(TEXT("/Game/City/Vehicles/SM_AirCar"));
	Body = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Craft"));
	Body->SetupAttachment(GetCapsuleComponent());
	Body->SetStaticMesh(Craft.Object);
	Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Body->SetRelativeScale3D(FVector(1.15f));
}

void AApexCourier::BeginPlay()
{
	Super::BeginPlay();
	PaintProp(Body, FLinearColor(1.f, 0.1f, 0.03f));
	GetCharacterMovement()->DisableMovement();
	Goal = GetActorLocation();
	LaneZ = Goal.Z;
}

void AApexCourier::PickLeg()
{
	// Follow the street grid: whichever ways are open, but only turn back when boxed in.
	const FVector Here = GetActorLocation();
	const FCollisionQueryParams Query(SCENE_QUERY_STAT(CourierLeg), true, this);
	TArray<TPair<FVector, float>> Open;
	float BackRun = 0.f;
	FVector Back = -Heading;
	for (const FVector& Dir : { FVector(1, 0, 0), FVector(-1, 0, 0), FVector(0, 1, 0), FVector(0, -1, 0) })
	{
		FHitResult Hit;
		const bool bHit = GetWorld()->SweepSingleByChannel(Hit, Here, Here + Dir * 7000.f, FQuat::Identity, ECC_Visibility, FCollisionShape::MakeSphere(170.f), Query);
		const float Run = (bHit ? Hit.Distance : 7000.f) - 250.f;
		if (Dir.Dot(Heading) < -0.7f) { BackRun = Run; Back = Dir; }
		else if (Run > 1300.f) { Open.Emplace(Dir, Run); }
	}
	if (const UCityInfo* City = GetWorld()->GetSubsystem<UCityInfo>())
	{
		const FBox Bounds = const_cast<UCityInfo*>(City)->GetCityBounds();
		Open.RemoveAll([&](const TPair<FVector, float>& Way) { return !Bounds.IsInsideXY(Here + Way.Key * 1500.f); });
	}
	if (Open.Num())
	{
		const auto& Way = Open[FMath::RandRange(0, Open.Num() - 1)];
		Heading = Way.Key;
		Goal = Here + Way.Key * FMath::FRandRange(1200.f, Way.Value);
	}
	else
	{
		Heading = Back;
		Goal = Here + Back * FMath::Max(BackRun * 0.8f, 0.f);
	}
	Goal.Z = LaneZ;
}

void AApexCourier::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const float Now = GetWorld()->GetTimeSeconds();
	if (IsDead()) { return; }
	const FVector Here = GetActorLocation();
	float Want = 0.f;
	if (bFleeing)
	{
		// Fast, but it waits up for a hero who has lost it, and limps when badly hit.
		const APawn* Hunter = UGameplayStatics::GetPlayerPawn(this, 0);
		const float Lead = Hunter ? FVector::Dist2D(Hunter->GetActorLocation(), Here) : 0.f;
		Want = FMath::GetMappedRangeValueClamped(FVector2D(1500.f, 8000.f), FVector2D(2100.f, 500.f), Lead) * (Health < MaxHealth * 0.4f ? 0.7f : 1.f);
		if (IsStunned()) { Want *= 0.3f; }
		if (FVector::Dist2D(Here, Goal) < 120.f) { PickLeg(); }
	}
	Speed = FMath::FInterpTo(Speed, Want, DeltaSeconds, 1.8f);
	const FVector Step = (Goal - Here).GetClampedToMaxSize(Speed * DeltaSeconds);
	const FVector Bob(0.f, 0.f, FMath::Sin(Now * 2.2f) * 14.f);
	SetActorLocation(Here + Step);
	const FRotator Turn = FMath::RInterpTo(GetActorRotation(), FRotator(0.f, Heading.Rotation().Yaw, 0.f), DeltaSeconds, 4.f);
	const float Bank = FMath::Clamp(FMath::FindDeltaAngleDegrees(GetActorRotation().Yaw, Heading.Rotation().Yaw) * 0.5f, -28.f, 28.f);
	SetActorRotation(Turn);
	Body->SetRelativeLocationAndRotation(Bob, FRotator(-Speed * 0.0025f, 0.f, Bank));
	if (Health < MaxHealth * 0.6f && Now > NextSpark)
	{
		NextSpark = Now + 0.35f;
		AHeroFX::Sparks(GetWorld(), Here + FVector(0.f, 0.f, 60.f), ESpark::Burst, 0.7f);
	}
}

void AApexCourier::OnDied(AActor* Killer)
{
	const FVector Here = GetActorLocation();
		APowerEffect::Blast(GetWorld(), Here, 286.f);
		AHeroCinema::Impact(this, Here, 1.f);
	AHeroFX::SpawnShockwave(GetWorld(), Here, 700.f, FLinearColor(1.f, 0.35f, 0.08f), 0.5f);
	AHeroFX::Sound(GetWorld(), Here, EHeroCue::Rupture, 0.8f);
	SetActorHiddenInGame(true);
	SetActorEnableCollision(false);
	SetLifeSpan(0.5f);
}

// ---------------------------------------------------------------------------
// Director

AMissionDirector::AMissionDirector()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	for (const TCHAR* Name : { TEXT("SM_Cage"), TEXT("SM_Relay"), TEXT("SM_Ring") })
	{
		ConstructorHelpers::FObjectFinder<UStaticMesh> Found(*FString::Printf(TEXT("/Game/Characters/Apex/Gear/%s"), Name));
		Meshes.Add(Found.Object);
	}
	Rng.GenerateNewSeed();
	Clock = -14.f; // a little quiet before the first call
}

AMissionDirector* AMissionDirector::Get(const UWorld* World)
{
	for (TActorIterator<AMissionDirector> It(World); It; ++It) { return *It; }
	return nullptr;
}

UStaticMeshComponent* AMissionDirector::AddProp(const TCHAR* Name, const FVector& At, float Scale)
{
	const TObjectPtr<UStaticMesh>* Found = Meshes.FindByPredicate([Name](const TObjectPtr<UStaticMesh>& M) { return M && M->GetName() == Name; });
	UStaticMeshComponent* Prop = NewObject<UStaticMeshComponent>(this);
	Prop->SetMobility(EComponentMobility::Movable);
	Prop->SetStaticMesh(Found ? Found->Get() : nullptr);
	Prop->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Prop->SetupAttachment(RootComponent);
	Prop->SetWorldLocation(At);
	Prop->SetWorldScale3D(FVector(Scale, Scale, FMath::Min(Scale, 3.f)));
	Prop->RegisterComponent();
	PaintProp(Prop, FLinearColor(0.2f, 0.8f, 1.f));
	Props.Add(Prop);
	return Prop;
}

void AMissionDirector::ClearProps()
{
	for (UStaticMeshComponent* Prop : Props)
	{
		if (Prop) { Prop->DestroyComponent(); }
	}
	Props.Reset();
}

FVector AMissionDirector::GroundAt(const FVector& Around, float Min, float Max)
{
	// Real street level with open sky above it: not the top of an awning, a parasol or a parked truck.
	const FCollisionQueryParams Query(SCENE_QUERY_STAT(MissionGround), true);
	FVector Best = Around;
	float BestScore = TNumericLimits<float>::Max();
	for (int32 Try = 0; Try < 16; ++Try)
	{
		const FVector Spot = GetWorld()->GetSubsystem<UCityInfo>()->PickGroundPoint(Around, Min, Max, Rng);
		FHitResult Hit, Roof;
		if (!GetWorld()->LineTraceSingleByChannel(Hit, Spot + FVector(0.f, 0.f, 150.f), Spot - FVector(0.f, 0.f, 900.f), ECC_Visibility, Query)) { continue; }
		const bool bCovered = GetWorld()->LineTraceSingleByChannel(Roof, Hit.ImpactPoint + FVector(0.f, 0.f, 20.f), Hit.ImpactPoint + FVector(0.f, 0.f, 900.f), ECC_Visibility, Query);
		const float Score = FMath::Max(0.f, Hit.ImpactPoint.Z - 25.f) + (bCovered ? 150.f : 0.f);
		if (Score < BestScore) { BestScore = Score; Best = Hit.ImpactPoint; }
		if (Score <= 0.f) { break; }
	}
	return Best;
}

void AMissionDirector::Offer()
{
	const APawn* Hero = UGameplayStatics::GetPlayerPawn(this, 0);
	if (!Hero) { return; }
	Kind = static_cast<EMissionKind>(Next % static_cast<int32>(EMissionKind::Count));
	Round = Next / static_cast<int32>(EMissionKind::Count);
	++Next;
	// Look for ground from the street below the hero, so it also works from a rooftop.
	FVector Street = Hero->GetActorLocation();
	const FBox City = GetWorld()->GetSubsystem<UCityInfo>()->GetCityBounds();
	FHitResult Hit;
	const FCollisionQueryParams Query(SCENE_QUERY_STAT(MissionStreet), false, Hero);
	for (int32 Try = 0; Try < 12; ++Try)
	{
		const FVector From = Street + (Try ? FVector(Rng.FRandRange(-4000.f, 4000.f), Rng.FRandRange(-4000.f, 4000.f), 0.f) : FVector::ZeroVector);
		if (GetWorld()->LineTraceSingleByChannel(Hit, From, From - FVector(0.f, 0.f, 25000.f), ECC_Visibility, Query) && Hit.ImpactPoint.Z < 300.f)
		{
			Street = Hit.ImpactPoint + FVector(0.f, 0.f, 100.f);
			break;
		}
	}
	Site = GroundAt(Street, 9000.f, 18000.f);
	if (City.IsValid && !City.IsInsideXY(Site)) { Site = GroundAt(Street, 3000.f, 9000.f); }
	Stage = EMissionStage::Offered;
	Clock = 0.f;
	Limit = 0.f;
	if (AHeroPlayerController* PC = Player(this))
	{
		AHeroFX::Sound(GetWorld(), Hero->GetActorLocation(), EHeroCue::Hatch, 1.6f);
	}
	UE_LOG(LogTemp, Log, TEXT("HeroVerse: mission %d offered at %s"), static_cast<int32>(Kind), *Site.ToCompactString());
}

void AMissionDirector::Force(EMissionKind What)
{
	const APawn* Hero = UGameplayStatics::GetPlayerPawn(this, 0);
	if (!Hero) { return; }
	if (Stage == EMissionStage::Active) { Finish(false); }
	Kind = What;
	Next = static_cast<int32>(What) + 1;
	Site = GroundAt(Hero->GetActorLocation(), 1500.f, 2600.f);
	Begin();
}

void AMissionDirector::Guard(const FVector& Around, int32 Soldiers, int32 Gunners, int32 Heavies, bool bHunting)
{
	const int32 Total = Soldiers + Gunners + Heavies;
	for (int32 i = 0; i < Total; ++i)
	{
		const EEnemyKind Which = i < Soldiers ? EEnemyKind::Soldier : i < Soldiers + Gunners ? EEnemyKind::Gunner : EEnemyKind::Heavy;
		const float A = 2.f * PI * i / Total;
		if (AEnemyCharacter* Bot = AEnemyCharacter::Spawn(GetWorld(), Which, Around + FVector(FMath::Cos(A) * 420.f, FMath::Sin(A) * 420.f, 130.f)))
		{
			if (bHunting) { Bot->Hunt(); }
		}
	}
}

void AMissionDirector::Begin()
{
	Stage = EMissionStage::Active;
	Clock = 0.f;
	Limit = 0.f;
	Charge = 0.f;
	Freed = 0;
	NextWave = 3.f;
	const int32 Extra = FMath::Min(Round, 3);
	switch (Kind)
	{
	case EMissionKind::Rescue:
		Limit = 180.f;
		for (int32 i = 0; i < 3; ++i)
		{
			FVector At = Site + FRotator(0.f, 120.f * i, 0.f).RotateVector(FVector(330.f, 0.f, 0.f));
			FHitResult Hit;
			const FCollisionQueryParams Query(SCENE_QUERY_STAT(CageGround), true);
			if (!GetWorld()->LineTraceSingleByChannel(Hit, At + FVector(0.f, 0.f, 200.f), At - FVector(0.f, 0.f, 400.f), ECC_Visibility, Query)
				|| FMath::Abs(Hit.ImpactPoint.Z - Site.Z) > 120.f)
			{
				At = GroundAt(Site, 200.f, 900.f);
			}
			else { At = Hit.ImpactPoint; }
			FActorSpawnParameters Params;
			Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
			ACivilianCharacter* Who = GetWorld()->SpawnActor<ACivilianCharacter>(At + FVector(0.f, 0.f, 105.f), FRotator(0.f, 120.f * i, 0.f), Params);
			if (!Who) { continue; }
			Who->SetCaptive(true);
			Captives.Add({ Who, AddProp(TEXT("SM_Cage"), At, 1.f), 0.f });
		}
		Guard(Site, 2 + Extra, 2, 1, false);
		break;
	case EMissionKind::Chase:
	{
		Limit = 120.f;
		// Give it air: a spot with room at lamp-post height.
		FVector Air = Site + FVector(0.f, 0.f, 650.f);
		const FCollisionQueryParams Query(SCENE_QUERY_STAT(CourierAir), true);
		for (int32 Try = 0; Try < 16; ++Try)
		{
			FHitResult Hit;
			if (!GetWorld()->SweepSingleByChannel(Hit, Air, Air + FVector(0.f, 0.f, 10.f), FQuat::Identity, ECC_Visibility, FCollisionShape::MakeSphere(230.f), Query)) { break; }
			Air = GroundAt(Site, 300.f, 2500.f) + FVector(0.f, 0.f, 650.f);
		}
		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		Courier = GetWorld()->SpawnActor<AApexCourier>(Air, FRotator::ZeroRotator, Params);
		if (Courier.IsValid()) { Courier->bFleeing = true; }
		break;
	}
	case EMissionKind::Hold:
		AddProp(TEXT("SM_Relay"), Site, 1.f);
		AddProp(TEXT("SM_Ring"), Site + FVector(0.f, 0.f, 6.f), HoldRadius / 100.f);
		break;
	default:
		Boss = AEnemyCharacter::Spawn(GetWorld(), EEnemyKind::Boss, Site + FVector(0.f, 0.f, 345.f));
		if (Boss.IsValid())
		{
			Boss->Hunt();
			AHeroFX::SpawnShockwave(GetWorld(), Site, 1400.f, FLinearColor(1.f, 0.15f, 0.05f), 0.8f);
		APowerEffect::Blast(GetWorld(), Site, 260.f);
		AHeroCinema::Impact(this, Site, 1.f);
			AHeroFX::Sound(GetWorld(), Site, EHeroCue::Rupture, 0.55f);
		}
		break;
	}
	UE_LOG(LogTemp, Log, TEXT("HeroVerse: mission %d started at %s"), static_cast<int32>(Kind), *Site.ToCompactString());
}

void AMissionDirector::Finish(bool bSuccess)
{
	const int32 Pay = Kind == EMissionKind::Boss ? 400 : Kind == EMissionKind::Hold ? 220 : 160;
	bWon = bSuccess;
	Result = bSuccess ? FString::Printf(TEXT("MISSION COMPLETE   +%d XP"), Pay) : FString(TEXT("MISSION FAILED"));
	ResultTime = GetWorld()->GetTimeSeconds();
	if (AHeroPlayerController* PC = Player(this))
	{
		if (bSuccess) { PC->MissionDone(Pay); }
	}
	for (FCaptive& Captive : Captives)
	{
		if (Captive.Who.IsValid()) { Captive.Who->SetCaptive(false); }
	}
	Captives.Reset();
	if (Courier.IsValid() && !Courier->IsDead()) { Courier->Destroy(); }
	if (Boss.IsValid() && !Boss->IsDead()) { Boss->Destroy(); }
	Courier = nullptr;
	Boss = nullptr;
	ClearProps();
	Stage = EMissionStage::Quiet;
	Clock = -18.f;
	Limit = 0.f;
	UE_LOG(LogTemp, Log, TEXT("HeroVerse: mission %d %s"), static_cast<int32>(Kind), bSuccess ? TEXT("won") : TEXT("lost"));
}

void AMissionDirector::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	AHeroPlayerController* PC = Player(this);
	const AHeroCharacter* Hero = PC ? Cast<AHeroCharacter>(PC->GetPawn()) : nullptr;
	if (!Hero) { return; }

	// Every robot put down pays a little.
	if (const UCombatFeed* Feed = GetWorld()->GetSubsystem<UCombatFeed>(); Feed && Feed->EnemiesDefeated > KillsSeen)
	{
		PC->RobotsDestroyed(Feed->EnemiesDefeated - KillsSeen);
		KillsSeen = Feed->EnemiesDefeated;
	}

	Clock += DeltaSeconds;
	const FVector Here = Hero->GetActorLocation();
	if (Stage == EMissionStage::Quiet)
	{
		if (Clock > 0.f) { Offer(); }
		return;
	}
	if (Stage == EMissionStage::Offered)
	{
		if (FVector::Dist2D(Here, Site) < 3500.f && Here.Z - Site.Z < 5000.f) { Begin(); }
		return;
	}
	if (Limit > 0.f && Clock > Limit)
	{
		Finish(false);
		return;
	}

	// The mech and the titan reach further than a man-sized hero.
	const float Reach = Hero->GetCapsuleComponent()->GetScaledCapsuleRadius();
	const float Feet = Here.Z - Hero->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	switch (Kind)
	{
	case EMissionKind::Rescue:
		for (FCaptive& Captive : Captives)
		{
			if (!Captive.Cage || !Captive.Who.IsValid()) { continue; }
			const FVector At = Captive.Cage->GetComponentLocation();
			const bool bNear = FVector::Dist2D(Here, At) < 240.f + Reach && FMath::Abs(Feet - At.Z) < 350.f;
			Captive.Held = bNear ? Captive.Held + DeltaSeconds : FMath::Max(0.f, Captive.Held - DeltaSeconds);
			Captive.Cage->SetWorldRotation(FRotator(0.f, Clock * (30.f + 400.f * Captive.Held), 0.f));
			if (Captive.Held >= FreeSeconds)
			{
				AHeroFX::Sparks(GetWorld(), At + FVector(0.f, 0.f, 110.f), ESpark::Burst, 1.6f);
				AHeroFX::SpawnShockwave(GetWorld(), At, 260.f, FLinearColor(0.2f, 0.8f, 1.f), 0.4f);
				AHeroFX::Sound(GetWorld(), At, EHeroCue::Breaker, 1.3f);
				Captive.Cage->SetVisibility(false);
				Captive.Cage = nullptr;
				Captive.Who->SetCaptive(false);
				++Freed;
			}
		}
		if (Freed >= Captives.Num()) { Finish(true); }
		break;
	case EMissionKind::Chase:
		if (!Courier.IsValid() || Courier->IsDead()) { Finish(true); }
		break;
	case EMissionKind::Hold:
		bInside = FVector::Dist2D(Here, Site) < HoldRadius && FMath::Abs(Feet - Site.Z) < 900.f;
		Charge = FMath::Clamp(Charge + DeltaSeconds * (bInside ? 1.f / HoldSeconds : -0.4f / HoldSeconds), 0.f, 1.f);
		if (Props.Num() > 1)
		{
			Props[0]->SetWorldRotation(FRotator(0.f, Clock * (20.f + 160.f * Charge), 0.f));
			Props[1]->SetWorldRotation(FRotator(0.f, Clock * -6.f, 0.f));
		}
		if (Clock > NextWave)
		{
			NextWave = Clock + 15.f;
			int32 Alive = 0;
			for (TActorIterator<AEnemyCharacter> It(GetWorld()); It; ++It) { Alive += !It->IsDead() && FVector::Dist(It->GetActorLocation(), Site) < 6000.f; }
			if (Alive < 12) { Guard(GroundAt(Site, 1800.f, 3200.f), 2, 1, Clock > 25.f ? 1 : 0, true); }
		}
		if (Charge >= 1.f) { Finish(true); }
		break;
	default:
		if (!Boss.IsValid() || Boss->IsDead()) { Finish(true); }
		break;
	}
}

FString AMissionDirector::Title() const
{
	static const TCHAR* Names[] = { TEXT("Rescue the Captives"), TEXT("Stop the Courier"), TEXT("Hold the Relay"), TEXT("Destroy the Colossus") };
	return Names[static_cast<int32>(Kind)];
}

FString AMissionDirector::Detail() const
{
	if (Stage == EMissionStage::Offered) { return TEXT("Go to the marker to begin"); }
	switch (Kind)
	{
	case EMissionKind::Rescue: return FString::Printf(TEXT("Stand by a cage to open it (%d/%d)"), Freed, Captives.Num());
	case EMissionKind::Chase: return TEXT("Bring it down before it gets away");
	case EMissionKind::Hold: return bInside ? TEXT("Uploading: stay in the ring") : TEXT("Get back inside the ring");
	default: return TEXT("Bring down the APEX war machine");
	}
}

float AMissionDirector::Progress() const
{
	if (Stage != EMissionStage::Active) { return -1.f; }
	switch (Kind)
	{
	case EMissionKind::Rescue: return Captives.Num() ? static_cast<float>(Freed) / Captives.Num() : 0.f;
	case EMissionKind::Chase: return Courier.IsValid() ? 1.f - Courier->Health / Courier->MaxHealth : 1.f;
	case EMissionKind::Hold: return Charge;
	default: return Boss.IsValid() ? 1.f - Boss->Health / Boss->MaxHealth : 1.f;
	}
}

AEnemyCharacter* AMissionDirector::GetBoss() const
{
	return Boss.Get();
}

bool AMissionDirector::GetWaypoint(FVector& Out) const
{
	if (Stage == EMissionStage::Quiet) { return false; }
	Out = Site;
	if (Stage == EMissionStage::Active)
	{
		if (Courier.IsValid()) { Out = Courier->GetActorLocation(); }
		if (Boss.IsValid()) { Out = Boss->GetActorLocation() + FVector(0.f, 0.f, 330.f); }
		for (const FCaptive& Captive : Captives)
		{
			if (Captive.Cage) { Out = Captive.Cage->GetComponentLocation() + FVector(0.f, 0.f, 180.f); break; }
		}
	}
	return true;
}
