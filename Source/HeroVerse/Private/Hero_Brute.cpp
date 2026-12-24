#include "Hero_Brute.h"
#include "HeroCinema.h"

#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/SpringArmComponent.h"
#include "HeroCombat.h"
#include "HeroFX.h"

AHero_Brute::AHero_Brute()
{
	HeroName = NSLOCTEXT("Heroes", "Brute", "Titan Form");
	HeroColor = FLinearColor(0.35f, 0.9f, 0.75f);
	MaxHealth = 300.f;
	Defense = 40.f;
	AttackPower = 1.4f;
	ComboDamage = { 16.f, 20.f, 30.f };
	MeleeReach = 190.f;
	MeleeRadius = 170.f;
	DodgeSpeed = 1500.f;
	bRageResource = true;
	EnergyRegenPerSecond = 0.f;
	ResourceName = NSLOCTEXT("Heroes", "Rage", "RAGE");
	SuitPrimary = FLinearColor(0.08f, 0.35f, 0.05f);
	SuitSecondary = FLinearColor(0.1f, 0.42f, 0.07f);
	SuitEmblem = FLinearColor(0.2f, 0.05f, 0.3f);
	WalkSpeed = 520.f;
	SprintSpeed = 1150.f;

	// Big guy: 1.6x overall, and the body a further 12% broader than it is tall.
	GetCapsuleComponent()->SetRelativeScale3D(FVector(1.6f));
	GetCapsuleComponent()->SetCapsuleRadius(48.f);
	GetMesh()->SetRelativeScale3D(FVector(1.12f, 1.12f, 1.f));
	UseSuit(TEXT("Paragon")); // the same hero, grown: no change of skin
	UseArmor();

	UCharacterMovementComponent* Move = GetCharacterMovement();
	Move->JumpZVelocity = 1100.f;
	Move->GravityScale = 1.7f;
	Move->AirControl = 0.25f;

	CameraBoom->TargetArmLength = 720.f;

	auto AddAbility = [this](const FText& Name, const TCHAR* Glyph, float Cooldown, float Cost)
	{
		FHeroAbility Ability;
		Ability.Name = Name;
		Ability.Glyph = Glyph;
		Ability.Cooldown = Cooldown;
		Ability.EnergyCost = Cost;
		Abilities.Add(Ability);
	};
	AddAbility(NSLOCTEXT("Heroes", "GroundSmash", "Smash"), TEXT("vVv"), 3.f, 20.f);
	AddAbility(NSLOCTEXT("Heroes", "Charge", "Charge"), TEXT("=>"), 4.f, 15.f);
	AddAbility(NSLOCTEXT("Heroes", "Thunderclap", "Thunderclap"), TEXT(")|("), 5.f, 25.f);
	AddAbility(NSLOCTEXT("Heroes", "RageMode", "Rage Mode"), TEXT("!!!"), 1.f, 0.f);
	// Slow, heavy haymakers.
	SetCombo({ TEXT("attacks_punch4"), TEXT("Volume1_cross_uppercut"), TEXT("attacks_punch_chargestyle") }, { 16.f, 20.f, 32.f });
	AttackPlayRate = 1.5f;
	StompAnim = HeroCombat::FindMartialAnim(TEXT("Volume1_footpress"));
	SetUIArt(TEXT("Titan"), { TEXT("GroundSmash"), TEXT("Charge"), TEXT("Thunderclap"), TEXT("RageMode") });
}

bool AHero_Brute::PerformAbility(int32 Slot)
{
	UWorld* World = GetWorld();
	if (Slot == 0)
	{
		// Ground smash: in the air it becomes the slam; on the ground it hits right away.
		if (!GetCharacterMovement()->IsMovingOnGround())
		{
			bSlamming = true;
			LaunchCharacter(FVector(0.f, 0.f, -SlamSpeed), true, true);
			return true;
		}
		DoSlamImpact();
		return true;
	}
	if (Slot == 1)
	{
		// Charge: a rush forward that bowls over whatever it meets.
		FVector Dir = GetMoveDirection();
		if (Dir.IsNearlyZero())
		{
			Dir = GetCameraForward();
		}
		SetActorRotation(Dir.Rotation());
		LaunchCharacter(Dir * 2800.f, true, false);
		ChargeRushUntil = World->GetTimeSeconds() + 0.55f;
		ChargeVictims.Reset();
		SetInvulnerable(0.3f);
		return true;
	}
	if (Slot == 2)
	{
		// Thunderclap: a blast in front.
		const FVector Center = GetActorLocation() + GetCameraForward() * 700.f;
		HitArea(Center, 800.f, 24.f, 1600.f, 300.f, 1.2f);
		AHeroFX::SpawnShockwave(World, Center - FVector(0.f, 0.f, 120.f), 800.f, FLinearColor(0.6f, 1.f, 0.6f), 0.4f);
		return true;
	}
	if (Slot == UltimateSlot)
	{
		// Rage mode: harder hits, tougher hide, faster feet for 8 seconds.
		RageModeUntil = World->GetTimeSeconds() + 8.f;
		AttackPower *= 1.5f;
		Defense += 20.f;
		ApplySpeed();
		DoSlamImpact();
		return true;
	}
	return false;
}

