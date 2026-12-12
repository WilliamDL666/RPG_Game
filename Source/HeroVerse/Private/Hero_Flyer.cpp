#include "Hero_Flyer.h"

#include "Animation/AnimSequence.h"
#include "Camera/CameraComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/SpringArmComponent.h"
#include "HeroCombat.h"
#include "HeroFX.h"
#include "TimerManager.h"
#include "HeroVisuals.h"
#include "HeroPlayerController.h"
#include "Engine/StaticMesh.h"
#include "Components/CapsuleComponent.h"
#include "UObject/ConstructorHelpers.h"
#include "Engine/Texture2D.h"

namespace
{
	const FLinearColor ThrusterColor(1.f, 0.55f, 0.15f);
	const FLinearColor ReactorColor(0.35f, 0.85f, 1.f);
}

AHero_Flyer::AHero_Flyer()
{
	HeroName = NSLOCTEXT("Heroes", "Flyer", "Giant Mech");
	HeroColor = FLinearColor(1.f, 0.6f, 0.15f);
	MaxHealth = 600.f;
	Defense = 50.f;
	AttackPower = 2.5f;
	MeleeReach = 520.f;
	MeleeRadius = 460.f;
	MaxEnergy = 150.f;
	EnergyRegenPerSecond = 12.f;
	WalkSpeed = 800.f;
	SprintSpeed = 1500.f;

	// A machine the hero pilots: everything about the body is four times the size.
	GetCapsuleComponent()->SetRelativeScale3D(FVector(MechScale));
	// People-sized things don't stop a machine this big. Blocking them made the engine treat every robot and
	// pedestrian underfoot as something it had landed on, and bounce the mech into the air off each one.
	GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Pawn, ECR_Overlap);
	GetMesh()->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);

	SuitPrimary = FLinearColor(0.75f, 0.5f, 0.08f);
	SuitSecondary = FLinearColor(0.45f, 0.02f, 0.02f);
	SuitEmblem = ReactorColor;
	SuitEmblemGlow = 40.f;
	SuitMetallic = 1.f;

	UCharacterMovementComponent* Move = GetCharacterMovement();
	Move->BrakingDecelerationFlying = 3000.f;
	Move->MaxAcceleration = 4000.f;
	Move->RotationRate = FRotator(0.f, 540.f, 0.f);

	Move->MaxStepHeight = 160.f;
	Move->JumpZVelocity = 1000.f; // a short hop; flight is what the thrusters are for
	Move->RotationRate = FRotator(0.f, 220.f, 0.f); // heavy: it turns like a machine

	CameraBoom->TargetArmLength = ChaseArmLength;
	CameraBoom->SocketOffset = FVector(0.f, 160.f, 320.f);

	auto AddAbility = [this](const FText& Name, const TCHAR* Glyph, float Cooldown, float Cost)
	{
		FHeroAbility Ability;
		Ability.Name = Name;
		Ability.Glyph = Glyph;
		Ability.Cooldown = Cooldown;
		Ability.EnergyCost = Cost;
		Abilities.Add(Ability);
	};
	AddAbility(NSLOCTEXT("Heroes", "Missiles", "Missiles"), TEXT("^^^"), 5.f, 30.f);
	AddAbility(NSLOCTEXT("Heroes", "Thrust", "Thrust"), TEXT(">>"), 3.f, 15.f);
	AddAbility(NSLOCTEXT("Heroes", "EnergyShield", "Shield"), TEXT("(O)"), 10.f, 35.f);
	AddAbility(NSLOCTEXT("Heroes", "Unibeam", "Unibeam"), TEXT("O"), 1.f, 0.f);
	// Armoured punches.
	SetCombo({ TEXT("attacks_punch1"), TEXT("attacks_punch2"), TEXT("attacks_punch3") }, { 11.f, 12.f, 19.f });
	SetUIArt(TEXT("IronMan"), { TEXT("Missiles"), TEXT("Thrust"), TEXT("EnergyShield"), TEXT("Unibeam") });
	{
		static ConstructorHelpers::FObjectFinder<UTexture2D> MechPortrait(TEXT("/Game/UI/Portraits/T_Portrait_Mech"));
		Portrait = MechPortrait.Object; // null until the art is imported: the HUD then draws an emblem
	}

	static ConstructorHelpers::FObjectFinder<UAnimSequence> IdleAnim(TEXT("/Game/Characters/Mannequins/Anims/Unarmed/MM_Idle"));
	FlightAnim = IdleAnim.Object;

	// First choice: the mech built by Scripts/blender_build_mech.py. It sits on the mannequin skeleton, so the stock
	// anim blueprint, bone names and every martial-arts clip work on it directly.
	static ConstructorHelpers::FObjectFinder<USkeletalMesh> BuiltMech(TEXT("/Game/Characters/MechBuilt/SKM_MechBuilt"));
	if (BuiltMech.Succeeded())
	{
		GetMesh()->SetSkeletalMeshAsset(BuiltMech.Object);
		bTintSuit = false;
		bModelledMech = true;
		// A heavier, longer string for the machine: jab, hook, uppercut, kick, then a charged haymaker.
		SetCombo({ TEXT("attacks_punch1"), TEXT("attacks_punch2"), TEXT("Volume1_cross_uppercut"), TEXT("attacks_kick2"), TEXT("attacks_punch_chargestyle") },
			{ 11.f, 12.f, 16.f, 18.f, 28.f });
		AirAttackAnim = HeroCombat::FindMartialAnim(TEXT("Volume1_MT_airspinkick"));
		StompAnim = HeroCombat::FindMartialAnim(TEXT("Volume1_footpress"));
		CannonAnim = HeroCombat::FindMartialAnim(TEXT("Volume1_jab_cross"));
		BeamAnim = HeroCombat::FindMartialAnim(TEXT("attacks_punch_chargestyle"));
		RamAnim = HeroCombat::FindMartialAnim(TEXT("attacks_Jump_kick01"));
		return;
	}

	// Otherwise a delivered model if one has been imported, or the mannequin wearing placeholder armor blocks.
	bModelledMech = UseImportedModel(TEXT("Mech"));
	if (bModelledMech)
	{
		// Its skeleton is the Mixamo one, with the animations retargeted onto it.
		ThrusterBones = { TEXT("LeftHand"), TEXT("RightHand"), TEXT("LeftFoot"), TEXT("RightFoot") };
		ChestBone = TEXT("Spine2");
		HeadBone = TEXT("Head");
		if (UAnimSequence* Idle = FindImportedAnim(TEXT("Mech"), TEXT("MM_Idle")))
		{
			FlightAnim = Idle;
		}
		AttackAnims = { FindImportedAnim(TEXT("Mech"), TEXT("attacks_punch1_UE5")), FindImportedAnim(TEXT("Mech"), TEXT("attacks_punch2_UE5")),
			FindImportedAnim(TEXT("Mech"), TEXT("attacks_punch3_UE5")) };
		// A heavier, longer string for the machine: jab, hook, uppercut, kick, then a charged haymaker.
		const TArray<UAnimSequence*> Longer = { AttackAnims[0], AttackAnims[1], FindImportedAnim(TEXT("Mech"), TEXT("Volume1_cross_uppercut_UE5")),
			FindImportedAnim(TEXT("Mech"), TEXT("attacks_kick2_UE5")), FindImportedAnim(TEXT("Mech"), TEXT("attacks_punch_chargestyle_UE5")) };
		if (!Longer.Contains(nullptr))
		{
			AttackAnims.Reset();
			for (UAnimSequence* Clip : Longer)
			{
				AttackAnims.Add(Clip);
			}
			ComboDamage = { 11.f, 12.f, 16.f, 18.f, 28.f };
		}
		AirAttackAnim = FindImportedAnim(TEXT("Mech"), TEXT("Volume1_MT_airspinkick_UE5"));
		StompAnim = FindImportedAnim(TEXT("Mech"), TEXT("Volume1_footpress_UE5"));
		CannonAnim = FindImportedAnim(TEXT("Mech"), TEXT("Volume1_jab_cross_UE5"));
		BeamAnim = FindImportedAnim(TEXT("Mech"), TEXT("attacks_punch_chargestyle_UE5"));
		RamAnim = FindImportedAnim(TEXT("Mech"), TEXT("attacks_Jump_kick01_UE5"));
		ShoulderBones = { TEXT("LeftShoulder"), TEXT("RightShoulder") };
		DodgeAnims = { FindImportedAnim(TEXT("Mech"), TEXT("avoid_Front_UE5")), FindImportedAnim(TEXT("Mech"), TEXT("avoid_back_UE5")),
			FindImportedAnim(TEXT("Mech"), TEXT("avoid_Left_UE5")), FindImportedAnim(TEXT("Mech"), TEXT("avoid_Right_UE5")) };
		HitReactAnim = FindImportedAnim(TEXT("Mech"), TEXT("hit_light_front_UE5"));
		HeavyHitReactAnim = FindImportedAnim(TEXT("Mech"), TEXT("hitstrong_body_front_UE5"));
	}
	else
	{
		UseSuit(TEXT("IronMan"));
	}
}

