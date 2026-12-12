#include "Hero_Agile.h"

#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "HeroFX.h"
#include "EnemyCharacter.h"
#include "HeroCombat.h"
#include "HeroShield.h"

AHero_Agile::AHero_Agile()
{
	HeroName = NSLOCTEXT("Heroes", "Agile", "Captain America");
	HeroColor = FLinearColor(0.2f, 0.45f, 1.f);
	MaxHealth = 180.f;
	Defense = 30.f;
	ComboDamage = { 11.f, 13.f, 20.f };
	DodgeSpeed = 2100.f;
	WalkSpeed = 680.f;
	SprintSpeed = 1450.f;

	SuitPrimary = FLinearColor(0.02f, 0.05f, 0.25f);
	SuitSecondary = FLinearColor(0.04f, 0.1f, 0.45f);
	SuitEmblem = FLinearColor(0.9f, 0.9f, 0.9f);
	SuitEmblemGlow = 2.f;

	JumpMaxCount = 2;

	UCharacterMovementComponent* Move = GetCharacterMovement();
	Move->JumpZVelocity = 820.f;
	Move->AirControl = 0.55f;

	UseSuit(TEXT("CaptainAmerica"));

	auto AddAbility = [this](const FText& Name, const TCHAR* Glyph, float Cooldown, float Cost)
	{
		FHeroAbility Ability;
		Ability.Name = Name;
		Ability.Glyph = Glyph;
		Ability.Cooldown = Cooldown;
		Ability.EnergyCost = Cost;
		Abilities.Add(Ability);
	};
	AddAbility(NSLOCTEXT("Heroes", "ShieldThrow", "Shield Throw"), TEXT("(*)"), 1.5f, 10.f);
	AddAbility(NSLOCTEXT("Heroes", "ShieldCharge", "Shield Charge"), TEXT("=>"), 4.f, 15.f);
	AddAbility(NSLOCTEXT("Heroes", "ShieldSlam", "Shield Slam"), TEXT("_*_"), 3.f, 20.f);
	AddAbility(NSLOCTEXT("Heroes", "ShieldStorm", "Shield Storm"), TEXT("***"), 1.f, 0.f);
	// Boxing: jab, cross, kick, jumping uppercut.
	SetCombo({ TEXT("Volume1_jab_L"), TEXT("Volume1_jab_cross"), TEXT("attacks_kick3"), TEXT("attacks_Jump_UpperCut01") }, { 9.f, 11.f, 13.f, 22.f });
	AttackPlayRate = 1.8f;
	SetUIArt(TEXT("CaptainAmerica"), { TEXT("ShieldThrow"), TEXT("ShieldCharge"), TEXT("ShieldSlam"), TEXT("ShieldStorm") });
}

void AHero_Agile::BeginPlay()
{
	Super::BeginPlay();

	FActorSpawnParameters Params;
	Params.Owner = this;
	Shield = GetWorld()->SpawnActor<AHeroShield>(AHeroShield::StaticClass(), GetActorTransform(), Params);
	if (Shield)
	{
		Shield->Stow(this);
	}
}

void AHero_Agile::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	// The shield goes with the hero when you switch away.
	if (Shield)
	{
		Shield->Destroy();
		Shield = nullptr;
	}
	Super::EndPlay(EndPlayReason);
}

