#include "HeroPlayerController.h"

#include "CityInfo.h"
#include "UnrealClient.h"
#include "EnhancedInputComponent.h"
#include "EngineUtils.h"
#include "EnhancedInputSubsystems.h"
#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Hero_Prime.h"
#include "CityClock.h"
#include "Containers/Ticker.h"
#include "DynamicRHI.h"
#include "EnemyCharacter.h"
#include "Engine/StaticMeshActor.h"
#include "Components/StaticMeshComponent.h"
#include "HeroVisuals.h"
#include "HeroHUD.h"
#include "CivilianCharacter.h"
#include "HeroSave.h"
#include "HeroSuits.h"
#include "MissionDirector.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/ConfigCacheIni.h"
#include "HeroLocale.h"
#include "GameFramework/SpringArmComponent.h"
#include "Components/CapsuleComponent.h"
#include "Hero_Brute.h"
#include "Hero_Flyer.h"
#include "Hero_Swinger.h"
#include "GameFramework/PlayerStart.h"
#include "InputAction.h"
#include "InputMappingContext.h"
#include "InputModifiers.h"

AHeroPlayerController::AHeroPlayerController()
{
	Roster = {
		AHero_Prime::StaticClass(),
		AHero_Flyer::StaticClass(),
		AHero_Brute::StaticClass(),
	};
}

void AHeroPlayerController::BeginPlay()
{
	Super::BeginPlay();

	HeroStates.SetNum(Roster.Num());
	for (int32 i = 0; i < Roster.Num(); ++i)
	{
		if (Roster[i])
		{
			const AHeroCharacter* CDO = Roster[i]->GetDefaultObject<AHeroCharacter>();
			HeroStates[i].Health = CDO->MaxHealth;
			// Rage starts empty; energy starts full.
			HeroStates[i].Energy = CDO->EnergyRegenPerSecond > 0.f ? CDO->MaxEnergy : 0.f;
		}
	}

	LoadProgress();

	int32 StartHero = 0;
	if (FParse::Value(FCommandLine::Get(), TEXT("StartHero="), StartHero))
	{
		PendingStartHero = StartHero - 1;
	}
	LoadLoadout();

	bTestClock = FParse::Param(FCommandLine::Get(), TEXT("HvTestClock"));
	// Only the isolated game process started by run.ps1 uses deterministic capture.
	if (bTestClock && FParse::Param(FCommandLine::Get(),TEXT("HvCapture24")) && !GIsEditor)
	{
		FApp::SetFixedDeltaTime(1.0/24.0);
		FApp::SetUseFixedTimeStep(true);
	}
	FString Script;
	if (FParse::Value(FCommandLine::Get(), TEXT("HvScript="), Script))
	{
		TArray<FString> Steps;
		Script.ParseIntoArray(Steps, TEXT("|"));
		for (const FString& Step : Steps)
		{
			FString When, Command;
			if (Step.Split(TEXT("="), &When, &Command))
			{
				DebugScript.Emplace(FCString::Atof(*When), Command);
			}
		}
	}

	CreateInputAssets();
	if (ULocalPlayer* LocalPlayer = GetLocalPlayer())
	{
		if (UEnhancedInputLocalPlayerSubsystem* Subsystem = LocalPlayer->GetSubsystem<UEnhancedInputLocalPlayerSubsystem>())
		{
			Subsystem->AddMappingContext(MappingContext, 0);
		}
	}
}

void AHeroPlayerController::OnPossess(APawn* InPawn)
{
	Super::OnPossess(InPawn);

	if (InPawn)
	{
		const int32 Found = Roster.IndexOfByKey(InPawn->GetClass());
		if (Found != INDEX_NONE)
		{
			CurrentHeroIndex = Found;
			if (Found == FormBase)
			{
				LoadLoadout();
				CastChecked<AHeroCharacter>(InPawn)->SetLoadout(Loadout);
			}
			CastChecked<AHeroCharacter>(InPawn)->WearSuit(SuitIndex, false);
		}
	}
}

AHeroCharacter* AHeroPlayerController::GetHero() const
{
	return Cast<AHeroCharacter>(GetPawn());
}

void AHeroPlayerController::SwitchToHero(int32 Index)
{
	DoSwitch(Index, false);
}

const AHeroCharacter* AHeroPlayerController::GetBaseHeroDefaults() const
{
	return Roster.IsValidIndex(FormBase) && Roster[FormBase] ? Roster[FormBase]->GetDefaultObject<AHeroCharacter>() : nullptr;
}

bool AHeroPlayerController::RequestTransform(int32 Form)
{
	const AHeroCharacter* Hero = GetHero();
	if (InTransfer() || Form == FormMech || CurrentHeroIndex == FormMech || !Hero || Hero->IsDead() || Form == CurrentHeroIndex || !Roster.IsValidIndex(Form) || PendingForm != INDEX_NONE)
	{
		return false;
	}
	PendingForm = Form;
	TransferAt = GetWorld()->GetTimeSeconds() + (Form==FormTitan ? .37f : 0.f);
	return true;
}

void AHeroPlayerController::RevertForm()
{
	if (CurrentHeroIndex == FormMech) { HvBoard(); return; }
	if (CurrentHeroIndex != FormBase && GetWorld()->GetTimeSeconds() - LastSwitchTime > 1.f)
	{
		RequestTransform(FormBase);
	}
}

void AHeroPlayerController::OnHeroDowned(AHeroCharacter* Hero)
{
	PendingForm=INDEX_NONE;
	if (Hero == Machine.Get() && Pilot.IsValid())
	{
		EndRide(true);
		return;
	}
	if (CurrentHeroIndex != FormBase)
	{
		DoSwitch(FormBase, true);
	}
	Respawn();
}

