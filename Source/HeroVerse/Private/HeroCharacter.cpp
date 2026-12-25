#include "HeroCharacter.h"
#include "HeroCinema.h"

#include "TimeStop.h"
#include "HeroFX.h"

#include "Animation/AnimSequence.h"
#include "Engine/Texture2D.h"
#include "Materials/MaterialInterface.h"
#include "EnemyCharacter.h"
#include "EngineUtils.h"
#include "HeroCombat.h"
#include "HeroPlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "TimerManager.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "CityAtmosphere.h"
#include "FluidMesh.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/SpringArmComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "StreetTraffic.h"
#include "UObject/ConstructorHelpers.h"

AHeroCharacter::AHeroCharacter()
{
	PrimaryActorTick.bCanEverTick = true;

	GetCapsuleComponent()->InitCapsuleSize(42.f, 96.f);

	// Character faces where it moves; the camera is driven by the controller.
	bUseControllerRotationPitch = false;
	bUseControllerRotationYaw = false;
	bUseControllerRotationRoll = false;

	UCharacterMovementComponent* Move = GetCharacterMovement();
	Move->bOrientRotationToMovement = true;
	Move->RotationRate = FRotator(0.f, 720.f, 0.f);
	Move->JumpZVelocity = 750.f;
	Move->AirControl = 0.4f;
	Move->MinAnalogWalkSpeed = 20.f;
	Move->BrakingDecelerationWalking = 2000.f;
	Move->BrakingDecelerationFalling = 0.f;
	Move->GravityScale = 1.3f;

	CameraBoom = CreateDefaultSubobject<USpringArmComponent>(TEXT("CameraBoom"));
	CameraBoom->SetupAttachment(RootComponent);
	CameraBoom->TargetArmLength = 420.f;
	CameraBoom->SocketOffset = FVector(0.f, 60.f, 60.f);
	CameraBoom->bUsePawnControlRotation = true;
	CameraBoom->bEnableCameraLag = true;
	CameraBoom->CameraLagSpeed = 12.f;

	FollowCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("FollowCamera"));
	FollowCamera->SetupAttachment(CameraBoom, USpringArmComponent::SocketName);
	FollowCamera->bUsePawnControlRotation = false;

	// Template mannequin until real hero models exist.
	static ConstructorHelpers::FObjectFinder<USkeletalMesh> MannyMesh(TEXT("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple"));
	static ConstructorHelpers::FClassFinder<UAnimInstance> UnarmedAnim(TEXT("/Game/Characters/Mannequins/Anims/Unarmed/ABP_Unarmed"));
	if (MannyMesh.Succeeded())
	{
		GetMesh()->SetSkeletalMeshAsset(MannyMesh.Object);
	}
	if (UnarmedAnim.Succeeded())
	{
		GetMesh()->SetAnimInstanceClass(UnarmedAnim.Class);
	}
	GetMesh()->SetRelativeLocationAndRotation(FVector(0.f, 0.f, -96.f), FRotator(0.f, -90.f, 0.f));

	Team = ECombatTeam::Heroes;
	static ConstructorHelpers::FObjectFinder<UAnimSequence> Attack1(TEXT("/Game/Characters/Mannequins/Anims/Unarmed/Attack/MM_Attack_01"));
	static ConstructorHelpers::FObjectFinder<UAnimSequence> Attack2(TEXT("/Game/Characters/Mannequins/Anims/Unarmed/Attack/MM_Attack_02"));
	static ConstructorHelpers::FObjectFinder<UAnimSequence> Attack3(TEXT("/Game/Characters/Mannequins/Anims/Unarmed/Attack/MM_Attack_03"));
	AttackAnims = { Attack1.Object, Attack2.Object, Attack3.Object };

	// Martial-arts pack: dodges and hit reactions shared by every hero.
	DodgeAnims = { HeroCombat::FindMartialAnim(TEXT("avoid_Front")), HeroCombat::FindMartialAnim(TEXT("avoid_back")),
		HeroCombat::FindMartialAnim(TEXT("avoid_Left")), HeroCombat::FindMartialAnim(TEXT("avoid_Right")) };
	HitReactAnim = HeroCombat::FindMartialAnim(TEXT("hit_light_front"));
	HeavyHitReactAnim = HeroCombat::FindMartialAnim(TEXT("hitstrong_body_front"));
}

