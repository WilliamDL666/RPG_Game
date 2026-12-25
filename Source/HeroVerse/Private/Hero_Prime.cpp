#include "Hero_Prime.h"
#include "Animation/AnimSequence.h"

#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "HeroCombat.h"
#include "FluidMesh.h"
#include "HeroCombat.h"
#include "HeroFX.h"
#include "EnergyDisc.h"
#include "EnergyFx.h"
#include "PowerEffect.h"
#include "HeroPlayerController.h"
#include "TimeStop.h"

AHero_Prime::AHero_Prime()
{
	HeroName = NSLOCTEXT("Heroes", "Prime", "Paragon");
	HeroColor = FLinearColor(0.25f, 0.85f, 1.f);
	MaxHealth = 150.f;
	Defense = 10.f;
	UseSuit(TEXT("Paragon"));
	UseArmor();
	LoadStrikes();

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
		TEXT("Summon a mech. F board or exit, C cockpit, G transform."), 12.f, 0.f);
	AddPower(NSLOCTEXT("Heroes", "EnergyDisc", "Energy Disc"), TEXT("(*)"), TEXT("ENERGY"),
		TEXT("Throw a disc that bounces between up to three enemies and returns."), 2.f, 12.f);
	AddPower(NSLOCTEXT("Heroes", "Shockwave", "Shockwave"), TEXT("_*_"), TEXT("ENERGY"),
		TEXT("Blast everything around you off its feet."), 6.f, 25.f);
	AddPower(NSLOCTEXT("Heroes", "Blink", "Blink"), TEXT("->"), TEXT("TIME"),
		TEXT("Teleport a short way in the direction you move or look."), 3.f, 15.f);
	AddPower(NSLOCTEXT("Heroes", "Repulsor", "Repulsor"), TEXT("=O"), TEXT("ENERGY"),
		TEXT("Fire an energy beam from your palm at the crosshair."), 1.2f, 10.f);

	AddPower(NSLOCTEXT("Heroes","Telekinesis","Telekinesis"), TEXT("TK"), TEXT("MIND"),
		TEXT("Lift an enemy or prop. Repeat to throw, or left-click to slam. Impacts hit nearby enemies."), .42f, 0.f);
	AddPower(NSLOCTEXT("Heroes","FreeFlight","Free Flight"), TEXT("FLY"), TEXT("MOTION"),
		TEXT("Toggle flight. Space rises, Ctrl descends, Shift boosts."), .4f, 0.f);
	AddPower(NSLOCTEXT("Heroes","GravityWell","Gravity Well"), TEXT("WELL"), TEXT("MIND"),
		TEXT("Pull enemies and loose objects together for three seconds."), 9.f, 28.f);
	AddPower(NSLOCTEXT("Heroes","LightningChain","Lightning Chain"), TEXT("ZAP"), TEXT("ELEMENT"),
		TEXT("Lightning leaps from your hand through up to six enemies."), 5.f, 24.f);
	AddPower(NSLOCTEXT("Heroes","MeteorFall","Meteor Fall"), TEXT("MET"), TEXT("ELEMENT"),
		TEXT("Call eight meteors down where you aim."), 13.f, 45.f);
	AddPower(NSLOCTEXT("Heroes","BladeOrbit","Blade Orbit"), TEXT("BLD"), TEXT("ENERGY"),
		TEXT("Seven blades of light circle you for 7 seconds, cutting whoever comes close."), 12.f, 30.f);
	AddPower(NSLOCTEXT("Heroes","Aegis","Aegis"), TEXT("DOM"), TEXT("ENERGY"),
		TEXT("Nothing can hurt you for 5 seconds, and enemies are thrown off the dome."), 15.f, 30.f);
	AddPower(NSLOCTEXT("Heroes","FrostNova","Frost Nova"), TEXT("ICE"), TEXT("ELEMENT"),
		TEXT("Ice bursts out around you and freezes enemies for 3 seconds."), 9.f, 28.f);
	// The later powers borrow the closest existing casting motion.
	const TCHAR* Keys[] = {TEXT("WebPull"),TEXT("WebDash"),TEXT("WebBind"),TEXT("WebBurst"),
		TEXT("TimeStop"),TEXT("TitanForm"),TEXT("MechArmor"),TEXT("EnergyDisc"),TEXT("Shockwave"),TEXT("Blink"),
		TEXT("Repulsor"),TEXT("Telekinesis"),TEXT("FreeFlight"),TEXT("GravityWell"),
		TEXT("Repulsor"),TEXT("GravityWell"),TEXT("EnergyDisc"),TEXT("Shockwave"),TEXT("Shockwave")};
	static_assert(UE_ARRAY_COUNT(Keys) == PowerCount);
	for (const TCHAR* Key : Keys)
	{
		const FString Path = FString::Printf(TEXT("/Game/Characters/Vanguard/Cast_%s"),Key);
		ConstructorHelpers::FObjectFinder<UAnimSequence> Motion(*Path);
		Casts.Add(Motion.Object);
	}
	// The five newer powers have their own moves, cut out of longer martial arts clips.
	JumpMaxCount = 2;
	CastCuts.Init(FVector3f::ZeroVector, PowerCount);
	const auto Own = [this](int32 Slot, const TCHAR* Clip, float From, float To, float Speed)
	{
		if (UAnimSequence* Anim = HeroCombat::FindMartialAnim(Clip)) { Casts[Slot] = Anim; CastCuts[Slot] = FVector3f(From, To, Speed); }
	};
	Own(LightningChain, TEXT("attacks_punch_chargestyle"), 66.f, 112.f, 1.35f); // both fists thrown forward from a deep stance
	Own(MeteorFall, TEXT("attacks_Jump_UpperCut01"), 2.f, 46.f, 0.95f);         // a fist to the sky
	Own(BladeOrbit, TEXT("attacks_combo1"), 10.f, 56.f, 1.25f);                 // a leaping turn
	Own(FrostNova, TEXT("Inplace_Jump3"), 36.f, 63.f, 0.75f);                   // drops to one knee, fist to the ground
	FlipAnims = { HeroCombat::FindMartialAnim(TEXT("Inplace_Jump4")), HeroCombat::FindMartialAnim(TEXT("Inplace_Jump5")) };
	HeroLandingAnim = HeroCombat::FindMartialAnim(TEXT("Inplace_Jump3"));
	RollAnim = HeroCombat::FindMartialAnim(TEXT("down_roll_front_rise"));
	if (UFluidMesh* Body = Cast<UFluidMesh>(GetMesh())) 
	{
		Body->bPinHips = true;
		for (UAnimSequence* Flip : FlipAnims) { if (Flip) { Body->HipRise.Add(Flip, 0.12f); } }
		if (const UAnimSequence* Axe = HeroCombat::FindMartialAnim(TEXT("Inplace_Jump_atk1"))) { Body->HipRise.Add(Axe, 0.3f); }
	}
	SetUIArt(TEXT("Paragon"), { TEXT("WebPull"), TEXT("WebDash"), TEXT("WebBind"), TEXT("WebBurst"),
		TEXT("TimeStop"), TEXT("TitanForm"), TEXT("MechArmor"), TEXT("ShieldThrow"), TEXT("Shockwave"), TEXT("Blink"), TEXT("Repulsor"),
		TEXT("Telekinesis"), TEXT("FreeFlight"), TEXT("GravityWell"),
		TEXT("LightningChain"), TEXT("MeteorFall"), TEXT("BladeOrbit"), TEXT("Aegis"), TEXT("FrostNova") });

	// Out of the box: one of each flavour.
	Loadout = { WebPull, TimeStop, TitanForm, MechArmor };
}