void AHero_Flyer::BeginPlay()
{
	Super::BeginPlay();
	BaseArmLength = CameraBoom->TargetArmLength;

	// Thruster glows on palms and boots.
	for (const FName& Socket : ThrusterBones)
	{
		UStaticMeshComponent* Glow = HeroVisuals::AddPart(this, GetMesh(), Socket, HeroVisuals::Sphere(),
			FVector::ZeroVector, FRotator::ZeroRotator, FVector(0.08f), HeroVisuals::MakeGlow(this, ThrusterColor, 12.f));
		Glow->SetCastShadow(false);
		Thrusters.Add(Glow);
	}
	for (int32 i = 2; i < ThrusterBones.Num(); ++i)
	{
		UPointLightComponent* Light = NewObject<UPointLightComponent>(this);
		Light->SetupAttachment(GetMesh(), ThrusterBones[i]);
		Light->SetLightColor(ThrusterColor);
		Light->SetIntensity(9000.f);
		Light->SetAttenuationRadius(900.f);
		Light->SetCastShadows(false);
		Light->RegisterComponent();
		ThrusterLights.Add(Light);
	}
	SetThrustersVisible(false);

	ShieldBubble = HeroVisuals::AddPart(this, RootComponent, NAME_None, HeroVisuals::Sphere(),
		FVector::ZeroVector, FRotator::ZeroRotator, FVector(2.4f), HeroVisuals::MakeGlowAdditive(this, ReactorColor, 0.6f));
	ShieldBubble->SetCastShadow(false);
	ShieldBubble->SetVisibility(false);
}

bool AHero_Flyer::IsFlying() const
{
	return GetCharacterMovement()->MovementMode == MOVE_Flying;
}

void AHero_Flyer::StartFlying()
{
	UCharacterMovementComponent* Move = GetCharacterMovement();
	const bool bWasGrounded = Move->IsMovingOnGround();
	Move->SetMovementMode(MOVE_Flying);
	// Yaw is steered manually in flight so pure up/down input doesn't snap the facing.
	Move->bOrientRotationToMovement = false;
	if (bWasGrounded)
	{
		Move->Velocity.Z = 900.f;
		// Lift-off kicks up a ring of dust and shoves loose things away.
		AHeroFX::SpawnShockwave(GetWorld(), GetFeet(), 700.f, ThrusterColor, 0.45f);
		ApplyRadialPush(GetFeet(), 700.f, 900.f);
		AddCameraShake(7.f);
	}
	FlightTime = 0.f;
	PlayOverrideAnim(FlightAnim);
	SetThrustersVisible(true);
	ApplySpeed();
}

void AHero_Flyer::StopFlying()
{
	UCharacterMovementComponent* Move = GetCharacterMovement();
	Move->SetMovementMode(MOVE_Falling);
	Move->bOrientRotationToMovement = !bCockpit;
	bAscending = false;
	bDescending = false;
	LeanQuat = FQuat::Identity;
	ClearOverrideAnim();
	ResetMeshTransform();
	SetThrustersVisible(false);
	FollowCamera->SetFieldOfView(BaseFieldOfView);
	CameraBoom->TargetArmLength = BaseArmLength;
}

