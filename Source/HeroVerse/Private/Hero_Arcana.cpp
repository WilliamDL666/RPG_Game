#include "Hero_Prime.h"

#include "Components/CapsuleComponent.h"
#include "EnemyCharacter.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "HeroCombat.h"
#include "HeroFX.h"
#include "PowerEffect.h"
#include "TimerManager.h"

// Chain lightning, meteors, orbiting blades, the Aegis dome and the frost nova.

void AHero_Prime::CastChain()
{
	const FVector Hand = GetMesh()->GetSocketLocation(TEXT("hand_r"));
	ACombatCharacter* First = FindTargetInFront(2800.f, 0.6f);
	if (!First)
	{
		// Nobody there: the bolt grounds itself on whatever the crosshair is over.
		const FVector Ground = GetAimPoint(2400.f);
		APowerEffect::Play(EPowerEffect::Bolt, this, Hand, 1.35f, nullptr, Ground, -1.f);
		ApplyRadialPush(Ground, 260.f, 700.f);
		return;
	}
	TArray<TWeakObjectPtr<ACombatCharacter>> Links = { First };
	while (Links.Num() < 6)
	{
		ACombatCharacter* Next = nullptr;
		for (ACombatCharacter* Enemy : HeroCombat::FindEnemies(this, Links.Last()->GetActorLocation(), 1100.f))
		{
			if (!Links.Contains(Enemy)) { Next = Enemy; break; }
		}
		if (!Next) { break; }
		Links.Add(Next);
	}
	const TWeakObjectPtr<AHero_Prime> Self(this);
	for (int32 i = 0; i < Links.Num(); ++i)
	{
		const TWeakObjectPtr<ACombatCharacter> From = i ? Links[i - 1] : nullptr;
		const TWeakObjectPtr<ACombatCharacter> To = Links[i];
		auto Strike = [Self, From, To, i]()
		{
			if (!Self.IsValid() || !To.IsValid()) { return; }
			const FVector Start = i == 0 ? Self->GetMesh()->GetSocketLocation(TEXT("hand_r")) : From.IsValid() ? From->GetActorLocation() : To->GetActorLocation() + FVector(0.f, 0.f, 500.f);
			APowerEffect::Play(EPowerEffect::Bolt, Self.Get(), Start, 1.35f, To->GetRootComponent(), To->GetActorLocation(), i == 0 ? -1.f : 1.f);
			FCombatHit Hit = Self->MakeHit(22.f * FMath::Pow(0.88f, i), 0.8f);
			Hit.Knockback = FVector(0.f, 0.f, 260.f);
			To->ReceiveHit(Hit, Self.Get());
			AHeroFX::Sound(Self->GetWorld(), To->GetActorLocation(), EHeroCue::Strike, 1.3f + 0.08f * i);
			Self->AddCameraShake(3.f);
		};
		if (i == 0) { Strike(); }
		else
		{
			FTimerHandle Handle;
			GetWorldTimerManager().SetTimer(Handle, Strike, 0.085f * i, false);
		}
	}
}

void AHero_Prime::CastMeteors()
{
	UWorld* World = GetWorld();
	const ACombatCharacter* Target = FindTargetInFront(4500.f, 0.8f);
	FVector Centre = Target ? Target->GetActorLocation() : GetAimPoint(4500.f);
	// Aimed at the sky or a wall: bring it down to whatever is underneath.
	FHitResult Floor;
	const FCollisionQueryParams Query(SCENE_QUERY_STAT(MeteorGround), false, this);
	auto Land = [&](const FVector& At)
	{
		return World->LineTraceSingleByChannel(Floor, At + FVector(0.f, 0.f, 150.f), At - FVector(0.f, 0.f, 6000.f), ECC_WorldStatic, Query) ? Floor.ImpactPoint : At;
	};
	Centre = Land(Centre);
	const FVector Away = GetCameraForward();
	const FVector Side = FVector::CrossProduct(FVector::UpVector, Away);
	const TWeakObjectPtr<AHero_Prime> Self(this);
	for (int32 i = 0; i < 8; ++i)
	{
		const float Angle = i * 2.4f;
		const FVector At = i == 0 ? Centre : Land(Centre + FVector(FMath::Cos(Angle), FMath::Sin(Angle), 0.f) * (170.f + 62.f * i));
		if (i && FVector::Dist2D(At, GetActorLocation()) < 480.f) { continue; } // not on our own head
		// In from ahead and high, where the player can watch it come; steeper if a tower is in the way.
		FVector Sky = At;
		for (const float Slant : { 2700.f, 1700.f, 700.f })
		{
			Sky = At + FVector(0.f, 0.f, 2400.f) + Away * Slant + Side * (420.f * FMath::Sin(i * 1.7f));
			if (!World->LineTraceTestByChannel(At + FVector(0.f, 0.f, 200.f), Sky, ECC_WorldStatic, Query)) { break; }
		}
		const float Size = i == 0 ? 1.5f : FMath::FRandRange(0.7f, 1.05f);
		FTimerHandle Fall, Hit;
		GetWorldTimerManager().SetTimer(Fall, [Self, At, Sky, Size]()
		{
			if (Self.IsValid()) { APowerEffect::Play(EPowerEffect::Meteor, Self.Get(), At, 1.75f, nullptr, Sky, Size); }
		}, 0.02f + 0.16f * i, false);
		GetWorldTimerManager().SetTimer(Hit, [Self, At, Size]()
		{
			if (!Self.IsValid()) { return; }
			Self->HitArea(At + FVector(0.f, 0.f, 60.f), 330.f * Size, 26.f * Size, 700.f, 520.f, 0.9f);
			AHeroFX::Sound(Self->GetWorld(), At, EHeroCue::Rupture, 0.95f / Size);
			Self->AddCameraShake(6.f * Size);
		}, 0.02f + 0.16f * i + APowerEffect::MeteorFall, false);
	}
}

