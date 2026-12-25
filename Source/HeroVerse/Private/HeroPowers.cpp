#include "Hero_Prime.h"
#include "HeroCinema.h"

#include "Animation/AnimSequence.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "Camera/CameraComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "EnemyCharacter.h"
#include "EnergyDisc.h"
#include "EnergyFx.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "HeroCombat.h"
#include "HeroFX.h"
#include "PowerEffect.h"
#include "StreetTraffic.h"
#include "TimeStop.h"
#include "TimerManager.h"

namespace
{
	TArray<UPrimitiveComponent*> LooseBodies(const AActor* Source, FVector At, float Range)
	{
		FCollisionObjectQueryParams Types;
		Types.AddObjectTypesToQuery(ECC_PhysicsBody);
		Types.AddObjectTypesToQuery(ECC_WorldDynamic);
		Types.AddObjectTypesToQuery(ECC_Vehicle);
		TArray<FOverlapResult> Results;
		TArray<UPrimitiveComponent*> Bodies;
		Source->GetWorld()->OverlapMultiByObjectType(Results,At,FQuat::Identity,Types,FCollisionShape::MakeSphere(Range),
			FCollisionQueryParams(SCENE_QUERY_STAT(LiftTargets),false,Source));
		for (const auto& Hit:Results)
		{
			UPrimitiveComponent* Body=Hit.GetComponent();
			if (Body && Body->IsSimulatingPhysics() && !Cast<APawn>(Hit.GetActor()))
			{
				Bodies.AddUnique(Body);
			}
		}
		return Bodies;
	}
	bool VisibleFrom(const AActor* Hero, const AActor* Target, FVector From, FVector To)
	{
		FCollisionQueryParams Q(SCENE_QUERY_STAT(PowerSight),false,Hero);
		Q.AddIgnoredActor(Target);
		return !Hero->GetWorld()->LineTraceTestByChannel(From,To,ECC_Visibility,Q);
	}
}

bool AHero_Prime::ToggleLift()
{
	if (HoldTime>0.f) { DropLift(true); return true; }
	if (GetWorld()->GetSubsystem<UTimeStop>()->IsActive()) { return false; }
	const FVector Eye=GetActorLocation()+FVector(0,0,42);
	const FVector Dir=GetControlRotation().Vector();
	float Best=.69f;
	auto Pick=[&](AActor* Target,FVector Center)
	{
		const FVector Delta=Center-Eye;
		const float Score=Dir.Dot(Delta.GetSafeNormal())-.000035f*Delta.Size();
		if (Score<Best || !VisibleFrom(this,Target,Eye,Center)) { return false; }
		Best=Score;
		return true;
	};
	for (auto* Body:LooseBodies(this,Eye,2600.f))
	{
		if (Pick(Body->GetOwner(),Body->Bounds.Origin)) { HeldBody=Body; }
	}
	for (auto* Enemy:HeroCombat::FindEnemies(this,Eye,2600.f,Dir,.7f))
	{
		if (!Enemy->IsMassive() && Pick(Enemy,Enemy->GetActorLocation()))
		{
			HeldEnemy=Enemy;
			HeldBody.Reset();
		}
	}
	if (AStreetTraffic* Traffic=AStreetTraffic::Get(GetWorld()))
	{
		// Failing a better aim at something loose, a car straight out of the traffic.
		if (UPrimitiveComponent* Car=Traffic->Lift(Eye,Dir,2600.f,Best,this)) { HeldBody=Car; HeldEnemy.Reset(); }
	}
	if (!HeldBody.IsValid() && !HeldEnemy.IsValid()) { return false; }
	HoldTime=5.5f;
	const FVector At=HeldEnemy.IsValid() ? HeldEnemy->GetActorLocation() : HeldBody->Bounds.Origin;
	USceneComponent* Held=HeldEnemy.IsValid() ? HeldEnemy->GetRootComponent() : HeldBody.Get();
	LiftAura=AEnergyFx::Lift(this,Held,HeldEnemy.IsValid()?81.f:FMath::Clamp(float(Held->Bounds.SphereRadius),36.f,260.f));
	HoldVelocity=FVector::ZeroVector;
	UE_LOG(LogTemp,Log,TEXT("HeroVerse: lifting %s at %s"),HeldEnemy.IsValid()?*HeldEnemy->GetName():*HeldBody->GetOwner()->GetName(),*At.ToString());
	return true;
}