void AHero_Prime::BeginPlay()
{
	Super::BeginPlay();

	FActorSpawnParameters Params;
	Params.Owner = this;
	Disc = GetWorld()->SpawnActor<AEnergyDisc>(AEnergyDisc::StaticClass(), GetActorTransform(), Params);
	if (Disc) { Disc->Stow(this); }
}

void AHero_Prime::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	EndArcana();
	DropLift(false);
	StopThrown();
	if (Disc)
	{
		Disc->Destroy();
		Disc = nullptr;
	}
	Super::EndPlay(EndPlayReason);
}

void AHero_Prime::Tick(float DeltaSeconds)
{
	if (bInFlight) { AHeroCharacter::Tick(DeltaSeconds); }
	else { Super::Tick(DeltaSeconds); }
	TickPowers(DeltaSeconds);
	AdvanceStrike(DeltaSeconds);
}

void AHero_Prime::PlayTransformIn(int32 FromForm)
{
	if (FromForm != AHeroPlayerController::FormTitan) { Super::PlayTransformIn(FromForm); }
	else
	{
		APowerEffect::Play(EPowerEffect::Growth,this,GetActorLocation()-FVector(0,0,84),.67f,nullptr,FVector::ZeroVector,-1.f);
		StartScalePulse(1.6f, 0.45f); // shrinking back down
	}
}

