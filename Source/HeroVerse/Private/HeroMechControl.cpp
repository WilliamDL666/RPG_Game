#include "HeroPlayerController.h"
#include "HeroCinema.h"

#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/SpringArmComponent.h"
#include "Hero_Flyer.h"
#include "Hero_Prime.h"
#include "HeroFX.h"
#include "PowerEffect.h"
#include "TimeStop.h"

namespace
{
	float SmoothFlight(float T)
	{
		const float U = FMath::Clamp(T, 0.f, 1.f);
		return U * U * (3.f - 2.f * U);
	}
}

bool AHeroPlayerController::InTransfer() const
{
	return Phase == EBoardPhase::Boarding || Phase == EBoardPhase::Leaving ||
		(Machine.IsValid() && Machine->Converting());
}

// Check floor, capsule clearance, and the vertical descent corridor independently.
bool AHeroPlayerController::FindStandingSpot(AHeroCharacter* Body, const FVector& Seed, const FVector& Facing,
	float Range, FVector& Out, bool bSky) const
{
	const UCapsuleComponent* Shape = Body->GetCapsuleComponent();
	// Class defaults have no registered component transform yet.
	const float Scale = bSky ? Shape->GetRelativeScale3D().GetAbsMin() : Shape->GetShapeScale();
	const float Half = Shape->GetUnscaledCapsuleHalfHeight() * Scale;
	const float Radius = Shape->GetUnscaledCapsuleRadius() * Scale;
	FCollisionQueryParams Query(SCENE_QUERY_STAT(PilotClearance), false, GetPawn());
	Query.AddIgnoredActor(Body);
	if (Machine.IsValid()) { Query.AddIgnoredActor(Machine.Get()); }
	for (const float Yaw : {0.f, 32.f, -32.f, 65.f, -65.f, 90.f, -90.f, 145.f, -145.f, 180.f})
	{
		const FVector Base = Seed + Facing.RotateAngleAxis(Yaw, FVector::UpVector) * Range;
		FHitResult Hit;
		if (!GetWorld()->LineTraceSingleByChannel(Hit, Base + FVector(0,0,130), Base - FVector(0,0,500),
			ECC_Visibility, Query) || Hit.ImpactNormal.Z < .73f || Cast<APawn>(Hit.GetActor())) { continue; }
		const FVector Place = Hit.ImpactPoint + FVector(0,0,Half + 4);
		const FCollisionShape Test = FCollisionShape::MakeCapsule(Radius, Half);
		if (GetWorld()->OverlapBlockingTestByChannel(Place, FQuat::Identity, ECC_Pawn, Test, Query)) { continue; }
		if (bSky && GetWorld()->SweepTestByChannel(Place, Place + FVector(0,0,2500), FQuat::Identity, ECC_WorldStatic, Test, Query)) { continue; }
		if (GetWorld()->LineTraceTestByChannel(Seed + FVector(0,0,90), Place, ECC_Visibility, Query)) { continue; }
		Out = Place;
		return true;
	}
	return false;
}

