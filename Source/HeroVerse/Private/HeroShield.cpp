#include "HeroShield.h"

#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "CombatCharacter.h"
#include "HeroCombat.h"
#include "HeroVisuals.h"
#include "Hero_Prime.h"
#include "PowerEffect.h"

namespace
{
	// Ring layout from the outside in: radius in cm, how far it sits in front, color.
	struct FShieldRing { float Radius; float Front; FLinearColor Color; };
	const FShieldRing Rings[] = {
		{ 38.f, 0.0f, FLinearColor(0.6f, 0.03f, 0.03f) },
		{ 30.f, 0.6f, FLinearColor(0.85f, 0.85f, 0.85f) },
		{ 22.f, 1.2f, FLinearColor(0.6f, 0.03f, 0.03f) },
		{ 14.f, 1.8f, FLinearColor(0.03f, 0.08f, 0.45f) },
	};

	// Back-mounted position relative to the holder's capsule.
	const FVector StowOffset(-24.f, 0.f, 25.f);
}

AHeroShield::AHeroShield()
{
	PrimaryActorTick.bCanEverTick = true;

	Collision = CreateDefaultSubobject<USphereComponent>(TEXT("Collision"));
	Collision->InitSphereRadius(32.f);
	Collision->SetCollisionObjectType(ECC_WorldDynamic);
	Collision->SetCollisionResponseToAllChannels(ECR_Block);
	Collision->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
	Collision->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	Collision->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	RootComponent = Collision;

	Spinner = CreateDefaultSubobject<USceneComponent>(TEXT("Spinner"));
	Spinner->SetupAttachment(Collision);
}

void AHeroShield::BeginPlay()
{
	Super::BeginPlay();

	// Shield face points along +X. The engine cylinder's axis is Z, so pitch each disc 90 degrees.
	const bool bEnergy=Cast<AHero_Prime>(GetOwner())!=nullptr;
	for (const FShieldRing& Ring : Rings)
	{
		const float Diameter = Ring.Radius * 2.f / 100.f;
		HeroVisuals::AddPart(this, Spinner, NAME_None, HeroVisuals::Cylinder(),
			FVector(Ring.Front, 0.f, 0.f), FRotator(90.f, 0.f, 0.f), FVector(Diameter, Diameter, 0.03f),
			HeroVisuals::MakeSolid(this, bEnergy ? (Ring.Radius>35.f ? FLinearColor(.93f,.28f,.025f) : FLinearColor(.04f,.052f,.081f)) : Ring.Color, 0.9f, 0.3f));
	}
	if(bEnergy) {return;}
	// Center star, approximated by three crossed bars.
	for (float Roll : { 0.f, 72.f, 144.f })
	{
		HeroVisuals::AddPart(this, Spinner, NAME_None, HeroVisuals::Cube(),
			FVector(2.6f, 0.f, 0.f), FRotator(0.f, 0.f, Roll), FVector(0.01f, 0.2f, 0.04f),
			HeroVisuals::MakeSolid(this, FLinearColor(0.9f, 0.9f, 0.9f), 0.9f, 0.3f));
	}
}

