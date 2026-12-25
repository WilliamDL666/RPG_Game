#include "EnemyCharacter.h"

#include "AIController.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "HeroCombat.h"
#include "HeroCharacter.h"
#include "HeroFX.h"
#include "HeroVisuals.h"
#include "PowerEffect.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/SkeletalMesh.h"
#include "RobotWreck.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "TimerManager.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	struct FGearPiece
	{
		const TCHAR* Mesh;
		const TCHAR* Bone;
		uint8 Kinds; // bit per EEnemyKind
	};
	constexpr uint8 GunnerBit = 1 << static_cast<int32>(EEnemyKind::Gunner);
	constexpr uint8 HeavyBit = 1 << static_cast<int32>(EEnemyKind::Heavy);
	constexpr uint8 BossBit = 1 << static_cast<int32>(EEnemyKind::Boss);
	const FGearPiece GearPieces[] = {
		{ TEXT("SM_Gear_Cannon"), TEXT("lowerarm_r"), GunnerBit }, { TEXT("SM_Gear_Scope"), TEXT("head"), GunnerBit }, { TEXT("SM_Gear_Drum"), TEXT("spine_05"), GunnerBit },
		{ TEXT("SM_Gear_PauldronL"), TEXT("upperarm_l"), HeavyBit | BossBit }, { TEXT("SM_Gear_PauldronR"), TEXT("upperarm_r"), HeavyBit | BossBit },
		{ TEXT("SM_Gear_FistL"), TEXT("lowerarm_l"), HeavyBit | BossBit }, { TEXT("SM_Gear_FistR"), TEXT("lowerarm_r"), HeavyBit | BossBit },
		{ TEXT("SM_Gear_Furnace"), TEXT("spine_05"), HeavyBit | BossBit }, { TEXT("SM_Gear_Jaw"), TEXT("head"), HeavyBit },
		{ TEXT("SM_Gear_Crown"), TEXT("head"), BossBit }, { TEXT("SM_Gear_Guns"), TEXT("spine_05"), BossBit } };

	FLinearColor EyeColor(EEnemyKind Kind)
	{
		return Kind == EEnemyKind::Gunner ? FLinearColor(1.f, 0.75f, 0.05f) : Kind == EEnemyKind::Boss ? FLinearColor(1.f, 0.03f, 0.12f) : FLinearColor(1.f, 0.07f, 0.03f);
	}
}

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
	const TPair<const TCHAR*, const TCHAR*> Falls[] = { { TEXT("knockdown_up_03"), TEXT("down_rise_Inplace1") }, { TEXT("knockdown_down_01"), TEXT("down_down_rise_Inplace") },
		{ TEXT("knockdown_up_03"), TEXT("down_rise_Inplace2") } };
	for (const auto& Pair : Falls)
	{
		UAnimSequence* Fall = HeroCombat::FindMartialAnim(Pair.Key);
		UAnimSequence* Rise = HeroCombat::FindMartialAnim(Pair.Value);
		if (Fall && Rise) { FallAnims.Add(Fall); RiseAnims.Add(Rise); }
	}
	DeathAnims = { HeroCombat::FindMartialAnim(TEXT("Dead1")), HeroCombat::FindMartialAnim(TEXT("Dead2")),
		HeroCombat::FindMartialAnim(TEXT("Dead3")), HeroCombat::FindMartialAnim(TEXT("Dead4")) };
	GetMesh()->SetRelativeLocationAndRotation(FVector(0.f, 0.f, -96.f), FRotator(0.f, -90.f, 0.f));
	// Hits are traced against the capsule: the bones have no bodies to drag along until the ragdoll, and far ones pose less often.
	GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	GetMesh()->KinematicBonesUpdateType = EKinematicBonesUpdateToPhysics::SkipAllBones;
	GetMesh()->SetGenerateOverlapEvents(false);
	GetMesh()->bEnableUpdateRateOptimizations = true;

	for (const FGearPiece& Piece : GearPieces)
	{
		ConstructorHelpers::FObjectFinder<UStaticMesh> Found(*FString::Printf(TEXT("/Game/Characters/Apex/Gear/%s"), Piece.Mesh));
		Gear.Add(Found.Object);
	}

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
	case EEnemyKind::Boss:
		MaxHealth = 2600.f; Defense = 40.f; AttackDamage = 30.f; AttackRange = 750.f;
		WindUpTime = 1.05f; RecoverTime = 0.7f; AttackCooldown = 2.6f; MoveSpeed = 520.f; SightRange = 9000.f;
		SetActorScale3D(FVector(3.4f));
		GetMesh()->GlobalAnimRateScale = 0.75f;
		break;
	}
}