void AHero_Prime::DropLift(bool bThrow, bool bSlam)
{
	if (LiftAura.IsValid()) { LiftAura->Finish(bThrow?.12f:.4f); }
	if (auto* Node=GetMesh()->GetSingleNodeInstance(); Node && Node->GetCurrentAsset()==Casts[Telekinesis])
	{
		if (bInFlight) { PlayPose(Casts[FreeFlight],true); }
		else { ResumeLocomotion(); }
	}
	if (auto* Enemy=HeldEnemy.Get(); Enemy && !Enemy->IsDead())
	{
		if (bThrow) { LaunchHeld(Cast<UPrimitiveComponent>(Enemy->GetRootComponent()),bSlam); }
		else {Enemy->GetCharacterMovement()->StopMovementImmediately();}
	}
	else if (auto* Body=HeldBody.Get(); Body && Body->IsSimulatingPhysics())
	{
		if(bThrow) {LaunchHeld(Body,bSlam);}
		else {Body->SetPhysicsLinearVelocity(FVector::ZeroVector);}
	}
	HeldBody.Reset();
	HeldEnemy.Reset();
	LiftAura.Reset();
	HoldTime=0.f;
}

void AHero_Prime::ToggleFlight()
{
	UCharacterMovementComponent* Move=GetCharacterMovement();
	bInFlight=!bInFlight;
	bRise=bSink=false;
	if (bInFlight)
	{
		ReleaseTraversal();
		Move->SetMovementMode(MOVE_Flying);
		// Kick off the ground, or just catch the fall.
		if (GetWorld()->LineTraceTestByChannel(GetActorLocation(),GetActorLocation()-FVector(0,0,220),ECC_Visibility,FCollisionQueryParams(SCENE_QUERY_STAT(PrimeLiftOff),false,this)))
		{
			AHeroFX::SpawnShockwave(GetWorld(),GetActorLocation()-FVector(0,0,86),320.f,HeroColor,.45f);
			AddCameraShake(5.f);
		}
		Move->Velocity.Z=1040.f;
		FlightYaw=GetActorRotation().Yaw;
		FlightTime=0.f;
		Move->bOrientRotationToMovement=false;
		Move->BrakingDecelerationFlying=2300.f;
		PlayPose(Casts[FreeFlight],true);
		FlightWake=APowerEffect::Play(EPowerEffect::Flight,this,GetActorLocation(),0.f);
	}
	else
	{
		if(FlightWake.IsValid()) { FlightWake->Finish(.235f); FlightWake.Reset(); }
		Move->SetMovementMode(MOVE_Falling);
		Move->bOrientRotationToMovement=true;
		Move->Velocity=Move->Velocity.GetClampedToMaxSize(1300);
		ResumeLocomotion();
	}
	UE_LOG(LogTemp,Log,TEXT("HeroVerse: free flight %d at %s"),bInFlight,*GetActorLocation().ToString());
}

void AHero_Prime::ReleasePowers()
{
	CancelStrike();
	EndArcana();
	StopThrown();
	if (HoldTime>0.f) { DropLift(false); }
	if (bInFlight) { ToggleFlight(); }
	ReleaseTraversal();
	if(WellAura.IsValid()) { WellAura->Finish(.14f); WellAura.Reset(); }
	WellRemaining=0.f;
}