FString AHero_Prime::GetStatusText() const
{
	if (const UTimeStop* Stop = GetWorld()->GetSubsystem<UTimeStop>(); Stop && Stop->IsActive())
	{
		return FString::Printf(TEXT("Time stopped  %.1fs"), Stop->GetRemaining());
	}
	if (HoldTime>0.f) { return TEXT("Lifted - repeat to throw | LMB to slam"); }
	if (bInFlight) { return bSprinting ? TEXT("Flying - Boost") : TEXT("Free Flight"); }
	return Super::GetStatusText();
}

bool AHero_Prime::PerformAbility(int32 Slot)
{
	if (!ExecutePower(Slot)) { return false; }
	CancelStrike();
	ShowCast(Slot);
	UE_LOG(LogTemp, Log, TEXT("HeroVerse: cast %d %s animation=%s"),Slot,*Abilities[Slot].Name.ToString(),*GetNameSafe(Casts[Slot]));
	return true;
}

bool AHero_Prime::ExecutePower(int32 Slot)
{
	UWorld* World = GetWorld();
	AHeroPlayerController* PC = Cast<AHeroPlayerController>(GetController());

	switch (Slot)
	{
	case Telekinesis:
		return ToggleLift();
	case FreeFlight:
		ToggleFlight();
		return true;
	case GravityWell:
	{
		const FVector Origin = GetActorLocation();
		const FVector Aim = GetControlRotation().Vector();
		auto* Target = FindTargetInFront(2800.f,.84f);
		WellCenter = Target ? Target->GetActorLocation() : Origin + Aim*1080.f;
		FHitResult Block;
		if (World->LineTraceSingleByChannel(Block,Origin,WellCenter,ECC_Visibility,
			FCollisionQueryParams(SCENE_QUERY_STAT(WellAim),false,this)))
		{
			WellCenter = Block.ImpactPoint + Block.ImpactNormal * 110.f;
		}
		WellCenter.Z += 85.f;
		WellRemaining=3.f;
		WellTick=0.f;
		WellAura=APowerEffect::Play(EPowerEffect::Gravity,this,WellCenter,3.f);
		AHeroFX::Sound(World,WellCenter,EHeroCue::Well);
		AddCameraShake(5.f);
		return true;
	}
	case TimeStop:
		DropLift(false);
		World->GetSubsystem<UTimeStop>()->Start(TimeStopSeconds, this);
		APowerEffect::Play(EPowerEffect::Clock,this,GetActorLocation(),1.74f);
		AddCameraShake(6.f);
		return true;

	case TitanForm:
		return PC && PC->RequestTransform(AHeroPlayerController::FormTitan);

	case MechArmor:
		return PC && PC->SummonMech();

	case EnergyDisc:
	case Shockwave:
	case Repulsor:
	case LightningChain:
	case MeteorFall:
	case FrostNova:
	{
		if (Slot==EnergyDisc && (!Disc || !Disc->IsHeld())) { return false; }
		SetActorRotation(FRotator(0,GetControlRotation().Yaw,0));
		// Match the authored reach or ground-contact frame.
		FTimerHandle Release;
		World->GetTimerManager().SetTimer(Release,FTimerDelegate::CreateUObject(this,&AHero_Prime::ReleaseCast,Slot),.19f,false);
		return true;
	}

	case BladeOrbit:
		StartBlades();
		return true;

	case Aegis:
		StartAegis();
		return true;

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
		AEnergyFx::Blink(this,From,GetActorLocation());
		return true;
	}

	default:
		return Super::PerformAbility(Slot);
	}
}