void AHero_Flyer::SetThrustersVisible(bool bVisible)
{
	for (UStaticMeshComponent* Thruster : Thrusters)
	{
		Thruster->SetVisibility(bVisible);
	}
	for (UPointLightComponent* Light : ThrusterLights)
	{
		Light->SetVisibility(bVisible);
	}
}

void AHero_Flyer::ApplySpeed()
{
	Super::ApplySpeed();
	GetCharacterMovement()->MaxFlySpeed = bSprinting ? BoostFlySpeed : FlySpeed;
}

void AHero_Flyer::HandleMove(const FVector2D& Input)
{
	if (!IsFlying())
	{
		Super::HandleMove(Input);
		return;
	}

	// In the air, forward follows the full camera pitch: look down and push forward to dive.
	LastMoveInput = Input;
	AddMovementInput(GetCameraForward(false), Input.Y);
	AddMovementInput(GetCameraRight(), Input.X);
}

void AHero_Flyer::HandleJumpPressed()
{
	if (IsFlying())
	{
		bAscending = true;
		return;
	}
	// Jump again while falling to take off.
	if (GetCharacterMovement()->IsFalling())
	{
		StartFlying();
		return;
	}
	Super::HandleJumpPressed();
}

void AHero_Flyer::HandleJumpReleased()
{
	bAscending = false;
	Super::HandleJumpReleased();
}

void AHero_Flyer::HandleDescend(bool bPressed)
{
	// Ctrl descends in flight and dodges on foot.
	if (IsFlying())
	{
		bDescending = bPressed;
		return;
	}
	bDescending = false;
	Super::HandleDescend(bPressed);
}

void AHero_Flyer::HandleAttack()
{
	if (!IsFlying())
	{
		Super::HandleAttack();
		return;
	}
	// In the air the left button fires the palm repulsor: light, fast, free.
	const float Now = GetWorld()->GetTimeSeconds();
	if (Now - LastRepulsorTime < 0.22f || IsStunned())
	{
		return;
	}
	LastRepulsorTime = Now;
	FHitResult Hit;
	const FVector Target = GetAimPoint(6000.f, &Hit);
	const FVector Palm = GetMesh()->GetSocketLocation(ThrusterBones[1]);
	AHeroFX::SpawnBeam(GetWorld(), Palm, Target, FLinearColor(1.f, 0.85f, 0.6f), 8.f, 0.1f);
	if (ACombatCharacter* Enemy = HeroCombat::TraceEnemy(this, Palm, Target + (Target - Palm).GetSafeNormal() * 50.f, 50.f))
	{
		FCombatHit Shot = MakeHit(7.f, 0.2f);
		Shot.Knockback = (Target - Palm).GetSafeNormal2D() * 250.f;
		Shot.HitStop = 0.02f;
		Enemy->ReceiveHit(Shot, this);
	}
	ApplyRadialPush(Target, 150.f, 500.f);
}

float AHero_Flyer::ModifyIncomingDamage(float Damage, const FCombatHit& Hit, AActor* Source)
{
	if (GetWorld()->GetTimeSeconds() < ShieldUntil)
	{
		AHeroFX::SpawnShockwave(GetWorld(), GetActorLocation(), 520.f, ReactorColor, 0.2f);
		return Damage * 0.25f;
	}
	return Damage;
}

void AHero_Flyer::HandleAbilityPressed()
{
	if (IsFlying())
	{
		StopFlying();
	}
	else
	{
		StartFlying();
	}
}