void AHero_Prime::HandleMove(const FVector2D& Input)
{
	if (!bInFlight) { Super::HandleMove(Input); return; }
	LastMoveInput=Input;
	AddMovementInput(GetCameraForward(false),Input.Y);
	AddMovementInput(GetCameraRight(),Input.X);
}
void AHero_Prime::HandleDescend(bool bPressed)
{
	if (bInFlight) { bSink=bPressed; }
	else { if(bPressed) {CancelStrike();} Super::HandleDescend(bPressed); }
}
void AHero_Prime::HandleJumpPressed()
{
	if (bInFlight) { bRise=true; }
	else
	{
		const bool bAir=GetCharacterMovement()->IsFalling();
		const bool bLine=IsBusyMoving();
		Super::HandleJumpPressed();
		// The second jump turns over: forwards on the move, backwards from a standstill.
		if (bAir && !bLine && CanJump()) { AirFlip(GetVelocity().SizeSquared2D()<62500.f); }
	}
}
void AHero_Prime::Landed(const FHitResult& Hit)
{
	const float Fall=-GetVelocity().Z, Run=GetVelocity().Size2D();
	const float Now=GetWorld()->GetTimeSeconds();
	Super::Landed(Hit);
	if (Now<FlipUntil) { ResumeLocomotion(); FlipUntil=-1.f; }
	if (Fall<850.f || IsDead() || IsStunned() || bInFlight || (ActiveStrike!=INDEX_NONE && Fall<1500.f)) { return; }
	CancelStrike();
	if (Run>280.f && RollAnim) { PlayOneShot(RollAnim,1.55f,false,10.f/60.f,45.f/60.f); }
	else if (HeroLandingAnim)
	{
		// One knee, one fist, and the street knows about it.
		PlayOneShot(HeroLandingAnim,.62f,false,47.f/60.f,63.f/60.f);
		GetCharacterMovement()->StopMovementImmediately();
	}
	AddCameraShake(FMath::Min(14.f,Fall*.006f));
	if (Fall>1900.f && Run<=280.f) { if (AHeroCinema* Cam=AHeroCinema::Get(this)) { Cam->Shoot(EHeroShot::Rise,this,1.15f,.4f); } }
	AEnergyFx::Quake(this,GetActorLocation()-FVector(0,0,88),FMath::Clamp(Fall*.00035f,.35f,.9f));
}

void AHero_Prime::HandleJumpReleased() { bRise=false; Super::HandleJumpReleased(); }
void AHero_Prime::HandleAbilityPressed() { if (!bInFlight) { Super::HandleAbilityPressed(); } }
void AHero_Prime::HandleZip() { if (!bInFlight) { Super::HandleZip(); } }
void AHero_Prime::HandleDive(bool bPressed) { if (!bInFlight) { Super::HandleDive(bPressed); } }
FString AHero_Prime::GetTraversalHint() const
{
	return bInFlight ? TEXT("Space up  |  Ctrl down  |  Shift boost") : Super::GetTraversalHint();
}

void AHero_Prime::PoseFlight(float Dt)
{
	if (!bInFlight && FlightTilt.IsNearlyZero(.6)) { return; }
	FVector2D Want=FVector2D::ZeroVector;
	float Bob=0.f;
	if (bInFlight)
	{
		FlightTime+=Dt;
		const float Yaw=GetActorRotation().Yaw;
		const float Turn=Dt>0.f ? FMath::FindDeltaAngleDegrees(FlightYaw,Yaw)/Dt : 0.f;
		FlightYaw=Yaw;
		const FVector V=GetVelocity();
		const float Pace=FMath::Clamp(V.Size()/2400.f,0.f,2.f);
		// Upright in a hover, chest down at cruise, flat out under boost, and nose along the path when climbing or diving.
		const float Along=FMath::RadiansToDegrees(FMath::Atan2(V.Z,FMath::Max(1.,V.Size2D())));
		Want.X=FMath::Min(Pace,1.f)*56.f+FMath::Max(0.f,Pace-1.f)*22.f-Along*.55f*FMath::Min(Pace,1.f);
		if (V.Size2D()<300.f) { Want.X=FMath::Clamp(Want.X,-8.f,12.f); }
		Want.Y=FMath::Clamp(Turn*.2f*FMath::Min(Pace,1.f)+LastMoveInput.X*15.f*FMath::Min(Pace,1.f),-46.f,46.f);
		Bob=FMath::Sin(FlightTime*2.1f)*5.f*(1.f-FMath::Min(1.f,Pace*2.f));
	}
	else if (GetCharacterMovement()->MovementMode==MOVE_Flying) { FlightTilt=FVector2D::ZeroVector; return; } // a web line or wall has the body now
	FlightTilt.X=FMath::FInterpTo(FlightTilt.X,Want.X,Dt,bInFlight ? 4.5f : 9.f);
	FlightTilt.Y=FMath::FInterpTo(FlightTilt.Y,Want.Y,Dt,bInFlight ? 3.6f : 9.f);
	if (!bInFlight && FlightTilt.IsNearlyZero(.6)) { FlightTilt=FVector2D::ZeroVector; ResetMeshTransform(); return; }
	const FQuat Tilt=FRotator(-FlightTilt.X,0,FlightTilt.Y).Quaternion();
	GetMesh()->SetRelativeLocationAndRotation(Tilt.RotateVector(FVector(0,0,-96))+FVector(0,0,Bob),Tilt*FRotator(0,-90,0).Quaternion());
}