void AHeroPlayerController::Respawn()
{
	PendingForm=INDEX_NONE;
	if (auto* Prime=Cast<AHero_Prime>(GetPawn())) { Prime->ReleasePowers(); }
	for (int32 i = 0; i < Roster.Num(); ++i)
	{
		HeroStates[i].Health = Roster[i]->GetDefaultObject<AHeroCharacter>()->MaxHealth;
	}
	FVector Start(0.f, 0.f, 200.f);
	for (TActorIterator<APlayerStart> It(GetWorld()); It; ++It)
	{
		Start = It->GetActorLocation();
		break;
	}
	if (AHeroCharacter* Hero = GetHero())
	{
		Hero->TeleportTo(Start, FRotator::ZeroRotator);
		Hero->GetCharacterMovement()->StopMovementImmediately();
		Hero->Health = Hero->MaxHealth;
		Hero->SetInvulnerable(2.f);
	}
	LastSwitchTime = GetWorld()->GetTimeSeconds();
}

void AHeroPlayerController::DoSwitch(int32 Index, bool bForced)
{
	if (Index == FormMech) { SummonMech(); return; }
	if (InTransfer() || CurrentHeroIndex == FormMech || !Roster.IsValidIndex(Index) || !Roster[Index] || Index == CurrentHeroIndex)
	{
		return;
	}

	UWorld* World = GetWorld();
	const float Now = World->GetTimeSeconds();
	AHeroCharacter* OldHero = GetHero();
	if (!OldHero || (!bForced && (Now - LastSwitchTime < SwitchCooldown || OldHero->IsDead())))
	{
		return;
	}

	if (HeroStates.IsValidIndex(CurrentHeroIndex) && !OldHero->IsDead())
	{
		HeroStates[CurrentHeroIndex] = OldHero->SaveState();
	}

	// Step off walls before spawning, and never hand a walker the flyer's top speed.
	// Forms differ a lot in height (the mech is four times the hero): keep the feet where they were.
	const float OldHalfHeight = OldHero->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	const UCapsuleComponent* NewCapsule = Roster[Index]->GetDefaultObject<AHeroCharacter>()->GetCapsuleComponent();
	const float NewHalfHeight = NewCapsule->GetUnscaledCapsuleHalfHeight() * NewCapsule->GetRelativeScale3D().Z;
	const FVector NewHeroLocation = OldHero->GetActorLocation() + OldHero->GetSwitchSafetyOffset() + FVector(0.f, 0.f, NewHalfHeight - OldHalfHeight + 5.f);
	const FTransform SpawnTransform(FRotator(0.f, OldHero->GetActorRotation().Yaw, 0.f), NewHeroLocation);
	const FVector Velocity = OldHero->GetVelocity().GetClampedToMaxSize(MaxInheritedSpeed);
	const bool bWasAirborne = !OldHero->GetCharacterMovement()->IsMovingOnGround();
	const FRotator SavedControlRotation = GetControlRotation();
	const float HealthFraction = FMath::Max(0.f, OldHero->Health / OldHero->MaxHealth);
	const int32 OldIndex = CurrentHeroIndex;

	// Get the old hero out of the way so the new one can spawn in the exact same spot.
	OldHero->SetActorEnableCollision(false);

	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
	AHeroCharacter* NewHero = World->SpawnActor<AHeroCharacter>(Roster[Index], SpawnTransform, Params);
	if (!NewHero)
	{
		OldHero->SetActorEnableCollision(true);
		return;
	}

	Possess(NewHero);
	// Possess snaps the camera to the pawn's facing; keep where the player was looking.
	SetControlRotation(SavedControlRotation);
	OldHero->Destroy();

	CurrentHeroIndex = Index;
	LastSwitchTime = Now;
	// Same person in a different shape: health carries over as a fraction.
	HeroStates[Index].Health = HealthFraction * NewHero->MaxHealth;
	NewHero->OnSwitchedIn(HeroStates[Index], Velocity, bWasAirborne);
	if (Index == FormBase)
	{
		NewHero->SetLoadout(Loadout);
	}
	NewHero->PlayTransformIn(OldIndex);
}

// ---------------------------------------------------------------------------
// Power loadout

void AHeroPlayerController::LoadLoadout()
{
	if (bLoadoutLoaded)
	{
		return;
	}
	bLoadoutLoaded = true;
	const AHeroCharacter* Base = GetBaseHeroDefaults();
	Loadout = Base ? Base->Loadout : TArray<int32>();
	Loadout.SetNum(4);

	FString Saved;
	TArray<FString> Parts;
	if (FParse::Value(FCommandLine::Get(), TEXT("Loadout="), Saved, false) || GConfig->GetString(TEXT("HeroVerse"), TEXT("Loadout"), Saved, GGameUserSettingsIni))
	{
		Saved.ParseIntoArray(Parts, TEXT(","));
	}
	if (!FParse::Value(FCommandLine::Get(), TEXT("Suit="), SuitIndex))
	{
		GConfig->GetInt(TEXT("HeroVerse"), TEXT("Suit"), SuitIndex, GGameUserSettingsIni);
	}
	SuitIndex = FMath::Clamp(SuitIndex, 0, HeroSuits::All().Num() - 1);
	for (int32 i = 0; i < 4 && i < Parts.Num() && Base; ++i)
	{
		const int32 Index = FCString::Atoi(*Parts[i]);
		if (Base->Abilities.IsValidIndex(Index))
		{
			Loadout[i] = Index;
		}
	}
}

void AHeroPlayerController::AssignPower(int32 Slot, int32 AbilityIndex)
{
	const AHeroCharacter* Base = GetBaseHeroDefaults();
	if (!Loadout.IsValidIndex(Slot) || !Base || !Base->Abilities.IsValidIndex(AbilityIndex))
	{
		return;
	}
	const int32 Other = Loadout.IndexOfByKey(AbilityIndex);
	if (Other != INDEX_NONE)
	{
		Loadout[Other] = Loadout[Slot];
	}
	Loadout[Slot] = AbilityIndex;
	MenuSelection = INDEX_NONE;

	if (!bTestClock)
	{
		GConfig->SetString(TEXT("HeroVerse"), TEXT("Loadout"),
			*FString::JoinBy(Loadout, TEXT(","), [](int32 Index) { return FString::FromInt(Index); }), GGameUserSettingsIni);
		GConfig->Flush(false, GGameUserSettingsIni);
	}

	if (AHeroCharacter* Hero = GetHero(); Hero && CurrentHeroIndex == FormBase)
	{
		Hero->SetLoadout(Loadout);
	}
}