void AHeroCharacter::SetQuinnMesh()
{
	static ConstructorHelpers::FObjectFinder<USkeletalMesh> QuinnMesh(TEXT("/Game/Characters/Mannequins/Meshes/SKM_Quinn_Simple"));
	if (QuinnMesh.Succeeded())
	{
		GetMesh()->SetSkeletalMeshAsset(QuinnMesh.Object);
	}
}

void AHeroCharacter::SetCombo(const TArray<const TCHAR*>& Clips, const TArray<float>& Damage)
{
	TArray<TObjectPtr<UAnimSequence>> Found;
	for (const TCHAR* Clip : Clips)
	{
		if (UAnimSequence* Anim = HeroCombat::FindMartialAnim(Clip))
		{
			Found.Add(Anim);
		}
	}
	if (Found.Num() == Clips.Num())
	{
		AttackAnims = Found;
		ComboDamage = Damage;
	}
}

bool AHeroCharacter::UseSuit(const FString& Hero)
{
	bool bAll = true;
	for (int32 Slot = 0; Slot < 2; ++Slot)
	{
		const FString Path = FString::Printf(TEXT("/Game/Characters/Suits/MI_Suit_%s_%d"), *Hero, Slot);
		ConstructorHelpers::FObjectFinder<UMaterialInterface> Suit(*Path);
		if (Suit.Succeeded())
		{
			GetMesh()->SetMaterial(Slot, Suit.Object);
		}
		bAll &= Suit.Succeeded();
	}
	bTintSuit = !bAll;
	return bAll;
}

bool AHeroCharacter::UseToonModel(const FString& Hero)
{
	const FString MeshPath = FString::Printf(TEXT("/Game/Characters/Toon/SKM_Toon_%s"), *Hero);
	ConstructorHelpers::FObjectFinder<USkeletalMesh> Model(*MeshPath);
	if (!Model.Succeeded())
	{
		return false;
	}
	GetMesh()->SetSkeletalMeshAsset(Model.Object);
	bTintSuit = false;
	return true;
}

void AHeroCharacter::SetUIArt(const FString& Hero, const TArray<FString>& IconNames)
{
	const FString PortraitPath = FString::Printf(TEXT("/Game/UI/Portraits/T_Portrait_%s"), *Hero);
	ConstructorHelpers::FObjectFinder<UTexture2D> PortraitTex(*PortraitPath);
	if (PortraitTex.Succeeded())
	{
		Portrait = PortraitTex.Object;
	}
	for (int32 i = 0; i < IconNames.Num() && i < Abilities.Num(); ++i)
	{
		const FString IconPath = FString::Printf(TEXT("/Game/UI/Icons/T_Icon_%s"), *IconNames[i]);
		ConstructorHelpers::FObjectFinder<UTexture2D> IconTex(*IconPath);
		if (IconTex.Succeeded())
		{
			Abilities[i].Icon = IconTex.Object;
		}
	}
}

void AHeroCharacter::AddCameraShake(float Strength)
{
	if (!IsPlayerControlled()) { return; }
	if (AHeroCinema* Cam = AHeroCinema::Get(this))
	{
		// Repeated small knocks hold the shake up instead of piling on.
		const float Want = 0.12f + FMath::Min(Strength, 18.f) * 0.034f;
		Cam->AddTrauma(FMath::Max(Want - Cam->GetTrauma(), Want * 0.15f));
	}
}

bool AHeroCharacter::UseImportedModel(const FString& Hero)
{
	// FObjectFinder resolves right away; the Optional variant keeps the TCHAR* and would read a dead temporary.
	const FString MeshPath = FString::Printf(TEXT("/Game/Characters/%s/SKM_%s"), *Hero, *Hero);
	const FString AnimPath = FString::Printf(TEXT("/Game/Characters/%s/ABP_Unarmed_%s"), *Hero, *Hero);
	ConstructorHelpers::FObjectFinder<USkeletalMesh> Model(*MeshPath);
	ConstructorHelpers::FClassFinder<UAnimInstance> Anim(*AnimPath);
	if (!Model.Succeeded() || !Anim.Succeeded())
	{
		return false;
	}
	GetMesh()->SetSkeletalMeshAsset(Model.Object);
	GetMesh()->SetAnimInstanceClass(Anim.Class);
	bTintSuit = false;
	return true;
}

