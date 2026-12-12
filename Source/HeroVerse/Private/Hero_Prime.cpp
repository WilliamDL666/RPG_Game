#include "Hero_Prime.h"

#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "HeroCombat.h"
#include "HeroFX.h"
#include "HeroPlayerController.h"
#include "HeroShield.h"
#include "TimeStop.h"

AHero_Prime::AHero_Prime()
{
	HeroName = NSLOCTEXT("Heroes", "Prime", "Paragon");
	HeroColor = FLinearColor(0.25f, 0.85f, 1.f);
	MaxHealth = 150.f;
	Defense = 10.f;
	UseSuit(TEXT("Paragon"));

	// The four web powers come from the base class; describe them for the menu.
	const TCHAR* WebText[] = {
		TEXT("Yank an enemy or a loose object to you."),
		TEXT("Zip to the enemy ahead and land a flying kick."),
		TEXT("Web up the enemies in front so they can't move."),
		TEXT("Ultimate. Webs burst out in every direction.") };
	for (int32 i = 0; i < 4 && i < Abilities.Num(); ++i)
	{
		Abilities[i].Category = TEXT("WEB");
		Abilities[i].Description = WebText[i];
	}
	Abilities[WebBurst].bUltimate = true;

	auto AddPower = [this](const FText& Name, const TCHAR* Glyph, const TCHAR* Category, const TCHAR* Description, float Cooldown, float Cost)
	{
		FHeroAbility Ability;
		Ability.Name = Name;
		Ability.Glyph = Glyph;
		Ability.Category = Category;
		Ability.Description = Description;
		Ability.Cooldown = Cooldown;
		Ability.EnergyCost = Cost;
		Abilities.Add(Ability);
	};
	AddPower(NSLOCTEXT("Heroes", "TimeStop", "Time Stop"), TEXT("||"), TEXT("TIME"),
		TEXT("Freeze everyone and everything but you for 5 seconds."), 25.f, 50.f);
	AddPower(NSLOCTEXT("Heroes", "TitanForm", "Titan Form"), TEXT("^^"), TEXT("FORM"),
		TEXT("Grow into a giant: huge health, smashes and leaps. V to change back."), 12.f, 0.f);
	AddPower(NSLOCTEXT("Heroes", "MechArmor", "Giant Mech"), TEXT("[M]"), TEXT("FORM"),
		TEXT("Call down a giant mech and pilot it: cannons, missiles, flight. C switches view, V to eject."), 12.f, 0.f);
	AddPower(NSLOCTEXT("Heroes", "EnergyDisc", "Energy Disc"), TEXT("(*)"), TEXT("ENERGY"),
		TEXT("Throw a disc that bounces between up to three enemies and returns."), 2.f, 12.f);
	AddPower(NSLOCTEXT("Heroes", "Shockwave", "Shockwave"), TEXT("_*_"), TEXT("ENERGY"),
		TEXT("Blast everything around you off its feet."), 6.f, 25.f);
	AddPower(NSLOCTEXT("Heroes", "Blink", "Blink"), TEXT("->"), TEXT("TIME"),
		TEXT("Teleport a short way in the direction you move or look."), 3.f, 15.f);
	AddPower(NSLOCTEXT("Heroes", "Repulsor", "Repulsor"), TEXT("=O"), TEXT("ENERGY"),
		TEXT("Fire an energy beam from your palm at the crosshair."), 1.2f, 10.f);

	SetUIArt(TEXT("Paragon"), { TEXT("WebPull"), TEXT("WebDash"), TEXT("WebBind"), TEXT("WebBurst"),
		TEXT("TimeStop"), TEXT("TitanForm"), TEXT("MechArmor"), TEXT("ShieldThrow"), TEXT("Shockwave"), TEXT("Blink"), TEXT("Repulsor") });

	// Out of the box: one of each flavour.
	Loadout = { WebPull, TimeStop, TitanForm, MechArmor };
}

void AHero_Prime::BeginPlay()
{
	Super::BeginPlay();

	FActorSpawnParameters Params;
	Params.Owner = this;
	Disc = GetWorld()->SpawnActor<AHeroShield>(AHeroShield::StaticClass(), GetActorTransform(), Params);
	if (Disc)
	{
		Disc->Stow(this);
		Disc->SetActorHiddenInGame(true);
	}
}

void AHero_Prime::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (Disc)
	{
		Disc->Destroy();
		Disc = nullptr;
	}
	Super::EndPlay(EndPlayReason);
}

void AHero_Prime::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	// The disc is an energy construct: it only exists while it's in the air.
	if (Disc)
	{
		Disc->SetActorHiddenInGame(Disc->IsHeld());
	}
}