bool AHeroPlayerController::SummonMech()
{
	AHero_Prime* Who = Cast<AHero_Prime>(GetPawn());
	if (!Who || InTransfer() || PendingForm != INDEX_NONE || Phase == EBoardPhase::Incoming || Phase == EBoardPhase::Departing) { return false; }
	if (const auto* Freeze = GetWorld()->GetSubsystem<UTimeStop>(); Freeze && Freeze->IsActive()) { return false; }
	const FVector Facing = FRotator(0,GetControlRotation().Yaw,0).Vector();
	FVector Seed = Who->GetActorLocation() - FVector(0,0,Who->GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
	if (Who->GetCharacterMovement()->IsFalling() || Who->GetCharacterMovement()->IsFlying())
	{
		FHitResult Ground;
		if (!GetWorld()->LineTraceSingleByChannel(Ground, Who->GetActorLocation(), Seed-FVector(0,0,16000),
			ECC_Visibility, FCollisionQueryParams(SCENE_QUERY_STAT(MechSite),false,Who))) { return false; }
		Seed = Ground.ImpactPoint;
	}
	auto* Defaults = GetMutableDefault<AHero_Flyer>();
	if (!FindStandingSpot(Defaults,Seed,Facing,1010.f,LandingPoint,true) &&
		!FindStandingSpot(Defaults,Seed,Facing,690.f,LandingPoint,true)) { return false; }
	const FRotator FacePilot = (Seed - LandingPoint).GetSafeNormal2D().Rotation();
	const FVector From = LandingPoint + FVector(0,0,APowerEffect::MechSky);
	if (!Machine.IsValid())
	{
		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		Machine = GetWorld()->SpawnActor<AHero_Flyer>(AHero_Flyer::StaticClass(), From, FacePilot, Params);
	}
	if (!Machine.IsValid()) { return false; }
	Machine->SetActorEnableCollision(false);
	Machine->SetActorLocationAndRotation(From,FacePilot);
	Machine->SetParked(true,true);
	Machine->SetInvulnerable(3.2f);
	Machine->PoseArrival(-1.f, 1.f);
	const float GroundOffset=Machine->GetCapsuleComponent()->GetScaledCapsuleHalfHeight()-7.f;
	APowerEffect::Play(EPowerEffect::Landing,Machine.Get(),LandingPoint-FVector(0,0,GroundOffset),16.f);
	bMechDown = false;
	Phase = EBoardPhase::Incoming;
	PhaseTime = 0.f;
	Who->GetCameraBoom()->TargetArmLength = 690.f;
	SetControlRotation(FRotator(10.f,(LandingPoint-Seed).Rotation().Yaw,0.f));
	if (AHeroCinema* Cam = AHeroCinema::Get(this)) { Cam->Shoot(EHeroShot::Arrival, Who, 4.1f, 1.f, Machine.Get()); }
	UE_LOG(LogTemp,Log,TEXT("HeroVerse: arrival %s near %s at %s"), *Machine->GetName(),*Who->GetName(),*LandingPoint.ToString());
	return true;
}

bool AHeroPlayerController::CanBoard() const
{
	const AHeroCharacter* Hero = GetHero();
	if (!Machine.IsValid() || Phase != EBoardPhase::Parked || CurrentHeroIndex != FormBase || !Hero ||
		PendingForm != INDEX_NONE || Hero->IsDead() || Hero->IsStunned() || !Hero->GetCharacterMovement()->IsMovingOnGround()) { return false; }
	if (const auto* Freeze = GetWorld()->GetSubsystem<UTimeStop>(); Freeze && Freeze->IsActive()) { return false; }
	const FVector Offset = Hero->GetActorLocation() - Machine->GetActorLocation();
	if (Offset.Size2D() > 510.f || FMath::Abs(Offset.Z + 288.f) > 160.f) { return false; }
	FCollisionQueryParams Q(SCENE_QUERY_STAT(BoardSight),false,Hero);
	Q.AddIgnoredActor(Machine.Get());
	return !GetWorld()->LineTraceTestByChannel(Hero->GetActorLocation(), Machine->SeatTransform().GetLocation(), ECC_Visibility,Q);
}

FString AHeroPlayerController::MechPrompt() const
{
	if (!Machine.IsValid()) { return FString(); }
	if (Phase == EBoardPhase::Incoming) { return TEXT("Mech inbound"); }
	if (Phase == EBoardPhase::Boarding) { return TEXT("Boarding"); }
	if (Phase == EBoardPhase::Leaving) { return TEXT("Disembarking"); }
	if (Phase == EBoardPhase::Driving)
	{
		if (Machine->Converting()) { return TEXT("Transforming"); }
		if (Machine->IsJet()) { return TEXT("G  Walker     C  View     Shift  Boost"); }
		if (Machine->GetCharacterMovement()->IsFlying()) { return TEXT("G  VTOL     C  View     Ctrl  Land"); }
		return TEXT("F  Exit     G  VTOL     C  View");
	}
	if (Phase == EBoardPhase::Parked && CurrentHeroIndex == FormBase && GetPawn() && GetPawn()->GetDistanceTo(Machine.Get())<1750.f)
	{
		return CanBoard() ? TEXT("F  Board mech") : TEXT("Approach the mech");
	}
	return FString();
}

void AHeroPlayerController::UseDetailView(FVector Eye, FVector Aim)
{
	if (!DetailView.IsValid())
	{
		DetailView = GetWorld()->SpawnActor<ACameraActor>();
		if (!DetailView.IsValid()) { return; }
		DetailView->GetCameraComponent()->FieldOfView = 70.f;
	}
	FCollisionQueryParams Q(SCENE_QUERY_STAT(HatchCamera),false,GetPawn());
	if (Machine.IsValid()) { Q.AddIgnoredActor(Machine.Get()); }
	if (Pilot.IsValid()) { Q.AddIgnoredActor(Pilot.Get()); }
	FHitResult Block;
	if (GetWorld()->LineTraceSingleByChannel(Block,Aim,Eye,ECC_Camera,Q))
	{
		Eye = Block.ImpactPoint + Block.Normal * 28;
	}
	DetailView->SetActorLocationAndRotation(Eye,(Aim-Eye).Rotation());
	if (GetViewTarget() != DetailView.Get()) { SetViewTarget(DetailView.Get()); }
}

void AHeroPlayerController::EndDetailView()
{
	if (DetailView.IsValid())
	{
		SetViewTarget(GetPawn());
		DetailView->Destroy();
		DetailView.Reset();
	}
}

void AHeroPlayerController::HvInspect(float Angle, float Distance, float Height)
{
	if (!Machine.IsValid() || !bTestClock) { return; }
	if (Distance <= 0) { EndDetailView(); return; }
	const FVector At = Machine->GetActorLocation() + FVector(0,0,50);
	UseDetailView(At + Machine->GetActorForwardVector().RotateAngleAxis(Angle,FVector::UpVector)*Distance + FVector(0,0,Height), At);
}

void AHeroPlayerController::HvBoard()
{
	if (bMenuOpen || !Machine.IsValid() || InTransfer()) { return; }
	const bool bIn = CanBoard();
	AHero_Flyer* M = Machine.Get();
	if (bIn)
	{
		Pilot = Cast<AHero_Prime>(GetPawn());
		if (!Pilot.IsValid()) { return; }
		FootPoint = Pilot->GetActorLocation();
		Pilot->ReleasePowers();
		Pilot->HandleAbilityReleased();
		Pilot->HandleSprint(false);
		Pilot->GetCharacterMovement()->StopMovementImmediately();
		Pilot->GetCharacterMovement()->DisableMovement();
		Pilot->SetActorEnableCollision(false);
		Pilot->SetActorTickEnabled(false);
		Pilot->GetMesh()->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
		Phase = EBoardPhase::Boarding;
	}
	else
	{
		if (Phase != EBoardPhase::Driving || !Pilot.IsValid() || M->IsJet() || !M->GetCharacterMovement()->IsMovingOnGround()) { return; }
		const FVector Feet = M->GetActorLocation() - FVector(0,0,M->GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
		if (!FindStandingSpot(Pilot.Get(),Feet,M->GetActorForwardVector(),372.f,FootPoint,false)) { return; }
		if (M->IsCockpitView()) { M->HandleViewToggle(); }
		Phase = EBoardPhase::Leaving;
	}
	WalkTest = 0.f;
	bWalkingToMech = bHatchClosing = false;
	PhaseTime = 0.f;
	M->SetParked(true);
	M->Hatch(true);
	M->SetInvulnerable(2.35f);
	Pilot->SetInvulnerable(2.35f);
	UE_LOG(LogTemp,Log,TEXT("HeroVerse: hatch open, boarding=%d, pilot=%s, seat %s"), bIn, *Pilot->GetName(),*M->SeatTransform().ToString());
}


void AHeroPlayerController::MovePilot(float Time, bool bIn)
{
	AHero_Prime* P = Pilot.Get();
	AHero_Flyer* M = Machine.Get();
	const FTransform Seat = M->SeatTransform();
	const FVector End = Seat.GetLocation();
	const FVector Face = M->GetActorForwardVector();
	const FVector Right = M->GetActorRightVector();
	const float U = SmoothFlight((Time - .56f) / .97f);
	const float Path = bIn ? U : 1.f - U;
	if (!bIn && U > 0.f && bActorInSeat)
	{
		P->DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
		bActorInSeat = false;
		M->AnimatePilot(P,false);
	}
	if (bIn && U > 0.f && !bActorInSeat && P->GetMesh()->GetAnimationMode() != EAnimationMode::AnimationSingleNode)
	{
		M->AnimatePilot(P,false);
	}
	if (!bActorInSeat)
	{
		const FVector Sill = End + Face * 145.f + FVector(0,0,12);
		const FVector Jump = FMath::Lerp(FootPoint, Sill, FMath::Min(Path/.72f,1.f)) +
			FVector(0,0,100.f * FMath::Sin(PI * FMath::Min(Path/.72f,1.f)));
		const FVector Location = FMath::Lerp(Jump,End,SmoothFlight((Path-.72f)/.28f));
		const float Turn = bIn ? SmoothFlight((Path-.5f)/.35f) : 1.f;
		const float Yaw = Face.Rotation().Yaw + 180.f * (1.f - Turn);
		P->SetActorLocationAndRotation(Location,FRotator(0,Yaw,0));
		if (bIn && U >= .87f) { M->AnimatePilot(P,true); }
		if (bIn && U >= 1.f)
		{
			P->SetActorTransform(Seat);
			P->AttachToComponent(M->GetMesh(),FAttachmentTransformRules::KeepWorldTransform,TEXT("mech_seat"));
			bActorInSeat = true;
			M->SetPilot(P);
			UE_LOG(LogTemp,Log,TEXT("HeroVerse: seated %s, rotation %s, scale %s"),*P->GetName(),*P->GetActorRotation().ToString(),*P->GetActorScale3D().ToString());
		}
	}
	const float Framing = bIn ? SmoothFlight((Time-.34f)/1.3f) : 1.f-SmoothFlight((Time-.55f)/1.1f);
	const FVector Aim = FMath::Lerp(M->GetActorLocation()-FVector(0,0,62), End+FVector(0,0,29), Framing);
	const FVector Eye = Aim + Face * FMath::Lerp(790.f,350.f,Framing) + Right*FMath::Lerp(405.f,92.f,Framing) + FVector(0,0,64);
	UseDetailView(Eye,Aim);
	if (Time > 1.54f && !bHatchClosing)
	{
		bHatchClosing = true;
		M->Hatch(false);
		if (!bIn) { P->ResumeLocomotion(); }
	}
	if (Time < 2.18f) { return; }
	if (bIn)
	{
		M->SetParked(false);
		Possess(M);
		SetControlRotation(FRotator(-8.f,M->GetActorRotation().Yaw,0.f));
		Phase = EBoardPhase::Driving;
		PhaseTime = 0.f;
		EndDetailView();
		UE_LOG(LogTemp,Log,TEXT("HeroVerse: driving %s with %s attached=%d"),*M->GetName(),*P->GetName(),P->GetAttachParentActor()==M);
	}
	else { EndRide(false); }
}

void AHeroPlayerController::EndRide(bool bEjected)
{
	AHero_Prime* P = Pilot.Get();
	AHero_Flyer* M = Machine.Get();
	if (!P || !M) { return; }
	M->SetPilot(nullptr);
	P->DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
	const FVector Place = bEjected ? M->GetActorLocation()+FVector(0,0,530) : FootPoint;
	P->SetActorLocationAndRotation(Place,FRotator(0,M->GetActorRotation().Yaw,0));
	P->SetActorEnableCollision(true);
	P->SetActorTickEnabled(true);
	P->ResumeLocomotion();
	P->GetCameraBoom()->TargetArmLength = 420.f;
	Possess(P);
	P->GetCharacterMovement()->SetMovementMode(MOVE_Falling);
	P->SetInvulnerable(1.75f);
	EndDetailView();
	bActorInSeat = false;
	PhaseTime = 0.f;
	Phase = EBoardPhase::Parked;
	SetControlRotation(FRotator(-6.f, M->GetActorRotation().Yaw+180.f,0));
	if (bEjected)
	{
		P->Abilities[AHero_Prime::MechArmor].LastUsedTime = GetWorld()->GetTimeSeconds();
		P->LaunchCharacter(FVector(0,0,920)+M->GetActorForwardVector()*470,true,true);
		AHeroFX::SpawnShockwave(GetWorld(),M->GetActorLocation(),850,FLinearColor(1,.38,.1),.6f);
		APowerEffect::Blast(GetWorld(), M->GetActorLocation(), 390.f);
		AHeroCinema::Impact(this, M->GetActorLocation(), 1.f);
		Phase = EBoardPhase::Absent;
		M->Destroy();
		Machine.Reset();
	}
	UE_LOG(LogTemp,Log,TEXT("HeroVerse: disembarked %s ejected=%d health=%.1f parked=%d"),*P->GetName(),bEjected,P->Health,Machine.IsValid());
	Pilot.Reset();
}

void AHeroPlayerController::HvFold()
{
	if (Phase == EBoardPhase::Driving && Machine.IsValid() && !bMenuOpen)
	{
		EndDetailView();
		Machine->Convert();
	}
}
void AHeroPlayerController::HvMechDown()
{
	if (bTestClock && Phase == EBoardPhase::Driving && Machine.IsValid())
	{
		FCombatHit Hit;
		Hit.Damage = 100000.f;
		Machine->ReceiveHit(Hit,nullptr);
	}
}
void AHeroPlayerController::HvAngle(float Yaw, float Distance, float Height, float AimDistance)
{
	if (!bTestClock || !GetPawn()) { return; }
	if (Distance <= 0) { EndDetailView(); return; }
	const FVector Fwd = FRotator(0,GetControlRotation().Yaw,0).Vector();
	const FVector At = GetPawn()->GetActorLocation() + Fwd*AimDistance;
	const FVector Eye=At-Fwd.RotateAngleAxis(Yaw,FVector::UpVector)*Distance+FVector(0,0,Height);
	UseDetailView(Eye,At);
	// Scripted comparisons can aim at an enemy. Its capsule must not pull
	// the test camera inside that enemy. Keep boarding cameras unchanged.
	if(DetailView.IsValid()) {DetailView->SetActorLocationAndRotation(Eye,(At-Eye).Rotation());}
}

void AHeroPlayerController::HvApproach() { bWalkingToMech = Machine.IsValid(); }
void AHeroPlayerController::HvWalk(float Seconds) { WalkTest = Seconds; }

void AHeroPlayerController::TickMech(float DeltaTime)
{
	if (bMenuOpen) { return; }
	if (WalkTest > 0.f && GetHero())
	{
		WalkTest -= DeltaTime;
		GetHero()->HandleMove(FVector2D(0,WalkTest > 0.f ? 1.f : 0.f));
	}
	AHero_Flyer* M = Machine.Get();
	if (!M) { return; }
	PhaseTime += DeltaTime;
	if (Phase == EBoardPhase::Incoming)
	{
		// The same clock as the effect: it waits in the sky, drops like a bomb, holds the crouch, stands up.
		constexpr float Hit = APowerEffect::MechHit, Rise = APowerEffect::MechRise - Hit;
		const float Fall = FMath::Clamp((PhaseTime - Hit + APowerEffect::MechFall)/APowerEffect::MechFall,0.f,1.f);
		M->SetActorLocation(LandingPoint+FVector(0,0,(1.f-FMath::Pow(Fall,1.15f))*APowerEffect::MechSky));
		if (Fall >= 1.f && !bMechDown)
		{
			bMechDown = true;
			M->TouchDown();
			if (GetHero()) { GetHero()->CameraKick(14.f); }
			if (AHeroCinema* Cam = AHeroCinema::Get(this)) { Cam->Slow(.32f,.55f); }
		}
		M->PoseArrival(PhaseTime-Hit,Rise);
		if (PhaseTime >= APowerEffect::MechRise+.65f)
		{
			M->SetActorEnableCollision(true);
			Phase = EBoardPhase::Parked;
			PhaseTime = 0.f;
			UE_LOG(LogTemp,Log,TEXT("HeroVerse: parked at %s"),*M->GetActorLocation().ToString());
		}
	}
	else if (Phase == EBoardPhase::Departing)
	{
		const float Alpha = FMath::Min(PhaseTime/1.65f,1.f);
		M->SetActorLocation(LandingPoint+FVector(0,0,Alpha*Alpha*2400.f));
		if (Alpha >= 1.f)
		{
			M->Destroy();
			Machine.Reset();
			Phase = EBoardPhase::Absent;
			PhaseTime = 0.f;
		}
	}
	else if (Phase == EBoardPhase::Parked)
	{
		if (GetHero() && CurrentHeroIndex == FormBase)
		{
			const FVector Offset = M->GetActorLocation() - GetHero()->GetActorLocation();
			if (PhaseTime<4.5f)
			{
				auto* Boom = GetHero()->GetCameraBoom();
				Boom->TargetArmLength = FMath::FInterpTo(Boom->TargetArmLength,420.f,DeltaTime,1.6f);
			}
			if (bWalkingToMech)
			{
				if (Offset.Size2D() > 355.f) { GetHero()->AddMovementInput(Offset.GetSafeNormal2D(),1.f); }
				else { bWalkingToMech = false; }
			}
		}
		if (PhaseTime > 90.f)
		{
			PhaseTime = 0.f;
			Phase = EBoardPhase::Departing;
			UE_LOG(LogTemp,Log,TEXT("HeroVerse: idle mech departure"));
			LandingPoint = M->GetActorLocation();
			M->SetActorEnableCollision(false);
			M->SetParked(true,true);
		}
	}
	else if ((Phase == EBoardPhase::Boarding || Phase == EBoardPhase::Leaving) && Pilot.IsValid())
	{
		MovePilot(PhaseTime,Phase == EBoardPhase::Boarding);
	}
}