namespace
{
	const TCHAR* const SaveSlot = TEXT("HeroVerse");
	/** Total XP needed to hold a rank. */
	int32 RankXP(int32 Rank) { return 60 * (Rank - 1) * Rank; }
}

void AHeroPlayerController::LoadProgress()
{
	// Test runs start clean and leave the player's save alone, unless they are testing the save itself.
	bKeepSave = !FParse::Param(FCommandLine::Get(), TEXT("HvTestClock")) || FParse::Param(FCommandLine::Get(), TEXT("TestSave"));
	const FString Slot = FParse::Param(FCommandLine::Get(), TEXT("TestSave")) ? FString(TEXT("HeroVerseTest")) : FString(SaveSlot);
	Save = bKeepSave ? Cast<UHeroSave>(UGameplayStatics::LoadGameFromSlot(Slot, 0)) : nullptr;
	if (!Save)
	{
		Save = NewObject<UHeroSave>(this);
		return;
	}
	PowersUsedMask = Save->PowersUsedMask;
	DistanceTravelled = Save->Distance;
	bReachedTower = Save->bReachedTower;
	if (ACityClock* Clock = ACityClock::Get(GetWorld()); Clock && Save->Hour >= 0.f) { Clock->SetHour(Save->Hour); }
	APawn* Hero = GetPawn();
	if (Hero && Save->Map == GetWorld()->GetMapName() && !Save->Location.IsNearlyZero())
	{
		// Back to where the last session ended, if there is still room to stand.
		Hero->TeleportTo(Save->Location + FVector(0.f, 0.f, 30.f), FRotator(0.f, Save->Yaw, 0.f));
		SetControlRotation(FRotator(-5.f, Save->Yaw, 0.f));
	}
	if (AHeroCharacter* Wearer = GetHero()) { Wearer->WearSuit(SuitIndex, false); }
	UE_LOG(LogTemp, Log, TEXT("HeroVerse: progress loaded, rank %d, %d XP, %d missions"), GetRank(), Save->XP, Save->MissionsDone);
}

void AHeroPlayerController::SaveProgress()
{
	if (!Save || !bKeepSave) { return; }
	Save->PowersUsedMask = PowersUsedMask;
	Save->Distance = DistanceTravelled;
	Save->bReachedTower = bReachedTower;
	if (const ACityClock* Clock = ACityClock::Get(GetWorld())) { Save->Hour = Clock->GetHour(); }
	if (bHasSafeGround)
	{
		Save->Map = GetWorld()->GetMapName();
		Save->Location = LastSafeGround;
		Save->Yaw = GetControlRotation().Yaw;
	}
	const bool bTest = FParse::Param(FCommandLine::Get(), TEXT("TestSave"));
	const bool bSaved = UGameplayStatics::SaveGameToSlot(Save, bTest ? FString(TEXT("HeroVerseTest")) : FString(SaveSlot), 0);
	UE_LOG(LogTemp, Log, TEXT("HeroVerse: progress %s, %d XP"), bSaved ? TEXT("saved") : TEXT("could not be saved"), Save->XP);
}

void AHeroPlayerController::EndPlay(const EEndPlayReason::Type Reason)
{
	SaveProgress();
	Super::EndPlay(Reason);
}

int32 AHeroPlayerController::GetRank() const
{
	int32 Rank = 1;
	while (Save && Rank < 25 && Save->XP >= RankXP(Rank + 1)) { ++Rank; }
	return Rank;
}

float AHeroPlayerController::GetRankProgress() const
{
	const int32 Rank = GetRank();
	return Save && Rank < 25 ? float(Save->XP - RankXP(Rank)) / (RankXP(Rank + 1) - RankXP(Rank)) : 1.f;
}

void AHeroPlayerController::AddXP(int32 Amount)
{
	if (!Save) { return; }
	const int32 Before = GetRank();
	Save->XP += Amount;
	if (GetRank() > Before)
	{
		if (AHeroCharacter* Hero = GetHero())
		{
			Hero->WearSuit(SuitIndex, true); // picks up the new attack bonus, and shows off
			Hero->Health = Hero->MaxHealth;
		}
	}
}

void AHeroPlayerController::MissionDone(int32 Pay)
{
	if (Save) { ++Save->MissionsDone; }
	if (AHeroCharacter* Hero = GetHero())
	{
		Hero->Health = Hero->MaxHealth;
		Hero->UltimateCharge = 100.f;
	}
	AddXP(Pay);
	SaveProgress();
}

void AHeroPlayerController::RobotsDestroyed(int32 Count)
{
	if (Save) { Save->RobotsDown += Count; }
	AddXP(Count * 8);
}

void AHeroPlayerController::HvMission(int32 Kind)
{
	if (AMissionDirector* Director = AMissionDirector::Get(GetWorld())) { Director->Force(static_cast<EMissionKind>(FMath::Clamp(Kind, 0, 3))); }
}

void AHeroPlayerController::ChooseSuit(int32 Index)
{
	if (InTransfer()) { return; }
	const int32 Count = HeroSuits::All().Num();
	Index = Index < 0 ? (SuitIndex + 1) % Count : FMath::Min(Index, Count - 1);
	if (Index == SuitIndex) { return; }
	SuitIndex = Index;
	if (!bTestClock)
	{
		GConfig->SetInt(TEXT("HeroVerse"), TEXT("Suit"), SuitIndex, GGameUserSettingsIni);
		GConfig->Flush(false, GGameUserSettingsIni);
	}
	if (AHeroCharacter* Hero = GetHero()) { Hero->WearSuit(SuitIndex, true); }
}

void AHeroPlayerController::TogglePowerMenu()
{
	if (InTransfer()) { return; }
	bMenuOpen = !bMenuOpen;
	MenuSelection = INDEX_NONE;
	// The world crawls while you choose.
	UGameplayStatics::SetGlobalTimeDilation(this, bMenuOpen ? 0.05f : 1.f);
	bShowMouseCursor = bMenuOpen;
	if (bMenuOpen)
	{
		FInputModeGameAndUI Mode;
		Mode.SetHideCursorDuringCapture(false);
		Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
		SetInputMode(Mode);
	}
	else
	{
		SetInputMode(FInputModeGameOnly());
	}
}

