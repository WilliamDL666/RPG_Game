#include "FiberLine.h"

#include "Animation/AnimSequence.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "EnemyCharacter.h"
#include "FluidMesh.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GroundScar.h"
#include "HeroCinema.h"
#include "HeroCombat.h"
#include "HeroFX.h"
#include "Hero_Swinger.h"
#include "PowerCanvas.h"
#include "PowerEffect.h"

// What the four filament powers do from the shot to the last thread. The lines themselves are the loom's business (FiberLine.cpp).

namespace FiberMoves
{
	using namespace PowerArt;

	constexpr float Gravity = 980.f;

	/** The point of a robot's chest that faces From, and the way out of it. */
	FFiberEnd Chest(const ACombatCharacter* Who, const FVector& From, FVector& Out, FName Bone = TEXT("spine_04"), float Aside = 0.f)
	{
		const FVector Core = Who->GetMesh()->GetSocketLocation(Bone);
		Out = (From - Core).GetSafeNormal(SMALL_NUMBER, FVector::UpVector).RotateAngleAxis(Aside, FVector::UpVector);
		Out = (Out + Who->GetActorForwardVector() * 0.15).GetSafeNormal();
		return FFiberEnd::On(Who->GetMesh(), Bone, Core + Out * (21.f * Who->GetActorScale3D().X));
	}

	/** The street below a place. */
	FVector Ground(const AActor* Who, const FVector& At, float Down = 420.f)
	{
		FHitResult Hit;
		FCollisionQueryParams Query(SCENE_QUERY_STAT(FiberGround), false, Who);
		return Who->GetWorld()->LineTraceSingleByObjectType(Hit, At, At - Up * Down, FCollisionObjectQueryParams(ECC_WorldStatic), Query) ? Hit.ImpactPoint : At - Up * FMath::Min(Down, 120.f);
	}

	FVector Feet(const ACharacter* Who) { return Who->GetActorLocation() - Up * Who->GetCapsuleComponent()->GetScaledCapsuleHalfHeight(); }

	/** The launch that carries a body from one place to another in a given time. */
	FVector Lob(const FVector& From, const FVector& To, float Seconds, float Pull)
	{
		FVector V = (To - From) / Seconds;
		V.Z += 0.5f * Pull * Seconds;
		return V;
	}

	/** Which way hand I points when he fires: apart, so that the lines run past his shoulders and not behind his head. */
	FVector Spread(const FVector& Flat, const FVector& Beside, int32 I) { return (Flat * 0.76f + Beside * (I ? -0.44f : 0.56f) + Up * 0.5f).GetSafeNormal(); }

	/** How band I of a binding runs. */
	FFiberWrap Coil(const ACharacter* Body, int32 I, float Phase)
	{
		// Two that cross on the chest and back over the strapped arms, one round the wrists and hips, one round the knees.
		struct FRun { float From, To, Turns, Phase; };
		static const FRun Runs[4] = { { 0.80f, 0.56f, 1.5f, 0.5f }, { 0.54f, 0.78f, 1.5f, 0.35f }, { 0.44f, 0.485f, 1.75f, -0.5f }, { 0.215f, 0.27f, 1.75f, 0.3f } };
		const FRun& Run = Runs[I % 4];
		FFiberWrap W;
		W.Body = Body;
		W.From = Run.From;
		W.To = Run.To;
		W.Sense = I & 1 ? -1.f : 1.f;
		W.Turns = Run.Turns;
		W.Phase = Phase + Run.Phase;
		W.Thick = I < 2 ? 1.f : 0.9f;
		return W;
	}
}

AFiberCast::AFiberCast()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostPhysics; // after everybody has moved, before the camera looks
}

AFiberCast* AFiberCast::Begin(AHero_Swinger* Hero, EAct Act)
{
	AFiberLoom* Loom = AFiberLoom::Get(Hero);
	AFiberCast* Cast = Loom ? Hero->GetWorld()->SpawnActor<AFiberCast>(Hero->GetActorLocation(), FRotator::ZeroRotator) : nullptr;
	if (!Cast) { return nullptr; }
	Cast->SetOwner(Hero);
	Cast->Act = Act;
	Cast->Hero = Hero;
	Cast->Loom = Loom;
	return Cast;
}

FVector AFiberCast::HandAt(int32 Hand) const
{
	return Hero->GetMesh()->GetSocketLocation(Hand ? TEXT("hand_l") : TEXT("hand_r"));
}

void AFiberCast::Stand(EStance Stance, float Seconds)
{
	// Cut out of longer clips, in their frames (60 a second), and played slowly enough to last.
	struct FCut { float From, Length; };
	static const FCut Cuts[] = { { 8.f, 44.f }, { 23.f, 25.f }, { 16.f, 12.f } };
	UAnimSequence* Clip = Hero->Stances.IsValidIndex(int32(Stance)) ? Hero->Stances[int32(Stance)].Get() : nullptr;
	if (!Clip || Hero->InPoweredFlight() || !Hero->GetCharacterMovement()->IsMovingOnGround()) { return; }
	const FCut& Cut = Cuts[int32(Stance)];
	Hero->PlayOneShot(Clip, Cut.Length / (60.f * Seconds), true, Cut.From / 60.f, (Cut.From + Cut.Length) / 60.f);
}

void AFiberCast::Arm(int32 Hand, const FVector& At, float Stretch) const
{
	if (UFluidMesh* Body = Cast<UFluidMesh>(Hero->GetMesh())) { Body->Reach(Hand, At, Stretch); }
}

