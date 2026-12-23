#include "EnemyCharacter.h"

#include "AIController.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "HeroCombat.h"
#include "HeroFX.h"
#include "RobotWreck.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "TimerManager.h"
#include "UObject/ConstructorHelpers.h"

AEnemyCharacter::AEnemyCharacter()
{
	Team = ECombatTeam::Enemies;
	Tags.Add(TEXT("Apex"));
	AIControllerClass = AAIController::StaticClass();
	AutoPossessAI = EAutoPossessAI::PlacedInWorldOrSpawned;

	GetCapsuleComponent()->InitCapsuleSize(42.f, 96.f);
	bUseControllerRotationYaw = false;
	UCharacterMovementComponent* Move = GetCharacterMovement();
	Move->bOrientRotationToMovement = true;
	Move->RotationRate = FRotator(0.f, 540.f, 0.f);
	Move->GravityScale = 1.3f;

	static ConstructorHelpers::FObjectFinder<USkeletalMesh> SkelMesh(TEXT("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple"));
	static ConstructorHelpers::FClassFinder<UAnimInstance> Anim(TEXT("/Game/Characters/Mannequins/Anims/Unarmed/ABP_Unarmed"));
	static ConstructorHelpers::FObjectFinder<UAnimSequence> Attack(TEXT("/Game/Characters/Mannequins/Anims/Unarmed/Attack/MM_Attack_01"));
	if (SkelMesh.Succeeded())
	{
		GetMesh()->SetSkeletalMeshAsset(SkelMesh.Object);
	}
	if (Anim.Succeeded())
	{
		GetMesh()->SetAnimInstanceClass(Anim.Class);
	}
	AttackAnim = HeroCombat::FindMartialAnim(TEXT("attacks_punch1"));
	if (!AttackAnim)
	{
		AttackAnim = Attack.Object;
	}
	HeavyAttackAnim = HeroCombat::FindMartialAnim(TEXT("attacks_punch_chargestyle"));
	HitAnims = { HeroCombat::FindMartialAnim(TEXT("hit_light_front")), HeroCombat::FindMartialAnim(TEXT("hit_head_front")),
		HeroCombat::FindMartialAnim(TEXT("hit_body_front")) };
	KnockdownAnim = HeroCombat::FindMartialAnim(TEXT("knockdown_down_01"));
	GetUpAnim = HeroCombat::FindMartialAnim(TEXT("down_rise_Inplace1"));
	DeathAnims = { HeroCombat::FindMartialAnim(TEXT("Dead1")), HeroCombat::FindMartialAnim(TEXT("Dead2")),
		HeroCombat::FindMartialAnim(TEXT("Dead3")), HeroCombat::FindMartialAnim(TEXT("Dead4")) };
	GetMesh()->SetRelativeLocationAndRotation(FVector(0.f, 0.f, -96.f), FRotator(0.f, -90.f, 0.f));

	static ConstructorHelpers::FObjectFinder<USkeletalMesh> ShellMesh(TEXT("/Game/Characters/Apex/SKM_ApexArmor"));
	if (ShellMesh.Succeeded())
	{
		Shell = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Shell"));
		Shell->SetupAttachment(GetMesh());
		Shell->SetSkeletalMeshAsset(ShellMesh.Object);
		Shell->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		// Skip animating the shell when the robot is off screen; the body still updates.
		Shell->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
	}
}

AEnemyCharacter* AEnemyCharacter::Spawn(UWorld* World, EEnemyKind Kind, const FVector& Location)
{
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
	AEnemyCharacter* Enemy = World->SpawnActorDeferred<AEnemyCharacter>(AEnemyCharacter::StaticClass(), FTransform(Location),
		nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn);
	if (Enemy)
	{
		Enemy->Configure(Kind);
		Enemy->FinishSpawning(FTransform(FRotator(0.f, FMath::FRandRange(0.f, 360.f), 0.f), Location));
	}
	return Enemy;
}