void AHeroPlayerController::OnLanguage()
{
	HeroLocale::Toggle();
}

void AHeroPlayerController::OnTimeSkip()
{
	if (ACityClock* Clock = ACityClock::Get(GetWorld())) { Clock->SkipAhead(); }
}

void AHeroPlayerController::HvTime(float Hour)
{
	if (Hour < 0.f) { OnTimeSkip(); }
	else if (ACityClock* Clock = ACityClock::Get(GetWorld())) { Clock->SetHour(Hour); }
}

void AHeroPlayerController::HvPerf(const FString& Label, int32 Frames)
{
	TSharedRef<TArray<double>> Times = MakeShared<TArray<double>>();
	TSharedRef<double> Last = MakeShared<double>(FPlatformTime::Seconds());
	TSharedRef<double> Gpu = MakeShared<double>(0.0);
	FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Label, Frames, Times, Last, Gpu](float)
	{
		const double Now = FPlatformTime::Seconds();
		Times->Add((Now - *Last) * 1000.0);
		*Last = Now;
		*Gpu += FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles());
		if (Times->Num() < Frames) { return true; }
		double Sum = 0.0;
		for (const double T : *Times) { Sum += T; }
		Times->Sort();
		UE_LOG(LogTemp, Log, TEXT("HeroVerse: perf %s: %.1f ms avg (%.0f fps), slowest 5%% %.1f ms, worst %.1f ms, GPU %.1f ms, %d frames"), *Label,
			Sum / Frames, 1000.0 * Frames / Sum, (*Times)[Frames * 95 / 100], Times->Last(), *Gpu / Frames, Frames);
		return false;
	}));
}

void AHeroPlayerController::OnViewToggle()
{
	if (AHeroCharacter* Hero = GetHero(); Hero && !InTransfer() && !bMenuOpen)
	{
		EndDetailView();
		Hero->HandleViewToggle();
	}
}

void AHeroPlayerController::HvGoto(const FString& Tag, int32 Index, float Distance)
{
	TArray<AActor*> Found;
	for (TActorIterator<AActor> It(GetWorld()); It; ++It)
	{
		if (It->ActorHasTag(FName(*Tag)))
		{
			Found.Add(*It);
		}
	}
	if (!Found.IsValidIndex(Index))
	{
		UE_LOG(LogTemp, Warning, TEXT("HeroVerse: HvGoto found %d actors tagged %s"), Found.Num(), *Tag);
		return;
	}
	// Screens face their actor X axis; stand out in front of it at eye level and look back.
	const AActor* Target = Found[Index];
	FVector Facing = Target->GetActorForwardVector().GetSafeNormal2D();
	if (Facing.IsNearlyZero())
	{
		Facing = FVector::ForwardVector;
	}
	const FVector Spot = Target->GetActorLocation() + Facing * Distance;
	const FVector Look = Target->GetActorLocation() - Spot;
	HvTp(Spot.X, Spot.Y, FMath::Max(Spot.Z - 150.f, 120.f), Look.Rotation().Yaw, FMath::Clamp(Look.Rotation().Pitch, -30.f, 30.f));
	UE_LOG(LogTemp, Log, TEXT("HeroVerse: HvGoto %s %d of %d at %s"), *Tag, Index, Found.Num(), *Target->GetActorLocation().ToString());
}

void AHeroPlayerController::HvTp(float X, float Y, float Z, float Yaw, float Pitch)
{
	if (APawn* Mine = GetPawn())
	{
		Mine->TeleportTo(FVector(X, Y, Z), FRotator(0.f, Yaw, 0.f));
		if (ACharacter* Body = Cast<ACharacter>(Mine))
		{
			// Hang in place so the shot is taken from where it was asked for.
			Body->GetCharacterMovement()->StopMovementImmediately();
			Body->GetCharacterMovement()->SetMovementMode(Z > 2000.f ? MOVE_Flying : MOVE_Falling);
		}
	}
	SetControlRotation(FRotator(Pitch, Yaw, 0.f));
}

void AHeroPlayerController::HvArm(float Length)
{
	if (AHeroCharacter* Hero = GetHero())
	{
		Hero->GetCameraBoom()->TargetArmLength = Length;
	}
}