void AFiberCast::Strap(FCatch& C, float Strain, float Time)
{
	using namespace FiberMoves;
	ACombatCharacter* Who = C.Who.Get();
	UFluidMesh* Body = Who ? Cast<UFluidMesh>(Who->GetMesh()) : nullptr;
	if (!Body || Who->IsDead() || Body->IsAnySimulatingPhysics()) { return; }
	if (!C.bTied)
	{
		C.bTied = true;
		C.Upright = Body->GetRelativeRotation().Quaternion();
	}
	// He lunges one way, is held, and tries another.
	const float Beat = Time / 0.44f;
	const int32 Lunge = FMath::FloorToInt(Beat);
	const float U = Beat - Lunge, Push = Strain * Ease(U / 0.22f) * (1.f - Ease((U - 0.62f) / 0.38f)), Seed = float(Who->GetUniqueID() % 97);
	const float Shiver = Strain * (0.4f + 0.6f * Push) * FMath::Sin(Time * 88.f + Seed);
	const float Way = (Lunge * 2.4f + Seed), Scale = float(Who->GetActorScale3D().Z);
	Body->SetRelativeRotation(FRotator(FMath::Cos(Way) * 8.f * Push + 0.5f * Shiver, Shiver * 0.7f + 7.f * Push * FMath::Sin(Way * 1.7f), FMath::Sin(Way) * 8.f * Push).Quaternion() * C.Upright);
	const FVector At = Who->GetActorLocation(), X = Who->GetActorForwardVector(), Y = Who->GetActorRightVector();
	for (int32 Hand = 0; Hand < 2; ++Hand)
	{
		const float Out = 21.f + 5.f * Push + 0.8f * Shiver;
		Body->Reach(Hand, At + (Y * (Hand ? -Out : Out) + X * (7.f + 5.f * Push * (Hand ? 1.f : -1.f)) - Up * 34.f) * Scale, 0.93f - 0.05f * Push);
	}
}

void AFiberCast::Untie(FCatch& C)
{
	if (!C.bTied) { return; }
	C.bTied = false;
	if (const ACombatCharacter* Who = C.Who.Get(); Who && Who->GetMesh() && !Who->GetMesh()->IsAnySimulatingPhysics()) { Who->GetMesh()->SetRelativeRotation(C.Upright); }
}

void AFiberCast::HoldAbove(FCatch& C, float Dt, bool bOver)
{
	const ACombatCharacter* Who = C.Who.Get();
	USkeletalMeshComponent* Body = Who ? Who->GetMesh() : nullptr;
	if (!Body || Body->IsAnySimulatingPhysics()) { return; }
	float Want = 0.f;
	if (!bOver && !Who->IsDead() && Who->GetCharacterMovement()->IsMovingOnGround())
	{
		static const FName Joints[] = { TEXT("head"), TEXT("spine_05"), TEXT("hand_l"), TEXT("hand_r"), TEXT("lowerarm_l"), TEXT("lowerarm_r"), TEXT("foot_l"), TEXT("foot_r") };
		const float Scale = float(Who->GetActorScale3D().Z), Floor = float(FiberMoves::Feet(Who).Z);
		float Low = Floor;
		for (int32 I = 0; I < UE_ARRAY_COUNT(Joints); ++I) { Low = FMath::Min(Low, float(Body->GetSocketLocation(Joints[I]).Z) - C.Lift - (I < 2 ? 14.f : 6.f) * Scale); }
		Want = FMath::Min(Floor - Low, 120.f * Scale);
	}
	const float Now = bOver ? 0.f : FMath::FInterpTo(C.Lift, Want, Dt, Want > C.Lift ? 30.f : 9.f);
	if (FMath::Abs(Now - C.Lift) < 0.01f) { return; }
	Body->AddWorldOffset(FVector(0.f, 0.f, Now - C.Lift));
	C.Lift = Now;
}

void AFiberCast::Brace(float Back, float Twist)
{
	if (Hero->InPoweredFlight() || Hero->bClimbing || Hero->bSwinging) { return; }
	bBraced = Back != 0.f || Twist != 0.f;
	Hero->ResetMeshTransform();
	if (bBraced)
	{
		USceneComponent* Body = Hero->GetMesh();
		Body->SetRelativeRotation(FRotator(0.f, Twist, 0.f).Quaternion() * FRotator(Back, 0.f, 0.f).Quaternion() * Body->GetRelativeRotation().Quaternion());
	}
}

void AFiberCast::Pull(AHero_Swinger* Hero, ACombatCharacter* Enemy, UPrimitiveComponent* Prop, const FCombatHit& Blow)
{
	AFiberCast* Cast = Begin(Hero, EAct::Pull);
	if (!Cast) { return; }
	FCatch& C = Cast->Catches.AddDefaulted_GetRef();
	C.Who = Enemy;
	C.Prop = Prop;
	Cast->Hit = Blow;
	Cast->Aim = Enemy ? Enemy->GetActorLocation() : Prop->GetComponentLocation();
	if (Hero->GetCharacterMovement()->IsMovingOnGround()) { Hero->SetActorRotation(FRotator(0.f, (Cast->Aim - Hero->GetActorLocation()).Rotation().Yaw, 0.f)); }
	if (AEnemyCharacter* Robot = ::Cast<AEnemyCharacter>(Enemy)) { Robot->Bind(0.45f); }
}

void AFiberCast::Dash(AHero_Swinger* Hero, ACombatCharacter* Enemy, const FCombatHit& Blow)
{
	AFiberCast* Cast = Begin(Hero, EAct::Dash);
	if (!Cast) { return; }
	Cast->Catches.AddDefaulted_GetRef().Who = Enemy;
	Cast->Hit = Blow;
	Cast->Aim = Enemy->GetActorLocation();
	if (!Hero->InPoweredFlight()) { Hero->SetActorRotation(FRotator(0.f, (Cast->Aim - Hero->GetActorLocation()).Rotation().Yaw, 0.f)); }
	if (AEnemyCharacter* Robot = ::Cast<AEnemyCharacter>(Enemy)) { Robot->Bind(0.7f); }
}

void AFiberCast::Bind(AHero_Swinger* Hero, ACombatCharacter* Enemy, const FCombatHit& Blow, float Seconds)
{
	AFiberCast* Cast = Begin(Hero, EAct::Bind);
	if (!Cast) { return; }
	Cast->Catches.AddDefaulted_GetRef().Who = Enemy;
	Cast->Hit = Blow;
	Cast->Span = Seconds;
	Cast->Aim = Enemy->GetActorLocation();
	if (Hero->GetCharacterMovement()->IsMovingOnGround()) { Hero->SetActorRotation(FRotator(0.f, (Cast->Aim - Hero->GetActorLocation()).Rotation().Yaw, 0.f)); }
}