void AHero_Prime::PoseRecoil(float Dt)
{
	if (Recoil<=0.f) { return; }
	Recoil-=Dt;
	if (Recoil<=0.f || bInFlight || !FlightTilt.IsNearlyZero(.6)) { Recoil=0.f; if (!bInFlight) { ResetMeshTransform(); } return; }
	// Thrown back on the heels at once, then straightening up.
	const float T=1.f-Recoil/.46f, Kick=T<.1f ? T/.1f : 1.f-FMath::SmoothStep(.18f,1.f,T);
	GetMesh()->SetRelativeLocationAndRotation(FVector(-9.f*Kick,0,-96),FRotator(8.5f*Kick,0,0).Quaternion()*FRotator(0,-90,0).Quaternion());
}

void AHero_Prime::TickPowers(float Dt)
{
	PoseFlight(Dt);
	PoseRecoil(Dt);
	if (bInFlight && (!Loadout.Contains(FreeFlight) || IsDead())) { ToggleFlight(); }
	if (bInFlight)
	{
		auto* Move=GetCharacterMovement();
		Move->MaxFlySpeed=FMath::FInterpTo(Move->MaxFlySpeed,bSprinting ? 4800.f : 2400.f,Dt,2.6f);
		AddMovementInput(FVector::UpVector,float(bRise)-float(bSink));
		SetActorRotation(FRotator(0,GetControlRotation().Yaw,0));
		const double Lean=FMath::Clamp(GetVelocity().Size2D()/2400.,0.,1.);
		FollowCamera->SetFieldOfView(FMath::FInterpTo(FollowCamera->FieldOfView,BaseFieldOfView+float(Lean)*14.f,Dt,4.f));
		if (bSink && GetWorld()->LineTraceTestByChannel(GetActorLocation(),GetActorLocation()-FVector(0,0,128),ECC_Visibility,
			FCollisionQueryParams(SCENE_QUERY_STAT(PrimeLand),false,this))) { ToggleFlight(); }
	}
	if (!GetWorld()->GetSubsystem<UTimeStop>()->IsActive())
	{
		if (WellRemaining>0.f) { TickWell(Dt); }
		if (!Thrown.IsEmpty()) {TickThrown(Dt);}
	}
	TickArcana(Dt);
	if (HoldTime<=0.f) { return; }
	HoldTime-=Dt;
	auto* Body=HeldBody.Get();
	auto* Enemy=HeldEnemy.Get();
	if (HoldTime<=0.f || IsDead() || IsStunned() || !Loadout.Contains(Telekinesis) ||
		(!Enemy && (!Body || !Body->IsSimulatingPhysics())) || (Enemy && Enemy->IsDead()))
	{
		DropLift(false);
		return;
	}
	const FVector Aim=GetControlRotation().Vector();
	// Keep the arm at the authored apex while standing. Let locomotion,
	// attacks, hit reactions and powered flight retain their own animation.
	if (UAnimSequence* Pose=Casts[Telekinesis]; Pose && HoldTime<5.18f && !bInFlight)
	{
		const bool bStationary=GetCharacterMovement()->IsMovingOnGround() && GetVelocity().SizeSquared2D()<625.f;
		if (bStationary && GetMesh()->GetAnimationMode()==EAnimationMode::AnimationBlueprint)
		{
			GetMesh()->PlayAnimation(Pose,false);
		}
		if (auto* Node=GetMesh()->GetSingleNodeInstance(); Node && Node->GetCurrentAsset()==Pose)
		{
			if (bStationary)
			{
				GetMesh()->SetPosition(Pose->GetPlayLength()*(.41f+.065f*FMath::Sin(HoldTime*4.f)),false);
				GetMesh()->SetPlayRate(0.f);
			}
			else { ResumeLocomotion(); }
		}
	}
	// A weight: it comes away slowly, swings past the point and settles, and trembles more the longer it is held.
	const float HeldFor=5.5f-HoldTime, Strain=FMath::SmoothStep(.8f,5.2f,HeldFor);
	// Something the size of a car is held further out.
	const float Reach=410.f+(HeldBody.IsValid() ? FMath::Max(0.f,float(HeldBody->Bounds.SphereRadius)-130.f) : 0.f);
	const FVector Point=GetActorLocation()+Aim*Reach+GetCameraRight()*48.f+FVector(0,0,137.f+9*FMath::Sin(HoldTime*2.6f))
		+FVector(FMath::Sin(HeldFor*31.f),FMath::Sin(HeldFor*37.f+1.f),FMath::Sin(HeldFor*43.f+2.f))*(3.6f*Strain);
	const FVector Current=Enemy ? Enemy->GetActorLocation() : Body->Bounds.Origin;
	const FVector Pull=((Point-Current)*FMath::Lerp(1.4f,8.f,FMath::SmoothStep(.05f,.95f,HeldFor))).GetClampedToMaxSize(2350.f)+GetVelocity();
	HoldVelocity=FMath::Lerp(HoldVelocity,Pull,1.f-FMath::Exp(-Dt*11.f));
	const FVector Toward=HoldVelocity;
	if (Enemy)
	{
		if (AEnemyCharacter* Bot=Cast<AEnemyCharacter>(Enemy)) { Bot->Bind(.18f); }
		auto* Move=Enemy->GetCharacterMovement();
		Move->SetMovementMode(MOVE_Falling);
		Move->Velocity=Toward;
	}
	else
	{
		Body->SetPhysicsLinearVelocity(Toward);
		Body->SetPhysicsAngularVelocityInDegrees(FVector(14.f*FMath::Sin(HeldFor*.8f),24.f,17.f)*FMath::SmoothStep(.1f,1.2f,HeldFor));
		if (AStreetCar* Car=Cast<AStreetCar>(Body->GetOwner())) { Car->Carry(); }
	}
}