UAnimSequence* AHeroCharacter::FindImportedAnim(const FString& Hero, const FString& MannequinAnimName)
{
	const FString Path = FString::Printf(TEXT("/Game/Characters/%s/Anims/%s_%s"), *Hero, *MannequinAnimName, *Hero);
	ConstructorHelpers::FObjectFinder<UAnimSequence> Anim(*Path);
	return Anim.Object;
}

void AHeroCharacter::BeginPlay()
{
	Super::BeginPlay();

	Energy = bRageResource ? 0.f : MaxEnergy;
	if (UFluidMesh* Body = Cast<UFluidMesh>(GetMesh()); Body && Body->AnimClass) { Body->GiveLegs(); }
	MeshBaseLocation = GetMesh()->GetRelativeLocation();
	MeshBaseRotation = GetMesh()->GetRelativeRotation();
	BaseFieldOfView = FollowCamera->FieldOfView;
	MeshBaseScale = GetMesh()->GetRelativeScale3D();
	if (Armor)
	{
		// The plates are skinned to the same skeleton: let them follow the body's animated pose exactly.
		Armor->SetLeaderPoseComponent(GetMesh());
	}
	// Fixed-kit heroes: Q/E/R/T are the first four powers and the fourth is the ultimate.
	if (Loadout.Num() == 0)
	{
		for (int32 i = 0; i < 4; ++i)
		{
			Loadout.Add(Abilities.IsValidIndex(i) ? i : INDEX_NONE);
		}
		if (Abilities.IsValidIndex(UltimateSlot) && !Abilities.ContainsByPredicate([](const FHeroAbility& A) { return A.bUltimate; }))
		{
			Abilities[UltimateSlot].bUltimate = true;
		}
	}

	// Time stop drains the colour from the world; the weight is driven from Tick.
	FPostProcessSettings& Post = FollowCamera->PostProcessSettings;
	Post.bOverride_ColorSaturation = true;
	Post.ColorSaturation = FVector4(0.15f, 0.2f, 0.3f, 1.f);
	Post.bOverride_ColorGain = true;
	Post.ColorGain = FVector4(0.8f, 0.92f, 1.15f, 1.f);
	Post.bOverride_VignetteIntensity = true;
	Post.VignetteIntensity = 0.9f;
	FollowCamera->PostProcessBlendWeight = 0.f;
	ApplySpeed();
	if (bTintSuit)
	{
		ApplySuit();
	}
}

void AHeroCharacter::ApplySuit()
{
	// Both mannequin material instances expose "Paint Tint"; the torso one also has the chest logo.
	USkeletalMeshComponent* Body = GetMesh();
	for (int32 Slot = 0; Slot < Body->GetNumMaterials(); ++Slot)
	{
		UMaterialInstanceDynamic* MID = Body->CreateDynamicMaterialInstance(Slot);
		if (!MID)
		{
			continue;
		}
		MID->SetVectorParameterValue(TEXT("Paint Tint"), Slot == 0 ? SuitPrimary : SuitSecondary);
		MID->SetScalarParameterValue(TEXT("MetalPaintMetallic"), SuitMetallic);
		MID->SetScalarParameterValue(TEXT("MetalPaintRoughness"), FMath::Lerp(0.6f, 0.25f, SuitMetallic));
		MID->SetVectorParameterValue(TEXT("LogoTint"), SuitEmblem);
		MID->SetScalarParameterValue(TEXT("EmissivePower"), SuitEmblemGlow);
	}
}

void AHeroCharacter::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	Energy = FMath::Min(MaxEnergy, Energy + EnergyRegenPerSecond * DeltaSeconds);

	if (const UTimeStop* TimeStop = GetWorld()->GetSubsystem<UTimeStop>())
	{
		FollowCamera->PostProcessBlendWeight = FMath::FInterpTo(FollowCamera->PostProcessBlendWeight, TimeStop->IsActive() ? 1.f : 0.f, DeltaSeconds, 8.f);
	}

	// Transformation pulse: ease the body out to its real size with a little overshoot.
	if (PulseDuration > 0.f)
	{
		PulseTime += DeltaSeconds;
		const float T = FMath::Clamp(PulseTime / PulseDuration, 0.f, 1.f);
		const float Back = 1.f + 2.70158f * FMath::Pow(T - 1.f, 3.f) + 1.70158f * FMath::Square(T - 1.f);
		GetMesh()->SetRelativeScale3D(MeshBaseScale * FMath::Lerp(PulseStartScale, 1.f, Back));
		if (T >= 1.f)
		{
			PulseDuration = 0.f;
			GetMesh()->SetRelativeScale3D(MeshBaseScale);
		}
	}

	UpdateBodyLanguage(DeltaSeconds);
}