void AFiberCast::Burst(AHero_Swinger* Hero, float Radius, TFunction<void()> OnSnap)
{
	AFiberCast* Cast = Begin(Hero, EAct::Burst);
	if (!Cast) { return; }
	Cast->Span = Radius;
	Cast->Snap = MoveTemp(OnSnap);
	Cast->Aim = Hero->GetActorLocation();
	for (ACombatCharacter* Enemy : HeroCombat::FindEnemies(Hero, Cast->Aim, Radius * 1.1f))
	{
		if (Cast->Catches.Num() >= 8) { break; }
		FCatch& C = Cast->Catches.AddDefaulted_GetRef();
		C.Who = Enemy;
		if (AEnemyCharacter* Robot = ::Cast<AEnemyCharacter>(Enemy)) { Robot->Bind(2.2f); }
	}
}

void AFiberCast::EndPlay(const EEndPlayReason::Type Reason)
{
	// Nothing may be left hanging if the cast is cut short.
	if (AFiberLoom* L = Loom.Get())
	{
		for (int32& Id : Web) { L->Release(Id); }
		for (FCatch& C : Catches)
		{
			for (int32& Id : C.Lines) { L->Release(Id); }
			TearLoose(C, 0.5f);
		}
	}
	for (FCatch& C : Catches) { Untie(C); HoldAbove(C, 0.f, true); }
	if (Hero.IsValid() && bRiding && !Hero->InPoweredFlight()) { Hero->ClearOverrideAnim(); Hero->ResetMeshTransform(); }
	else if (Hero.IsValid() && bBraced) { Brace(0.f, 0.f); }
	Super::EndPlay(Reason);
}

void AFiberCast::Tick(float Dt)
{
	Super::Tick(Dt);
	Age += Dt;
	if (!Hero.IsValid() || !Loom.IsValid() || Hero->IsDead()) { Destroy(); return; }
	switch (Act)
	{
	case EAct::Pull: TickPull(Dt); break;
	case EAct::Dash: TickDash(Dt); break;
	case EAct::Bind: TickBind(Dt); break;
	default: TickBurst(Dt); break;
	}
}

// ---------------------------------------------------------------------------
// Pull: caught, dragged on his heels, torn off his feet