void AHero_Prime::TickWell(float Dt)
{
	WellRemaining-=Dt;
	WellTick-=Dt;
	if (WellTick>0.f && WellRemaining>0.f) { return; }
	WellTick=.066f;
	const bool bLast=WellRemaining<=0.f;
	int32 Captured=0;
	for (auto* Enemy : HeroCombat::FindEnemies(this,WellCenter,830.f))
	{
		if (Enemy==HeldEnemy.Get() || !VisibleFrom(this,Enemy,WellCenter,Enemy->GetActorLocation())) { continue; }
		++Captured;
		if (bLast)
		{
			FCombatHit Hit=MakeHit(28.f,.6f);
			Hit.Knockback=(Enemy->GetActorLocation()-WellCenter).GetSafeNormal2D()*780.f+FVector(0,0,460.f);
			Enemy->ReceiveHit(Hit,this);
			continue;
		}
		if (auto* Bot=Cast<AEnemyCharacter>(Enemy)) { Bot->Bind(.16f); }
		auto* Move=Enemy->GetCharacterMovement();
		Move->SetMovementMode(MOVE_Falling);
		// Round and round, not straight in: the last stretch is an orbit just outside the disc.
		const FVector In=WellCenter-Enemy->GetActorLocation();
		const FVector Round=(FVector::UpVector^In).GetSafeNormal()*FMath::GetMappedRangeValueClamped(FVector2f(120.f,700.f),FVector2f(620.f,430.f),float(In.Size2D()));
		Move->Velocity=(In.GetSafeNormal()*((In.Size()-165.)*2.6)).GetClampedToMaxSize(1100.)-Round+FVector(0,0,70);
	}
	if (AStreetTraffic* Traffic=AStreetTraffic::Get(GetWorld())) { Traffic->Loosen(WellCenter,830.f); }
	for(auto* Body:LooseBodies(this,WellCenter,830.f))
	{
		if (Body==HeldBody.Get() || !VisibleFrom(this,Body->GetOwner(),WellCenter,Body->Bounds.Origin)) { continue; }
		const FVector In=WellCenter-Body->Bounds.Origin;
		const FVector V=(In.GetSafeNormal()*((In.Size()-215.)*3.)).GetClampedToMaxSize(1200.)-(FVector::UpVector^In).GetSafeNormal()*560.;
		Body->SetPhysicsLinearVelocity(bLast ? -In.GetSafeNormal2D()*760.+FVector(0,0,420) : V+FVector(0,0,80));
		++Captured;
	}
	if (bLast)
	{
		APowerEffect::Play(EPowerEffect::Implode,this,WellCenter,1.7f);
		AHeroFX::Sound(GetWorld(),WellCenter,EHeroCue::Rupture,.76f);
		UE_LOG(LogTemp,Log,TEXT("HeroVerse: gravity well finished with %d visible targets"),Captured);
	}
}