void AHeroCharacter::UpdateBodyLanguage(float DeltaSeconds)
{
	UFluidMesh* Body = Cast<UFluidMesh>(GetMesh());
	if (!Body || DeltaSeconds <= 0.f)
	{
		return;
	}
	const float Yaw = GetActorRotation().Yaw;
	const float TurnRate = FMath::FindDeltaAngleDegrees(LastBodyYaw, Yaw) / DeltaSeconds;
	LastBodyYaw = Yaw;
	const bool bGround = GetCharacterMovement()->IsMovingOnGround();
	const float Speed = GetVelocity().Size2D();
	const float Pace = FMath::Clamp(Speed / 900.f, 0.f, 1.2f);
	Body->WantLegs = bUpperShot && bGround && Speed > 120.f && GetWorldTimerManager().IsTimerActive(OneShotTimer) ? 1.f : 0.f;
	Body->WantLean = bGround ? FVector2D(FMath::Clamp(TurnRate * 0.075f * Pace, -20.f, 20.f), Pace * 7.f) : FVector2D::ZeroVector;

	// A step sounds when a foot that was lifted comes back down.
	const float Scale = GetActorScale3D().Z * GetMesh()->GetRelativeScale3D().Z;
	const float Ground = GetActorLocation().Z - GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	const FName Feet[] = { TEXT("ball_l"), TEXT("ball_r") };
	for (int32 i = 0; i < 2; ++i)
	{
		if (!bGround || Speed < 60.f || !GetMesh()->DoesSocketExist(Feet[i])) { continue; }
		const FVector Foot = GetMesh()->GetSocketLocation(Feet[i]);
		const float Lift = (Foot.Z - Ground) / FMath::Max(0.1f, Scale);
		if (Lift > 13.f) { bFootUp[i] = true; }
		else if (Lift < 8.5f && bFootUp[i])
		{
			bFootUp[i] = false;
			ACityAtmosphere::Play(this, TEXT("Step"), Foot, FMath::Clamp(0.16f + 0.16f * Pace, 0.f, 0.4f) * FMath::Sqrt(Scale), FMath::FRandRange(0.94f, 1.06f) / FMath::Sqrt(FMath::Sqrt(Scale)));
		}
	}
	const bool bFalling = GetCharacterMovement()->IsFalling();
	if (bWasFalling && bGround) { ACityAtmosphere::Play(this, TEXT("Land"), GetActorLocation(), 0.4f); }
	bWasFalling = bFalling;

	// Eyes on the crosshair, unless it is behind the back.
	const FRotator Gaze = (GetControlRotation() - GetActorRotation()).GetNormalized();
	Body->WantLook = FMath::Abs(Gaze.Yaw) < 115.f
		? FVector2D(FMath::Clamp(Gaze.Yaw, -65.f, 65.f), FMath::Clamp(Gaze.Pitch, -30.f, 35.f)) : FVector2D::ZeroVector;
}

// ---------------------------------------------------------------------------
// Combat

FCombatHit AHeroCharacter::MakeHit(float Damage, float Stun) const
{
	FCombatHit Hit;
	Hit.Damage = Damage * AttackPower;
	Hit.StunTime = Stun;
	return Hit;
}

int32 AHeroCharacter::HitArea(const FVector& Center, float Radius, float Damage, float KnockSpeed, float KnockUp, float Stun)
{
	ApplyRadialPush(Center, Radius, KnockSpeed * 2.f + 600.f, 0.4f);
	FCombatHit Hit = MakeHit(Damage, Stun);
	Hit.HitStop = 0.06f;
	return HeroCombat::HitSphere(this, Center, Radius, Hit, KnockSpeed, KnockUp);
}

ACombatCharacter* AHeroCharacter::FindTargetInFront(float Range, float MinDot) const
{
	const TArray<ACombatCharacter*> Found = HeroCombat::FindEnemies(this, GetActorLocation(), Range, GetControlRotation().Vector(), MinDot);
	return Found.Num() > 0 ? Found[0] : nullptr;
}

bool AHeroCharacter::IsBusyMoving() const
{
	// Climbing, swinging and flying use MOVE_Flying; melee only from the ground or a plain jump.
	return GetCharacterMovement()->MovementMode == MOVE_Flying;
}