void AFiberCast::TickPull(float Dt)
{
	using namespace FiberMoves;
	constexpr float Fire = 0.13f, Yank = 0.36f;
	FCatch& C = Catches[0];
	ACombatCharacter* Who = C.Who.Get();
	UPrimitiveComponent* Prop = C.Prop.Get();
	UWorld* World = GetWorld();
	if (!Who && !Prop) { Destroy(); return; }
	const FVector Here = Hero->GetActorLocation(), There = Who ? Who->GetActorLocation() : Prop->GetComponentLocation();
	const FVector Flat = (There - Here).GetSafeNormal2D(), Beside = Up ^ Flat;

	if (Passed(0.02f, Dt)) { Stand(EStance::Guard, 0.7f); }
	if (Step < 3)
	{
		Hero->Sidestep = 62.f;
		// Both fists flung out at him, wide enough that the lines clear the shoulders, then hauled down past the right hip.
		const float Punch = Ease((Age - Fire + 0.05f) / 0.05f), Heave = Step < 2 ? 0.f : Ease((Age - Mark) / 0.13f);
		for (int32 I = 0; I < 2; ++I)
		{
			const FVector Out = Here + Spread(Flat, Beside, I) * 100.f, Low = Here + (I ? Beside * 26.f + Flat * 30.f - Up * 6.f : Beside * 48.f - Flat * 34.f - Up * 2.f);
			Arm(I, Heave > 0.f ? Here + Up * 50.f + FMath::Lerp(Spread(Flat, Beside, I) * 60.f, Low - Here - Up * 50.f, double(Heave)) : Out, FMath::Lerp(0.52f + 0.46f * Punch - (Step ? 0.06f : 0.f), I ? 0.62f : 0.78f, Heave));
		}
	}
	if (Passed(Fire, Dt))
	{
		for (int32 I = 0; I < 2; ++I)
		{
			FFiberShot Shot;
			Shot.From = FFiberEnd::On(Hero->GetMesh(), I ? TEXT("hand_l") : TEXT("hand_r"), HandAt(I));
			if (Who) { Shot.To = Chest(Who, HandAt(I), Shot.Normal, I ? TEXT("spine_02") : TEXT("spine_04"), I ? -24.f : 10.f); }
			else
			{
				FVector Skin = There;
				if (Prop->GetClosestPointOnCollision(HandAt(I) + Up * (I * 30.f), Skin) <= 0.f) { Skin = There; }
				Shot.Normal = (HandAt(I) - Skin).GetSafeNormal();
				Shot.To = FFiberEnd::On(Prop, NAME_None, Skin);
			}
			Shot.Curve = Who ? 27.f : 0.f;
			Shot.Delay = I * 0.035f;
			Shot.Thick = I ? 0.72f : 1.05f;
			Shot.Roots = I ? 26.f : 36.f;
			Shot.Load = 0.8f;
			C.Lines.Add(Loom->Shoot(Shot));
		}
		Hero->CameraKick(1.5f);
	}
	if (C.Lines.IsEmpty()) { return; }
	const bool bCaught = Loom->HasStruck(C.Lines[0]);
	if (Step == 0 && bCaught)
	{
		// The line bites and he digs in.
		Step = 1;
		if (Who && Who->GetCharacterMovement()->IsMovingOnGround()) { APowerEffect::Play(EPowerEffect::Pull, Hero.Get(), Feet(Who), 1.3f, Who->GetRootComponent()); }
		APowerEffect::Shower(World, Loom->GetTip(C.Lines[0]), -Flat + Up * 0.4f, 0.45f);
		AHeroCinema::Impact(this, There, 0.16f);
	}
	if (Step == 1 && Who && Age < Yank && Who->GetCharacterMovement()->IsMovingOnGround())
	{
		const float K = Ease((Age - Fire - 0.06f) / 0.14f);
		Who->GetCharacterMovement()->Velocity = -Flat * (620.f * K);
		for (int32 Id : C.Lines) { Loom->SetLoad(Id, 1.3f); }
	}
	// Weight into the line: braced against it, then the whole back goes into the heave.
	if (Step >= 1 && Age < Yank + 0.8f && Hero->GetCharacterMovement()->IsMovingOnGround())
	{
		const float Heave = Step < 2 ? 0.f : Ease((Age - Yank) / 0.12f) * (1.f - Ease((Age - Yank - 0.34f) / 0.36f));
		Brace(4.f * Ease((Age - Fire - 0.07f) / 0.1f) * (1.f - Ease((Age - Yank) / 0.1f)), 24.f * Heave);
	}
	if (Step == 1 && Age >= Yank)
	{
		Step = 2;
		Mark = Age;
		Stand(EStance::Haul, 0.66f);
		const float Far = float(FVector::Dist2D(Here, There));
		const float Pull = Gravity * (Who ? Who->GetCharacterMovement()->GravityScale : 1.f);
		// Over in an arc to land at the hero's feet.
		Span = FMath::Clamp(0.46f + Far / 4200.f, 0.5f, 0.92f);
		// ...a step to the side, where the camera can see him.
		const FVector Spot = FVector(Here.X, Here.Y, There.Z) + Flat * FMath::Min(265.f, Far) + (Up ^ Flat) * 125.f + Up * FMath::Clamp(Here.Z - There.Z, -200.f, 900.f);
		const FVector Launch = Lob(There, Spot, Span, Pull);
		if (Who)
		{
			Hit.Knockback = Launch;
			Who->ReceiveHit(Hit, Hero.Get());
		}
		else { Prop->SetPhysicsLinearVelocity(Launch); Prop->AddAngularImpulseInDegrees((Up ^ Flat) * -160.f + Up * 60.f, NAME_None, true); }
		for (int32 Id : C.Lines) { Loom->SetLoad(Id, 1.5f); Loom->Pluck(Id, 9.f); }
		APowerEffect::Billow(World, Ground(Who ? static_cast<AActor*>(Who) : Hero.Get(), There + Up * 20.f), 80.f);
		AHeroFX::Sound(World, There, EHeroCue::Fling, 1.05f);
		Hero->CameraKick(4.f);
		if (AHeroCinema* Cam = AHeroCinema::Get(this)) { Cam->AddTrauma(0.22f); }
	}
	if (Step == 2)
	{
		const float U = (Age - Mark) / Span;
		// Hand over hand: the line comes in faster than he does at the end, and drops.
		for (int32 Id : C.Lines) { Loom->SetSlack(Id, 70.f * Ease((U - 0.55f) / 0.45f)); Loom->SetLoad(Id, FMath::Lerp(1.5f, 0.3f, Ease((U - 0.4f) / 0.5f))); }
		const bool bDown = Who ? Age - Mark > 0.12f && !Who->GetCharacterMovement()->IsFalling() : U >= 1.f;
		if (bDown || U > 1.7f || (Who && Who->IsDead() && U > 1.f))
		{
			Step = 3;
			Mark = Age;
			if (bDown)
			{
				const FVector Floor = Ground(Hero.Get(), There);
				if (Who) { Who->GetCharacterMovement()->Velocity *= 0.22f; }
				APowerEffect::Billow(World, Floor, 130.f);
				AGroundScar::Leave(World, Floor + Up * 30.f, 95.f, 9.f, FLinearColor::Black);
				AHeroCinema::Impact(this, Floor, 0.5f);
				AHeroFX::Sound(World, Floor, EHeroCue::Drop, 1.25f);
				Hero->CameraKick(4.f);
			}
			for (int32& Id : C.Lines) { Loom->Release(Id, 0.6f, false, Up * 90.f); }
		}
	}
	if (Step >= 2) { HoldAbove(C, Dt); }
	if ((Step == 3 && Age - Mark > 2.2f) || Age > 5.f) { Destroy(); }
}

// ---------------------------------------------------------------------------
// Dash: the hero rides the line in

void AFiberCast::Kick()
{
	bRiding = false;
	Hero->ClearOverrideAnim();
	Hero->ResetMeshTransform();
	Hero->PlayOneShot(Hero->AirAttackAnim, 1.9f, false, 0.3f, 1.05f);
}

