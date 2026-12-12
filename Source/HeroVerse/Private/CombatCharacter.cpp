#include "CombatCharacter.h"

#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "HeroCombat.h"
#include "TimerManager.h"
#include "TimeStop.h"

ACombatCharacter::ACombatCharacter()
{
	PrimaryActorTick.bCanEverTick = true;
}

void ACombatCharacter::BeginPlay()
{
	Super::BeginPlay();
	Health = MaxHealth;
}

bool ACombatCharacter::IsStunned() const
{
	return GetWorld() && GetWorld()->GetTimeSeconds() < StunUntil;
}

bool ACombatCharacter::IsInvulnerable() const
{
	return GetWorld() && GetWorld()->GetTimeSeconds() < InvulnerableUntil;
}

void ACombatCharacter::SetInvulnerable(float Seconds)
{
	InvulnerableUntil = FMath::Max(InvulnerableUntil, GetWorld()->GetTimeSeconds() + Seconds);
}

float ACombatCharacter::ReceiveHit(const FCombatHit& Hit, AActor* Source)
{
	if (IsDead() || IsInvulnerable())
	{
		return 0.f;
	}

	const float Raw = Hit.Damage * 100.f / (100.f + FMath::Max(0.f, Defense));
	const float Dealt = FMath::Min(Health, ModifyIncomingDamage(Raw, Hit, Source));
	if (Dealt <= 0.f)
	{
		return 0.f;
	}

	UWorld* World = GetWorld();
	Health -= Dealt;
	LastDamageTime = World->GetTimeSeconds();
	StunUntil = FMath::Max(StunUntil, World->GetTimeSeconds() + Hit.StunTime);
	if (!Hit.Knockback.IsNearlyZero())
	{
		LaunchCharacter(Hit.Knockback, true, Hit.Knockback.Z > 0.f);
	}

	ACombatCharacter* Attacker = Cast<ACombatCharacter>(Source);
	if (Attacker)
	{
		Attacker->OnDealtDamage(Dealt, this);
	}
	if (Hit.HitStop > 0.f)
	{
		ApplyHitStop(Hit.HitStop, Attacker);
	}
	HeroCombat::RecordDamage(World, GetActorLocation() + FVector(0.f, 0.f, 100.f), Dealt, Team == ECombatTeam::Enemies);

	if (IsDead())
	{
		OnDied(Source);
	}
	return Dealt;
}

void ACombatCharacter::ApplyHitStop(float Seconds, ACombatCharacter* Other)
{
	// Freeze both sides for a moment; the timer runs on real-ish time because global dilation is untouched.
	// (Someone frozen by the time stop stays frozen.)
	CustomTimeDilation = FMath::Min(CustomTimeDilation, 0.05f);
	if (Other)
	{
		Other->CustomTimeDilation = FMath::Min(Other->CustomTimeDilation, 0.05f);
	}
	TWeakObjectPtr<ACombatCharacter> Self(this), Them(Other);
	FTimerHandle Handle;
	GetWorldTimerManager().SetTimer(Handle, [Self, Them]()
	{
		for (const TWeakObjectPtr<ACombatCharacter>& Who : { Self, Them })
		{
			if (Who.IsValid())
			{
				const UTimeStop* TimeStop = Who->GetWorld()->GetSubsystem<UTimeStop>();
				Who->CustomTimeDilation = TimeStop ? TimeStop->GetBaseDilation(Who.Get()) : 1.f;
			}
		}
	}, Seconds, false);
}