void AEnemyCharacter::Hunt()
{
	SightRange = FMath::Max(SightRange, 20000.f);
	State = EEnemyState::Chase;
	StateTime = 0.f;
}

void AEnemyCharacter::Dress()
{
	const bool bBoss = Kind == EEnemyKind::Boss;
	const FLinearColor Plate = Kind == EEnemyKind::Gunner ? FLinearColor(0.42f, 0.36f, 0.24f) : bBoss ? FLinearColor(0.05f, 0.05f, 0.058f)
		: Kind == EEnemyKind::Heavy ? FLinearColor(0.2f, 0.028f, 0.02f) : FLinearColor(0.07f, 0.075f, 0.085f);
	const FLinearColor Trim = Kind == EEnemyKind::Gunner ? FLinearColor(0.9f, 0.58f, 0.04f) : bBoss ? FLinearColor(0.42f, 0.012f, 0.02f) : FLinearColor(0.8f, 0.28f, 0.03f);
	if (Shell && Kind != EEnemyKind::Soldier)
	{
		const TArray<FName> Slots = Shell->GetMaterialSlotNames();
		for (int32 i = 0; i < Slots.Num(); ++i)
		{
			const FString Slot = Slots[i].ToString();
			if (Slot.StartsWith(TEXT("Glow")) || Slot.Contains(TEXT("Dark"))) { continue; }
			if (UMaterialInstanceDynamic* MID = Shell->CreateDynamicMaterialInstance(i))
			{
				MID->SetVectorParameterValue(TEXT("Color"), Slot.Contains(TEXT("Hazard")) ? Trim : Plate);
			}
		}
	}

	UMaterialInterface* Paints[4] = {};
	const FReferenceSkeleton& Bones = GetMesh()->GetSkeletalMeshAsset()->GetRefSkeleton();
	for (int32 i = 0; i < UE_ARRAY_COUNT(GearPieces); ++i)
	{
		const FGearPiece& Piece = GearPieces[i];
		int32 Bone = Bones.FindBoneIndex(Piece.Bone);
		if (!(Piece.Kinds & (1 << static_cast<int32>(Kind))) || !Gear[i] || Bone == INDEX_NONE) { continue; }
		if (!Paints[0])
		{
			Paints[0] = HeroVisuals::MakeSolid(this, FLinearColor(0.022f, 0.022f, 0.027f), 0.7f, 0.38f);
			Paints[1] = HeroVisuals::MakeSolid(this, Plate * 1.15f, 0.7f, 0.33f);
			Paints[2] = HeroVisuals::MakeSolid(this, Trim, 0.35f, 0.42f);
			Paints[3] = HeroVisuals::MakeGlow(this, EyeColor(Kind), 7.f);
		}
		// The parts are modelled in place round the rest pose: undo the bone's rest transform to hang them on it.
		FTransform Rest = Bones.GetRefBonePose()[Bone];
		while ((Bone = Bones.GetParentIndex(Bone)) != INDEX_NONE) { Rest *= Bones.GetRefBonePose()[Bone]; }
		UStaticMeshComponent* Part = NewObject<UStaticMeshComponent>(this);
		Part->SetStaticMesh(Gear[i]);
		Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Part->SetupAttachment(GetMesh(), Piece.Bone);
		Part->SetRelativeTransform(Rest.Inverse());
		Part->RegisterComponent();
		const TArray<FName> Slots = Part->GetMaterialSlotNames();
		for (int32 k = 0; k < Slots.Num(); ++k)
		{
			const FString Slot = Slots[k].ToString();
			Part->SetMaterial(k, Paints[Slot.Contains(TEXT("Glow")) ? 3 : Slot.Contains(TEXT("Hazard")) ? 2 : Slot.Contains(TEXT("Metal")) ? 1 : 0]);
		}
	}
}

