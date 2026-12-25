#include "Hero_Flyer.h"

#include "Engine/SkeletalMesh.h"

#include "Animation/AnimSequence.h"
#include "Animation/AnimSingleNodeInstance.h"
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
	const FLinearColor ThrusterColor(0.12f, 0.68f, 1.f);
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
	CameraBoom->SocketOffset = FVector(0.f, 100.f, 120.f);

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

	// Original Manny joints plus rigid mechanical children authored in Blender.
	static ConstructorHelpers::FObjectFinder<USkeletalMesh> BuiltMech(TEXT("/Game/Characters/Vanguard/SKM_Vanguard"));
	if (BuiltMech.Succeeded())
	{
		GetMesh()->SetSkeletalMeshAsset(BuiltMech.Object);
		GetMesh()->SetBoundsScale(2.5f); // deployed span exceeds the standing physics asset
		GetMesh()->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
		bTintSuit = false;
		auto Clip = [](const TCHAR* Name)
		{
			const FString Path = FString(TEXT("/Game/Characters/Vanguard/")) + Name;
			return ConstructorHelpers::FObjectFinder<UAnimSequence>(*Path).Object.Get();
		};
		OpenClip = Clip(TEXT("Mech_HatchOpen"));
		ShutClip = Clip(TEXT("Mech_HatchClose"));
		FoldClip = Clip(TEXT("Mech_TransformToVehicle"));
		UnfoldClip = Clip(TEXT("Mech_TransformToRobot"));
		CruiseClip = Clip(TEXT("Mech_Cruise"));
		SeatedClip = Clip(TEXT("Pilot_Sit"));
		static ConstructorHelpers::FObjectFinder<UAnimSequence> Leap(TEXT("/Game/Characters/Mannequins/Anims/Unarmed/Jump/MM_Jump"));
		LeapClip = Leap.Object;
		// A heavier, longer string for the machine: jab, hook, uppercut, kick, then a charged haymaker.
		SetCombo({ TEXT("attacks_punch1"), TEXT("attacks_punch2"), TEXT("Volume1_cross_uppercut"), TEXT("attacks_kick2"), TEXT("attacks_punch_chargestyle") },
			{ 11.f, 12.f, 16.f, 18.f, 28.f });
		AirAttackAnim = HeroCombat::FindMartialAnim(TEXT("Volume1_MT_airspinkick"));
		StompAnim = HeroCombat::FindMartialAnim(TEXT("Volume1_footpress"));
		HeroLandingAnim = HeroCombat::FindMartialAnim(TEXT("Inplace_Jump3"));
		CannonAnim = HeroCombat::FindMartialAnim(TEXT("Volume1_jab_cross"));
		BeamAnim = HeroCombat::FindMartialAnim(TEXT("attacks_punch_chargestyle"));
		RamAnim = HeroCombat::FindMartialAnim(TEXT("attacks_Jump_kick01"));
		return;
	}

	UE_LOG(LogTemp, Error, TEXT("HeroVerse: Missing Vanguard mesh. Run import_vanguard.py."));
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
		Light->SetIntensity(200.f);
		Light->SetAttenuationRadius(900.f);
		Light->SetCastShadows(false);
		Light->RegisterComponent();
		ThrusterLights.Add(Light);
	}
	SetThrustersVisible(false);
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
	GetCharacterMovement()->MaxFlySpeed = bJet ? (bSprinting ? 11500.f : 6800.f) : (bSprinting ? BoostFlySpeed : FlySpeed);
	GetCharacterMovement()->MaxAcceleration = bJet ? 8000.f : 4000.f;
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
	const FVector Palm = GetMesh()->GetSocketLocation(bJet ? FName("mech_core_r") : ThrusterBones[1]);
	if (bJet)
	{
		const FVector Other = GetMesh()->GetSocketLocation(TEXT("mech_core_l"));
		AHeroFX::SpawnBeam(GetWorld(),Other,Target,ReactorColor,9.f,.15f);
		AHeroFX::Pattern(GetWorld(),Other,86.f,ReactorColor,.18f,EPowerShape::Flare);
	}
	AHeroFX::SpawnBeam(GetWorld(), Palm, Target, FLinearColor(1.f, 0.85f, 0.6f), 8.f, 0.1f);
	if (ACombatCharacter* Enemy = HeroCombat::TraceEnemy(this, Palm, Target + (Target - Palm).GetSafeNormal() * 50.f, 50.f))
	{
		FCombatHit Shot = MakeHit(bJet ? 12.f : 7.f, 0.2f);
		Shot.Knockback = (Target - Palm).GetSafeNormal2D() * 250.f;
		Shot.HitStop = 0.02f;
		Enemy->ReceiveHit(Shot, this);
	}
	ApplyRadialPush(Target, 150.f, 500.f);
}

