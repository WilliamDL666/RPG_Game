#include "EnergyDisc.h"

#include "CombatCharacter.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "EnergyFx.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "HeroCinema.h"
#include "HeroCombat.h"
#include "HeroFX.h"
#include "Materials/MaterialInstanceDynamic.h"

AEnergyDisc::AEnergyDisc()
{
	PrimaryActorTick.bCanEverTick = true;
	Body = CreateDefaultSubobject<USphereComponent>(TEXT("Body"));
	Body->InitSphereRadius(15.f);
	Body->SetCollisionObjectType(ECC_WorldDynamic);
	Body->SetCollisionResponseToAllChannels(ECR_Block);
	Body->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
	Body->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Body->SetCanEverAffectNavigation(false);
	RootComponent = Body;
	Blade = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Blade"));
	Blade->SetupAttachment(Body);
	Blade->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Blade->SetCanEverAffectNavigation(false);
}

void AEnergyDisc::BeginPlay()
{
	Super::BeginPlay();
	Blade->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Game/HeroVerse/Cinema/SM_EnDisc.SM_EnDisc")));
	if (UMaterialInterface* Look = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/HeroVerse/Cinema/M_EnBlade.M_EnBlade")))
	{
		Steel = UMaterialInstanceDynamic::Create(Look, this);
		Blade->SetMaterial(0, Steel);
	}
	Stow(GetOwner());
}

void AEnergyDisc::EndPlay(const EEndPlayReason::Type Reason)
{
	if (Tail.IsValid()) { Tail->Finish(.1f); }
	Super::EndPlay(Reason);
}

FVector AEnergyDisc::Palm() const
{
	const ACharacter* Hero = Cast<ACharacter>(HolderActor.Get());
	if (!Hero || !Hero->GetMesh()) { return HolderActor.IsValid() ? HolderActor->GetActorLocation() : GetActorLocation(); }
	return Hero->GetMesh()->GetSocketLocation(TEXT("hand_r"));
}

void AEnergyDisc::Stow(AActor* Holder)
{
	if (Tail.IsValid()) { Tail->Finish(.12f); }
	Tail.Reset();
	HolderActor = Holder;
	State = EState::Held;
	DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
	Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	SetActorHiddenInGame(true);
}

void AEnergyDisc::Forge()
{
	if (State != EState::Held) { return; }
	State = EState::Forging;
	StateTime = 0.f;
	Heat = 1.15f;
	SetActorHiddenInGame(false);
	Show(0.f);
}

void AEnergyDisc::Throw(const FVector& Way, const TArray<ACombatCharacter*>& Enemies, float Damage)
{
	if (!IsHeld()) { return; }
	Targets.Reset();
	Struck.Reset();
	for (ACombatCharacter* Enemy : Enemies) { Targets.Add(Enemy); }
	HitDamage = Damage;
	const FVector Aim = Way.GetSafeNormal(SMALL_NUMBER, FVector::ForwardVector);
	const FVector Right = (FVector::UpVector ^ Aim).GetSafeNormal(SMALL_NUMBER, FVector::RightVector);
	// Leaves wide of the target and bends in, the way a disc flies.
	Turn = 1.f;
	Dir = Targets.IsEmpty() ? Aim : (Aim + Right * .30 + FVector(0, 0, .05)).GetSafeNormal();
	SetActorLocation(Palm() + Aim * 34.);
	State = EState::Out;
	StateTime = Flown = Total = 0.f;
	Bounces = 0;
	Heat = 1.f;
	SetActorHiddenInGame(false);
	Body->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	Tail = AEnergyFx::Wake(this);
	Show(0.f);
}

void AEnergyDisc::Show(float Dt)
{
	const float Rate = State == EState::Stuck ? 0.f : State == EState::Forging ? 26.f * FMath::Min(1.f, StateTime / .15f) : 52.f;
	Spin += Rate * Dt;
	Heat = FMath::FInterpTo(Heat, State == EState::Back ? .52f : .62f, Dt, 2.2f);
	FVector Want = Wall;
	if (State != EState::Stuck)
	{
		// Banked into the turn and tipped back, so the camera behind sees the face and not just the rim.
		const FVector Right = (FVector::UpVector ^ Dir).GetSafeNormal(SMALL_NUMBER, FVector::RightVector), Over = Dir ^ Right;
		Want = (Over * .74 - Right * (.42 * Turn) - Dir * (State == EState::Back ? -.5 : .5)).GetSafeNormal();
		if (State == EState::Forging) { Want = (FVector::UpVector * .5 - Dir * .8 + Right * .3).GetSafeNormal(); }
	}
	Plane = State == EState::Stuck || Dt <= 0.f ? Want : FMath::Lerp(Plane, Want, FMath::Min(1.f, Dt * 13.f)).GetSafeNormal(SMALL_NUMBER, Want);
	const FQuat Base = FRotationMatrix::MakeFromZX(Plane, Dir).ToQuat();
	FVector Shiver = FVector::ZeroVector;
	if (State == EState::Stuck) { Shiver = Plane * (FMath::Sin(StateTime * 260.f) * 1.5f * FMath::Exp(-StateTime * 14.f)); }
	Blade->SetWorldLocationAndRotation(GetActorLocation() + Shiver, Base * FQuat(FVector::UpVector, Spin));
	Blade->SetWorldScale3D(FVector(State == EState::Forging ? FMath::Lerp(.25f, 1.f, FMath::InterpEaseOut(0.f, 1.f, FMath::Min(1.f, StateTime / .17f), 2.f)) : 1.f));
	if (Steel) { Steel->SetScalarParameterValue(TEXT("Heat"), Heat); }
}

void AEnergyDisc::Tick(float Dt)
{
	Super::Tick(Dt);
	if (State == EState::Held) { return; }
	const AActor* Holder = HolderActor.Get();
	if (!Holder) { Destroy(); return; }
	StateTime += Dt;
	Total += Dt;
	if (Total > 5.f && State != EState::Forging) { Stow(HolderActor.Get()); return; }
	switch (State)
	{
	case EState::Forging:
		Dir = Holder->GetActorForwardVector();
		SetActorLocation(Palm() + Dir * 20.);
		if (StateTime > .6f) { Stow(HolderActor.Get()); return; } // the throw never came
		break;
	case EState::Stuck:
		if (StateTime > StuckFor)
		{
			DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
			AEnergyFx::Spray(GetWorld(), GetActorLocation(), Palm() - GetActorLocation(), Palm() - GetActorLocation(), .35f);
			State = EState::Back;
			StateTime = 0.f;
			// Torn loose upwards, then it comes round.
			Dir = ((Palm() - GetActorLocation()).GetSafeNormal() * .55 + FVector(0, 0, .5) + (FVector::UpVector ^ Dir).GetSafeNormal() * .55).GetSafeNormal();
			Turn = -1.f;
		}
		break;
	default:
		Fly(Dt);
		break;
	}
	if (State != EState::Held) { Show(Dt); }
}

void AEnergyDisc::Fly(float Dt)
{
	const float Pace = State == EState::Back ? Speed * FMath::Min(1.15f, .35f + StateTime * 3.4f) : Speed;
	const int32 Steps = FMath::Clamp(FMath::CeilToInt(Pace * Dt / 26.f), 1, 8);
	const float Slice = Dt / Steps;
	for (int32 K = 0; K < Steps; ++K)
	{
		FVector At = GetActorLocation();
		if (State == EState::Out)
		{
			while (Targets.Num() && (!Targets[0].IsValid() || Targets[0]->IsDead())) { Targets.RemoveAt(0); }
			if (Targets.Num())
			{
				ACombatCharacter* Enemy = Targets[0].Get();
				const FVector Aim = Enemy->GetActorLocation() + FVector(0, 0, 26), To = Aim - At;
				const double Left = To.Size();
				// Bends harder the closer it gets, so it always arrives.
				Dir = FMath::Lerp(Dir, To / FMath::Max(Left, 1.), FMath::Clamp(Slice * (5.5 + 5200. / FMath::Max(Left, 40.)), 0., 1.)).GetSafeNormal(SMALL_NUMBER, Dir);
				if (Left < 52.)
				{
					Targets.RemoveAt(0);
					Strike(Enemy, Aim - To.GetSafeNormal() * 24.);
					if (State != EState::Out) { return; }
					continue;
				}
			}
			FHitResult Hit;
			SetActorLocation(At + Dir * Pace * Slice, true, &Hit);
			Flown += Pace * Slice;
			if (Hit.bBlockingHit)
			{
				UPrimitiveComponent* Solid = Hit.GetComponent();
				if (Solid && Solid->IsSimulatingPhysics()) { Solid->AddImpulse(Dir * Push + FVector(0, 0, 300), NAME_None, true); }
				const FVector N = Hit.ImpactNormal, Off = Dir.MirrorByVector(N).GetSafeNormal();
				const bool bGlance = FMath::Abs(Dir.Dot(N)) < .74 || Targets.Num() || (Solid && Solid->IsSimulatingPhysics());
				Heat = 1.2f;
				AEnergyFx::Spray(GetWorld(), Hit.ImpactPoint, bGlance ? Off : N, N, 1.f);
				AHeroFX::Sound(GetWorld(), Hit.ImpactPoint, EHeroCue::Strike, 1.5f);
				if (bGlance && ++Bounces <= 3) { Dir = Off; Turn = -Turn; SetActorLocation(GetActorLocation() + N * 3.); }
				else { Bite(nullptr, Hit.ImpactPoint, N, .30f); return; }
			}
			// Enemies it merely brushes past are cut too.
			ACombatCharacter* Thrower = Cast<ACombatCharacter>(HolderActor.Get());
			if (Thrower && K == 0)
			{
				for (ACombatCharacter* Enemy : HeroCombat::FindEnemies(Thrower, GetActorLocation(), 105.f))
				{
					if (!Struck.Contains(Enemy) && !Targets.Contains(Enemy)) { Strike(Enemy, GetActorLocation()); if (State != EState::Out) { return; } }
				}
			}
			if (Flown > MaxDistance) { State = EState::Back; StateTime = 0.f; Turn = -1.f; }
		}
		else
		{
			const FVector Aim = Palm(), To = Aim - At;
			const double Left = To.Size();
			if (Left < FMath::Max(70.f, Pace * Slice * 1.2f))
			{
				if (AHeroCinema* Cam = AHeroCinema::Get(this)) { Cam->AddTrauma(.12f); }
				AHeroFX::Sound(GetWorld(), Aim, EHeroCue::Fold, 1.7f);
				Stow(HolderActor.Get());
				return;
			}
			Dir = FMath::Lerp(Dir, To / Left, FMath::Clamp(Slice * (4. + 4200. / Left + StateTime * 9.), 0., 1.)).GetSafeNormal(SMALL_NUMBER, Dir);
			SetActorLocation(At + Dir * Pace * Slice);
		}
		if (Tail.IsValid()) { Tail->Trace(GetActorLocation(), (Dir ^ Plane).GetSafeNormal() * 29.); }
	}
}

void AEnergyDisc::Strike(ACombatCharacter* Enemy, const FVector& At)
{
	ACombatCharacter* Thrower = Cast<ACombatCharacter>(HolderActor.Get());
	if (!Thrower || !Enemy || Struck.Contains(Enemy)) { return; }
	Struck.Add(Enemy);
	const bool bLast = Targets.IsEmpty();
	const FVector In = Dir;
	FCombatHit Hit;
	Hit.Damage = HitDamage;
	Hit.StunTime = .8f;
	Hit.HitStop = bLast ? .10f : .06f;
	Hit.Knockback = Dir.GetSafeNormal2D() * (bLast ? 420.f : 700.f) + FVector(0, 0, bLast ? 160.f : 250.f);
	Heat = 1.25f;
	FVector Next = FVector::ZeroVector;
	if (!bLast && Targets[0].IsValid()) { Next = (Targets[0]->GetActorLocation() - At).GetSafeNormal(); }
	AEnergyFx::Spray(GetWorld(), At, bLast ? -In * .6 + FVector(0, 0, .5) : (In + Next).GetSafeNormal(SMALL_NUMBER, In), -In, bLast ? 1.35f : 1.f);
	AHeroCinema::Impact(this, At, .3f);
	Enemy->ReceiveHit(Hit, Thrower);
	if (bLast) { Bite(Enemy->IsDead() ? nullptr : Enemy->GetMesh(), At, -In, .26f); return; }
	// Off this one towards the next, the long way round.
	Turn = -Turn;
	Dir = (Next + (FVector::UpVector ^ Next).GetSafeNormal() * (.42 * Turn) + FVector(0, 0, .10)).GetSafeNormal(SMALL_NUMBER, In);
}

void AEnergyDisc::Bite(USceneComponent* In, const FVector& At, const FVector& Normal, float Seconds)
{
	State = EState::Stuck;
	StateTime = 0.f;
	StuckFor = Seconds;
	Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	// Edge first: the blade stands out of the cut with a third of it buried.
	const FVector Side = (Normal ^ FVector::UpVector).GetSafeNormal(SMALL_NUMBER, FVector::RightVector);
	Wall = (Side * .55 + (Side ^ Normal) * .83).GetSafeNormal();
	SetActorLocation(At + Normal * (In ? 15. : 17.));
	const USkeletalMeshComponent* Flesh = Cast<USkeletalMeshComponent>(In);
	if (In) { AttachToComponent(In, FAttachmentTransformRules::KeepWorldTransform, Flesh ? Flesh->FindClosestBone(At) : NAME_None); }
}
