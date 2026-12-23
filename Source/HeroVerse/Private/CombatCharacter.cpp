#include "CombatCharacter.h"

#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "FluidMesh.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "HeroCombat.h"
#include "TimerManager.h"
#include "TimeStop.h"

ACombatCharacter::ACombatCharacter()
	: Super(FObjectInitializer::Get().SetDefaultSubobjectClass<UFluidMesh>(ACharacter::MeshComponentName))
{
	PrimaryActorTick.bCanEverTick = true;
}

void ACombatCharacter::BeginPlay()
{
	Super::BeginPlay();
	Health = MaxHealth;
	// Bodies never push the camera: a robot stepping behind the hero used to shove the view inside the armour.
	GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	GetMesh()->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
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
	if (!IsMassive()) { StunUntil = FMath::Max(StunUntil, World->GetTimeSeconds() + Hit.StunTime); }
	if (!Hit.Knockback.IsNearlyZero() && !IsMassive())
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
	// New hits can extend a freeze, but an older timer must never clear it early.
	for (ACombatCharacter* Who : {this,Other})
	{
		if (!Who) {continue;}
		auto& Timers=Who->GetWorldTimerManager();
		if (Timers.GetTimerRemaining(Who->HitStopTimer)>=Seconds) {continue;}
		Who->CustomTimeDilation=FMath::Min(Who->CustomTimeDilation,.05f);
		TWeakObjectPtr<ACombatCharacter> Pawn(Who);
		Timers.SetTimer(Who->HitStopTimer,[Pawn]()
		{
			if (!Pawn.IsValid()) {return;}
			const UTimeStop* Stop=Pawn->GetWorld()->GetSubsystem<UTimeStop>();
			Pawn->CustomTimeDilation=Stop ? Stop->GetBaseDilation(Pawn.Get()) : 1.f;
		},Seconds,false);
	}
}

void ACombatCharacter::SetInLens(bool bInside)
{
	if (bInside == bInLens) { return; }
	bInLens = bInside;
	TInlineComponentArray<UPrimitiveComponent*> Parts(this);
	for (UPrimitiveComponent* Part : Parts) { Part->SetOwnerNoSee(false); Part->SetRenderInMainPass(!bInside); }
}