FVector AHero_Flyer::GetFeet() const
{
	return GetActorLocation() - FVector(0.f, 0.f, GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
}

bool AHero_Flyer::PerformAbility(int32 Slot)
{
	UWorld* World = GetWorld();
	const float Now = World->GetTimeSeconds();
	if (Slot == 0)
	{
		// Missiles: a salvo from the shoulder pods at up to four enemies ahead, or at the crosshair if nobody is there.
		TArray<FVector> Impacts;
		TArray<TWeakObjectPtr<ACombatCharacter>> Locked;
		for (ACombatCharacter* Enemy : HeroCombat::FindEnemies(this, GetActorLocation(), 5000.f, GetControlRotation().Vector(), 0.4f))
		{
			if (Impacts.Num() < 4)
			{
				Impacts.Add(Enemy->GetActorLocation());
				Locked.Add(Enemy);
			}
		}
		if (Impacts.Num() == 0)
		{
			const FVector Aim = GetAimPoint(5000.f);
			for (int32 i = 0; i < 4; ++i)
			{
				Impacts.Add(Aim + FVector(FMath::FRandRange(-350.f, 350.f), FMath::FRandRange(-350.f, 350.f), 0.f));
				Locked.Add(nullptr);
			}
		}
		if (!IsFlying())
		{
			PlayOneShot(StompAnim, 1.3f); // braces as the pods fire
		}
		for (int32 i = 0; i < Impacts.Num(); ++i)
		{
			const FVector Pod = GetMesh()->GetSocketLocation(ShoulderBones[i % ShoulderBones.Num()]) + FVector(0.f, 0.f, 120.f);
			// Each missile climbs out of its pod, then dives on the target.
			const FVector Apex = FMath::Lerp(Pod, Impacts[i], 0.35f) + FVector(0.f, 0.f, 1400.f);
			const float Delay = 0.1f * i;
			TWeakObjectPtr<AHero_Flyer> Self(this);
			const TWeakObjectPtr<ACombatCharacter> Victim = Locked[i];
			const FVector Fallback = Impacts[i];
			FTimerHandle Launch, Hit;
			GetWorldTimerManager().SetTimer(Launch, [Self, Pod, Apex]()
			{
				if (Self.IsValid())
				{
					AHeroFX::SpawnBeam(Self->GetWorld(), Pod, Apex, FLinearColor(1.f, 0.7f, 0.3f), 14.f, 0.3f);
					AHeroFX::SpawnShockwave(Self->GetWorld(), Pod, 160.f, FLinearColor(1.f, 0.6f, 0.2f), 0.2f);
					Self->AddCameraShake(3.f);
				}
			}, 0.02f + Delay, false);
			GetWorldTimerManager().SetTimer(Hit, [Self, Victim, Fallback, Apex]()
			{
				if (!Self.IsValid())
				{
					return;
				}
				const FVector Impact = Victim.IsValid() && !Victim->IsDead() ? Victim->GetActorLocation() : Fallback;
				UWorld* W = Self->GetWorld();
				AHeroFX::SpawnBeam(W, Apex, Impact, FLinearColor(1.f, 0.5f, 0.1f), 16.f, 0.22f);
				AHeroFX::SpawnShockwave(W, Impact - FVector(0.f, 0.f, 60.f), 330.f, FLinearColor(1.f, 0.5f, 0.1f), 0.4f);
				AHeroFX::SpawnShockwave(W, Impact - FVector(0.f, 0.f, 60.f), 170.f, FLinearColor(1.f, 0.95f, 0.7f), 0.25f);
				Self->HitArea(Impact, 330.f, 24.f, 600.f, 400.f, 0.7f);
				Self->AddCameraShake(5.f);
			}, 0.4f + Delay, false);
		}
		return true;
	}

	if (Slot == 1)
	{
		// Thrust: a rocket-assisted ram along the aim; whoever is in the way gets flattened.
		const FVector Dir = IsFlying() ? GetControlRotation().Vector() : GetCameraForward();
		LaunchCharacter(Dir * 3800.f, true, true);
		SetInvulnerable(0.45f);
		RamUntil = Now + 0.45f;
		RamVictims.Reset();
		if (!IsFlying())
		{
			PlayOneShot(RamAnim, 1.5f);
		}
		const FVector Here = GetActorLocation();
		AHeroFX::SpawnShockwave(World, Here, 420.f, ThrusterColor, 0.35f);
		for (const FName& Bone : ThrusterBones)
		{
			const FVector Nozzle = GetMesh()->GetSocketLocation(Bone);
			AHeroFX::SpawnBeam(World, Nozzle, Nozzle - Dir * 1100.f, ThrusterColor, 34.f, 0.35f);
		}
		AddCameraShake(8.f);
		return true;
	}

	if (Slot == 2)
	{
		// Energy shield: 75% less damage for 4 seconds.
		ShieldUntil = Now + 4.f;
		AHeroFX::SpawnShockwave(World, GetActorLocation(), 620.f, ReactorColor, 0.4f);
		AHeroFX::SpawnShockwave(World, GetFeet(), 520.f, ReactorColor, 0.55f);
		return true;
	}

	if (Slot == UltimateSlot)
	{
		// Unibeam: the chest reactor gathers light for a beat, then lets go.
		const FVector Chest = GetMesh()->GetSocketLocation(ChestBone);
		for (int32 i = 0; i < 10; ++i)
		{
			AHeroFX::SpawnBeam(World, Chest + FMath::VRand() * FMath::FRandRange(500.f, 800.f), Chest, ReactorColor, 9.f, 0.3f + 0.01f * i);
		}
		AHeroFX::SpawnShockwave(World, Chest, 300.f, ReactorColor, 0.38f);
		if (!IsFlying())
		{
			PlayOneShot(BeamAnim, 1.2f);
			SetActorRotation(FRotator(0.f, GetControlRotation().Yaw, 0.f));
		}
		SetInvulnerable(0.9f);
		TWeakObjectPtr<AHero_Flyer> Self(this);
		FTimerHandle Handle;
		GetWorldTimerManager().SetTimer(Handle, [Self]() { if (Self.IsValid() && !Self->IsDead()) { Self->FireUnibeam(); } }, 0.38f, false);
		return true;
	}

	return false;
}

void AHero_Flyer::FireUnibeam()
{
	UWorld* World = GetWorld();
	const FVector Target = GetAimPoint(10000.f);
	const FVector Chest = GetMesh()->GetSocketLocation(ChestBone);
	const FVector Dir = (Target - Chest).GetSafeNormal();
	const float Length = FVector::Dist(Chest, Target);
	// A wide coloured beam with a white-hot core.
	AHeroFX::SpawnBeam(World, Chest, Target, ReactorColor, 110.f, 0.8f);
	AHeroFX::SpawnBeam(World, Chest, Target, FLinearColor(1.f, 1.f, 1.f), 36.f, 0.9f);
	AHeroFX::SpawnShockwave(World, Chest + Dir * 150.f, 380.f, ReactorColor, 0.35f);
	for (float Along = 300.f; Along < Length; Along += 400.f)
	{
		HitArea(Chest + Dir * Along, 280.f, 45.f, 700.f, 300.f, 1.f);
		if (FMath::Fmod(Along - 300.f, 1200.f) < 1.f)
		{
			AHeroFX::SpawnShockwave(World, Chest + Dir * Along, 260.f, ReactorColor, 0.3f);
		}
	}
	HitArea(Target, 750.f, 60.f, 1400.f, 500.f, 1.2f);
	AHeroFX::SpawnShockwave(World, Target, 750.f, ReactorColor, 0.5f);
	AHeroFX::SpawnShockwave(World, Target, 1100.f, FLinearColor(1.f, 1.f, 1.f), 0.7f);
	AddCameraShake(18.f);
}

// ---------------------------------------------------------------------------
// Extra moves

void AHero_Flyer::Stomp(float Power)
{
	const FVector Feet = GetFeet();
	HitArea(Feet, 750.f * Power, 14.f * Power, 900.f, 450.f, 0.8f);
	AHeroFX::SpawnShockwave(GetWorld(), Feet, 800.f * Power, HeroColor, 0.45f);
	AHeroFX::SpawnShockwave(GetWorld(), Feet, 420.f * Power, FLinearColor(1.f, 0.95f, 0.8f), 0.3f);
	AddCameraShake(FMath::Min(18.f, 9.f * Power));
	LastStompTime = GetWorld()->GetTimeSeconds();
}

void AHero_Flyer::HandleDive(bool bPressed)
{
	if (!bPressed || bAssembling || IsDead() || IsStunned())
	{
		return;
	}
	if (!GetCharacterMovement()->IsMovingOnGround())
	{
		// Air slam: cut the thrusters and come down like a meteor.
		if (IsFlying())
		{
			StopFlying();
		}
		bSlamming = true;
		LaunchCharacter(FVector(0.f, 0.f, -5200.f), false, true);
		SetInvulnerable(0.6f);
		return;
	}
	if (GetWorld()->GetTimeSeconds() - LastStompTime < 1.2f)
	{
		return;
	}
	LastStompTime = GetWorld()->GetTimeSeconds();
	PlayOneShot(StompAnim, 1.5f);
	TWeakObjectPtr<AHero_Flyer> Self(this);
	FTimerHandle Handle;
	GetWorldTimerManager().SetTimer(Handle, [Self]() { if (Self.IsValid() && !Self->IsDead()) { Self->Stomp(1.2f); } }, 0.28f, false);
}

void AHero_Flyer::HandleZip()
{
	const float Now = GetWorld()->GetTimeSeconds();
	if (bAssembling || IsDead() || IsStunned() || Now - LastCannonTime < 0.9f || !ConsumeEnergy(8.f))
	{
		return;
	}
	LastCannonTime = Now;
	if (!IsFlying())
	{
		SetActorRotation(FRotator(0.f, GetControlRotation().Yaw, 0.f));
		PlayOneShot(CannonAnim, 1.6f);
	}
	for (int32 Round = 0; Round < 3; ++Round)
	{
		TWeakObjectPtr<AHero_Flyer> Self(this);
		FTimerHandle Handle;
		GetWorldTimerManager().SetTimer(Handle, [Self, Round]() { if (Self.IsValid() && !Self->IsDead()) { Self->FireCannonRound(Round); } },
			0.06f + 0.11f * Round, false);
	}
}

void AHero_Flyer::FireCannonRound(int32 Round)
{
	UWorld* World = GetWorld();
	const FVector Muzzle = GetMesh()->GetSocketLocation(ThrusterBones[Round % 2]);
	const FVector Target = GetAimPoint(7000.f) + FMath::VRand() * 60.f;
	const FVector Dir = (Target - Muzzle).GetSafeNormal();
	AHeroFX::SpawnBeam(World, Muzzle, Target, FLinearColor(1.f, 0.6f, 0.15f), 20.f, 0.12f);
	AHeroFX::SpawnShockwave(World, Muzzle, 150.f, FLinearColor(1.f, 0.8f, 0.4f), 0.15f);
	if (ACombatCharacter* Enemy = HeroCombat::TraceEnemy(this, Muzzle, Target + Dir * 60.f, 70.f))
	{
		FCombatHit Shot = MakeHit(12.f, 0.3f);
		Shot.Knockback = Dir.GetSafeNormal2D() * 450.f + FVector(0.f, 0.f, 120.f);
		Shot.HitStop = 0.02f;
		Enemy->ReceiveHit(Shot, this);
	}
	AHeroFX::SpawnShockwave(World, Target, 240.f, FLinearColor(1.f, 0.5f, 0.1f), 0.3f);
	HitArea(Target, 240.f, 6.f, 400.f, 250.f, 0.3f);
	AddCameraShake(3.5f);
}

void AHero_Flyer::OnDealtDamage(float Amount, ACombatCharacter* Victim)
{
	Super::OnDealtDamage(Amount, Victim);
	// A fist the size of a car: every melee hit throws a ring off the point of impact.
	if (Victim && GetWorld()->GetTimeSeconds() - LastAttackTime < 0.7f)
	{
		const FVector At = Victim->GetActorLocation();
		AHeroFX::SpawnShockwave(GetWorld(), At, 200.f + Amount * 5.f, FLinearColor(1.f, 0.75f, 0.35f), 0.25f);
		if (Amount >= 40.f)
		{
			AHeroFX::SpawnShockwave(GetWorld(), At - FVector(0.f, 0.f, 80.f), 520.f, HeroColor, 0.4f);
		}
	}
}

void AHero_Flyer::TickEffects(float DeltaSeconds)
{
	UWorld* World = GetWorld();
	const float Now = World->GetTimeSeconds();
	const UCharacterMovementComponent* Move = GetCharacterMovement();
	const FVector Velocity = GetVelocity();

	// Footfalls: every stride lands with a puff and a tremor.
	if (Move->IsMovingOnGround() && Velocity.SizeSquared2D() > FMath::Square(150.f))
	{
		StrideDistance += Velocity.Size2D() * DeltaSeconds;
		if (StrideDistance > 560.f)
		{
			StrideDistance = 0.f;
			FVector Foot = GetMesh()->GetSocketLocation(ThrusterBones[bLeftFootNext ? 2 : 3]);
			Foot.Z = GetFeet().Z + 6.f;
			bLeftFootNext = !bLeftFootNext;
			AHeroFX::SpawnShockwave(World, Foot, bSprinting ? 320.f : 230.f, FLinearColor(0.75f, 0.8f, 0.85f), 0.35f);
			AddCameraShake(bSprinting ? 4.f : 2.5f);
		}
	}

	// Thruster trails while flying, and sonic rings on boost.
	if (IsFlying() && Now >= NextTrailTime)
	{
		NextTrailTime = Now + 0.04f;
		const float Speed = Velocity.Size();
		const FVector Back = Speed > 200.f ? -Velocity / Speed : -FVector::UpVector;
		for (int32 i = 2; i < ThrusterBones.Num(); ++i)
		{
			const FVector Nozzle = GetMesh()->GetSocketLocation(ThrusterBones[i]);
			AHeroFX::SpawnBeam(World, Nozzle, Nozzle + Back * (220.f + Speed * 0.09f), ThrusterColor, bSprinting ? 40.f : 26.f, 0.2f);
		}
		if (bSprinting && Now >= NextSonicTime && Speed > 3000.f)
		{
			NextSonicTime = Now + 0.3f;
			AHeroFX::SpawnShockwave(World, GetActorLocation(), 480.f, FLinearColor(0.9f, 0.95f, 1.f), 0.3f);
		}
	}

	// Trampling: enemies under the feet of a moving mech get kicked aside.
	if (Move->IsMovingOnGround() && Velocity.SizeSquared2D() > FMath::Square(250.f) && Now >= NextTrampleTime)
	{
		NextTrampleTime = Now + 0.25f;
		const FVector Feet = GetFeet() + FVector(0.f, 0.f, 100.f);
		for (ACombatCharacter* Enemy : HeroCombat::FindEnemies(this, Feet, 230.f))
		{
			FCombatHit Hit = MakeHit(6.f, 0.6f);
			Hit.Knockback = (Enemy->GetActorLocation() - Feet).GetSafeNormal2D() * 700.f + FVector(0.f, 0.f, 350.f);
			Enemy->ReceiveHit(Hit, this);
		}
	}

	// Ramming during a thrust.
	if (Now < RamUntil)
	{
		for (ACombatCharacter* Enemy : HeroCombat::FindEnemies(this, GetActorLocation(), 520.f))
		{
			if (!RamVictims.Contains(Enemy))
			{
				RamVictims.Add(Enemy);
				FCombatHit Hit = MakeHit(20.f, 1.f);
				Hit.Knockback = Velocity.GetSafeNormal2D() * 1300.f + FVector(0.f, 0.f, 500.f);
				Hit.HitStop = 0.05f;
				Enemy->ReceiveHit(Hit, this);
				AHeroFX::SpawnShockwave(World, Enemy->GetActorLocation(), 300.f, ThrusterColor, 0.3f);
			}
		}
	}
}

namespace
{
	/**
	 * Placeholder armor until the modelled mech arrives: one block per bone. Limb blocks sit halfway to the
	 * next joint (Toward); the rest sit on their bone. Sizes are in hero-scale metres (the body scales them up).
	 */
	struct FArmorSpec
	{
		const TCHAR* Bone;
		const TCHAR* Toward;
		FVector Size;
		int32 Paint; // 0 hull, 1 accent, 2 dark joints
	};
	const FArmorSpec ArmorSpecs[] = {
		{ TEXT("foot_l"), TEXT("ball_l"), FVector(0.30f, 0.16f, 0.17f), 2 },
		{ TEXT("foot_r"), TEXT("ball_r"), FVector(0.30f, 0.16f, 0.17f), 2 },
		{ TEXT("calf_l"), TEXT("foot_l"), FVector(0.46f, 0.23f, 0.23f), 0 },
		{ TEXT("calf_r"), TEXT("foot_r"), FVector(0.46f, 0.23f, 0.23f), 0 },
		{ TEXT("thigh_l"), TEXT("calf_l"), FVector(0.42f, 0.26f, 0.26f), 1 },
		{ TEXT("thigh_r"), TEXT("calf_r"), FVector(0.42f, 0.26f, 0.26f), 1 },
		{ TEXT("pelvis"), nullptr, FVector(0.22f, 0.30f, 0.44f), 2 },
		{ TEXT("spine_03"), nullptr, FVector(0.26f, 0.32f, 0.46f), 0 },
		{ TEXT("spine_05"), nullptr, FVector(0.34f, 0.44f, 0.66f), 1 },
		{ TEXT("clavicle_l"), TEXT("upperarm_l"), FVector(0.30f, 0.34f, 0.34f), 0 },
		{ TEXT("clavicle_r"), TEXT("upperarm_r"), FVector(0.30f, 0.34f, 0.34f), 0 },
		{ TEXT("upperarm_l"), TEXT("lowerarm_l"), FVector(0.30f, 0.20f, 0.20f), 2 },
		{ TEXT("upperarm_r"), TEXT("lowerarm_r"), FVector(0.30f, 0.20f, 0.20f), 2 },
		{ TEXT("lowerarm_l"), TEXT("hand_l"), FVector(0.32f, 0.24f, 0.24f), 1 },
		{ TEXT("lowerarm_r"), TEXT("hand_r"), FVector(0.32f, 0.24f, 0.24f), 1 },
		{ TEXT("hand_l"), TEXT("middle_01_l"), FVector(0.18f, 0.17f, 0.12f), 2 },
		{ TEXT("hand_r"), TEXT("middle_01_r"), FVector(0.18f, 0.17f, 0.12f), 2 },
		{ TEXT("head"), nullptr, FVector(0.26f, 0.27f, 0.25f), 0 },
	};
}

void AHero_Flyer::PlayTransformIn(int32 FromForm)
{
	if (bModelledMech)
	{
		// The finished mech needs no blocks: it grows out of the hero under beams of light from above.
		FRandomStream Rng(GetUniqueID());
		const FVector Here = GetActorLocation();
		for (int32 i = 0; i < 8; ++i)
		{
			const FVector From = Here + FVector(Rng.FRandRange(-2500.f, 2500.f), Rng.FRandRange(-2500.f, 2500.f), 6000.f);
			AHeroFX::SpawnBeam(GetWorld(), From, Here + Rng.GetUnitVector() * 250.f, FLinearColor(0.35f, 0.85f, 1.f), 26.f, 0.35f + 0.06f * i);
		}
		StartScalePulse(1.f / MechScale, 0.9f);
		SetThrustersVisible(false);
		bAssembling = true;
		AssembleTime = 0.f;
		SetInvulnerable(1.6f);
		ApplyView();
		return;
	}

	// Until the hull closes, the body still wears the base suit.
	const AHeroPlayerController* PC = Cast<AHeroPlayerController>(GetController());
	const AHeroCharacter* Base = PC ? PC->GetBaseHeroDefaults() : nullptr;
	for (int32 Slot = 0; Base && Slot < GetMesh()->GetNumMaterials(); ++Slot)
	{
		if (UMaterialInterface* Suit = Base->GetMesh()->GetMaterial(Slot))
		{
			GetMesh()->SetMaterial(Slot, Suit);
		}
	}

	UMaterialInterface* Paints[] = {
		HeroVisuals::MakeSolid(this, FLinearColor(0.55f, 0.57f, 0.6f), 0.85f, 0.35f),
		HeroVisuals::MakeSolid(this, FLinearColor(0.85f, 0.32f, 0.04f), 0.7f, 0.35f),
		HeroVisuals::MakeSolid(this, FLinearColor(0.03f, 0.035f, 0.045f), 0.9f, 0.4f) };
	FRandomStream Rng(GetUniqueID());
	const FTransform MeshToWorld = GetMesh()->GetComponentTransform();
	for (int32 i = 0; i < UE_ARRAY_COUNT(ArmorSpecs); ++i)
	{
		const FArmorSpec& Spec = ArmorSpecs[i];
		const FName Bone(Spec.Bone);
		if (GetMesh()->GetBoneIndex(Bone) == INDEX_NONE)
		{
			continue;
		}
		FArmorPlate Plate;
		// A modelled piece for this bone replaces the block: authored around the bone at hero scale.
		const FString CustomPath = FString::Printf(TEXT("/Game/Characters/Mech/SM_Mech_%s.SM_Mech_%s"), Spec.Bone, Spec.Bone);
		UStaticMesh* Custom = LoadObject<UStaticMesh>(nullptr, *CustomPath, nullptr, LOAD_NoWarn | LOAD_Quiet);
		Plate.Rest = FVector::ZeroVector;
		if (Custom)
		{
			Plate.Part = HeroVisuals::AddPart(this, GetMesh(), Bone, Custom, FVector::ZeroVector, FRotator::ZeroRotator, FVector::OneVector, nullptr);
		}
		else
		{
			const FTransform BoneWorld = GetMesh()->GetSocketTransform(Bone);
			if (Spec.Toward && GetMesh()->GetBoneIndex(FName(Spec.Toward)) != INDEX_NONE)
			{
				const FVector Mid = (BoneWorld.GetLocation() + GetMesh()->GetSocketLocation(FName(Spec.Toward))) * 0.5f;
				Plate.Rest = BoneWorld.InverseTransformPosition(Mid);
			}
			Plate.Part = HeroVisuals::AddPart(this, GetMesh(), Bone, HeroVisuals::ChamferCube(), Plate.Rest, FRotator::ZeroRotator, Spec.Size, Paints[Spec.Paint]);
		}
		if (Bone == TEXT("head"))
		{
			HeadPiece = Plate.Part;
		}
		// Pieces drop in from all around and above, feet first.
		Plate.StartOffset = (Rng.GetUnitVector() + FVector(0.f, 0.f, 0.8f)).GetSafeNormal() * Rng.FRandRange(900.f, 1500.f);
		Plate.StartRotation = FRotator(Rng.FRandRange(-180.f, 180.f), Rng.FRandRange(-180.f, 180.f), Rng.FRandRange(-180.f, 180.f));
		Plate.Delay = i * PlateStagger;
		Plate.bLanded = false;
		Plates.Add(Plate);
	}

	// The frame grows out of the hero while the hull pieces fly in.
	StartScalePulse(1.f / MechScale, 0.9f);
	SetThrustersVisible(false);
	bAssembling = true;
	AssembleTime = 0.f;
	UE_LOG(LogTemp, Log, TEXT("HeroVerse: mech assembling %d pieces"), Plates.Num());
	TickAssembly(0.f);
	SetInvulnerable(1.6f);
	ApplyView();
}

void AHero_Flyer::TickAssembly(float DeltaSeconds)
{
	AssembleTime += DeltaSeconds;
	bool bAllLanded = true;
	for (FArmorPlate& Plate : Plates)
	{
		if (Plate.bLanded)
		{
			continue;
		}
		const float T = FMath::Clamp((AssembleTime - Plate.Delay) / PlateTravelTime, 0.f, 1.f);
		const float Ease = T * T * T; // hang back, then snap on
		const FTransform Bone = GetMesh()->GetSocketTransform(Plate.Part->GetAttachSocketName());
		// The piece stays attached to its bone throughout; the flight path is worked out in world space
		// and expressed relative to the bone, so it ends exactly on its resting place.
		const FVector World = Bone.TransformPosition(Plate.Rest) + Plate.StartOffset * (1.f - Ease);
		const FQuat Spin = FQuat::Slerp(Plate.StartRotation.Quaternion(), FQuat::Identity, Ease);
		Plate.Part->SetRelativeLocationAndRotation(Bone.InverseTransformPosition(World), Spin);
		if (T >= 1.f)
		{
			Plate.bLanded = true;
			AddCameraShake(2.f);
			Plate.Part->SetRelativeLocationAndRotation(Plate.Rest, FRotator::ZeroRotator);
		}
		bAllLanded &= Plate.bLanded;
	}
	if (bAllLanded && (!bModelledMech || AssembleTime >= 0.9f))
	{
		FinishAssembly();
	}
}

void AHero_Flyer::FinishAssembly()
{
	bAssembling = false;
	for (const FArmorPlate& Plate : Plates)
	{
		UE_LOG(LogTemp, Verbose, TEXT("HeroVerse: piece on %s at %s"), *Plate.Part->GetAttachSocketName().ToString(), *Plate.Part->GetComponentLocation().ToString());
	}
	UE_LOG(LogTemp, Log, TEXT("HeroVerse: mech assembled after %.2fs"), AssembleTime);
	Plates.Reset();
	// Hull sealed: what shows between the plates is the dark frame, and the thrusters light.
	if (!bModelledMech)
	{
		UMaterialInterface* Frame = HeroVisuals::MakeSolid(this, FLinearColor(0.025f, 0.03f, 0.04f), 0.9f, 0.45f);
		for (int32 Slot = 0; Slot < GetMesh()->GetNumMaterials(); ++Slot)
		{
			GetMesh()->SetMaterial(Slot, Frame);
		}
	}
	SetThrustersVisible(IsFlying());
	const FVector Feet = GetActorLocation() - FVector(0.f, 0.f, GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
	HitArea(Feet, 900.f, 15.f, 1200.f, 500.f, 1.f);
	AHeroFX::SpawnShockwave(GetWorld(), Feet, 1100.f, HeroColor, 0.5f);
	AddCameraShake(16.f);
}

void AHero_Flyer::Landed(const FHitResult& Hit)
{
	const float Speed = FMath::Abs(GetVelocity().Z);
	Super::Landed(Hit);
	if (bSlamming)
	{
		// The dive ends in a crater-sized shock.
		bSlamming = false;
		Stomp(1.8f);
		PlayOneShot(StompAnim, 1.6f);
	}
	else if (Speed > 500.f)
	{
		// Tonnes of metal coming down: a stomp that staggers whoever is underfoot.
		Stomp(FMath::Clamp(Speed / 1500.f, 0.7f, 1.2f));
	}
}

void AHero_Flyer::HandleViewToggle()
{
	bCockpit = !bCockpit;
	ApplyView();
}

void AHero_Flyer::ApplyView()
{
	UCharacterMovementComponent* Move = GetCharacterMovement();
	if (bCockpit)
	{
		// Eyes of the machine: the camera sits in the head and the body turns with the view.
		CameraBoom->TargetArmLength = 0.f;
		CameraBoom->SetRelativeLocation(FVector(34.f, 0.f, 72.f));
		CameraBoom->SocketOffset = FVector::ZeroVector;
		CameraBoom->bDoCollisionTest = false;
		bUseControllerRotationYaw = true;
		Move->bOrientRotationToMovement = false;
		GetMesh()->HideBoneByName(HeadBone, PBO_None);
	}
	else
	{
		CameraBoom->TargetArmLength = ChaseArmLength;
		CameraBoom->SetRelativeLocation(FVector::ZeroVector);
		CameraBoom->SocketOffset = FVector(0.f, 160.f, 320.f);
		CameraBoom->bDoCollisionTest = true;
		bUseControllerRotationYaw = false;
		Move->bOrientRotationToMovement = !IsFlying();
		GetMesh()->UnHideBoneByName(HeadBone);
	}
	BaseArmLength = CameraBoom->TargetArmLength;
	BaseSocketOffset = CameraBoom->SocketOffset;
	if (HeadPiece)
	{
		HeadPiece->SetOwnerNoSee(bCockpit);
	}
}

void AHero_Flyer::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (bAssembling)
	{
		TickAssembly(DeltaSeconds);
	}

	TickEffects(DeltaSeconds);

	ShieldBubble->SetVisibility(GetWorld()->GetTimeSeconds() < ShieldUntil);
	if (!IsFlying())
	{
		return;
	}
	FlightTime += DeltaSeconds;

	const float Vertical = (bAscending ? 1.f : 0.f) - (bDescending ? 1.f : 0.f);
	if (Vertical != 0.f)
	{
		AddMovementInput(FVector::UpVector, Vertical);
	}

	// Boost burns energy; running dry drops back to cruise speed.
	if (bSprinting && !ConsumeEnergy(BoostEnergyPerSecond * DeltaSeconds))
	{
		bSprinting = false;
		ApplySpeed();
	}

	// Descending onto the ground lands instead of skidding along it.
	if (bDescending)
	{
		FHitResult Hit;
		const FVector Start = GetActorLocation();
		FCollisionQueryParams Params(SCENE_QUERY_STAT(FlyerLand), false, this);
		const float Reach = GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + 60.f;
		if (GetWorld()->LineTraceSingleByChannel(Hit, Start, Start - FVector(0.f, 0.f, Reach), ECC_Visibility, Params))
		{
			StopFlying();
			return;
		}
	}

	UpdateFlightPose(DeltaSeconds);
}

void AHero_Flyer::UpdateFlightPose(float DeltaSeconds)
{
	const FVector Velocity = GetCharacterMovement()->Velocity;

	// Face the direction of travel when moving, otherwise where the camera looks.
	const float TargetYaw = Velocity.Size2D() > 300.f ? Velocity.Rotation().Yaw : GetControlRotation().Yaw;
	SetActorRotation(FMath::RInterpTo(GetActorRotation(), FRotator(0.f, TargetYaw, 0.f), DeltaSeconds, 5.f));

	// Lean the body (not the capsule) into the horizontal velocity, measured in the actor's frame.
	const FVector Local = GetActorQuat().UnrotateVector(Velocity) / FlySpeed;
	const FVector Horizontal(FMath::Clamp(Local.X, -1.f, 1.f), FMath::Clamp(Local.Y, -1.f, 1.f), 0.f);
	const float LeanTan = FMath::Tan(FMath::DegreesToRadians(MaxLeanAngle));
	const FVector BodyUp = (FVector::UpVector + Horizontal * LeanTan).GetSafeNormal();
	const FQuat TargetLean = FRotationMatrix::MakeFromZX(BodyUp, FVector::ForwardVector).ToQuat();
	LeanQuat = FQuat::Slerp(LeanQuat, TargetLean, FMath::Clamp(DeltaSeconds * 5.f, 0.f, 1.f));

	// Pivot around the capsule center, plus a gentle hover bob when nearly still.
	const float Stillness = 1.f - FMath::Clamp(Velocity.Size() / 600.f, 0.f, 1.f);
	const FVector Bob(0.f, 0.f, FMath::Sin(FlightTime * 2.2f) * 8.f * Stillness);
	const FVector BaseLocation(0.f, 0.f, -96.f);
	GetMesh()->SetRelativeLocationAndRotation(LeanQuat.RotateVector(BaseLocation) + Bob, LeanQuat * FRotator(0.f, -90.f, 0.f).Quaternion());

	// Speed sells itself through the camera.
	const float SpeedAlpha = FMath::Clamp(Velocity.Size() / BoostFlySpeed, 0.f, 1.f);
	FollowCamera->SetFieldOfView(FMath::FInterpTo(FollowCamera->FieldOfView, BaseFieldOfView + 20.f * SpeedAlpha, DeltaSeconds, 4.f));
	if (!bCockpit)
	{
		CameraBoom->TargetArmLength = FMath::FInterpTo(CameraBoom->TargetArmLength, BaseArmLength + 600.f * SpeedAlpha, DeltaSeconds, 3.f);
	}
}

FString AHero_Flyer::GetStatusText() const
{
	if (bAssembling)
	{
		return TEXT("Assembling");
	}
	if (IsFlying())
	{
		return bSprinting ? TEXT("Flying - Boost") : TEXT("Flying");
	}
	return Super::GetStatusText();
}

void AHero_Flyer::OnSwitchedIn(const FHeroState& State, const FVector& InheritedVelocity, bool bWasAirborne)
{
	Super::OnSwitchedIn(State, InheritedVelocity, bWasAirborne);
	// Switching to the flyer mid-air catches you.
	if (bWasAirborne)
	{
		StartFlying();
	}
}
