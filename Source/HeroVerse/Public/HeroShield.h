#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "HeroShield.generated.h"

class ACombatCharacter;
class USphereComponent;
class UStaticMeshComponent;

/**
 * Round shield built from stacked discs. Rides on its owner's back; when thrown it flies
 * to the crosshair, ricochets off walls and objects, then homes back to the owner.
 */
UCLASS(NotPlaceable)
class HEROVERSE_API AHeroShield : public AActor
{
	GENERATED_BODY()

public:
	AHeroShield();

	virtual void Tick(float DeltaSeconds) override;

	/** Puts the shield on Holder's back. */
	void Stow(AActor* Holder);
	/** Throw along Direction; with Targets it homes from one enemy to the next before coming back. */
	void Throw(const FVector& Direction, const TArray<ACombatCharacter*>& Targets = TArray<ACombatCharacter*>(), float Damage = 20.f);
	bool IsHeld() const { return State == EState::Held; }

	UPROPERTY(EditDefaultsOnly, Category = "Shield")
	float ThrowSpeed = 4500.f;

	UPROPERTY(EditDefaultsOnly, Category = "Shield")
	float ReturnSpeed = 5000.f;

	UPROPERTY(EditDefaultsOnly, Category = "Shield")
	float MaxDistance = 4000.f;

	UPROPERTY(EditDefaultsOnly, Category = "Shield")
	int32 MaxBounces = 2;

	/** Launch speed given to physics objects the shield hits. */
	UPROPERTY(EditDefaultsOnly, Category = "Shield")
	float HitPushSpeed = 1600.f;

protected:
	virtual void BeginPlay() override;

	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USphereComponent> Collision;

	/** Spins around the shield's face axis while flying. */
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USceneComponent> Spinner;

private:
	enum class EState : uint8 { Held, Outgoing, Returning };

	void SetFlying(bool bFlying);

	EState State = EState::Held;
	FVector FlyDirection = FVector::ForwardVector;
	float Travelled = 0.f;
	int32 Bounces = 0;
	TWeakObjectPtr<AActor> HolderActor;
	TWeakObjectPtr<class APowerEffect> Wake;
	TArray<TWeakObjectPtr<ACombatCharacter>> Targets;
	TArray<TWeakObjectPtr<ACombatCharacter>> AlreadyHit;
	float HitDamage = 20.f;

	void StrikeEnemiesNear(const FVector& Where);
};