float AHero_Flyer::ModifyIncomingDamage(float Damage, const FCombatHit& Hit, AActor* Source)
{
	if (bParked) { return 0.f; }
	if (GetWorld()->GetTimeSeconds() < ShieldUntil)
	{
		AHeroFX::SpawnShockwave(GetWorld(), GetActorLocation(), 520.f, ReactorColor, 0.2f);
		return Damage * 0.25f;
	}
	return Damage;
}

void AHero_Flyer::HandleAbilityPressed()
{
	if (bJet || Converting()) { return; }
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

FVector AHero_Flyer::MissileTube(int32 Index) const
{
	// The pods ride on the shoulder caps. Tube mouths relative to that bone, as modelled in blender_build_vtol.py.
	const bool bLeft = Index % 2 == 0;
	const int32 Tube = (Index / 2) % 6;
	const FName Bone = bLeft ? TEXT("mech_cap_l") : TEXT("mech_cap_r");
	const FReferenceSkeleton& Skeleton = GetMesh()->GetSkeletalMeshAsset()->GetRefSkeleton();
	const int32 Found = Skeleton.FindBoneIndex(Bone);
	if (Found == INDEX_NONE)
	{
		return GetMesh()->GetSocketLocation(ShoulderBones[Index % 2]) + FVector(0.f, 0.f, 120.f);
	}
	FQuat Rest = FQuat::Identity;
	for (int32 b = Found; b != INDEX_NONE; b = Skeleton.GetParentIndex(b))
	{
		Rest = Skeleton.GetRefBonePose()[b].GetRotation() * Rest;
	}
	const FVector Offset((bLeft ? 5.5f : -5.5f) + (Tube % 3 - 1) * 4.7f, 4.8f, 21.f + (Tube / 3) * 4.7f);
	const FTransform Now = GetMesh()->GetSocketTransform(Bone);
	return Now.GetLocation() + Now.GetRotation().RotateVector(Rest.UnrotateVector(Offset)) * GetMesh()->GetComponentScale().X;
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
		// Eight missiles from alternating pods, each half as strong as the old four, two to a target when four are locked.
		constexpr int32 Salvo = 8;
		constexpr int32 Steps = 11;
		constexpr float Flight = 0.55f;
		for (int32 i = 0; i < Salvo; ++i)
		{
			const int32 Lock = i % Impacts.Num();
			const float Delay = 0.02f + 0.07f * i;
			const TWeakObjectPtr<AHero_Flyer> Self(this);
			const TWeakObjectPtr<ACombatCharacter> Victim = Locked[Lock];
			const FVector Fallback = Impacts[Lock];
			// Fans out sideways and up from the tube, then curls in on the target.
			const float Side = i % 2 ? -1.f : 1.f;
			const float Reach = FMath::Clamp(FVector::Dist(GetActorLocation(), Fallback) / 3000.f, 0.2f, 1.f);
			const FVector Bend = Reach * (GetActorRightVector() * Side * FMath::FRandRange(-900.f, -250.f) + FVector(0.f, 0.f, FMath::FRandRange(450.f, 900.f)));
			const TSharedRef<FVector> Tip = MakeShared<FVector>(FVector::ZeroVector);
			const TSharedRef<FVector> Tube = MakeShared<FVector>(FVector::ZeroVector);
			for (int32 Step = 0; Step <= Steps; ++Step)
			{
				FTimerHandle Handle;
				GetWorldTimerManager().SetTimer(Handle, [Self, Victim, Fallback, Bend, Tip, Tube, Step, i]()
				{
					if (!Self.IsValid())
					{
						return;
					}
					UWorld* W = Self->GetWorld();
					if (Step == 0)
					{
						*Tube = *Tip = Self->MissileTube(i);
						AHeroFX::Pattern(W, *Tube, 90.f, FLinearColor(1.f, 0.55f, 0.15f), 0.16f, EPowerShape::Flare);
						Self->AddCameraShake(1.6f);
						return;
					}
					const FVector Impact = Victim.IsValid() && !Victim->IsDead() ? Victim->GetActorLocation() : Fallback;
					const float T = FMath::Square(float(Step) / Steps) * 0.4f + float(Step) / Steps * 0.6f; // speeds up as it dives
					const FVector Next = FMath::Lerp(*Tube, Impact, T) + Bend * (4.f * T * (1.f - T));
					AHeroFX::SpawnBeam(W, *Tip, Next, FLinearColor(1.f, 0.42f, 0.1f), 6.f, 0.2f);
					*Tip = Next;
					if (Step == Steps)
					{
						AHeroFX::SpawnShockwave(W, Impact - FVector(0.f, 0.f, 60.f), 330.f, FLinearColor(1.f, 0.5f, 0.1f), 0.4f);
						AHeroFX::Pattern(W, Impact, 170.f, FLinearColor(1.f, 0.38f, 0.08f), 0.3f, EPowerShape::Flare);
						AHeroFX::Sparks(W, Impact, ESpark::Burst, 1.2f);
						Self->HitArea(Impact, 330.f, 12.f, 600.f, 400.f, 0.7f);
						Self->AddCameraShake(3.5f);
					}
				}, Delay + Flight * Step / Steps, false);
			}
		}
		return true;
	}

	if (Slot == 1)
	{
		// Thrust: a rocket-assisted ram along the aim; whoever is in the way gets flattened.
		const FVector Dir = IsFlying() ? GetControlRotation().Vector() : GetCameraForward();
		if (IsFlying()) { GetCharacterMovement()->Velocity = Dir * (bJet ? 8900.f : 3800.f); }
		else { LaunchCharacter(Dir * 3800.f, true, true); }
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
		if (auto* Field=AHeroFX::Pattern(World,GetActorLocation(),480.f,FLinearColor(.06f,.55f,1.f),4.f,EPowerShape::Barrier))
		{
			Field->AttachToComponent(RootComponent,FAttachmentTransformRules::KeepWorldTransform);
		}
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
	if (!bPressed || Converting() || bJet || IsDead() || IsStunned())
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
	if (Converting() || bJet || IsDead() || IsStunned() || Now - LastCannonTime < 0.9f || !ConsumeEnergy(8.f))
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
	if (bJet && Now>=NextTrailTime && Velocity.SizeSquared()>FMath::Square(420.f))
	{
		NextTrailTime=Now+.072f;
		for (const FName Joint : {FName("mech_pack_l"), FName("mech_pack_r")})
		{
			const FVector Tail=GetMesh()->GetSocketLocation(Joint)-GetActorForwardVector()*85.f;
			AHeroFX::Pattern(World,Tail,bSprinting ? 53.f : 32.f,ThrusterColor,.15f,EPowerShape::Exhaust,-GetActorForwardVector());
		}
	}
	if (IsFlying() && !bJet && Now >= NextTrailTime)
	{
		NextTrailTime = Now + 0.04f;
		const float Speed = Velocity.Size();
		const FVector Back = Speed > 200.f ? -Velocity / Speed : -FVector::UpVector;
		for (int32 i = 2; i < ThrusterBones.Num(); ++i)
		{
			const FVector Nozzle = GetMesh()->GetSocketLocation(ThrusterBones[i]);
			AHeroFX::Pattern(World,Nozzle,bSprinting ? 40.f : 26.f,ThrusterColor,.14f,EPowerShape::Exhaust,Back);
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
	bUseControllerRotationYaw = bCockpit;
	GetCharacterMovement()->bOrientRotationToMovement = !bCockpit && !IsFlying();
	if (AHeroCharacter* Person = Driver.Get())
	{
		if (bCockpit) { Person->GetMesh()->HideBoneByName(TEXT("head"), PBO_None); }
		else { Person->GetMesh()->UnHideBoneByName(TEXT("head")); }
	}
}

void AHero_Flyer::SetPilot(AHeroCharacter* InPilot)
{
	bCockpit = false;
	ApplyView();
	Driver = InPilot;
}

FTransform AHero_Flyer::SeatTransform() const
{
	FTransform Seat = GetMesh()->GetSocketTransform(TEXT("mech_seat"));
	// Blender's Y-aligned seat node shares the mesh's bind basis.
	Seat.SetRotation(Seat.GetRotation() * FRotator(0.f,90.f,0.f).Quaternion());
	Seat.SetScale3D(FVector::OneVector);
	return Seat;
}

void AHero_Flyer::AnimatePilot(AHeroCharacter* Who, bool bSeat)
{
	Who->PlayPose(bSeat ? SeatedClip : LeapClip, bSeat);
}

void AHero_Flyer::CalcCamera(float DeltaTime, FMinimalViewInfo& OutResult)
{
	Super::CalcCamera(DeltaTime, OutResult);
	if (bCockpit)
	{
		const FTransform Seat = SeatTransform();
		OutResult.Location = Seat.TransformPosition(FVector(5.f,0.f,bJet ? 76.f : 52.f));
		const float Pitch = FRotator::NormalizeAxis(GetControlRotation().Pitch);
		OutResult.Rotation = FRotator(FMath::Clamp(Pitch,-33.f,24.f), Seat.Rotator().Yaw, 0.f);
		OutResult.FOV = 108.f;
	}
}

void AHero_Flyer::SetParked(bool bOnPad, bool bJets)
{
	bParked = bOnPad;
	HandleSprint(false);
	bAscending = bDescending = bSlamming = false;
	auto* Move = GetCharacterMovement();
	Move->StopMovementImmediately();
	Move->SetMovementMode(bOnPad ? MOVE_None : MOVE_Walking);
	Move->bOrientRotationToMovement = !bOnPad;
	SetThrustersVisible(bJets);
	ResetMeshTransform();
	if (!bOnPad || bJets) { ResumeLocomotion(); }
	if (bJets) { PlayPose(FlightAnim,true); }
}

void AHero_Flyer::TouchDown()
{
	SetParked(true);
	HitArea(GetFeet(), 620.f, 16.f, 1100.f, 520.f, 1.f);
	AHeroFX::Sound(GetWorld(),GetFeet(),EHeroCue::Drop);
	AHeroFX::Sparks(GetWorld(),GetFeet(),ESpark::Burst,.97f);
}

void AHero_Flyer::PoseArrival(float Seconds, float Rise)
{
	if (!HeroLandingAnim) { return; }
	USkeletalMeshComponent* Body = GetMesh();
	UAnimSingleNodeInstance* Node = Body->GetSingleNodeInstance();
	if (!Node || Node->GetCurrentAsset() != HeroLandingAnim) { PlayPose(HeroLandingAnim, false); }
	Body->SetPlayRate(0.f);
	const float Frame = Seconds < 0.f ? FMath::GetMappedRangeValueClamped(FVector2f(-0.30f, 0.f), FVector2f(40.f, 49.f), Seconds)
		: Seconds < Rise ? FMath::Lerp(49.f, 56.5f, 1.f - FMath::Exp(-Seconds * 13.f)) : FMath::GetMappedRangeValueClamped(FVector2f(0.f, 0.62f), FVector2f(56.5f, 64.f), Seconds - Rise);
	Body->SetPosition(Frame / 60.f, false);
	if (Seconds >= Rise + 0.62f) { PlayPose(FlightAnim, true); }
}

void AHero_Flyer::Hatch(bool bOpen)
{
	PlayPose(bOpen ? OpenClip : ShutClip, false);
	AHeroFX::Sound(GetWorld(),GetActorLocation(),EHeroCue::Hatch,bOpen ? 1.05f : .94f);
}

void AHero_Flyer::Convert()
{
	if (bParked || Converting() || IsDead() || !FoldClip || !UnfoldClip || !CruiseClip) { return; }
	bVerticalLaunch = !IsFlying() && GetCharacterMovement()->IsMovingOnGround();
	if (!IsFlying()) { StartFlying(); }
	GetCharacterMovement()->StopMovementImmediately();
	AHeroFX::Sound(GetWorld(),GetActorLocation(),EHeroCue::Fold,bJet ? .94f : 1.f);
	bAscending = bDescending = false;
	LeanQuat = FQuat::Identity;
	ResetMeshTransform();
	SetThrustersVisible(false);
	PlayPose(bJet ? UnfoldClip : FoldClip, false);
	FoldTime = (bJet ? UnfoldClip : FoldClip)->GetPlayLength();
	LastFoldFX = 0.f;
	AddCameraShake(3.f);
	UE_LOG(LogTemp, Log, TEXT("HeroVerse: folding %s"), bJet ? TEXT("to robot") : TEXT("to VTOL"));
}

void AHero_Flyer::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (bParked) { return; }
	if (Converting())
	{
		FoldTime = FMath::Max(0.f, FoldTime - DeltaSeconds);
		if (bVerticalLaunch) { GetCharacterMovement()->Velocity.Z = 610.f*FMath::Sin(FoldTime*PI/1.6f); }
		LastFoldFX -= DeltaSeconds;
		if (LastFoldFX <= 0.f)
		{
			LastFoldFX = .34f;
			for (const FName Joint : {FName("mech_pack_l"),FName("mech_pack_r")})
			{
				const FVector Vent=GetMesh()->GetSocketLocation(Joint);
				AHeroFX::Sparks(GetWorld(),Vent,ESpark::Vent,.55f,(Vent-GetActorLocation()).GetSafeNormal());
				AHeroFX::Pattern(GetWorld(),Vent,140.f,FLinearColor(1,.37f,.045f),.32f,EPowerShape::Flare);
			}
			AddCameraShake(1.4f);
		}
		if (!Converting())
		{
			bJet = !bJet;
			if (bJet) { PlayPose(CruiseClip,true); }
			else if (FlightAnim) { PlayPose(FlightAnim,true); }
			else { ResumeLocomotion(); }
			AHeroFX::Pattern(GetWorld(),GetActorLocation(),420.f,ReactorColor,.42f,EPowerShape::Wake,GetActorForwardVector());
			SetThrustersVisible(!bJet);
			ApplySpeed();
			AddCameraShake(5.f);
			UE_LOG(LogTemp, Log, TEXT("HeroVerse: mode %s. Wing %s"), bJet ? TEXT("VTOL") : TEXT("Walker"),
				*GetMesh()->GetSocketLocation(TEXT("mech_tip_l")).ToString());
		}
		return;
	}
	TickEffects(DeltaSeconds);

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
	if (bDescending && !bJet)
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
	const float TargetYaw = !bJet && !bCockpit && Velocity.Size2D() > 300.f ? Velocity.Rotation().Yaw : GetControlRotation().Yaw;
	SetActorRotation(FMath::RInterpTo(GetActorRotation(), FRotator(0.f, TargetYaw, 0.f), DeltaSeconds, 5.f));

	// Lean the body (not the capsule) into the horizontal velocity, measured in the actor's frame.
	const FVector Local = GetActorQuat().UnrotateVector(Velocity) / FlySpeed;
	const FVector Horizontal(FMath::Clamp(Local.X, -1.f, 1.f), FMath::Clamp(Local.Y, -1.f, 1.f), 0.f);
	const float LeanTan = FMath::Tan(FMath::DegreesToRadians((bCockpit ? 8.f : MaxLeanAngle)));
	const FVector BodyUp = (FVector::UpVector + Horizontal * LeanTan).GetSafeNormal();
	const FQuat TargetLean = bJet
		? FRotator(FMath::Clamp(Velocity.Z * .004,-26.,26.),0.,FMath::Clamp(Local.Y*22.,-35.,35.)).Quaternion()
		: FRotationMatrix::MakeFromZX(BodyUp, FVector::ForwardVector).ToQuat();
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
		CameraBoom->TargetArmLength = FMath::FInterpTo(CameraBoom->TargetArmLength, BaseArmLength + (bJet ? 180.f : 400.f) * SpeedAlpha, DeltaSeconds, 3.f);
	}
}

FString AHero_Flyer::GetStatusText() const
{
	if (Converting()) { return TEXT("Transforming"); }
	if (bJet) { return TEXT("VTOL cruise"); }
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