void AHeroCharacter::HandleAttack()
{
	if (IsDead() || IsStunned() || IsBusyMoving())
	{
		return;
	}
	const float Now = GetWorld()->GetTimeSeconds();
	if (Now - LastAttackTime < 0.32f)
	{
		return;
	}
	ComboIndex = Now - LastAttackTime < 0.9f ? (ComboIndex + 1) % ComboDamage.Num() : 0;
	LastAttackTime = Now;

	// Aim assist: turn toward the nearest enemy in front and lunge in if it's out of reach.
	FVector Facing = GetCameraForward();
	if (ACombatCharacter* Target = FindTargetInFront(600.f, 0.3f))
	{
		const FVector To = Target->GetActorLocation() - GetActorLocation();
		Facing = To.GetSafeNormal2D();
		if (To.Size2D() > MeleeReach)
		{
			LaunchCharacter(Facing * FMath::Min(To.Size2D() * 3.f, 1400.f), true, false);
		}
	}
	SetActorRotation(Facing.Rotation());
	UAnimSequence* Clip = AttackAnims.IsValidIndex(ComboIndex) ? AttackAnims[ComboIndex].Get() : nullptr;
	if (GetCharacterMovement()->IsFalling() && AirAttackAnim)
	{
		Clip = AirAttackAnim;
	}
	PlayOneShot(Clip, AttackPlayRate);
	// Most clips connect about a third of the way in.
	const float HitDelay = Clip ? FMath::Clamp(Clip->GetPlayLength() / AttackPlayRate * 0.33f, 0.12f, 0.38f) : 0.14f;

	// The hit lands a beat after the swing starts.
	const bool bFinisher = ComboIndex == ComboDamage.Num() - 1;
	const float Damage = ComboDamage[ComboIndex];
	TWeakObjectPtr<AHeroCharacter> Self(this);
	FTimerHandle Handle;
	GetWorldTimerManager().SetTimer(Handle, [Self, Damage, bFinisher]()
	{
		if (!Self.IsValid() || Self->IsDead())
		{
			return;
		}
		const FVector Center = Self->GetActorLocation() + Self->GetActorForwardVector() * Self->MeleeReach;
		FCombatHit Hit = Self->MakeHit(Damage, bFinisher ? 0.7f : 0.35f);
		Hit.HitStop = bFinisher ? 0.09f : 0.05f;
		HeroCombat::HitSphere(Self.Get(), Center, Self->MeleeRadius, Hit, bFinisher ? 900.f : 250.f, bFinisher ? 450.f : 0.f);
		Self->ApplyRadialPush(Center, Self->MeleeRadius, bFinisher ? 1400.f : 700.f, 0.3f);
	}, HitDelay, false);
}

void AHeroCharacter::HandleDescend(bool bPressed)
{
	if (!bPressed || IsDead() || IsBusyMoving())
	{
		return;
	}
	const float Now = GetWorld()->GetTimeSeconds();
	if (Now - LastDodgeTime < 0.6f)
	{
		return;
	}
	LastDodgeTime = Now;

	FVector Dir = GetMoveDirection();
	if (Dir.IsNearlyZero())
	{
		Dir = -GetCameraForward(); // no input: hop back
	}
	TryPerfectDodgeSlowMo();
	SetInvulnerable(0.35f);
	if (DodgeAnims.Num() == 4 && !GetCharacterMovement()->IsFalling())
	{
		// Pick the clip from the dodge direction relative to where we face.
		const FVector Local = GetActorQuat().UnrotateVector(Dir);
		const int32 Clip = FMath::Abs(Local.X) >= FMath::Abs(Local.Y) ? (Local.X >= 0.f ? 0 : 1) : (Local.Y < 0.f ? 2 : 3);
		PlayOneShot(DodgeAnims[Clip], 1.8f);
	}
	LaunchCharacter(Dir * DodgeSpeed + FVector(0.f, 0.f, GetCharacterMovement()->IsFalling() ? 200.f : 0.f), true, false);
}