void AHeroPlayerController::HvAct(const FString& What)
{
	AHeroCharacter* Hero = GetHero();
	if (!Hero)
	{
		return;
	}
	if (What == TEXT("attack")) { Hero->HandleAttack(); }
	else if (What == TEXT("dive")) { Hero->HandleDive(true); }
	else if (What == TEXT("zip")) { Hero->HandleZip(); }
	else if (What == TEXT("move")) { Hero->HandleAbilityPressed(); }
	else if (What == TEXT("jump")) { Hero->HandleJumpPressed(); }
	else if (What == TEXT("charge")) { Hero->UltimateCharge = 100.f; }
	else if (What == TEXT("swing")) { Hero->HandleAbilityPressed(); }
	else if (What == TEXT("unswing")) { Hero->HandleAbilityReleased(); }
	else if (What == TEXT("wall"))
	{
		if (AHero_Swinger* Swinger = Cast<AHero_Swinger>(Hero)) { Swinger->DebugClimbAhead(); }
	}
	else if (What == TEXT("climb")) { Hero->HandleMove(FVector2D(0.f, 1.f)); }
	else if (bTestClock && What == TEXT("run")) { bTestRun = !bTestRun; Hero->HandleSprint(bTestRun); }
	else if (bTestClock && What == TEXT("goal"))
	{
		// Straight to whatever the mission is pointing at.
		FVector Goal;
		const AMissionDirector* Director = AMissionDirector::Get(GetWorld());
		if (Director && Director->GetWaypoint(Goal))
		{
			const FVector From = (Hero->GetActorLocation() - Goal).GetSafeNormal2D();
			Hero->SetActorLocation(FVector(Goal.X, Goal.Y, FMath::Max(Goal.Z, 0.f) + 110.f) + From * 150.f, false, nullptr, ETeleportType::TeleportPhysics);
			SetControlRotation(FRotator(-6.f, (-From).Rotation().Yaw, 0.f));
		}
	}
	else if (bTestClock && What == TEXT("kill"))
	{
		// Everything hostile within 15 m drops dead, pushed away from the hero.
		for (TActorIterator<ACombatCharacter> It(GetWorld()); It; ++It)
		{
			if (*It == Hero || It->IsA<ACivilianCharacter>()) { continue; }
			const FVector Away = It->GetActorLocation() - Hero->GetActorLocation();
			if (Away.Size() < 1500.f)
			{
				FCombatHit Hit;
				Hit.Damage = 9999.f;
				Hit.Knockback = Away.GetSafeNormal2D() * 300.f;
				It->ReceiveHit(Hit, Hero);
			}
		}
	}
	else if (bTestClock && What==TEXT("rush")) { Hero->HandleSprint(true); Hero->HandleAttack(); Hero->HandleSprint(false); }
	else if (bTestClock && (What==TEXT("spar") || What==TEXT("partner") || What==TEXT("receiver")))
	{
		const FVector F=FRotator(0,GetControlRotation().Yaw,0).Vector();
		const float Dist=What==TEXT("spar")?226.f:What==TEXT("partner")?625.f:1400.f;
		if (auto* Bot=AEnemyCharacter::Spawn(GetWorld(),EEnemyKind::Soldier,Hero->GetActorLocation()+F*Dist+FVector(0,0,10)))
		{
			Bot->SetActorRotation((-F).Rotation());
			Bot->Bind(4.f);
		}
	}
	else if (bTestClock && What==TEXT("release")) { Hero->HandleJumpReleased(); }
	else if (bTestClock && What==TEXT("descend")) { Hero->HandleDescend(true); }
	else if (bTestClock && What==TEXT("bump"))
	{
		FCombatHit Hit;
		Hit.Damage=8.f;
		Hit.Knockback=FVector(-60,110,210);
		Hero->ReceiveHit(Hit,nullptr);
	}
	else if (bTestClock && What==TEXT("targets"))
	{
		const FVector F=FRotator(0,GetControlRotation().Yaw,0).Vector();
		for(int32 N=-1;N<=1;N++)
		{
			const FVector Place=Hero->GetActorLocation()+F*(1210.+N*170.)+(FVector::UpVector^F)*N*333.+FVector(0,0,40);
			if (auto* Bot=GetWorld()->SpawnActor<AEnemyCharacter>(Place,(-F).Rotation()))
			{
				Bot->Bind(1.4f);
			}
		}
	}
	else if (bTestClock && What==TEXT("crate"))
	{
		const FVector At=Hero->GetActorLocation()+FRotator(0,GetControlRotation().Yaw,0).Vector()*780.f;
		if (auto* Crate=GetWorld()->SpawnActor<AStaticMeshActor>(At,FRotator::ZeroRotator))
		{
			auto* Body=Crate->GetStaticMeshComponent();
			Body->SetMobility(EComponentMobility::Movable);
			Body->SetStaticMesh(LoadObject<UStaticMesh>(nullptr,TEXT("/Engine/BasicShapes/Cube.Cube")));
			Body->SetCollisionProfileName(TEXT("PhysicsActor"));
			Body->SetSimulatePhysics(true);
		}
	}
}

void AHeroPlayerController::HvPower(int32 Slot)
{
	ActivateAbility(Slot);
}

void AHeroPlayerController::HvShot(const FString& ShotName)
{
	if (!bTestClock || ShotName.IsEmpty()) { return; }
	for (const TCHAR Ch : ShotName)
	{
		if (!FChar::IsAlnum(Ch) && Ch != TEXT('_') && Ch != TEXT('-')) { return; }
	}
	const FString Path = FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() / TEXT("Shots") / (ShotName + TEXT(".png")));
	FScreenshotRequest::RequestScreenshot(Path, false, false);
	UE_LOG(LogTemp, Log, TEXT("HeroVerse: frame %.2f %s %s flying=%d hp=%.1f"), TestTime, *ShotName,
		*GetNameSafe(GetPawn()),GetHero() && GetHero()->GetCharacterMovement()->IsFlying(),GetHero() ? GetHero()->Health : 0.f);
}

void AHeroPlayerController::RunDebugScript()
{
	const float Now = bTestClock ? TestTime : GetWorld()->GetRealTimeSeconds();
	while (DebugScript.Num() > 0 && Now >= DebugScript[0].Key)
	{
		const FString Command = DebugScript[0].Value;
		DebugScript.RemoveAt(0);
		UE_LOG(LogTemp, Log, TEXT("HeroVerse: script %s"), *Command);
		ConsoleCommand(Command);
		if (Command.StartsWith(TEXT("HvShot "))) { break; }
	}
}

void AHeroPlayerController::ActivateAbility(int32 Slot)
{
	if (InTransfer() || PendingForm!=INDEX_NONE) { return; }
	AHeroCharacter* Hero = GetHero();
	if (bMenuOpen)
	{
		// In the menu the keys bind instead of fire: the picked power, or the one under the cursor.
		int32 Card = INDEX_NONE, HoverSlot = INDEX_NONE;
		if (const AHeroHUD* HUD = Cast<AHeroHUD>(GetHUD()))
		{
			HUD->GetMenuHover(Card, HoverSlot);
		}
		AssignPower(Slot, MenuSelection != INDEX_NONE ? MenuSelection : Card);
		return;
	}
	if (Hero)
	{
		const int32 Index = Hero->GetLoadoutAbility(Slot);
		if (Hero->TryActivateAbility(Slot) && Index != INDEX_NONE)
		{
			PowersUsedMask |= 1ull << FMath::Min(63, CurrentHeroIndex * 16 + Index);
		}
	}
}

