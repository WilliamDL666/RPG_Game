#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "EnergyDisc.generated.h"

class ACombatCharacter;
class AEnergyFx;
class UMaterialInstanceDynamic;
class USphereComponent;

/**
 * The blade of the Energy Disc power: forged in the hand, curves from one enemy to the next, glances off walls in a spray of sparks,
 * bites into the last thing it meets for a moment and comes back to the hand.
 */
UCLASS(NotPlaceable)
class HEROVERSE_API AEnergyDisc : public AActor
{
	GENERATED_BODY()
public:
	AEnergyDisc();
	virtual void Tick(float DeltaSeconds) override;

	/** Out of sight, ready to be thrown again. */
	void Stow(AActor* Holder);
	/** The blade gathers in the hand while the arm winds up. */
	void Forge();
	void Throw(const FVector& Way, const TArray<ACombatCharacter*>& Enemies, float Damage);
	bool IsHeld() const { return State == EState::Held || State == EState::Forging; }

	UPROPERTY(EditDefaultsOnly, Category = "Disc") float Speed = 3300.f;
	UPROPERTY(EditDefaultsOnly, Category = "Disc") float MaxDistance = 4000.f;
	/** Launch speed given to loose objects it hits. */
	UPROPERTY(EditDefaultsOnly, Category = "Disc") float Push = 1500.f;

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
	enum class EState : uint8 { Held, Forging, Out, Stuck, Back };
	void Fly(float Dt);
	void Strike(ACombatCharacter* Enemy, const FVector& At);
	void Bite(USceneComponent* In, const FVector& At, const FVector& Normal, float Seconds);
	void Show(float Dt);
	FVector Palm() const;

	UPROPERTY() TObjectPtr<USphereComponent> Body;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Blade;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> Steel;
	TWeakObjectPtr<AActor> HolderActor;
	TWeakObjectPtr<AEnergyFx> Tail;
	TArray<TWeakObjectPtr<ACombatCharacter>> Targets, Struck;
	EState State = EState::Held;
	FVector Dir = FVector::ForwardVector, Plane = FVector::UpVector, Wall = FVector::UpVector;
	float StateTime = 0.f, Flown = 0.f, Total = 0.f, Spin = 0.f, Heat = .7f, HitDamage = 18.f, StuckFor = .24f, Turn = 1.f;
	int32 Bounces = 0;
};