void AHeroCharacter::TryPerfectDodgeSlowMo()
{
	// Spider-sense: dodging while a nearby enemy is about to strike slows time for a moment.
	for (TActorIterator<AEnemyCharacter> It(GetWorld()); It; ++It)
	{
		if (It->GetState() == EEnemyState::WindUp && It->GetWindUpAlpha() > 0.4f && FVector::Dist(It->GetActorLocation(), GetActorLocation()) < 2500.f)
		{
			if (AHeroCinema* Cam = AHeroCinema::Get(this)) { Cam->Slow(0.3f, 0.55f, true); }
			return;
		}
	}
}

float AHeroCharacter::ReceiveHit(const FCombatHit& Hit, AActor* Source)
{
	// LaunchCharacter changes the movement mode to Falling. Apply an air impulse directly
	// for powered flight while preserving the ground, wall and swing reactions.
	FCombatHit Reaction = Hit;
	const bool bAirImpulse = InPoweredFlight() && !Hit.Knockback.IsNearlyZero();
	if (bAirImpulse) { Reaction.Knockback = FVector::ZeroVector; }
	const float Dealt = Super::ReceiveHit(Reaction, Source);
	if (Dealt > 0.f)
	{
		if (bAirImpulse && !IsDead()) { GetCharacterMovement()->Velocity += Hit.Knockback; }
		AddCameraShake(5.f + Dealt * 0.4f);
		if (!IsDead() && !IsBusyMoving() && Hit.StunTime > 0.15f)
		{
			PlayOneShot(Dealt >= 15.f ? HeavyHitReactAnim.Get() : HitReactAnim.Get(), 1.5f, true);
		}
	}
	if (Dealt > 0.f && bRageResource)
	{
		Energy = FMath::Min(MaxEnergy, Energy + Dealt * 0.8f);
	}
	return Dealt;
}

void AHeroCharacter::OnDealtDamage(float Amount, ACombatCharacter* Victim)
{
	UltimateCharge = FMath::Min(100.f, UltimateCharge + Amount * 0.6f);
	AddCameraShake(Amount >= 20.f ? 6.f : 2.f);
	if (bRageResource)
	{
		Energy = FMath::Min(MaxEnergy, Energy + Amount * 0.5f);
	}
}

void AHeroCharacter::OnDied(AActor* Killer)
{
	if (AHeroPlayerController* PC = Cast<AHeroPlayerController>(GetController()))
	{
		PC->OnHeroDowned(this);
	}
}

void AHeroCharacter::PlayOneShot(UAnimSequence* Anim, float Rate, bool bUpper, float From, float To)
{
	if (!Anim)
	{
		return;
	}
	bUpperShot = bUpper;
	GetMesh()->PlayAnimation(Anim, false);
	GetMesh()->SetPlayRate(Rate);
	if (From > 0.f) { GetMesh()->SetPosition(From, false); }
	// Clips end in a long neutral tail: leave before it, the blend covers the rest.
	const float Length = To > From ? To - From : Anim->GetPlayLength() * 0.75f;
	TWeakObjectPtr<AHeroCharacter> Self(this);
	GetWorldTimerManager().SetTimer(OneShotTimer, [Self]()
	{
		// Hand back to the anim blueprint unless a looping override (flight, wall) took over meanwhile.
		if (!Self.IsValid()) { return; }
		if (Self->CurrentOverrideAnim) { Self->PlayPose(Self->CurrentOverrideAnim,true); }
		else { Self->GetMesh()->SetAnimationMode(EAnimationMode::AnimationBlueprint); }
	}, FMath::Max(0.15f, Length / Rate), false);
}

void AHeroCharacter::AirFlip(bool bBack)
{
	if (FlipAnims.Num() < 2 || IsBusyMoving())
	{
		return;
	}
	PlayOneShot(FlipAnims[bBack ? 1 : 0], 1.25f, false, 18.f / 60.f, 50.f / 60.f);
	FlipUntil = GetWorld()->GetTimeSeconds() + 0.45f;
}


FVector AHeroCharacter::GetCameraForward(bool bFlatten) const
{
	const FRotator ControlRot = GetControlRotation();
	const FRotator Rot = bFlatten ? FRotator(0.f, ControlRot.Yaw, 0.f) : ControlRot;
	return FRotationMatrix(Rot).GetUnitAxis(EAxis::X);
}

FVector AHeroCharacter::GetCameraRight() const
{
	return FRotationMatrix(FRotator(0.f, GetControlRotation().Yaw, 0.f)).GetUnitAxis(EAxis::Y);
}