void AEnemyCharacter::Configure(EEnemyKind InKind)
{
	Kind = InKind;
	switch (Kind)
	{
	case EEnemyKind::Soldier:
		MaxHealth = 60.f; Defense = 0.f; AttackDamage = 8.f; AttackRange = 170.f;
		WindUpTime = 0.45f; AttackCooldown = 1.4f; MoveSpeed = 430.f;
		break;
	case EEnemyKind::Gunner:
		MaxHealth = 45.f; Defense = 0.f; AttackDamage = 6.f; AttackRange = 2200.f;
		WindUpTime = 0.7f; AttackCooldown = 2.f; MoveSpeed = 360.f; SightRange = 2800.f;
		break;
	case EEnemyKind::Heavy:
		MaxHealth = 220.f; Defense = 30.f; AttackDamage = 20.f; AttackRange = 300.f;
		WindUpTime = 0.9f; RecoverTime = 0.9f; AttackCooldown = 2.6f; MoveSpeed = 300.f;
		SetActorScale3D(FVector(1.3f));
		break;
	}
}

void AEnemyCharacter::BeginPlay()
{
	Super::BeginPlay();
	Home = GetActorLocation();
	PatrolPoint = Home;
	GetCharacterMovement()->MaxWalkSpeed = MoveSpeed;

	if (Shell)
	{
		Shell->SetLeaderPoseComponent(GetMesh());
		// Eye and chest light by kind: gunners yellow, soldiers and heavies red.
		const FLinearColor Eye = Kind == EEnemyKind::Gunner ? FLinearColor(1.f, 0.75f, 0.05f) : FLinearColor(1.f, 0.07f, 0.03f);
		const TArray<FName> Slots = Shell->GetMaterialSlotNames();
		for (int32 i = 0; i < Slots.Num(); ++i)
		{
			if (Slots[i].ToString().StartsWith(TEXT("Glow")))
			{
				if (UMaterialInstanceDynamic* MID = Shell->CreateDynamicMaterialInstance(i))
				{
					MID->SetVectorParameterValue(TEXT("Color"), Eye);
					MID->SetScalarParameterValue(TEXT("Intensity"), Kind == EEnemyKind::Heavy ? 6.f : 4.f);
				}
			}
		}
	}

	// APEX livery: dark plating with a glowing chest light per kind.
	const FLinearColor Plate = Kind == EEnemyKind::Heavy ? FLinearColor(0.04f, 0.04f, 0.05f) : FLinearColor(0.09f, 0.1f, 0.12f);
	const FLinearColor Light = Kind == EEnemyKind::Gunner ? FLinearColor(1.f, 0.8f, 0.1f) : FLinearColor(1.f, 0.25f, 0.05f);
	for (int32 Slot = 0; Slot < GetMesh()->GetNumMaterials(); ++Slot)
	{
		if (UMaterialInstanceDynamic* MID = GetMesh()->CreateDynamicMaterialInstance(Slot))
		{
			MID->SetVectorParameterValue(TEXT("Paint Tint"), Slot == 0 ? Plate : Plate * 1.6f);
			MID->SetScalarParameterValue(TEXT("MetalPaintMetallic"), 0.8f);
			MID->SetVectorParameterValue(TEXT("LogoTint"), Light);
			MID->SetScalarParameterValue(TEXT("EmissivePower"), 25.f);
		}
	}
}

ACombatCharacter* AEnemyCharacter::GetTarget() const
{
	ACombatCharacter* Target = Cast<ACombatCharacter>(UGameplayStatics::GetPlayerPawn(this, 0));
	return Target && !Target->IsDead() ? Target : nullptr;
}

bool AEnemyCharacter::CanSee(const ACombatCharacter* Target) const
{
	FHitResult Hit;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(EnemySight), false, this);
	Params.AddIgnoredActor(Target);
	return !GetWorld()->LineTraceSingleByChannel(Hit, GetActorLocation() + FVector(0.f, 0.f, 60.f), Target->GetActorLocation(), ECC_Visibility, Params);
}

void AEnemyCharacter::FaceTowards(const FVector& Point, float DeltaSeconds)
{
	const FRotator Want(0.f, (Point - GetActorLocation()).Rotation().Yaw, 0.f);
	SetActorRotation(FMath::RInterpTo(GetActorRotation(), Want, DeltaSeconds, 10.f));
}

float AEnemyCharacter::GetWindUpAlpha() const
{
	return State == EEnemyState::WindUp ? FMath::Clamp(StateTime / WindUpTime, 0.f, 1.f) : 0.f;
}