void AHero_Prime::PlayTransformIn(int32 FromForm)
{
	Super::PlayTransformIn(FromForm);
	if (FromForm == AHeroPlayerController::FormTitan)
	{
		StartScalePulse(1.6f, 0.45f); // shrinking back down
	}
	else if (FromForm == AHeroPlayerController::FormMech)
	{
		// Ejected: the mech breaks up into light going back where it came from.
		const FVector Here = GetActorLocation();
		for (int32 i = 0; i < 8; ++i)
		{
			const FVector Side(FMath::FRandRange(-400.f, 400.f), FMath::FRandRange(-400.f, 400.f), FMath::FRandRange(0.f, 500.f));
			AHeroFX::SpawnBeam(GetWorld(), Here + Side, Here + Side * 3.f + FVector(0.f, 0.f, 5000.f), FLinearColor(0.35f, 0.85f, 1.f), 22.f, 0.3f + 0.05f * i);
		}
		AHeroFX::SpawnShockwave(GetWorld(), Here, 700.f, FLinearColor(0.35f, 0.85f, 1.f), 0.45f);
		SetInvulnerable(0.8f);
	}
}

FString AHero_Prime::GetStatusText() const
{
	if (const UTimeStop* Stop = GetWorld()->GetSubsystem<UTimeStop>(); Stop && Stop->IsActive())
	{
		return FString::Printf(TEXT("Time stopped  %.1fs"), Stop->GetRemaining());
	}
	return Super::GetStatusText();
}

bool AHero_Prime::PerformAbility(int32 Slot)
{
	UWorld* World = GetWorld();
	AHeroPlayerController* PC = Cast<AHeroPlayerController>(GetController());

	switch (Slot)
	{
	case TimeStop:
		World->GetSubsystem<UTimeStop>()->Start(TimeStopSeconds, this);
		AHeroFX::SpawnShockwave(World, GetActorLocation(), 1500.f, FLinearColor(0.6f, 0.8f, 1.f), 0.5f);
		AddCameraShake(6.f);
		return true;

	case TitanForm:
		return PC && PC->RequestTransform(AHeroPlayerController::FormTitan);

	case MechArmor:
		return PC && PC->RequestTransform(AHeroPlayerController::FormMech);

	case EnergyDisc:
	{
		if (!Disc || !Disc->IsHeld())
		{
			return false;
		}
		const FVector Origin = GetActorLocation() + FVector(0.f, 0.f, 40.f) + GetCameraForward() * 60.f;
		TArray<ACombatCharacter*> Targets = HeroCombat::FindEnemies(this, GetActorLocation(), Disc->MaxDistance, GetControlRotation().Vector(), 0.6f);
		Targets.SetNum(FMath::Min(Targets.Num(), 3));
		const FVector Aim = Targets.Num() > 0 ? Targets[0]->GetActorLocation() : GetAimPoint(Disc->MaxDistance);
		Disc->SetActorLocation(Origin);
		Disc->SetActorHiddenInGame(false);
		Disc->Throw(Aim - Origin, Targets, 18.f * AttackPower);
		return true;
	}

	case Shockwave:
	{
		const FVector Feet = GetActorLocation() - FVector(0.f, 0.f, GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
		HitArea(Feet, 650.f, 22.f, 900.f, 500.f, 0.9f);
		AHeroFX::SpawnShockwave(World, Feet, 650.f, HeroColor, 0.4f);
		AddCameraShake(10.f);
		return true;
	}

	case Blink:
	{
		FVector Dir = GetMoveDirection();
		if (Dir.IsNearlyZero())
		{
			Dir = GetCameraForward(GetCharacterMovement()->IsMovingOnGround());
		}
		const FVector From = GetActorLocation();
		// Sweep so the blink stops at walls instead of ending up inside one.
		SetActorLocation(From + Dir * BlinkDistance + FVector(0.f, 0.f, 20.f), true, nullptr, ETeleportType::TeleportPhysics);
		if (FVector::DistSquared(From, GetActorLocation()) < FMath::Square(150.f))
		{
			return false;
		}
		GetCharacterMovement()->Velocity = Dir * 900.f;
		SetInvulnerable(0.3f);
		AHeroFX::SpawnBeam(World, From, GetActorLocation(), HeroColor, 14.f, 0.25f);
		AHeroFX::SpawnShockwave(World, GetActorLocation(), 180.f, HeroColor, 0.25f);
		return true;
	}

	case Repulsor:
	{
		const FVector Palm = GetMesh()->GetSocketLocation(TEXT("hand_r"));
		const FVector Target = GetAimPoint(5000.f);
		const FVector Dir = (Target - Palm).GetSafeNormal();
		SetActorRotation(FRotator(0.f, Dir.Rotation().Yaw, 0.f));
		AHeroFX::SpawnBeam(World, Palm, Target, HeroColor, 12.f, 0.15f);
		if (ACombatCharacter* Enemy = HeroCombat::TraceEnemy(this, Palm, Target + Dir * 50.f, 60.f))
		{
			FCombatHit Shot = MakeHit(18.f, 0.5f);
			Shot.Knockback = Dir.GetSafeNormal2D() * 700.f + FVector(0.f, 0.f, 200.f);
			Enemy->ReceiveHit(Shot, this);
		}
		ApplyRadialPush(Target, 220.f, 900.f);
		return true;
	}

	default:
		return Super::PerformAbility(Slot);
	}
}