void AFiberCast::TickDash(float Dt)
{
	using namespace FiberMoves;
	constexpr float Fire = 0.07f;
	ACombatCharacter* Who = Catches[0].Who.Get();
	auto& Lines = Catches[0].Lines;
	UCharacterMovementComponent* Move = Hero->GetCharacterMovement();
	UCameraComponent* Cam = Hero->GetFollowCamera();
	UWorld* World = GetWorld();
	const FVector Here = Hero->GetActorLocation();
	if (Who) { Aim = Who->GetActorLocation(); }
	const FVector To = Aim - Here, Way = To.GetSafeNormal(SMALL_NUMBER, Hero->GetActorForwardVector());
	const float Far = float(To.Size());

	if (Passed(0.02f, Dt)) { Stand(EStance::Guard, 0.3f); }
	if (Step < 3) { Hero->Sidestep = 100.f; }
	if (Step < 3 && Far > 230.f)
	{
		// Flung wide to fire, then reaching up the line that carries him.
		const FVector Flat = Way.GetSafeNormal2D(), Beside = Up ^ Flat;
		const float Ride = Step < 2 ? 0.f : Ease((Age - Span) / 0.12f);
		for (int32 I = 0; I < 2; ++I)
		{
			const FVector Out = Here + FMath::Lerp(Spread(Flat, Beside, I), (Way + Up * 0.4f + Beside * (I ? -0.2f : 0.35f)).GetSafeNormal(), double(Ride)) * 100.;
			Arm(I, Out, Age < Fire - 0.02f ? 0.55f : I ? 0.78f : 1.f);
		}
	}
	if (Passed(Fire, Dt) && Who)
	{
		for (int32 I = 0; I < 2; ++I)
		{
			FFiberShot Shot;
			Shot.From = FFiberEnd::On(Hero->GetMesh(), I ? TEXT("hand_l") : TEXT("hand_r"), HandAt(I));
			Shot.To = Chest(Who, HandAt(I), Shot.Normal, I ? TEXT("spine_02") : TEXT("spine_05"), I ? -20.f : 12.f);
			Shot.Curve = 27.f;
			Shot.Delay = I * 0.02f;
			Shot.Thick = I ? 0.8f : 1.05f;
			Shot.Roots = I ? 28.f : 38.f;
			Shot.Load = 1.4f;
			Shot.Flight = FMath::Clamp(Far / 16000.f, 0.05f, 0.1f);
			Lines.Add(Loom->Shoot(Shot));
		}
	}
	if (Step == 0 && Lines.Num() && Loom->HasStruck(Lines[0]))
	{
		// Taut: he sinks back against it...
		Step = 1;
		Span = Age + 0.06f; // when he leaves
		for (int32 Id : Lines) { Loom->Pluck(Id, 8.f); }
	}
	if (Step == 1 && Age < Span) { Brace(11.f * Ease((Age - Span + 0.06f) / 0.05f), 0.f); }
	if (Step == 1 && Age >= Span)
	{
		// ...and is off the ground in one jerk.
		Step = 2;
		bBraced = false;
		const FVector Floor = Ground(Hero.Get(), Here);
		if (Move->IsMovingOnGround()) { APowerEffect::Billow(World, Floor, 95.f); }
		APowerEffect::Play(EPowerEffect::Dash, Hero.Get(), Here, 0.95f, Who ? Who->GetRootComponent() : nullptr);
		AHeroFX::Sound(World, Here, EHeroCue::Swipe, 0.72f);
		Hero->SetInvulnerable(0.7f);
		Hero->NoClimbUntil = World->GetTimeSeconds() + 0.8f;
		if (!Hero->InPoweredFlight())
		{
			Hero->LaunchCharacter(Way * 1800.f + Up * 260.f, true, true);
			Hero->PlayOverrideAnim(Hero->SwingAnim);
			bRiding = true;
		}
	}
	if (Step == 2)
	{
		const float Ride = Age - Span;
		// Rises a little off the straight line, so the body crosses the picture instead of hiding its target.
		const float Near = 175.f, Left = FMath::Max(0.f, Far - Near);
		const float Speed = FMath::Clamp(Left / 0.16f, 1500.f, 4700.f) * (0.4f + 0.6f * Ease(Ride / 0.1f));
		FVector V = Way * Speed;
		V.Z += FMath::Clamp(Left * 0.55f, 0.f, 430.f) * (Ride < 0.12f ? 1.f : 0.35f);
		Move->Velocity = V;
		if (!Hero->InPoweredFlight())
		{
			// The body streams out behind the hand that holds the line.
			if (Ride < 0.05f || Far > 400.f || !Hero->AirAttackAnim)
			{
				const FVector Head = (Way * 0.82f + Up * 0.5f).GetSafeNormal();
				const FVector Front = FVector::VectorPlaneProject(-Up, Head).GetSafeNormal(SMALL_NUMBER, Way);
				const FQuat Want = FRotationMatrix::MakeFromZX(Head, -Front).ToQuat() * FRotator(0.f, -90.f, 0.f).Quaternion();
				USkeletalMeshComponent* Body = Hero->GetMesh();
				const FQuat Now = FQuat::Slerp(Body->GetComponentQuat(), Want, FMath::Clamp(Dt * 22.f, 0.f, 1.f));
				Body->SetWorldLocationAndRotation(Here + Now.RotateVector(FVector(0.f, 0.f, -96.f)), Now);
			}
			else if (bRiding) { Kick(); }
		}
		// The lens opens as he goes.
		Cam->SetFieldOfView(Hero->BaseFieldOfView + 21.f * Ease(Ride / 0.14f));
		if (Far <= Near + 25.f || Ride > 0.85f || (Ride > 0.15f && Move->Velocity.Size() < 200.f))
		{
			Step = 3;
			Span = Age;
			if (bRiding) { Kick(); }
			if (Who && Far < 460.f)
			{
				const FVector Point = (Here + Aim) * 0.5 + Way * 40.f + Up * 25.f, Flat = Way.GetSafeNormal2D();
				Hit.Knockback = Flat * 1450.f + Up * 430.f;
				Hit.HitStop = 0.11f;
				Who->ReceiveHit(Hit, Hero.Get());
				APowerEffect::Shower(World, Point, Flat + Up * 0.45f, 0.75f);
				APowerEffect::Billow(World, Ground(Hero.Get(), Aim), 190.f);
				AHeroCinema::Impact(this, Point, 0.85f);
				AHeroFX::Sound(World, Point, EHeroCue::Strike, 0.8f);
				Hero->CameraKick(7.f);
				Loom->Fray(Point, Flat * 0.7f + Up * 0.4f, 16, 700.f, 20.f);
				if (AHeroCinema* Film = AHeroCinema::Get(this)) { Film->Shoot(EHeroShot::Strike, Hero.Get(), 0.6f, 0.32f, Who); }
			}
			Move->Velocity = Way * 260.f + Up * 180.f;
			// Thrown off to either side of the blow.
			for (int32 I = 0; I < Lines.Num(); ++I) { Loom->Release(Lines[I], 0.42f, false, (Up ^ Way) * (I ? -260.f : 260.f) + Up * 220.f); }
		}
	}
	else if (Step == 3)
	{
		// ...and snaps shut on the blow.
		const float U = (Age - Span) / 0.3f;
		Cam->SetFieldOfView(Hero->BaseFieldOfView + 21.f * FMath::Exp(-U * 5.f) - 9.f * FMath::Sin(PI * Clamp01(U)));
		if (U >= 1.f) { Destroy(); return; }
	}
	if (Age > 2.f || (Step == 0 && Age > 0.6f)) { Destroy(); }
}

// ---------------------------------------------------------------------------
// Bind: strand after strand, wound tight and pinned down