void AEnemyCharacter::Bind(float Seconds)
{
	BoundUntil = FMath::Max(BoundUntil, GetWorld()->GetTimeSeconds() + Seconds);
	StunUntil = FMath::Max(StunUntil, BoundUntil);
	if (State == EEnemyState::WindUp)
	{
		State = EEnemyState::Recover;
		StateTime = 0.f;
	}
}

bool AEnemyCharacter::IsBound() const
{
	return GetWorld()->GetTimeSeconds() < BoundUntil;
}

void AEnemyCharacter::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (State == EEnemyState::Dead)
	{
		TickOverload(DeltaSeconds);
		return;
	}

	const float Now = GetWorld()->GetTimeSeconds();
	StateTime += DeltaSeconds;

	// Stunned or bound: no actions, and a hit interrupts a wind-up.
	if (IsStunned())
	{
		if (State == EEnemyState::WindUp)
		{
			State = EEnemyState::Recover;
			StateTime = 0.f;
		}
		return;
	}

	ACombatCharacter* Target = GetTarget();
	const FVector Me = GetActorLocation();
	// Measure to the nearest part of the target's body, not its centre: the mech's centre is metres overhead.
	FVector TargetPoint = Me;
	float Dist = BIG_NUMBER;
	if (Target)
	{
		const UCapsuleComponent* Body = Target->GetCapsuleComponent();
		const float HalfHeight = Body->GetScaledCapsuleHalfHeight();
		TargetPoint = Target->GetActorLocation();
		TargetPoint.Z = FMath::Clamp(Me.Z, TargetPoint.Z - HalfHeight, TargetPoint.Z + HalfHeight);
		Dist = FMath::Max(0.f, FVector::Dist(Me, TargetPoint) - FMath::Max(0.f, Body->GetScaledCapsuleRadius() - 42.f));
	}
	const float Height = TargetPoint.Z - Me.Z;
	// A hero up a wall or in the sky is out of reach for melee units.
	const bool bReachable = Height < 350.f;

	switch (State)
	{
	case EEnemyState::Patrol:
	{
		if (Target && Dist < SightRange && CanSee(Target))
		{
			State = EEnemyState::Chase;
			StateTime = 0.f;
			break;
		}
		if (FVector::Dist2D(Me, PatrolPoint) < 120.f || StateTime > 6.f)
		{
			PatrolPoint = Home + FVector(FMath::FRandRange(-600.f, 600.f), FMath::FRandRange(-600.f, 600.f), 0.f);
			StateTime = 0.f;
		}
		GetCharacterMovement()->MaxWalkSpeed = MoveSpeed * 0.4f;
		AddMovementInput((PatrolPoint - Me).GetSafeNormal2D(), 1.f);
		break;
	}
	case EEnemyState::Chase:
	{
		if (!Target || Dist > SightRange * 1.6f)
		{
			State = EEnemyState::Patrol;
			StateTime = 0.f;
			break;
		}
		GetCharacterMovement()->MaxWalkSpeed = MoveSpeed;
		const FVector ToTarget = (Target->GetActorLocation() - Me).GetSafeNormal2D();
		const bool bInRange = Kind == EEnemyKind::Gunner ? Dist < AttackRange && CanSee(Target) : Dist < AttackRange && bReachable;

		if (bInRange && Now >= NextAttackTime)
		{
			State = EEnemyState::WindUp;
			StateTime = 0.f;
			GetCharacterMovement()->StopMovementImmediately();
			break;
		}
		if (Kind == EEnemyKind::Gunner)
		{
			// Keep a firing distance: close in when far, back off when crowded.
			if (Dist > AttackRange * 0.8f || !CanSee(Target)) { AddMovementInput(ToTarget, 1.f); }
			else if (Dist < 700.f) { AddMovementInput(-ToTarget, 1.f); }
			FaceTowards(Target->GetActorLocation(), DeltaSeconds);
		}
		else if (bReachable || FVector::Dist2D(Me, Target->GetActorLocation()) > 250.f)
		{
			AddMovementInput(ToTarget, 1.f);
		}
		else
		{
			FaceTowards(Target->GetActorLocation(), DeltaSeconds); // hero is above us: wait below
		}
		break;
	}
	case EEnemyState::WindUp:
	{
		if (Target)
		{
			FaceTowards(Target->GetActorLocation(), DeltaSeconds);
		}
		if (StateTime >= WindUpTime)
		{
			if (Target)
			{
				Strike(Target);
			}
			State = EEnemyState::Recover;
			StateTime = 0.f;
			NextAttackTime = Now + AttackCooldown * FMath::FRandRange(0.8f, 1.2f);
		}
		break;
	}
	case EEnemyState::Recover:
	{
		if (StateTime >= RecoverTime)
		{
			State = EEnemyState::Chase;
			StateTime = 0.f;
		}
		break;
	}
	default:
		break;
	}
}