bool AHero_Agile::PerformAbility(int32 Slot)
{
	UWorld* World = GetWorld();
	const bool bShieldInHand = Shield && Shield->IsHeld();

	if (Slot == 0)
	{
		// Shield throw: bounces between up to three enemies ahead, then returns.
		if (!bShieldInHand)
		{
			return false;
		}
		const FVector Origin = GetActorLocation() + FVector(0.f, 0.f, 40.f) + GetCameraForward() * 60.f;
		TArray<ACombatCharacter*> Targets = HeroCombat::FindEnemies(this, GetActorLocation(), Shield->MaxDistance, GetControlRotation().Vector(), 0.6f);
		Targets.SetNum(FMath::Min(Targets.Num(), 3));
		const FVector Aim = Targets.Num() > 0 ? Targets[0]->GetActorLocation() : GetAimPoint(Shield->MaxDistance);
		Shield->SetActorLocation(Origin);
		Shield->Throw(Aim - Origin, Targets, 20.f * AttackPower);
		return true;
	}

	if (Slot == 1)
	{
		// Shield charge: a shoulder rush that knocks down whoever is in the way.
		FVector Dir = GetMoveDirection();
		if (Dir.IsNearlyZero())
		{
			Dir = GetCameraForward();
		}
		SetActorRotation(Dir.Rotation());
		LaunchCharacter(Dir * 2600.f, true, false);
		ChargeUntil = World->GetTimeSeconds() + 0.45f;
		ChargeVictims.Reset();
		SetInvulnerable(0.3f);
		return true;
	}

	if (Slot == 2)
	{
		// Shield slam: drives the shield into the ground around you.
		if (!bShieldInHand)
		{
			return false;
		}
		const FVector Feet = GetActorLocation() - FVector(0.f, 0.f, GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
		HitArea(Feet, 550.f, 20.f, 600.f, 450.f, 1.f);
		AHeroFX::SpawnShockwave(World, Feet, 550.f, FLinearColor(0.4f, 0.6f, 1.f), 0.4f);
		return true;
	}

	if (Slot == UltimateSlot)
	{
		// Shield storm: the shield rebounds through every enemy around.
		if (!bShieldInHand)
		{
			return false;
		}
		TArray<ACombatCharacter*> Targets = HeroCombat::FindEnemies(this, GetActorLocation(), 1800.f);
		if (Targets.Num() == 0)
		{
			return false;
		}
		Targets.SetNum(FMath::Min(Targets.Num(), 8));
		const FVector Origin = GetActorLocation() + FVector(0.f, 0.f, 40.f);
		Shield->SetActorLocation(Origin);
		Shield->Throw(Targets[0]->GetActorLocation() - Origin, Targets, 35.f * AttackPower);
		return true;
	}

	return false;
}

void AHero_Agile::HandleAbilityPressed()
{
	// Right mouse: raise the shield.
	if (!Shield || !Shield->IsHeld() || IsDead())
	{
		return;
	}
	bBlocking = true;
	BlockStartTime = GetWorld()->GetTimeSeconds();
	ApplySpeed();
}

void AHero_Agile::HandleAbilityReleased()
{
	bBlocking = false;
	ApplySpeed();
}

void AHero_Agile::ApplySpeed()
{
	Super::ApplySpeed();
	if (bBlocking)
	{
		GetCharacterMovement()->MaxWalkSpeed = 250.f;
	}
}

bool AHero_Agile::JustParried() const
{
	return GetWorld()->GetTimeSeconds() - LastParryTime < 0.6f;
}

float AHero_Agile::ModifyIncomingDamage(float Damage, const FCombatHit& Hit, AActor* Source)
{
	if (!bBlocking || !Source || !Shield || !Shield->IsHeld())
	{
		return Damage;
	}
	// Only hits from the front are blocked.
	const FVector ToSource = (Source->GetActorLocation() - GetActorLocation()).GetSafeNormal2D();
	if (FVector::DotProduct(GetActorForwardVector(), ToSource) < 0.2f)
	{
		return Damage;
	}
	const float Now = GetWorld()->GetTimeSeconds();
	if (Now - BlockStartTime < 0.3f)
	{
		// Perfect block: no damage, and the attacker reels.
		LastParryTime = Now;
		TryPerfectDodgeSlowMo();
		if (ACombatCharacter* Attacker = Cast<ACombatCharacter>(Source))
		{
			FCombatHit Counter = MakeHit(15.f, 1.5f);
			Counter.Knockback = ToSource * 600.f;
			Counter.HitStop = 0.1f;
			Attacker->ReceiveHit(Counter, this);
		}
		return 0.f;
	}
	return Damage * 0.2f;
}

void AHero_Agile::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	// Face the camera direction while blocking so the shield points where you look.
	if (bBlocking)
	{
		SetActorRotation(FRotator(0.f, GetControlRotation().Yaw, 0.f));
	}

	if (GetWorld()->GetTimeSeconds() < ChargeUntil)
	{
		for (ACombatCharacter* Enemy : HeroCombat::FindEnemies(this, GetActorLocation(), 180.f))
		{
			if (!ChargeVictims.Contains(Enemy))
			{
				ChargeVictims.Add(Enemy);
				FCombatHit Hit = MakeHit(18.f, 1.f);
				Hit.Knockback = GetVelocity().GetSafeNormal2D() * 1000.f + FVector(0.f, 0.f, 350.f);
				Enemy->ReceiveHit(Hit, this);
			}
		}
		ApplyRadialPush(GetActorLocation(), 180.f, 1200.f, 0.3f);
	}
}

FString AHero_Agile::GetStatusText() const
{
	if (JustParried())
	{
		return TEXT("PERFECT BLOCK!");
	}
	if (bBlocking)
	{
		return TEXT("Blocking");
	}
	if (Shield && !Shield->IsHeld())
	{
		return TEXT("Shield Thrown");
	}
	return Super::GetStatusText();
}
