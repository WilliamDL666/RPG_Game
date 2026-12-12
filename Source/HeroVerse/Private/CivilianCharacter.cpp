#include "CivilianCharacter.h"

#include "AIController.h"
#include "CityInfo.h"
#include "Components/CapsuleComponent.h"
#include "EnemyCharacter.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "HeroCombat.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "UObject/ConstructorHelpers.h"

ACivilianCharacter::ACivilianCharacter()
{
	PrimaryActorTick.bCanEverTick = true;
	AIControllerClass = AAIController::StaticClass();
	AutoPossessAI = EAutoPossessAI::PlacedInWorldOrSpawned;

	GetCapsuleComponent()->InitCapsuleSize(38.f, 92.f);
	// Web lines and aim traces pass through pedestrians.
	GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
	GetMesh()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
	bUseControllerRotationYaw = false;
	UCharacterMovementComponent* Move = GetCharacterMovement();
	Move->bOrientRotationToMovement = true;
	Move->RotationRate = FRotator(0.f, 360.f, 0.f);

	static ConstructorHelpers::FObjectFinder<USkeletalMesh> Manny(TEXT("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple"));
	static ConstructorHelpers::FClassFinder<UAnimInstance> Anim(TEXT("/Game/Characters/Mannequins/Anims/Unarmed/ABP_Unarmed"));
	if (Manny.Succeeded())
	{
		GetMesh()->SetSkeletalMeshAsset(Manny.Object); // half the crowd swaps to Quinn in BeginPlay
	}
	if (Anim.Succeeded())
	{
		GetMesh()->SetAnimInstanceClass(Anim.Class);
	}
	GetMesh()->SetRelativeLocationAndRotation(FVector(0.f, 0.f, -92.f), FRotator(0.f, -90.f, 0.f));
	// Pedestrians are background dressing: cheap shadows, skip ticking the pose when off screen.
	GetMesh()->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
	GetMesh()->bCastDynamicShadow = true;
}

void ACivilianCharacter::BeginPlay()
{
	Super::BeginPlay();
	Rng.Initialize(GetUniqueID());

	static USkeletalMesh* Quinn = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Characters/Mannequins/Meshes/SKM_Quinn_Simple"));
	if (Quinn && Rng.FRand() < 0.5f)
	{
		GetMesh()->SetSkeletalMeshAsset(Quinn);
	}
	const float Scale = Rng.FRandRange(0.92f, 1.06f);
	SetActorScale3D(FVector(Scale));

	// 1950s street clothes: muted coats and trousers, a pale skin-ish second slot.
	static const FLinearColor Coats[] = {
		FLinearColor(0.12f, 0.08f, 0.05f), FLinearColor(0.05f, 0.07f, 0.12f), FLinearColor(0.15f, 0.14f, 0.12f),
		FLinearColor(0.25f, 0.06f, 0.05f), FLinearColor(0.06f, 0.1f, 0.06f), FLinearColor(0.3f, 0.25f, 0.18f),
		FLinearColor(0.03f, 0.03f, 0.03f), FLinearColor(0.35f, 0.3f, 0.32f) };
	const FLinearColor Coat = Coats[Rng.RandRange(0, UE_ARRAY_COUNT(Coats) - 1)];
	const FLinearColor Trousers = Coats[Rng.RandRange(0, UE_ARRAY_COUNT(Coats) - 1)] * 0.7f;
	for (int32 Slot = 0; Slot < GetMesh()->GetNumMaterials(); ++Slot)
	{
		if (UMaterialInstanceDynamic* MID = GetMesh()->CreateDynamicMaterialInstance(Slot))
		{
			MID->SetVectorParameterValue(TEXT("Paint Tint"), Slot == 0 ? Coat : Trousers);
			MID->SetScalarParameterValue(TEXT("MetalPaintMetallic"), 0.f);
			MID->SetScalarParameterValue(TEXT("EmissivePower"), 0.f);
		}
	}

	WalkSpeed = Rng.FRandRange(130.f, 190.f);
	GetCharacterMovement()->MaxWalkSpeed = WalkSpeed;
	NextThreatCheck = Rng.FRand();
	PickNewTarget();
}

bool ACivilianCharacter::IsPanicking() const
{
	return GetWorld()->GetTimeSeconds() < PanicUntil;
}

void ACivilianCharacter::PickNewTarget()
{
	if (UCityInfo* City = GetWorld()->GetSubsystem<UCityInfo>())
	{
		Target = City->PickGroundPoint(GetActorLocation(), 400.f, 1600.f, Rng);
	}
	StuckTime = 0.f;
}

bool ACivilianCharacter::FindThreat(FVector& Out) const
{
	const FVector Here = GetActorLocation();
	for (TActorIterator<AEnemyCharacter> It(GetWorld()); It; ++It)
	{
		if (!It->IsDead() && It->IsAggro() && FVector::DistSquared(It->GetActorLocation(), Here) < FMath::Square(1600.f))
		{
			Out = It->GetActorLocation();
			return true;
		}
	}
	if (const UCombatFeed* Feed = GetWorld()->GetSubsystem<UCombatFeed>())
	{
		const float Now = GetWorld()->GetTimeSeconds();
		for (const FDamagePopup& Popup : Feed->Popups)
		{
			if (Now - Popup.Time < 0.6f && FVector::DistSquared(Popup.Location, Here) < FMath::Square(1400.f))
			{
				Out = Popup.Location;
				return true;
			}
		}
	}
	return false;
}

void ACivilianCharacter::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const float Now = GetWorld()->GetTimeSeconds();
	UCharacterMovementComponent* Move = GetCharacterMovement();

	if (Now >= NextThreatCheck)
	{
		NextThreatCheck = Now + 0.5f;
		FVector Threat;
		if (FindThreat(Threat))
		{
			if (!IsPanicking())
			{
				Move->MaxWalkSpeed = Rng.FRandRange(480.f, 600.f);
			}
			FleeFrom = Threat;
			PanicUntil = Now + 5.f;
		}
		else if (!IsPanicking() && Move->MaxWalkSpeed > WalkSpeed)
		{
			Move->MaxWalkSpeed = WalkSpeed;
			PickNewTarget();
		}
	}

	FVector Dir;
	if (IsPanicking())
	{
		Dir = (GetActorLocation() - FleeFrom).GetSafeNormal2D();
		// Veer off walls instead of running into them.
		FHitResult Hit;
		FCollisionQueryParams Params(SCENE_QUERY_STAT(CivilianFlee), false, this);
		if (GetWorld()->LineTraceSingleByChannel(Hit, GetActorLocation(), GetActorLocation() + Dir * 250.f, ECC_WorldStatic, Params))
		{
			Dir = FVector::CrossProduct(Hit.ImpactNormal, FVector::UpVector).GetSafeNormal2D();
		}
	}
	else
	{
		if (Now < PauseUntil)
		{
			return;
		}
		const FVector ToTarget = (Target - GetActorLocation()) * FVector(1.f, 1.f, 0.f);
		if (ToTarget.SizeSquared() < FMath::Square(80.f))
		{
			// Arrived: stand around for a moment, then wander on.
			PauseUntil = Now + Rng.FRandRange(0.5f, 4.f);
			PickNewTarget();
			return;
		}
		Dir = ToTarget.GetSafeNormal();
	}

	AddMovementInput(Dir, 1.f);
	StuckTime = GetVelocity().SizeSquared2D() < FMath::Square(30.f) ? StuckTime + DeltaSeconds : 0.f;
	if (StuckTime > 1.5f)
	{
		PickNewTarget();
	}
}