void AHero_Prime::StartBlades()
{
	if (BladeAura.IsValid()) { BladeAura->Finish(0.1f); }
	BladesRemaining = 7.f;
	BladeTick = 0.35f;
	BladeAura = APowerEffect::Play(EPowerEffect::Blades, this, GetActorLocation(), BladesRemaining);
	if (BladeAura.IsValid()) { BladeAura->SetHue(HeroColor); }
}

void AHero_Prime::StartAegis()
{
	if (AegisAura.IsValid()) { AegisAura->Finish(0.1f); }
	AegisRemaining = 5.f;
	AegisTick = 0.f;
	SetInvulnerable(AegisRemaining);
	AegisAura = APowerEffect::Play(EPowerEffect::Aegis, this, GetActorLocation(), AegisRemaining);
	if (AegisAura.IsValid()) { AegisAura->SetHue(HeroColor); }
}

float AHero_Prime::ReceiveHit(const FCombatHit& Hit, AActor* Source)
{
	// The dome takes it: show where.
	if (AegisRemaining > 0.f && AegisAura.IsValid())
	{
		if (Source) { AegisAura->Struck(Source->GetActorLocation()); }
		else if (!Hit.Knockback.IsNearlyZero()) { AegisAura->Struck(GetActorLocation() - Hit.Knockback.GetSafeNormal2D() * 300.f + FVector(0.f, 0.f, 60.f)); }
	}
	return Super::ReceiveHit(Hit, Source);
}

void AHero_Prime::CastFrost()
{
	const FVector Feet = GetActorLocation() - FVector(0.f, 0.f, GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
	APowerEffect::Play(EPowerEffect::Frost, this, Feet, 6.6f, nullptr, FVector::ZeroVector, 720.f);
	for (ACombatCharacter* Enemy : HeroCombat::FindEnemies(this, GetActorLocation(), 800.f))
	{
		FCombatHit Hit = MakeHit(16.f, 0.3f);
		Hit.HitStop = 0.f;
		Enemy->ReceiveHit(Hit, this);
		if (AEnemyCharacter* Bot = Cast<AEnemyCharacter>(Enemy); Bot && !Bot->IsDead())
		{
			Bot->Bind(3.2f);
			Bot->GetCharacterMovement()->StopMovementImmediately();
			// A block of ice closes over each one.
			const FVector Base = Bot->GetActorLocation() - FVector(0.f, 0.f, Bot->GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
			APowerEffect::Play(EPowerEffect::Frost, this, Base, 5.6f, nullptr, FVector::ZeroVector, 62.f);
		}
	}
	AHeroFX::Sound(GetWorld(), Feet, EHeroCue::Breaker, 1.5f);
	AddCameraShake(7.f);
}

void AHero_Prime::TickArcana(float Dt)
{
	if (BladesRemaining > 0.f)
	{
		BladesRemaining -= Dt;
		BladeTick -= Dt;
		if (IsDead()) { BladesRemaining = 0.f; }
		if (BladeTick <= 0.f)
		{
			BladeTick = 0.24f;
			for (ACombatCharacter* Enemy : HeroCombat::FindEnemies(this, GetActorLocation(), 290.f))
			{
				FCombatHit Cut = MakeHit(8.f, 0.18f);
				Cut.HitStop = 0.f;
				Cut.Knockback = (Enemy->GetActorLocation() - GetActorLocation()).GetSafeNormal2D() * 140.f;
				Enemy->ReceiveHit(Cut, this);
				if (BladeAura.IsValid()) { BladeAura->Struck(Enemy->GetActorLocation() + FVector(0.f, 0.f, 30.f)); }
			}
		}
		if (BladesRemaining <= 0.f && BladeAura.IsValid()) { BladeAura->Finish(0.3f); }
	}
	if (AegisRemaining > 0.f)
	{
		AegisRemaining -= Dt;
		AegisTick -= Dt;
		if (AegisTick <= 0.f)
		{
			AegisTick = 0.3f;
			for (ACombatCharacter* Enemy : HeroCombat::FindEnemies(this, GetActorLocation(), 250.f))
			{
				FCombatHit Shove = MakeHit(5.f, 0.5f);
				Shove.HitStop = 0.f;
				Shove.Knockback = (Enemy->GetActorLocation() - GetActorLocation()).GetSafeNormal2D() * 900.f + FVector(0.f, 0.f, 260.f);
				Enemy->ReceiveHit(Shove, this);
				if (AegisAura.IsValid()) { AegisAura->Struck(Enemy->GetActorLocation()); }
			}
		}
	}
}

void AHero_Prime::EndArcana()
{
	if (BladeAura.IsValid()) { BladeAura->Finish(0.15f); }
	if (AegisAura.IsValid()) { AegisAura->Finish(0.15f); }
	if (AegisRemaining > 0.f) { InvulnerableUntil = GetWorld()->GetTimeSeconds() + 0.3f; }
	BladesRemaining = AegisRemaining = 0.f;
}