void AHeroPlayerController::PlayerTick(float DeltaTime)
{
	Super::PlayerTick(DeltaTime);

	const float Now = GetWorld()->GetTimeSeconds();
	if (AHeroCharacter* Hero = GetHero(); Hero && !Hero->IsDead() && Now - Hero->GetLastDamageTime() > RegenDelay)
	{
		Hero->Health = FMath::Min(Hero->MaxHealth, Hero->Health + Hero->MaxHealth * RegenPerSecond * DeltaTime);
	}

	TickMech(DeltaTime);
	if (bTestRun) { if (AHeroCharacter* Runner = GetHero()) { Runner->HandleMove(FVector2D(0.f, 1.f)); } }
	// Anyone standing in the lens is left out of the picture.
	if (PlayerCameraManager)
	{
		const FVector Eye = PlayerCameraManager->GetCameraLocation();
		for (TActorIterator<ACombatCharacter> It(GetWorld()); It; ++It)
		{
			if (*It != GetPawn()) { It->SetInLens(FVector::DistSquared2D(Eye, It->GetActorLocation()) < FMath::Square(95.f * It->GetActorScale3D().X) && FMath::Abs(Eye.Z - It->GetActorLocation().Z) < 130.f * It->GetActorScale3D().X); }
		}
	}
	TestTime += DeltaTime;
	RunDebugScript();
	if (PendingForm != INDEX_NONE && Now>=TransferAt)
	{
		const int32 Form = PendingForm;
		PendingForm = INDEX_NONE;
		DoSwitch(Form, true);
	}

	if (PendingStartHero != INDEX_NONE && GetHero())
	{
		SwitchToHero(PendingStartHero);
		PendingStartHero = INDEX_NONE;
	}
	UpdateObjectives();
	if (Now > NextSave) { NextSave = Now + 30.f; SaveProgress(); }
	if (!InTransfer()) { UpdateFallRecovery(); }
}

void AHeroPlayerController::UpdateFallRecovery()
{
	AHeroCharacter* Hero = GetHero();
	if (!Hero || Hero->IsDead())
	{
		return;
	}
	const float Now = GetWorld()->GetTimeSeconds();
	const FVector Here = Hero->GetActorLocation();
	const UCharacterMovementComponent* Move = Hero->GetCharacterMovement();
	if (Now >= NextSafeGroundSample && Move->IsMovingOnGround() && Move->CurrentFloor.HitResult.GetActor()
		&& !Move->CurrentFloor.HitResult.GetActor()->IsA<APawn>())
	{
		NextSafeGroundSample = Now + 0.5f;
		if (!bHasSafeGround)
		{
			StreetZ = Here.Z;
		}
		LastSafeGround = Here;
		bHasSafeGround = true;
	}
	if (!bHasSafeGround)
	{
		return;
	}

	bool bLost = Here.Z < StreetZ - 2500.f;
	if (UCityInfo* City = GetWorld()->GetSubsystem<UCityInfo>())
	{
		const FBox Bounds = City->GetCityBounds();
		bLost |= Bounds.IsValid && !Bounds.ExpandBy(FVector(3000.f, 3000.f, 1e6f)).IsInsideXY(Here);
	}
	if (bLost)
	{
		Hero->TeleportTo(LastSafeGround + FVector(0.f, 0.f, 50.f), Hero->GetActorRotation());
		Hero->GetCharacterMovement()->StopMovementImmediately();
		Hero->GetCharacterMovement()->SetMovementMode(MOVE_Falling);
		LastSwitchTime = Now; // reuse the switch flash as a blink
		UE_LOG(LogTemp, Log, TEXT("HeroVerse: fell out of the city, recovered at %s"), *LastSafeGround.ToString());
	}
}

int32 AHeroPlayerController::GetPowersUsedCount() const
{
	return FMath::CountBits(PowersUsedMask);
}

bool AHeroPlayerController::GetTowerWaypoint(FVector& OutLocation) const
{
	UCityInfo* City = GetWorld()->GetSubsystem<UCityInfo>();
	return City && City->GetTallestRoof(OutLocation);
}

void AHeroPlayerController::UpdateObjectives()
{
	const APawn* MyPawn = GetPawn();
	if (!MyPawn)
	{
		return;
	}

	const FVector Location = MyPawn->GetActorLocation();
	if (bHasLastPawnLocation)
	{
		// Ignore jumps bigger than 20 m in a frame (respawns, teleports).
		const float Step = FVector::Dist(Location, LastPawnLocation);
		if (Step < 2000.f)
		{
			DistanceTravelled += Step;
		}
	}
	LastPawnLocation = Location;
	bHasLastPawnLocation = true;

	FVector Roof;
	if (!bReachedTower && GetTowerWaypoint(Roof))
	{
		bReachedTower = FVector::Dist2D(Location, Roof) < 2500.f && Location.Z > Roof.Z - 200.f;
	}
}

namespace
{
	UInputAction* MakeAction(UObject* Outer, const TCHAR* Name, EInputActionValueType Type)
	{
		UInputAction* Action = NewObject<UInputAction>(Outer, Name);
		Action->ValueType = Type;
		return Action;
	}

	void MapKey(UInputMappingContext* Context, UInputAction* Action, const FKey& Key, bool bSwizzle = false, bool bNegateX = false, bool bNegateY = false)
	{
		FEnhancedActionKeyMapping& Mapping = Context->MapKey(Action, Key);
		if (bSwizzle)
		{
			// Default swizzle order YXZ: a 1D key becomes the Y axis.
			Mapping.Modifiers.Add(NewObject<UInputModifierSwizzleAxis>(Context));
		}
		if (bNegateX || bNegateY)
		{
			UInputModifierNegate* Negate = NewObject<UInputModifierNegate>(Context);
			Negate->bX = bNegateX;
			Negate->bY = bNegateY;
			Negate->bZ = false;
			Mapping.Modifiers.Add(Negate);
		}
	}
}