FVector AHeroCharacter::GetMoveDirection() const
{
	const FVector Dir = GetCameraForward() * LastMoveInput.Y + GetCameraRight() * LastMoveInput.X;
	return Dir.GetSafeNormal();
}

FVector AHeroCharacter::GetAimPoint(float MaxDistance, FHitResult* OutHit) const
{
	FVector Start = FollowCamera->GetComponentLocation();
	FRotator Look = GetControlRotation();
	if (IsCockpitView())
	{
		if (const auto* PC = Cast<APlayerController>(GetController())) { PC->GetPlayerViewPoint(Start,Look); }
	}
	const FVector End = Start + Look.Vector() * MaxDistance;

	FHitResult Hit;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(HeroAim), false, this);
	const bool bHit = GetWorld()->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params);
	if (OutHit)
	{
		*OutHit = Hit;
	}
	return bHit ? Hit.ImpactPoint : End;
}

void AHeroCharacter::HandleMove(const FVector2D& Input)
{
	LastMoveInput = Input;
	if (Input.IsNearlyZero())
	{
		return;
	}
	AddMovementInput(GetCameraForward(), Input.Y);
	AddMovementInput(GetCameraRight(), Input.X);
}

void AHeroCharacter::HandleJumpPressed()
{
	Jump();
}

void AHeroCharacter::HandleJumpReleased()
{
	StopJumping();
}

void AHeroCharacter::HandleSprint(bool bPressed)
{
	bSprinting = bPressed;
	ApplySpeed();
}

void AHeroCharacter::ApplySpeed()
{
	GetCharacterMovement()->MaxWalkSpeed = bSprinting ? SprintSpeed : WalkSpeed;
}

bool AHeroCharacter::ConsumeEnergy(float Amount)
{
	if (Energy < Amount)
	{
		return false;
	}
	Energy -= Amount;
	return true;
}

float AHeroCharacter::GetAbilityCooldownRemaining(int32 Slot) const
{
	if (!Abilities.IsValidIndex(Slot))
	{
		return 0.f;
	}
	const FHeroAbility& Ability = Abilities[Slot];
	return FMath::Max(0.f, Ability.Cooldown - (GetWorld()->GetTimeSeconds() - Ability.LastUsedTime));
}

bool AHeroCharacter::CanAffordAbility(int32 Slot) const
{
	if (Abilities.IsValidIndex(Slot) && Abilities[Slot].bUltimate)
	{
		return Abilities.IsValidIndex(Slot) && UltimateCharge >= 100.f;
	}
	return Abilities.IsValidIndex(Slot) && Energy >= Abilities[Slot].EnergyCost;
}

int32 AHeroCharacter::GetLoadoutAbility(int32 Slot) const
{
	if (Loadout.Num() == 0)
	{
		return Abilities.IsValidIndex(Slot) && Slot < 4 ? Slot : INDEX_NONE; // CDOs and anything before BeginPlay
	}
	return Loadout.IsValidIndex(Slot) && Abilities.IsValidIndex(Loadout[Slot]) ? Loadout[Slot] : INDEX_NONE;
}

void AHeroCharacter::SetLoadout(const TArray<int32>& InLoadout)
{
	Loadout = InLoadout;
	Loadout.SetNum(4);
}

bool AHeroCharacter::TryActivateAbility(int32 Slot)
{
	const int32 Index = GetLoadoutAbility(Slot);
	if (IsDead() || IsStunned() || Index == INDEX_NONE || GetAbilityCooldownRemaining(Index) > 0.f || !CanAffordAbility(Index))
	{
		return false;
	}
	if (!PerformAbility(Index))
	{
		return false;
	}
	if (Abilities[Index].bUltimate)
	{
		UltimateCharge = 0.f;
	}
	else
	{
		Energy -= Abilities[Index].EnergyCost;
	}
	Abilities[Index].LastUsedTime = GetWorld()->GetTimeSeconds();
	return true;
}

void AHeroCharacter::PlayTransformIn(int32 FromForm)
{
	AHeroFX::SpawnShockwave(GetWorld(), GetActorLocation(), 260.f, HeroColor, 0.35f);
}

void AHeroCharacter::StartScalePulse(float StartScale, float Duration)
{
	PulseStartScale = StartScale;
	PulseDuration = Duration;
	PulseTime = 0.f;
	GetMesh()->SetRelativeScale3D(MeshBaseScale * StartScale);
}