void AFiberCast::Cocoon(FCatch& C, int32 Count, float Delay, float Gap)
{
	const ACombatCharacter* Who = C.Who.Get();
	const FVector D = Hero->GetActorLocation() - Who->GetActorLocation();
	C.Turn = FMath::Atan2(float(D | Who->GetActorRightVector()), float(D | Who->GetActorForwardVector()));
	for (int32 I = 0; I < Count; ++I)
	{
		FFiberWrap W = FiberMoves::Coil(Who, I, C.Turn);
		W.Delay = Delay + Gap * I;
		W.Seconds = 0.2f;
		C.Coils.Add(Loom->Wrap(W));
	}
}

void AFiberCast::PinDown(FCatch& C, int32 Count, float Delay)
{
	using namespace FiberMoves;
	const ACombatCharacter* Who = C.Who.Get();
	if (!Who || C.Coils.IsEmpty()) { return; }
	for (int32 I = 0; I < Count; ++I)
	{
		// Leaves the band where that band passes the side it is pinned to: one to either side of the hero's view, one behind.
		const float Side = C.Turn + (I == 0 ? 1.2f : I == 1 ? -1.1f : PI + 0.25f);
		const int32 K = I == 2 ? 2 : I;
		const FFiberWrap W = Coil(Who, K, C.Turn);
		float Turned = FMath::Fmod((Side - W.Phase) * W.Sense, 2.f * PI);
		if (Turned < 0.f) { Turned += 2.f * PI; }
		const FVector Way = Who->GetActorForwardVector() * FMath::Cos(Side) + Who->GetActorRightVector() * FMath::Sin(Side);
		FFiberShot Shot;
		Shot.From = FFiberEnd::OnLine(C.Coils[K], Turned / (2.f * PI * W.Turns));
		Shot.To = FFiberEnd::World(Ground(Who, Who->GetActorLocation() + Way * (165.f + 45.f * Rnd(I * 3))));
		Shot.Delay = Delay + I * 0.06f;
		Shot.Flight = 0.07f;
		Shot.Thick = 0.95f;
		Shot.Roots = 44.f;
		Shot.Load = 0.8f;
		C.Pins.Add(Loom->Shoot(Shot));
	}
}

void AFiberCast::TearLoose(FCatch& C, float Strength)
{
	using namespace FiberMoves;
	int32 I = 0;
	for (int32& Id : C.Pins) { Loom->Release(Id, 0.55f, false, Up * (260.f * Strength)); }
	for (int32& Id : C.Coils) { ++I; Loom->Tear(Id, Up * (120.f * Strength) + Circle(I * 2.4f) * (110.f * Strength), 0.44f + 0.06f * (I % 3)); }
}

void AFiberCast::TickBind(float Dt)
{
	using namespace FiberMoves;
	constexpr float Fire = 0.1f, Gap = 0.075f, Flight = 0.075f;
	constexpr int32 Count = 4;
	FCatch& C = Catches[0];
	ACombatCharacter* Who = C.Who.Get();
	if (!Who) { Destroy(); return; }
	const FVector Here = Hero->GetActorLocation(), Flat = (Who->GetActorLocation() - Here).GetSafeNormal2D(), Beside = Up ^ Flat;
	if (Passed(0.02f, Dt)) { Stand(EStance::Guard, 0.6f); }
	if (Step == 0 || Age < Mark + 0.8f)
	{
		Hero->Sidestep = 62.f;
		// Fist after fist, a strand from each; then both are hauled in to the chest.
		const float Haul = Step == 0 ? 0.f : Ease((Age - Mark - 0.28f) / 0.12f);
		for (int32 I = 0; I < 2; ++I)
		{
			float Punch = 0.f;
			for (int32 K = I; K < Count; K += 2) { Punch = FMath::Max(Punch, Ease((Age - Fire - K * Gap + 0.06f) / 0.06f) * (1.f - 0.75f * Ease((Age - Fire - K * Gap - 0.06f) / 0.08f))); }
			const FVector In = Flat * 60.f + Beside * (I ? -30.f : 36.f) + Up * 38.f;
			Arm(I, Here + FMath::Lerp(Spread(Flat, Beside, I) * 100., In, double(Haul)), FMath::Lerp(0.6f + 0.38f * Punch, 0.56f, Haul));
		}
	}
	AEnemyCharacter* Robot = Cast<AEnemyCharacter>(Who);

	if (Passed(Fire, Dt))
	{
		Cocoon(C, Count, Flight, Gap);
		for (int32 I = 0; I < Count; ++I)
		{
			FFiberShot Shot;
			Shot.From = FFiberEnd::On(Hero->GetMesh(), I & 1 ? TEXT("hand_l") : TEXT("hand_r"), HandAt(I & 1));
			Shot.To = FFiberEnd::OnLine(C.Coils[I], 0.f);
			Shot.Delay = I * Gap;
			Shot.Flight = Flight;
			Shot.Thick = I == 0 ? 1.f : 0.78f;
			Shot.Roots = 0.f;
			Shot.Load = 1.f;
			C.Lines.Add(Loom->Shoot(Shot));
		}
	}
	if (C.Lines.IsEmpty()) { return; }
	if (Step == 0 && Loom->HasStruck(C.Lines[0]))
	{
		Step = 1;
		Mark = Age;
		Who->ReceiveHit(Hit, Hero.Get());
		if (Robot) { Robot->Bind(Span); }
		if (Who->IsMassive()) { Span = 0.8f; }
		APowerEffect::Play(EPowerEffect::Bind, Hero.Get(), Feet(Who), Span + 0.5f, Who->GetRootComponent());
	}
	if (Step == 0) { return; }
	const float T = Age - Mark;
	Who->GetCharacterMovement()->Velocity *= FMath::Exp(-14.f * Dt);
	if (Passed(Mark + 0.29f, Dt)) { Stand(EStance::Haul, 0.5f); } // hauls back on them as the last band closes
	Strap(C, Ease((T - 0.1f) / 0.3f), T);
	for (int32 I = 0; I < Count; ++I)
	{
		// Each strand jerks him as it closes.
		if (Passed(Mark + I * Gap + 0.02f, Dt))
		{
			Loom->Fray(Loom->GetTip(C.Lines[I]), Up * 0.3f, 7, 260.f, 16.f);
			AHeroFX::Sound(GetWorld(), Who->GetActorLocation(), EHeroCue::Swipe, 1.5f + 0.09f * I);
		}
		if (Passed(Mark + 0.62f + I * 0.055f, Dt)) { Loom->Release(C.Lines[I], 0.3f, true); } // cut at the band and reeled in
	}
	if (Passed(Mark + 0.36f, Dt))
	{
		PinDown(C, Who->GetCharacterMovement()->IsMovingOnGround() ? 3 : 0, 0.f);
		AHeroCinema::Impact(this, Who->GetActorLocation(), 0.22f);
		Hero->CameraKick(3.f);
	}
	// He fights it: the pins take the strain in turn and light runs down them.
	if (T > 0.75f && T < Span - 0.1f)
	{
		const int32 Beat = FMath::FloorToInt(T / 0.44f);
		if (Beat != FMath::FloorToInt((T - Dt) / 0.44f))
		{
			for (int32 I = 0; I < C.Pins.Num(); ++I)
			{
				const bool bPulls = Rnd(Beat * 7 + I) > 0.5f;
				Loom->SetLoad(C.Pins[I], bPulls ? 1.5f : 0.3f);
				if (bPulls) { Loom->Pluck(C.Pins[I], 6.f); }
			}
			for (int32 I = 0; I < C.Coils.Num(); ++I) { Loom->SetLoad(C.Coils[I], Rnd(Beat * 3 + I) > 0.45f ? 1.2f : 0.3f); Loom->Pluck(C.Coils[I], 3.2f); }
		}
	}
	const bool bFree = T >= Span || Who->IsDead() || (Robot && !Robot->IsBound() && T > 0.2f);
	if (bFree && Step == 1)
	{
		Step = 2;
		Aim.X = Age;
		APowerEffect::Shower(GetWorld(), Who->GetActorLocation() + Up * 30.f, Up, 0.5f);
		AHeroCinema::Impact(this, Who->GetActorLocation(), 0.28f);
		AHeroFX::Sound(GetWorld(), Who->GetActorLocation(), EHeroCue::Rupture, 1.5f);
		TearLoose(C, 1.f);
		for (int32& Id : C.Lines) { Loom->Release(Id); }
		Destroy();
	}
}