void AHeroPlayerController::CreateInputAssets()
{
	if (MappingContext)
	{
		return;
	}

	MappingContext = NewObject<UInputMappingContext>(this, TEXT("IMC_Hero"));
	MoveAction = MakeAction(this, TEXT("IA_Move"), EInputActionValueType::Axis2D);
	LookAction = MakeAction(this, TEXT("IA_Look"), EInputActionValueType::Axis2D);
	JumpAction = MakeAction(this, TEXT("IA_Jump"), EInputActionValueType::Boolean);
	SprintAction = MakeAction(this, TEXT("IA_Sprint"), EInputActionValueType::Boolean);
	AbilityAction = MakeAction(this, TEXT("IA_Ability"), EInputActionValueType::Boolean);
	DescendAction = MakeAction(this, TEXT("IA_Descend"), EInputActionValueType::Boolean);
	RevertAction = MakeAction(this, TEXT("IA_Revert"), EInputActionValueType::Boolean);
	MenuAction = MakeAction(this, TEXT("IA_PowerMenu"), EInputActionValueType::Boolean);
	LanguageAction = MakeAction(this, TEXT("IA_Language"), EInputActionValueType::Boolean);
	TimeAction = MakeAction(this, TEXT("IA_Time"), EInputActionValueType::Boolean);
	ViewAction = MakeAction(this, TEXT("IA_View"), EInputActionValueType::Boolean);
	AttackAction = MakeAction(this, TEXT("IA_Attack"), EInputActionValueType::Boolean);
	DiveAction = MakeAction(this, TEXT("IA_Dive"), EInputActionValueType::Boolean);
	ZipAction = MakeAction(this, TEXT("IA_Zip"), EInputActionValueType::Boolean);

	// Keyboard & mouse
	MapKey(MappingContext, MoveAction, EKeys::W, true);
	MapKey(MappingContext, MoveAction, EKeys::S, true, false, true);
	MapKey(MappingContext, MoveAction, EKeys::D);
	MapKey(MappingContext, MoveAction, EKeys::A, false, true);
	MapKey(MappingContext, LookAction, EKeys::Mouse2D, false, false, true);
	MapKey(MappingContext, JumpAction, EKeys::SpaceBar);
	MapKey(MappingContext, SprintAction, EKeys::LeftShift);
	MapKey(MappingContext, AbilityAction, EKeys::RightMouseButton);
	MapKey(MappingContext, DescendAction, EKeys::LeftControl);
	SuitAction = MakeAction(this, TEXT("IA_Suit"), EInputActionValueType::Boolean);
	MapKey(MappingContext, SuitAction, EKeys::B);
	MapKey(MappingContext, SuitAction, EKeys::Gamepad_DPad_Up);
	MapKey(MappingContext, MenuAction, EKeys::Tab);
	BoardAction = MakeAction(this, TEXT("IA_Board"), EInputActionValueType::Boolean);
	ConvertAction = MakeAction(this, TEXT("IA_Convert"), EInputActionValueType::Boolean);
	MapKey(MappingContext, BoardAction, EKeys::F);
	MapKey(MappingContext, BoardAction, EKeys::Gamepad_DPad_Left);
	MapKey(MappingContext, ConvertAction, EKeys::G);
	MapKey(MappingContext, ConvertAction, EKeys::Gamepad_DPad_Right);
	MapKey(MappingContext, RevertAction, EKeys::V);
	MapKey(MappingContext, LanguageAction, EKeys::L);
	MapKey(MappingContext, TimeAction, EKeys::N);
	MapKey(MappingContext, ViewAction, EKeys::C);
	MapKey(MappingContext, ViewAction, EKeys::Gamepad_RightThumbstick);
	MapKey(MappingContext, AttackAction, EKeys::LeftMouseButton);
	MapKey(MappingContext, DiveAction, EKeys::X);
	MapKey(MappingContext, ZipAction, EKeys::MiddleMouseButton);

	// Gamepad
	MapKey(MappingContext, MoveAction, EKeys::Gamepad_Left2D);
	MapKey(MappingContext, LookAction, EKeys::Gamepad_Right2D, false, false, true);
	MapKey(MappingContext, JumpAction, EKeys::Gamepad_FaceButton_Bottom);
	MapKey(MappingContext, SprintAction, EKeys::Gamepad_LeftThumbstick);
	MapKey(MappingContext, AbilityAction, EKeys::Gamepad_RightTriggerAxis);
	MapKey(MappingContext, DescendAction, EKeys::Gamepad_FaceButton_Right);
	MapKey(MappingContext, AttackAction, EKeys::Gamepad_RightShoulder);
	MapKey(MappingContext, DiveAction, EKeys::Gamepad_LeftTriggerAxis);
	MapKey(MappingContext, ZipAction, EKeys::Gamepad_LeftShoulder);
	MapKey(MappingContext, MenuAction, EKeys::Gamepad_Special_Left);
	MapKey(MappingContext, RevertAction, EKeys::Gamepad_DPad_Down);

	// Q E R T, plus gamepad X / Y for the first two.
	const FKey AbilityKeys[] = { EKeys::Q, EKeys::E, EKeys::R, EKeys::T };
	const FKey AbilityPadKeys[] = { EKeys::Gamepad_FaceButton_Left, EKeys::Gamepad_FaceButton_Top, EKeys::Invalid, EKeys::Invalid };
	for (int32 i = 0; i < UE_ARRAY_COUNT(AbilityKeys); ++i)
	{
		UInputAction* Action = MakeAction(this, *FString::Printf(TEXT("IA_HeroAbility%d"), i + 1), EInputActionValueType::Boolean);
		MapKey(MappingContext, Action, AbilityKeys[i]);
		if (AbilityPadKeys[i].IsValid())
		{
			MapKey(MappingContext, Action, AbilityPadKeys[i]);
		}
		HeroAbilityActions.Add(Action);
	}
}