void AEnemyCharacter::BeginPlay()
{
	Super::BeginPlay();
	Home = GetActorLocation();
	PatrolPoint = Home;
	GetCharacterMovement()->MaxWalkSpeed = MoveSpeed;
	Dress();

	if (Shell)
	{
		Shell->SetLeaderPoseComponent(GetMesh());
		// Eye and chest light by kind: gunners yellow, soldiers and heavies red.
		const FLinearColor Eye = EyeColor(Kind);
		const TArray<FName> Slots = Shell->GetMaterialSlotNames();
		for (int32 i = 0; i < Slots.Num(); ++i)
		{
			if (Slots[i].ToString().StartsWith(TEXT("Glow")))
			{
				if (UMaterialInstanceDynamic* MID = Shell->CreateDynamicMaterialInstance(i))
				{
					MID->SetVectorParameterValue(TEXT("Color"), Eye);
					MID->SetScalarParameterValue(TEXT("Intensity"), Kind == EEnemyKind::Soldier ? 4.f : 6.f);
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
	if (IsMassive()) { Seconds = FMath::Min(Seconds * 0.25f, 0.8f); } // it tears loose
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
		const bool bInRange = Kind == EEnemyKind::Boss ? (Dist < AttackRange && bReachable) || (Dist < 7500.f && CanSee(Target)) : Kind == EEnemyKind::Gunner ? Dist < AttackRange && CanSee(Target) : Dist < AttackRange && bReachable;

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
	if (Kind == EEnemyKind::Boss)
	{
		BossStrike(Target);
		return;
	}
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

void AEnemyCharacter::BossStrike(ACombatCharacter* Target)
{
	UWorld* World = GetWorld();
	const FVector Feet = GetActorLocation() - FVector(0.f, 0.f, GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
	const FVector Aim = Target->GetActorLocation();
	FCombatHit Hit;
	Hit.Damage = AttackDamage;
	Hit.StunTime = 0.35f;
	Hit.HitStop = 0.05f;
	const TWeakObjectPtr<AEnemyCharacter> Self(this);
	if (FVector::Dist2D(Aim, Feet) < 1000.f && Aim.Z - Feet.Z < 900.f)
	{
		// Slam: everything on the ground nearby is thrown clear.
		PlayOneShot(HeavyAttackAnim ? HeavyAttackAnim.Get() : AttackAnim.Get());
		FTimerHandle Land;
		GetWorldTimerManager().SetTimer(Land, [Self, Feet, Hit]()
		{
			if (!Self.IsValid() || Self->IsDead()) { return; }
			APowerEffect::Play(EPowerEffect::Quake, Self.Get(), Feet, 1.f, nullptr, FVector::ZeroVector, .7f);
			AHeroFX::SpawnShockwave(Self->GetWorld(), Feet + FVector(0.f, 0.f, 20.f), 950.f, FLinearColor(1.f, 0.18f, 0.06f), 0.5f);
			AHeroFX::Sound(Self->GetWorld(), Feet, EHeroCue::Rupture, 0.6f);
			HeroCombat::HitSphere(Self.Get(), Feet + FVector(0.f, 0.f, 100.f), 900.f, Hit, 1300.f, 600.f);
			if (AHeroCharacter* Hero = Cast<AHeroCharacter>(UGameplayStatics::GetPlayerPawn(Self.Get(), 0))) { Hero->CameraKick(10.f); }
		}, 0.35f, false);
		return;
	}
	if (Aim.Z - Feet.Z > 1100.f)
	{
		// The hero is airborne: a burst of aimed bolts from the shoulder guns.
		for (int32 i = 0; i < (bEnraged ? 5 : 3); ++i)
		{
			FTimerHandle Shot;
			GetWorldTimerManager().SetTimer(Shot, [Self, i, Hit]()
			{
				ACombatCharacter* Prey = Self.IsValid() && !Self->IsDead() ? Self->GetTarget() : nullptr;
				if (!Prey) { return; }
				const FVector Muzzle = Self->GetMesh()->GetSocketLocation(TEXT("spine_05")) + Self->GetActorRightVector() * (i % 2 ? 85.f : -85.f) + FVector(0.f, 0.f, 110.f);
				const bool bHits = FMath::FRand() < 0.55f && !Prey->IsInvulnerable() && Self->CanSee(Prey);
				const FVector End = Prey->GetActorLocation() + (bHits ? FVector::ZeroVector : FMath::VRand() * 400.f);
				AHeroFX::SpawnBeam(Self->GetWorld(), Muzzle, End, FLinearColor(1.f, 0.12f, 0.08f), 22.f, 0.22f);
				AHeroFX::Sound(Self->GetWorld(), Muzzle, EHeroCue::Fling, 0.7f);
				FCombatHit Bolt = Hit;
				Bolt.Damage *= 0.4f;
				if (bHits) { Prey->ReceiveHit(Bolt, Self.Get()); }
			}, 0.02f + 0.2f * i, false);
		}
		return;
	}
	// Barrage: shells rain round the hero; each spot is ringed before it lands, so keep moving.
	const FCollisionQueryParams Query(SCENE_QUERY_STAT(BossShell), false, this);
	for (int32 i = 0; i < (bEnraged ? 9 : 6); ++i)
	{
		FTimerHandle Launch;
		GetWorldTimerManager().SetTimer(Launch, [Self, Query, Hit, i]()
		{
			ACombatCharacter* Prey = Self.IsValid() && !Self->IsDead() ? Self->GetTarget() : nullptr;
			if (!Prey) { return; }
			// Leads the hero a little; every third shell is aimed dead on.
			FVector At = Prey->GetActorLocation() + Prey->GetVelocity() * 0.45f + (i % 3 ? FVector(FMath::FRandRange(-520.f, 520.f), FMath::FRandRange(-520.f, 520.f), 0.f) : FVector::ZeroVector);
			FHitResult Floor;
			if (Self->GetWorld()->LineTraceSingleByChannel(Floor, At + FVector(0.f, 0.f, 100.f), At - FVector(0.f, 0.f, 3000.f), ECC_WorldStatic, Query)) { At = Floor.ImpactPoint; }
			const FVector From = Self->GetMesh()->GetSocketLocation(TEXT("spine_05"));
			APowerEffect::Play(EPowerEffect::Meteor, Self.Get(), At, 1.75f, nullptr, FMath::Lerp(At, From, 0.35f) + FVector(0.f, 0.f, 2400.f), 0.75f);
			FTimerHandle Impact;
			Self->GetWorldTimerManager().SetTimer(Impact, [Self, At, Hit]()
			{
				if (!Self.IsValid()) { return; }
				FCombatHit Shell = Hit;
				Shell.Damage *= 0.55f;
				HeroCombat::HitSphere(Self.Get(), At + FVector(0.f, 0.f, 60.f), 270.f, Shell, 600.f, 380.f);
				AHeroFX::Sound(Self->GetWorld(), At, EHeroCue::Rupture, 1.15f);
			}, APowerEffect::MeteorFall, false);
		}, 0.02f + 0.22f * i, false);
	}
}

float AEnemyCharacter::ReceiveHit(const FCombatHit& Hit, AActor* Source)
{
	const float Dealt = Super::ReceiveHit(Hit, Source);
	if (Kind == EEnemyKind::Boss)
	{
		// Shrugs off blows. At half health it burns brighter, attacks faster and calls for help.
		if (!IsDead() && !bEnraged && Health < MaxHealth * 0.5f)
		{
			bEnraged = true;
			AttackCooldown = 1.7f;
			WindUpTime = 0.8f;
			GetCharacterMovement()->MaxWalkSpeed = MoveSpeed = 680.f;
			AHeroFX::SpawnShockwave(GetWorld(), GetActorLocation(), 1500.f, FLinearColor(1.f, 0.05f, 0.1f), 0.8f);
			AHeroFX::Sound(GetWorld(), GetActorLocation(), EHeroCue::Rupture, 0.5f);
			for (int32 i = 0; i < 3; ++i)
			{
				const FVector Beside = GetActorLocation() + FRotator(0.f, 120.f * i, 0.f).RotateVector(FVector(700.f, 0.f, -180.f));
				if (AEnemyCharacter* Bot = Spawn(GetWorld(), i ? EEnemyKind::Soldier : EEnemyKind::Gunner, Beside)) { Bot->Hunt(); }
			}
		}
		return Dealt;
	}
	if (Dealt > 0.f && !IsDead())
	{
		// A later hit supersedes both the attack clip and any pending get-up.
		GetWorldTimerManager().ClearTimer(RiseTimer);
		// Big hits knock soldiers and gunners off their feet; heavies only stagger.
		const bool bKnockdown = Kind != EEnemyKind::Heavy && (Hit.Knockback.Z > 300.f || Dealt >= 25.f) && FallAnims.Num() > 0;
		if (bKnockdown)
		{
			StunUntil = FMath::Max(StunUntil, GetWorld()->GetTimeSeconds() + 1.6f);
			const int32 Way = FMath::RandHelper(FallAnims.Num());
			PlayClip(FallAnims[Way], 1.3f, 0.f);
			TWeakObjectPtr<AEnemyCharacter> Self(this);
			GetWorldTimerManager().SetTimer(RiseTimer, [Self, Way]()
			{
				if (Self.IsValid() && !Self->IsDead())
				{
					Self->PlayClip(Self->RiseAnims[Way], 1.4f, Self->RiseAnims[Way]->GetPlayLength() / 1.4f);
				}
			}, FMath::Max(0.9f, FallAnims[Way]->GetPlayLength() / 1.3f), false);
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
	const float Fuse = Kind == EEnemyKind::Boss ? 2.4f : (Kind == EEnemyKind::Heavy ? 1.1f : 0.7f) * FuseScale;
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
	const FLinearColor Eye = EyeColor(Kind);
	if (ARobotWreck::Burst(GetMesh(), GetVelocity(), Kind == EEnemyKind::Boss ? 3.2f : Kind == EEnemyKind::Heavy ? 1.5f : 1.f, Eye))
	{
		GetMesh()->SetVisibility(false, true);
		GetCapsuleComponent()->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		GetCharacterMovement()->DisableMovement();
		SetLifeSpan(1.f);
	}
}
