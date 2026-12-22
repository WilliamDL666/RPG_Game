#include "TimeStop.h"

#include "Components/PrimitiveComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Controller.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/HUD.h"
#include "GameFramework/Info.h"
#include "Camera/PlayerCameraManager.h"
#include "GameFramework/Pawn.h"
#include "HeroFX.h"
#include "PowerEffect.h"

bool UTimeStop::IsExempt(const AActor* Actor) const
{
	if (!Actor || Actor->IsA<AController>() || Actor->IsA<AInfo>() || Actor->IsA<AHUD>()
		|| Actor->IsA<APlayerCameraManager>() || Actor->IsA<AHeroFX>() || Actor->IsA<APowerEffect>())
	{
		return true;
	}
	// The hero, and anything the hero owns or threw (shield, web effects).
	for (const AActor* Check = Actor; Check; Check = Check->GetOwner())
	{
		if (Check == Owner.Get())
		{
			return true;
		}
	}
	const APawn* Pawn = Cast<APawn>(Actor);
	return (Pawn && Pawn->IsPlayerControlled()) || (Actor->GetInstigator() && Actor->GetInstigator() == Owner.Get());
}

void UTimeStop::Freeze(AActor* Actor)
{
	if (IsExempt(Actor) || Frozen.Contains(Actor))
	{
		return;
	}
	UPrimitiveComponent* Root = Cast<UPrimitiveComponent>(Actor->GetRootComponent());
	const bool bLooseProp = Root && Root->IsSimulatingPhysics();
	if (!bLooseProp && !Actor->CanEverTick())
	{
		return; // scenery
	}
	Frozen.Add(Actor);
	Actor->CustomTimeDilation = FrozenDilation;
	if (bLooseProp)
	{
		Parked.Add({ Root, Root->GetPhysicsLinearVelocity(), Root->GetPhysicsAngularVelocityInDegrees() });
		Root->SetSimulatePhysics(false);
	}
}

void UTimeStop::Start(float Seconds, AActor* Instigator)
{
	UWorld* World = GetWorld();
	Owner = Instigator;
	EndTime = FMath::Max(EndTime, World->GetTimeSeconds() + Seconds);
	bActive = true;
	NextSweep = 0.f;
}

void UTimeStop::Stop()
{
	if (!bActive)
	{
		return;
	}
	bActive = false;
	EndTime = 0.f;
	for (const TWeakObjectPtr<AActor>& Actor : Frozen)
	{
		if (Actor.IsValid())
		{
			Actor->CustomTimeDilation = 1.f;
		}
	}
	Frozen.Reset();
	for (const FParkedBody& Body : Parked)
	{
		if (Body.Body.IsValid())
		{
			Body.Body->SetSimulatePhysics(true);
			Body.Body->SetPhysicsLinearVelocity(Body.Linear);
			Body.Body->SetPhysicsAngularVelocityInDegrees(Body.Angular);
		}
	}
	Parked.Reset();
}

float UTimeStop::GetRemaining() const
{
	return bActive ? FMath::Max(0.f, EndTime - GetWorld()->GetTimeSeconds()) : 0.f;
}

float UTimeStop::GetBaseDilation(const AActor* Actor) const
{
	return bActive && Frozen.Contains(const_cast<AActor*>(Actor)) ? FrozenDilation : 1.f;
}

void UTimeStop::Tick(float DeltaTime)
{
	if (!bActive)
	{
		return;
	}
	UWorld* World = GetWorld();
	const float Now = World->GetTimeSeconds();
	if (Now >= EndTime || !Owner.IsValid())
	{
		Stop();
		return;
	}
	// Sweep a few times a second so reinforcements and anything knocked loose freeze too.
	if (Now >= NextSweep)
	{
		NextSweep = Now + 0.25f;
		for (TActorIterator<AActor> It(World); It; ++It)
		{
			Freeze(*It);
		}
	}
}