void AHeroPlayerController::SetupInputComponent()
{
	Super::SetupInputComponent();
	CreateInputAssets();

	UEnhancedInputComponent* Input = Cast<UEnhancedInputComponent>(InputComponent);
	if (!Input)
	{
		UE_LOG(LogTemp, Error, TEXT("HeroVerse needs EnhancedInputComponent as the default input component class."));
		return;
	}

	Input->BindAction(BoardAction, ETriggerEvent::Started, this, &AHeroPlayerController::HvBoard);
	Input->BindAction(ConvertAction, ETriggerEvent::Started, this, &AHeroPlayerController::HvFold);
	Input->BindAction(MoveAction, ETriggerEvent::Triggered, this, &AHeroPlayerController::OnMove);
	Input->BindAction(MoveAction, ETriggerEvent::Completed, this, &AHeroPlayerController::OnMove);
	Input->BindAction(LookAction, ETriggerEvent::Triggered, this, &AHeroPlayerController::OnLook);
	Input->BindAction(JumpAction, ETriggerEvent::Started, this, &AHeroPlayerController::OnJumpStarted);
	Input->BindAction(JumpAction, ETriggerEvent::Completed, this, &AHeroPlayerController::OnJumpCompleted);
	Input->BindAction(SprintAction, ETriggerEvent::Started, this, &AHeroPlayerController::OnSprintStarted);
	Input->BindAction(SprintAction, ETriggerEvent::Completed, this, &AHeroPlayerController::OnSprintCompleted);
	Input->BindAction(AbilityAction, ETriggerEvent::Started, this, &AHeroPlayerController::OnAbilityStarted);
	Input->BindAction(AbilityAction, ETriggerEvent::Completed, this, &AHeroPlayerController::OnAbilityCompleted);
	Input->BindAction(DescendAction, ETriggerEvent::Started, this, &AHeroPlayerController::OnDescendStarted);
	Input->BindAction(DescendAction, ETriggerEvent::Completed, this, &AHeroPlayerController::OnDescendCompleted);
	Input->BindAction(RevertAction, ETriggerEvent::Started, this, &AHeroPlayerController::OnRevert);
	Input->BindAction(SuitAction, ETriggerEvent::Started, this, &AHeroPlayerController::OnSuit);
	Input->BindAction(MenuAction, ETriggerEvent::Started, this, &AHeroPlayerController::OnMenu);
	Input->BindAction(LanguageAction, ETriggerEvent::Started, this, &AHeroPlayerController::OnLanguage);
	Input->BindAction(TimeAction, ETriggerEvent::Started, this, &AHeroPlayerController::OnTimeSkip);
	Input->BindAction(ViewAction, ETriggerEvent::Started, this, &AHeroPlayerController::OnViewToggle);
	Input->BindAction(HeroAbilityActions[0], ETriggerEvent::Started, this, &AHeroPlayerController::OnAbility1);
	Input->BindAction(HeroAbilityActions[1], ETriggerEvent::Started, this, &AHeroPlayerController::OnAbility2);
	Input->BindAction(HeroAbilityActions[2], ETriggerEvent::Started, this, &AHeroPlayerController::OnAbility3);
	Input->BindAction(HeroAbilityActions[3], ETriggerEvent::Started, this, &AHeroPlayerController::OnAbility4);
	Input->BindAction(AttackAction, ETriggerEvent::Started, this, &AHeroPlayerController::OnAttack);
	Input->BindAction(DiveAction, ETriggerEvent::Started, this, &AHeroPlayerController::OnDiveStarted);
	Input->BindAction(DiveAction, ETriggerEvent::Completed, this, &AHeroPlayerController::OnDiveCompleted);
	Input->BindAction(ZipAction, ETriggerEvent::Started, this, &AHeroPlayerController::OnZip);
}

void AHeroPlayerController::OnMove(const FInputActionValue& Value)
{
	if (InTransfer()) { return; }
	if (AHeroCharacter* Hero = GetHero())
	{
		Hero->HandleMove(bMenuOpen ? FVector2D::ZeroVector : Value.Get<FVector2D>());
	}
}

void AHeroPlayerController::OnLook(const FInputActionValue& Value)
{
	if (InTransfer()) { return; }
	if (bMenuOpen)
	{
		return;
	}
	const FVector2D Look = Value.Get<FVector2D>();
	AddYawInput(Look.X);
	AddPitchInput(Look.Y);
}

void AHeroPlayerController::OnJumpStarted()
{
	if (InTransfer()) { return; }
	if (AHeroCharacter* Hero = GetHero()) { Hero->HandleJumpPressed(); }
}

void AHeroPlayerController::OnJumpCompleted()
{
	if (AHeroCharacter* Hero = GetHero()) { Hero->HandleJumpReleased(); }
}

void AHeroPlayerController::OnSprintStarted()
{
	if (InTransfer()) { return; }
	if (AHeroCharacter* Hero = GetHero()) { Hero->HandleSprint(true); }
}

void AHeroPlayerController::OnSprintCompleted()
{
	if (AHeroCharacter* Hero = GetHero()) { Hero->HandleSprint(false); }
}

void AHeroPlayerController::OnAbilityStarted()
{
	if (InTransfer()) { return; }
	if (AHeroCharacter* Hero = GetHero()) { Hero->HandleAbilityPressed(); }
}

void AHeroPlayerController::OnAbilityCompleted()
{
	if (AHeroCharacter* Hero = GetHero()) { Hero->HandleAbilityReleased(); }
}

void AHeroPlayerController::OnDescendStarted()
{
	if (InTransfer()) { return; }
	if (AHeroCharacter* Hero = GetHero()) { Hero->HandleDescend(true); }
}

void AHeroPlayerController::OnDescendCompleted()
{
	if (AHeroCharacter* Hero = GetHero()) { Hero->HandleDescend(false); }
}

void AHeroPlayerController::OnAttack()
{
	if (InTransfer()) { return; }
	if (bMenuOpen)
	{
		// Click a power to pick it, then a key slot to bind it there.
		int32 Card = INDEX_NONE, Slot = INDEX_NONE;
		if (const AHeroHUD* HUD = Cast<AHeroHUD>(GetHUD()))
		{
			HUD->GetMenuHover(Card, Slot);
		}
		if (const AHeroHUD* HUD = Cast<AHeroHUD>(GetHUD()); HUD && HUD->GetMenuHoverSuit() != INDEX_NONE)
		{
			ChooseSuit(HUD->GetMenuHoverSuit());
			return;
		}
		if (Card != INDEX_NONE)
		{
			MenuSelection = Card;
		}
		else if (Slot != INDEX_NONE && MenuSelection != INDEX_NONE)
		{
			AssignPower(Slot, MenuSelection);
		}
		return;
	}
	if (AHeroCharacter* Hero = GetHero()) { Hero->HandleAttack(); }
}

void AHeroPlayerController::OnDiveStarted()
{
	if (InTransfer()) { return; }
	if (AHeroCharacter* Hero = GetHero()) { Hero->HandleDive(true); }
}

void AHeroPlayerController::OnDiveCompleted()
{
	if (AHeroCharacter* Hero = GetHero()) { Hero->HandleDive(false); }
}

void AHeroPlayerController::OnZip()
{
	if (InTransfer()) { return; }
	if (AHeroCharacter* Hero = GetHero()) { Hero->HandleZip(); }
}