void AHero_Brute::ApplySpeed()
{
	const float RageBoost = RageModeUntil > 0.f ? 1.25f : 1.f;
	GetCharacterMovement()->MaxWalkSpeed = bCharging ? 150.f : (bSprinting ? SprintSpeed : WalkSpeed) * RageBoost;
}

void AHero_Brute::HandleAbilityPressed()
{
	UCharacterMovementComponent* Move = GetCharacterMovement();
	if (Move->IsMovingOnGround())
	{
		bCharging = true;
		ChargeTime = 0.f;
		ApplySpeed();
		return;
	}

	if (!bSlamming)
	{
		bSlamming = true;
		LaunchCharacter(FVector(0.f, 0.f, -SlamSpeed), true, true);
	}
}

void AHero_Brute::HandleAbilityReleased()
{
	if (!bCharging)
	{
		return;
	}
	bCharging = false;
	ApplySpeed();

	if (!GetCharacterMovement()->IsMovingOnGround())
	{
		return;
	}

	const float Power = FMath::Lerp(0.3f, 1.f, ChargeTime / MaxChargeTime);
	FVector Dir = GetMoveDirection();
	if (Dir.IsNearlyZero())
	{
		Dir = GetCameraForward();
	}
	LaunchCharacter(Dir * LeapForwardSpeed * Power + FVector(0.f, 0.f, LeapUpSpeed * Power), true, true);
	bLeaping = true;
}

void AHero_Brute::PlayTransformIn(int32 FromForm)
{
	// Swell up from normal size, and the burst throws back whoever is standing close.
	StartScalePulse(0.6f, 0.7f);
	const FVector Feet = GetActorLocation() - FVector(0.f, 0.f, GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
	HitArea(Feet, 450.f, 10.f, 900.f, 400.f, 0.8f);
	AddCameraShake(14.f);
	SetInvulnerable(1.2f);
	if (AHeroCinema* Cam = AHeroCinema::Get(this)) { Cam->Shoot(EHeroShot::Rise, this, 1.5f, 0.45f); }
}

void AHero_Brute::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (bCharging)
	{
		ChargeTime = FMath::Min(ChargeTime + DeltaSeconds, MaxChargeTime);
	}

	const float Now = GetWorld()->GetTimeSeconds();
	if (Now < ChargeRushUntil)
	{
		// Charging tackle: everything in the path gets bowled over once.
		for (ACombatCharacter* Enemy : HeroCombat::FindEnemies(this, GetActorLocation(), 220.f))
		{
			if (!ChargeVictims.Contains(Enemy))
			{
				ChargeVictims.Add(Enemy);
				FCombatHit Hit = MakeHit(22.f, 0.9f);
				Hit.Knockback = GetVelocity().GetSafeNormal2D() * 1300.f + FVector(0.f, 0.f, 500.f);
				Enemy->ReceiveHit(Hit, this);
			}
		}
		ApplyRadialPush(GetActorLocation(), 220.f, 1500.f, 0.4f);
	}
	if (RageModeUntil > 0.f && Now >= RageModeUntil)
	{
		RageModeUntil = 0.f;
		WearSuit(GetSuit(), false); // back to normal strength
		ApplySpeed();
	}
}

void AHero_Brute::Landed(const FHitResult& Hit)
{
	Super::Landed(Hit);

	if (bSlamming || bLeaping)
	{
		DoSlamImpact();
	}
	bSlamming = false;
	bLeaping = false;
}

void AHero_Brute::DoSlamImpact()
{
	if (GetCharacterMovement()->IsMovingOnGround())
	{
		PlayOneShot(StompAnim, 1.6f);
	}
	const FVector Feet = GetActorLocation() - FVector(0.f, 0.f, GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
	HitArea(Feet, SlamRadius, 28.f, 700.f, 500.f, 0.8f);
	AHeroFX::SpawnShockwave(GetWorld(), Feet, SlamRadius, FLinearColor(0.5f, 1.f, 0.4f), 0.5f);
}

FString AHero_Brute::GetStatusText() const
{
	if (bCharging)
	{
		return FString::Printf(TEXT("Charging %d%%"), FMath::RoundToInt(100.f * ChargeTime / MaxChargeTime));
	}
	if (RageModeUntil > 0.f)
	{
		return TEXT("RAGE MODE");
	}
	if (bSlamming)
	{
		return TEXT("Slamming");
	}
	if (bLeaping)
	{
		return TEXT("Leaping");
	}
	return Super::GetStatusText();
}