// ---------------------------------------------------------------------------
// Burst: everything within reach on one web of lines, for one breath

void AFiberCast::TickBurst(float Dt)
{
	using namespace FiberMoves;
	constexpr float Fire = 0.19f, Jerk = 0.47f, Break = 1.9f;
	UWorld* World = GetWorld();
	const FVector Core = Hero->GetActorLocation(), Ahead = Hero->GetActorForwardVector(), Beside = Hero->GetActorRightVector();
	if (Passed(0.02f, Dt)) { Stand(EStance::Wide, Break + 0.25f); }
	{
		// Fists crossed on the chest, flung wide as the lines go, then dragged in against the load, and down when it breaks.
		const float Fling = Ease((Age - Fire + 0.07f) / 0.08f), Drag = Ease((Age - Jerk) / 0.14f), Drop = Ease((Age - Break) / 0.09f);
		const float Shake = (Age > Jerk && Age < Break ? 1.f : 0.f) * FMath::Sin(Age * 71.f) * (1.2f + 2.f * Ease((Age - Jerk - 0.5f) / 0.8f));
		for (int32 I = 0; I < 2; ++I)
		{
			const FVector Side = Beside * (I ? -1.f : 1.f);
			const FVector Crossed = Ahead * 40.f - Side * 30.f + Up * 62.f, Wide = Side * 100.f + Ahead * 26.f + Up * 92.f;
			const FVector Held = Side * 92.f + Ahead * 44.f + Up * (70.f + Shake), Done = Side * 62.f - Ahead * 34.f - Up * 4.f;
			const FVector At = FMath::Lerp(FMath::Lerp(FMath::Lerp(Crossed, Wide, double(Fling)), Held, double(Drag)), Done, double(Drop));
			Arm(I, Core + At, FMath::Lerp(FMath::Lerp(FMath::Lerp(0.5f, 1.f, Fling), 0.74f, Drag), 0.95f, Drop));
		}
	}
	const auto Hand = [&](const FVector& Way) { return FVector::DotProduct(Way, Hero->GetActorRightVector()) < 0. ? 1 : 0; };

	if (Passed(Fire, Dt))
	{
		FCollisionQueryParams Query(SCENE_QUERY_STAT(FiberBurst), false, Hero.Get());
		FCollisionObjectQueryParams Things(ECC_WorldStatic);
		Things.AddObjectTypesToQuery(ECC_WorldDynamic);
		Things.AddObjectTypesToQuery(ECC_PhysicsBody);
		constexpr int32 Count = 46;
		for (int32 I = 0; I < Count; ++I)
		{
			// Evenly over the sphere, thinned towards straight up; whatever finds only sky is turned down to the street.
			const float Z = -0.42f + 1.2f * (I + 0.5f) / Count;
			const FVector Round = Circle(I * 2.39996f + 0.4f);
			const FVector Way = Round * FMath::Sqrt(1.f - Z * Z) + Up * Z;
			const int32 Side = Hand(Way);
			const FVector From = HandAt(Side);
			FHitResult Struck;
			if (!World->LineTraceSingleByObjectType(Struck, From, From + Way * 2300., Things, Query) || Struck.Distance < 160.f)
			{
				const float Far = 330.f + 1150.f * FMath::Sqrt(Rnd(I * 13 + 5));
				const FVector Over = Core + Round * Far + Up * 90.f;
				if (!World->LineTraceSingleByObjectType(Struck, Over, Over - Up * 900., Things, Query)) { continue; }
			}
			FFiberShot Shot;
			Shot.From = FFiberEnd::On(Hero->GetMesh(), Side ? TEXT("hand_l") : TEXT("hand_r"), From);
			Shot.To = Struck.GetComponent() && Struck.GetComponent()->Mobility == EComponentMobility::Movable
				? FFiberEnd::On(Struck.GetComponent(), NAME_None, Struck.ImpactPoint) : FFiberEnd::World(Struck.ImpactPoint);
			Shot.Normal = Struck.ImpactNormal;
			Shot.Delay = 0.13f * Rnd(I * 5 + 2);
			Shot.Thick = 0.62f + 0.38f * Rnd(I * 7);
			Shot.Roots = 34.f + 26.f * Rnd(I * 3);
			Shot.Load = 0.9f;
			Shot.bFine = false;
			Web.Add(Loom->Shoot(Shot));
		}
		for (FCatch& C : Catches)
		{
			ACombatCharacter* Who = C.Who.Get();
			if (!Who) { continue; }
			C.Spot = Who->GetActorLocation();
			const int32 Side = Hand(C.Spot - Core);
			for (int32 K = 0; K < 2; ++K)
			{
				FFiberShot Shot;
				Shot.From = FFiberEnd::On(Hero->GetMesh(), (Side ^ K) ? TEXT("hand_l") : TEXT("hand_r"), HandAt(Side ^ K));
				Shot.To = Chest(Who, HandAt(Side), Shot.Normal, K ? TEXT("spine_02") : TEXT("spine_04"), K ? 26.f : -12.f);
				Shot.Curve = 27.f;
				Shot.Delay = 0.02f + K * 0.03f;
				Shot.Thick = K ? 0.8f : 1.05f;
				Shot.Load = 1.2f;
				Shot.bFine = K == 0;
				C.Lines.Add(Loom->Shoot(Shot));
			}
			Cocoon(C, 3, 0.15f, 0.045f);
		}
		APowerEffect::Play(EPowerEffect::WebField, Hero.Get(), Ground(Hero.Get(), Core), Break + 0.9f, nullptr, FVector(Break - Age, Jerk - Age, 0.f), Span);
	}
	if (Passed(Jerk, Dt))
	{
		for (int32 Id : Web) { Loom->SetLoad(Id, 1.4f); Loom->Pluck(Id, 9.f); }
		AHeroCinema::Impact(this, Core, 0.7f);
		AHeroFX::Sound(World, Core, EHeroCue::Well, 1.2f);
		Hero->CameraKick(6.f);
		for (FCatch& C : Catches)
		{
			ACombatCharacter* Who = C.Who.Get();
			if (!Who || Who->IsMassive()) { continue; }
			APowerEffect::Billow(World, Feet(Who), 95.f);
			Who->LaunchCharacter((Core - Who->GetActorLocation()).GetSafeNormal2D() * 900.f + Up * 780.f, true, true);
		}
	}
	if (Age >= Jerk && Age < Break)
	{
		const float T = Age - Jerk, Strain = Ease((T - 0.45f) / 0.9f);
		int32 I = 0;
		for (FCatch& C : Catches)
		{
			++I;
			ACombatCharacter* Who = C.Who.Get();
			if (!Who || Who->IsDead()) { continue; }
			Strap(C, 0.4f + 0.6f * Strain, T + I);
			if (!Who->IsMassive())
			{
				const FVector Off = C.Spot - Core;
				const float Far = FMath::Max(330.f, 0.5f * float(Off.Size2D()));
				const FVector Want = Core + Off.GetSafeNormal2D() * Far + Up * (175.f + 45.f * Rnd(I * 3) + 13.f * FMath::Sin(Age * 3.4f + I * 2.f));
				UCharacterMovementComponent* Move = Who->GetCharacterMovement();
				const FVector V = ((Want - Who->GetActorLocation()) * (4.5f + 4.f * Ease(T / 0.3f))).GetClampedToMaxSize(1500.);
				if (!Move->IsMovingOnGround()) { Move->Velocity = FMath::Lerp(Move->Velocity, V, 1.f - FMath::Exp(-16.f * Dt)) + Up * (Gravity * Move->GravityScale * Dt); }
			}
			for (int32 Id : C.Lines) { Loom->SetLoad(Id, 1.1f + 0.4f * Strain); }
			for (int32 Id : C.Coils) { Loom->SetLoad(Id, 0.3f + 0.8f * Strain); }
		}
		// The lines hum, louder and brighter up to the break.
		const int32 Beat = FMath::FloorToInt(T / 0.12f);
		if (T > 0.25f && Beat != FMath::FloorToInt((T - Dt) / 0.12f))
		{
			for (int32 K = 0; K < Web.Num(); ++K) { if ((K + Beat) % 3 == 0) { Loom->Pluck(Web[K], 2.5f + 5.5f * Strain); Loom->SetLoad(Web[K], 0.7f + 0.8f * Strain); } }
			Hero->CameraKick(0.7f + 1.6f * Strain);
		}
	}
	if (Age >= Break && Step == 0)
	{
		Step = 1;
		int32 I = 0;
		for (int32& Id : Web)
		{
			const FVector Kick = (Loom->GetTip(Id) - Core).GetSafeNormal() * 220.f + Up * (120.f + 260.f * Rnd(I * 3));
			if (++I % 2 == 0) { Loom->Tear(Id, Kick, 0.4f + 0.14f * Rnd(I)); }
			else { Loom->Release(Id, 0.4f + 0.14f * Rnd(I), false, Kick); }
		}
		for (FCatch& C : Catches)
		{
			for (int32& Id : C.Lines) { Loom->Release(Id, 0.42f, false, Up * 200.f); }
			TearLoose(C, 1.5f);
			Untie(C);
		}
		if (Snap) { Snap(); }
		const FVector Floor = Ground(Hero.Get(), Core);
		APowerEffect::Billow(World, Floor, 430.f);
		AGroundScar::Leave(World, Floor + Up * 30.f, 300.f, 9.f, FLinearColor::Black);
		AHeroCinema::Impact(this, Core, 1.25f);
		AHeroFX::Sound(World, Core, EHeroCue::Rupture, 0.85f);
		Loom->Fray(HandAt(0), Up * 0.4f, 22, 520.f, 26.f);
		Loom->Fray(HandAt(1), Up * 0.4f, 22, 520.f, 26.f);
		Hero->CameraKick(9.f);
		if (AHeroCinema* Cam = AHeroCinema::Get(this)) { Cam->AddTrauma(0.35f); Cam->Slow(0.3f, 0.45f); }
	}
	if (Age > Break + 0.22f) { Destroy(); }
}