void AHero_Prime::ShowCast(int32 Slot)
{
	if (Slot==Telekinesis && HoldTime>0.f && !bInFlight)
	{
		// The hold owns this pose until movement or release. A generic
		// one-shot timer would briefly lower the arms mid-suspension.
		ResumeLocomotion();
		GetMesh()->PlayAnimation(Casts[Slot],false);
		GetMesh()->SetPlayRate(1.f);
	}
	else if (CastCuts.IsValidIndex(Slot) && CastCuts[Slot].Z>0.f)
	{
		PlayOneShot(Casts[Slot],CastCuts[Slot].Z,Slot==LightningChain,CastCuts[Slot].X/60.f,CastCuts[Slot].Y/60.f);
	}
	else if (Slot!=FreeFlight) { PlayOneShot(Casts[Slot],1.f,true); }
	if (Slot!=GravityWell && !(Slot==Telekinesis && HoldTime<=0.f)) { AHeroFX::Sound(GetWorld(),GetActorLocation(),EHeroCue::Cast,.79f+.052f*(Slot>GravityWell ? Slot-9 : Slot)); }
	// Weight: every cast kicks the camera in and flares at the casting hand; the big ones also shake the ground.
	const bool bBig = Slot==Shockwave || Slot==TimeStop || Slot==GravityWell || Slot==WebBurst || Slot==TitanForm || Slot==MechArmor
		|| Slot==MeteorFall || Slot==FrostNova || Slot==Aegis;
	ZoomPulse = 1.f;
	ZoomPeak = bBig ? 9.f : 4.5f;
	AddCameraShake(bBig ? 6.f : 2.5f);
	if (AHeroCinema* Cam=AHeroCinema::Get(this))
	{
		// The showpieces get a framed shot; it ends as the power lands.
		if (Slot==MeteorFall) { Cam->Shoot(EHeroShot::Sky,this,1.9f,.42f); }
		else if (Slot==TimeStop) { Cam->Shoot(EHeroShot::Sky,this,1.5f,.5f); }
		else if (Slot==WebBurst) { Cam->Shoot(EHeroShot::Rise,this,1.3f,.34f); }
	}
	const FLinearColor Tone = Slot<=WebBurst ? FLinearColor(.8f,.92f,1.f) : Slot==GravityWell || Slot==Telekinesis ? FLinearColor(.62f,.36f,1.f)
		: Slot==TimeStop || Slot==MeteorFall ? FLinearColor(1.f,.74f,.26f) : Slot==BladeOrbit || Slot==Aegis ? HeroColor : FLinearColor(.25f,.85f,1.f);
	// These bring their own light and dust; a drawn flare in the hand or ring on the street would only cheapen them.
	const bool bOwnShow = Slot<=WebBurst || Slot==GravityWell || Slot==MechArmor || Slot==LightningChain || Slot==BladeOrbit || Slot==Aegis || Slot==FrostNova
		|| Slot==Repulsor || Slot==Shockwave || Slot==Blink || Slot==EnergyDisc || Slot==Telekinesis;
	if (!bOwnShow) { AHeroFX::Pattern(GetWorld(),GetMesh()->GetSocketLocation(TEXT("hand_r")),bBig?70.f:42.f,Tone,.26f,EPowerShape::Flare); }
	if (bBig && !bOwnShow && GetCharacterMovement()->IsMovingOnGround())
	{
		AHeroFX::SpawnShockwave(GetWorld(),GetActorLocation()-FVector(0,0,88),260.f,Tone,.42f);
	}
	if (Slot==Repulsor) { AEnergyFx::Charge(this,.19f); }
	if (Slot==EnergyDisc && Disc) { Disc->Forge(); }
	if (Slot==TitanForm)
	{
		APowerEffect::Play(EPowerEffect::Growth,this,GetActorLocation()-FVector(0,0,85),1.15f);
	}
}