void AEnemyCharacter::Strike(ACombatCharacter* Target)
{
	FCombatHit Hit;
	Hit.Damage = AttackDamage;
	Hit.StunTime = 0.3f;
	Hit.HitStop = 0.04f;

	if (Kind == EEnemyKind::Gunner)
	{
		// Hitscan with a miss chance; a dodging hero is never hit.
		const FVector Muzzle = GetMesh()->GetSocketLocation(TEXT("hand_r"));
		const FVector Aim = Target->GetActorLocation() + FVector(0.f, 0.f, 30.f);
		const bool bHits = FMath::FRand() < 0.75f && !Target->IsInvulnerable() && CanSee(Target);
		const FVector End = bHits ? Aim : Aim + FMath::VRand() * 250.f;
		AHeroFX::SpawnBeam(GetWorld(), Muzzle, End, FLinearColor(1.f, 0.6f, 0.1f), 6.f, 0.12f);
		if (bHits)
		{
			Hit.Knockback = (Aim - Muzzle).GetSafeNormal2D() * 150.f;
			Target->ReceiveHit(Hit, this);
		}
		return;
	}

	PlayOneShot(Kind == EEnemyKind::Heavy && HeavyAttackAnim ? HeavyAttackAnim.Get() : AttackAnim.Get());
	if (Kind == EEnemyKind::Heavy)
	{
		const FVector Feet = GetActorLocation() - FVector(0.f, 0.f, GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
		HeroCombat::HitSphere(this, Feet, 320.f, Hit, 900.f, 450.f);
		AHeroFX::SpawnShockwave(GetWorld(), Feet, 320.f, FLinearColor(1.f, 0.3f, 0.1f), 0.4f);
		return;
	}
	// Soldier: a punch that only lands if the hero is still in front and close.
	const FVector Facing = GetActorForwardVector();
	const FVector ToTarget = (Target->GetActorLocation() - GetActorLocation()) * FVector(1.f, 1.f, 0.f);
	const float Reach = AttackRange + 60.f + FMath::Max(0.f, Target->GetCapsuleComponent()->GetScaledCapsuleRadius() - 42.f);
	if (ToTarget.Size() < Reach && FVector::DotProduct(Facing, ToTarget.GetSafeNormal()) > 0.4f)
	{
		Hit.Knockback = Facing * 400.f;
		Target->ReceiveHit(Hit, this);
	}
}

float AEnemyCharacter::ReceiveHit(const FCombatHit& Hit, AActor* Source)
{
	const float Dealt = Super::ReceiveHit(Hit, Source);
	if (Dealt > 0.f && !IsDead())
	{
		// A later hit supersedes both the attack clip and any pending get-up.
		GetWorldTimerManager().ClearTimer(RiseTimer);
		// Big hits knock soldiers and gunners off their feet; heavies only stagger.
		const bool bKnockdown = Kind != EEnemyKind::Heavy && (Hit.Knockback.Z > 300.f || Dealt >= 25.f) && KnockdownAnim;
		if (bKnockdown)
		{
			StunUntil = FMath::Max(StunUntil, GetWorld()->GetTimeSeconds() + 1.6f);
			PlayClip(KnockdownAnim, 1.3f, 0.f);
			TWeakObjectPtr<AEnemyCharacter> Self(this);
			GetWorldTimerManager().SetTimer(RiseTimer, [Self]()
			{
				if (Self.IsValid() && !Self->IsDead())
				{
					Self->PlayClip(Self->GetUpAnim, 1.4f, Self->GetUpAnim ? Self->GetUpAnim->GetPlayLength() / 1.4f : 0.2f);
				}
			}, 0.9f, false);
		}
		else if (HitAnims.Num() > 0)
		{
			int32 Index=0;
			switch(Hit.Reaction)
			{
			case EStrikeReaction::Light: Index=0; break;
			case EStrikeReaction::Head: Index=1; break;
			case EStrikeReaction::Body: Index=2; break;
			default: Index=FMath::RandRange(0,HitAnims.Num()-1); break;
			}
			UAnimSequence* Clip=HitAnims.IsValidIndex(Index)?HitAnims[Index].Get():HitAnims[0].Get();
			PlayClip(Clip, 1.6f, Clip ? Clip->GetPlayLength() / 1.6f * 0.8f : 0.2f);
		}
	}
	return Dealt;
}

void AEnemyCharacter::PlayClip(UAnimSequence* Anim, float Rate, float BackToBlueprintAfter)
{
	if (!Anim)
	{
		return;
	}
	GetMesh()->PlayAnimation(Anim, false);
	GetMesh()->SetPlayRate(Rate);
	GetWorldTimerManager().ClearTimer(ClipTimer);
	if (BackToBlueprintAfter > 0.f)
	{
		TWeakObjectPtr<AEnemyCharacter> Self(this);
		GetWorldTimerManager().SetTimer(ClipTimer, [Self]()
		{
			if (Self.IsValid() && !Self->IsDead())
			{
				Self->GetMesh()->SetAnimationMode(EAnimationMode::AnimationBlueprint);
			}
		}, BackToBlueprintAfter, false);
	}
}

void AEnemyCharacter::PlayOneShot(UAnimSequence* Anim)
{
	if (!Anim)
	{
		return;
	}
	PlayClip(Anim,1.f,FMath::Max(0.2f,Anim->GetPlayLength()*.8f));
}

void AEnemyCharacter::OnDied(AActor* Killer)
{
	State = EEnemyState::Dead;
	StateTime = 0.f;
	FuseScale = FMath::FRandRange(0.75f, 1.7f);
	if (UCombatFeed* Feed = GetWorld()->GetSubsystem<UCombatFeed>())
	{
		++Feed->EnemiesDefeated;
	}

	// A death clip (held on its last frame), no longer blocking anyone, then clean up.
	GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
	GetCharacterMovement()->StopMovementImmediately();
	UAnimSequence* Death = DeathAnims.Num() > 0 ? DeathAnims[FMath::RandRange(0, DeathAnims.Num() - 1)].Get() : nullptr;
	if (Death)
	{
		PlayClip(Death, 1.2f, 0.f);
	}
	else
	{
		GetMesh()->SetCollisionProfileName(TEXT("Ragdoll"));
		GetMesh()->SetSimulatePhysics(true);
	}
	SetLifeSpan(6.f);
}

void AEnemyCharacter::TickOverload(float DeltaSeconds)
{
	if (bBurst)
	{
		return;
	}
	StateTime += DeltaSeconds;
	const float Fuse = (Kind == EEnemyKind::Heavy ? 1.1f : 0.7f) * FuseScale;
	const float Alpha = FMath::Clamp(StateTime / Fuse, 0.f, 1.f);
	if (Shell)
	{
		const float Pulse = 0.5f + 0.5f * FMath::Sin(Alpha * Alpha * 40.f);
		for (int32 Slot = 0; Slot < Shell->GetNumMaterials(); ++Slot)
		{
			if (UMaterialInstanceDynamic* MID = Cast<UMaterialInstanceDynamic>(Shell->GetMaterial(Slot)))
			{
				MID->SetScalarParameterValue(TEXT("Intensity"), 3.f + 22.f * Alpha * Pulse);
			}
		}
	}
	if (Alpha < 1.f)
	{
		return;
	}
	bBurst = true;
	const FLinearColor Eye = Kind == EEnemyKind::Gunner ? FLinearColor(1.f, 0.75f, 0.05f) : FLinearColor(1.f, 0.07f, 0.03f);
	if (ARobotWreck::Burst(GetMesh(), GetVelocity(), Kind == EEnemyKind::Heavy ? 1.5f : 1.f, Eye))
	{
		GetMesh()->SetVisibility(false, true);
		GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		GetCharacterMovement()->DisableMovement();
		SetLifeSpan(1.f);
	}
}