void AHero_Prime::ReleaseCast(int32 Slot)
{
	if (IsDead() || !IsActorTickEnabled() || !IsPlayerControlled()) { return; }
	UWorld* World=GetWorld();
	switch (Slot)
	{
	case EnergyDisc:
	{
		if (!Disc || !Disc->IsHeld())
		{
			return;
		}
		const FVector Origin = GetMesh()->GetSocketLocation(TEXT("hand_r"));
		TArray<ACombatCharacter*> Targets = HeroCombat::FindEnemies(this, GetActorLocation(), Disc->MaxDistance, GetControlRotation().Vector(), 0.6f);
		Targets.SetNum(FMath::Min(Targets.Num(), 3));
		const FVector Aim = Targets.Num() > 0 ? Targets[0]->GetActorLocation() : GetAimPoint(Disc->MaxDistance);
		Disc->Throw(Aim - Origin, Targets, 18.f * AttackPower);
		break;
	}

	case LightningChain: CastChain(); break;
	case MeteorFall: CastMeteors(); break;
	case FrostNova: CastFrost(); break;

	case Shockwave:
	{
		const FVector Feet = GetActorLocation() - FVector(0.f, 0.f, GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
		HitArea(Feet, 650.f, 22.f, 900.f, 500.f, 0.9f);
		AEnergyFx::Quake(this,Feet,1.f);
		AddCameraShake(10.f);
		break;
	}

	case Repulsor:
	{
		const FVector Palm = GetMesh()->GetSocketLocation(TEXT("hand_r"));
		const FVector Target = GetAimPoint(5000.f);
		const FVector Dir = (Target - Palm).GetSafeNormal();
		SetActorRotation(FRotator(0.f, Dir.Rotation().Yaw, 0.f));
		FHitResult Seen;
		GetAimPoint(5000.f,&Seen);
		FVector Contact=Target, Facing=Seen.bBlockingHit ? FVector(Seen.ImpactNormal) : -Dir;
		USceneComponent* Struck=Seen.bBlockingHit && Seen.GetComponent() && Seen.GetComponent()->Mobility==EComponentMobility::Movable ? Seen.GetComponent() : nullptr;
		bool bHit=FVector::DistSquared(Palm,Target)<FMath::Square(4820.f);
		if (ACombatCharacter* Enemy = HeroCombat::TraceEnemy(this, Palm, Target + Dir * 50.f, 60.f))
		{
			FCombatHit Shot = MakeHit(18.f, 0.5f);
			Shot.Knockback = Dir.GetSafeNormal2D() * 700.f + FVector(0.f, 0.f, 200.f);
			Enemy->ReceiveHit(Shot, this);
			// On the chest plate, not in the middle of the body.
			Contact=Enemy->GetActorLocation()+FVector(0,0,30)-Dir*19.;
			Facing=(FVector(0,0,.12)-Dir).GetSafeNormal();
			Struck=Enemy->GetMesh();
			bHit=true;
		}
		AEnergyFx::Beam(this,Contact,Facing,Struck,bHit);
		// The shot pushes back.
		if (!bInFlight) { Recoil=.46f; }
		GetCharacterMovement()->Velocity-=Dir.GetSafeNormal2D()*(GetCharacterMovement()->IsMovingOnGround() ? 300. : 520.);
		AddCameraShake(6.f);
		ZoomPulse=1.f;
		ZoomPeak=7.f;
		ApplyRadialPush(Target, 220.f, 900.f);
		break;
	}

	}
}