void AHeroShield::Stow(AActor* Holder)
{
	if(Wake.IsValid()) {Wake->Finish(); Wake.Reset();}
	HolderActor = Holder;
	State = EState::Held;
	SetFlying(false);
	AttachToActor(Holder, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
	// Face points backwards, away from the holder.
	SetActorRelativeLocation(StowOffset);
	SetActorRelativeRotation(FRotator(0.f, 180.f, 0.f));
	Spinner->SetRelativeRotation(FRotator::ZeroRotator);
}

void AHeroShield::Throw(const FVector& Direction, const TArray<ACombatCharacter*>& InTargets, float Damage)
{
	if (State != EState::Held)
	{
		return;
	}
	Targets.Reset();
	for (ACombatCharacter* Target : InTargets)
	{
		Targets.Add(Target);
	}
	AlreadyHit.Reset();
	HitDamage = Damage;
	DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
	FlyDirection = Direction.GetSafeNormal();
	SetActorRotation(FlyDirection.Rotation());
	Travelled = 0.f;
	Bounces = 0;
	State = EState::Outgoing;
	SetFlying(true);
	if(Cast<AHero_Prime>(HolderActor.Get()))
	{
		Spinner->SetRelativeRotation(FRotator(72,0,0));
		Wake=APowerEffect::Play(EPowerEffect::Disc,this,GetActorLocation(),0.f,Spinner);
	}
}

void AHeroShield::SetFlying(bool bFlying)
{
	Collision->SetCollisionEnabled(bFlying ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
}

void AHeroShield::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (State == EState::Held)
	{
		return;
	}

	AActor* Holder = HolderActor.Get();
	if (!Holder)
	{
		Destroy();
		return;
	}

	// Frisbee spin, face toward the direction of travel tipped flat.
	Spinner->AddLocalRotation(FRotator(0.f, 0.f, 1440.f * DeltaSeconds));

	if (State == EState::Outgoing)
	{
		// Homing: chase the next target in the list, ricochet to the one after.
		while (Targets.Num() > 0 && (!Targets[0].IsValid() || Targets[0]->IsDead()))
		{
			Targets.RemoveAt(0);
		}
		if (Targets.Num() > 0)
		{
			const FVector Aim = Targets[0]->GetActorLocation() + FVector(0.f, 0.f, 30.f);
			FlyDirection = (Aim - GetActorLocation()).GetSafeNormal();
			if (FVector::Dist(Aim, GetActorLocation()) < 120.f)
			{
				StrikeEnemiesNear(Aim);
				Targets.RemoveAt(0);
				if (Targets.Num() == 0)
				{
					State = EState::Returning;
				}
				return;
			}
		}
		StrikeEnemiesNear(GetActorLocation());
		const FVector Step = FlyDirection * ThrowSpeed * DeltaSeconds;
		FHitResult Hit;
		SetActorLocation(GetActorLocation() + Step, true, &Hit);
		Travelled += Step.Size();

		if (Hit.bBlockingHit)
		{
			if (UPrimitiveComponent* Comp = Hit.GetComponent(); Comp && Comp->IsSimulatingPhysics())
			{
				Comp->AddImpulse(FlyDirection * HitPushSpeed + FVector(0.f, 0.f, 300.f), NAME_None, true);
			}
			// Ricochet, like the comics.
			if(Wake.IsValid()) {APowerEffect::Play(EPowerEffect::Contact,this,Hit.ImpactPoint,.31f);}
			FlyDirection = FlyDirection.MirrorByVector(Hit.ImpactNormal).GetSafeNormal();
			SetActorRotation(FlyDirection.Rotation());
			if (++Bounces > MaxBounces)
			{
				State = EState::Returning;
			}
		}
		if (Travelled > MaxDistance)
		{
			State = EState::Returning;
		}
		return;
	}

	// Returning: home in on the holder, passing through anything in the way.
	const FVector Target = Holder->GetActorLocation() + FVector(0.f, 0.f, 40.f);
	const FVector ToTarget = Target - GetActorLocation();
	const float Dist = ToTarget.Size();
	const float StepLength = ReturnSpeed * DeltaSeconds;
	if (Dist <= FMath::Max(StepLength, 80.f))
	{
		Stow(Holder);
		return;
	}
	SetActorLocation(GetActorLocation() + ToTarget / Dist * StepLength);
}

void AHeroShield::StrikeEnemiesNear(const FVector& Where)
{
	ACombatCharacter* Thrower = Cast<ACombatCharacter>(HolderActor.Get());
	if (!Thrower)
	{
		return;
	}
	for (ACombatCharacter* Enemy : HeroCombat::FindEnemies(Thrower, Where, 130.f))
	{
		if (AlreadyHit.Contains(Enemy))
		{
			continue;
		}
		AlreadyHit.Add(Enemy);
		FCombatHit Hit;
		Hit.Damage = HitDamage;
		Hit.StunTime = 0.8f;
		Hit.HitStop = 0.06f;
		Hit.Knockback = FlyDirection.GetSafeNormal2D() * 700.f + FVector(0.f, 0.f, 250.f);
		Enemy->ReceiveHit(Hit, Thrower);
		if(Wake.IsValid()) {APowerEffect::Play(EPowerEffect::Contact,this,Where,.34f);}
	}
}