FString AHeroCharacter::GetStatusText() const
{
	const UCharacterMovementComponent* Move = GetCharacterMovement();
	if (Move->IsFalling())
	{
		return TEXT("Airborne");
	}
	return bSprinting ? TEXT("Sprinting") : TEXT("");
}

FHeroState AHeroCharacter::SaveState() const
{
	FHeroState State;
	State.Health = Health;
	State.Energy = Energy;
	State.UltimateCharge = UltimateCharge;
	for (const FHeroAbility& Ability : Abilities)
	{
		State.AbilityLastUsed.Add(Ability.LastUsedTime);
	}
	return State;
}

void AHeroCharacter::OnSwitchedIn(const FHeroState& State, const FVector& InheritedVelocity, bool bWasAirborne)
{
	Health = FMath::Clamp(State.Health, 1.f, MaxHealth);
	Energy = FMath::Clamp(State.Energy, 0.f, MaxEnergy);
	UltimateCharge = State.UltimateCharge;
	for (int32 i = 0; i < Abilities.Num() && i < State.AbilityLastUsed.Num(); ++i)
	{
		Abilities[i].LastUsedTime = State.AbilityLastUsed[i];
	}
	ApplySpeed();

	UCharacterMovementComponent* Move = GetCharacterMovement();
	if (bWasAirborne)
	{
		Move->SetMovementMode(MOVE_Falling);
	}
	Move->Velocity = InheritedVelocity;
}

void AHeroCharacter::PlayPose(UAnimSequence* Clip, bool bLoop)
{
	if (!Clip) { return; }
	GetWorldTimerManager().ClearTimer(OneShotTimer);
	CurrentOverrideAnim = Clip;
	GetMesh()->PlayAnimation(Clip, bLoop);
	GetMesh()->SetPlayRate(1.f);
}

void AHeroCharacter::ResumeLocomotion()
{
	GetWorldTimerManager().ClearTimer(OneShotTimer);
	CurrentOverrideAnim = nullptr;
	GetMesh()->SetAnimationMode(EAnimationMode::AnimationBlueprint);
}

void AHeroCharacter::PlayOverrideAnim(UAnimSequence* Anim)
{
	if (!Anim || Anim == CurrentOverrideAnim)
	{
		return;
	}
	CurrentOverrideAnim = Anim;
	GetMesh()->PlayAnimation(Anim, true);
}

void AHeroCharacter::ClearOverrideAnim()
{
	if (!CurrentOverrideAnim)
	{
		return;
	}
	CurrentOverrideAnim = nullptr;
	GetMesh()->SetAnimationMode(EAnimationMode::AnimationBlueprint);
}

void AHeroCharacter::ResetMeshTransform()
{
	GetMesh()->SetRelativeLocationAndRotation(MeshBaseLocation, MeshBaseRotation);
}

int32 AHeroCharacter::ApplyRadialPush(const FVector& Center, float Radius, float Speed, float UpBias) const
{
	TArray<FOverlapResult> Overlaps;
	FCollisionObjectQueryParams Objects;
	Objects.AddObjectTypesToQuery(ECC_PhysicsBody);
	Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(HeroPush), false, this);
	GetWorld()->OverlapMultiByObjectType(Overlaps, Center, FQuat::Identity, Objects, FCollisionShape::MakeSphere(Radius), Params);

	int32 Count = 0;
	if (AStreetTraffic* Traffic = AStreetTraffic::Get(GetWorld()))
	{
		Count += Traffic->Shove(Center, Radius, GetCapsuleComponent()->GetScaledCapsuleRadius() > 65.f ? Speed * 1.8f : Speed, UpBias); // a giant throws them
	}
	for (const FOverlapResult& Overlap : Overlaps)
	{
		UPrimitiveComponent* Comp = Overlap.GetComponent();
		if (!Comp || !Comp->IsSimulatingPhysics() || (Overlap.GetActor() && Overlap.GetActor()->IsA<AStreetCar>()))
		{
			continue; // the traffic has thrown its own cars already
		}
		const FVector Away = (Comp->GetComponentLocation() - Center).GetSafeNormal2D();
		const float Falloff = 1.f - FMath::Clamp(FVector::Dist(Comp->GetComponentLocation(), Center) / Radius, 0.f, 0.7f);
		Comp->AddImpulse((Away + FVector(0.f, 0.f, UpBias)).GetSafeNormal() * Speed * Falloff, NAME_None, true);
		++Count;
	}
	return Count;
}
