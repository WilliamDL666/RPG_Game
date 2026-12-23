#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "CombatCharacter.generated.h"

UENUM(BlueprintType)
enum class ECombatTeam : uint8
{
	Heroes,
	Enemies,
};

enum class EStrikeReaction : uint8 { Automatic, Light, Head, Body };

/** One hit: how much it hurts and how it shoves. */
USTRUCT(BlueprintType)
struct FCombatHit
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Combat")
	float Damage = 10.f;

	/** Launch velocity added to the victim (cm/s). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Combat")
	FVector Knockback = FVector::ZeroVector;

	/** Seconds the victim can't act. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Combat")
	float StunTime = 0.25f;

	/** Freeze both sides for a beat on impact. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Combat")
	float HitStop = 0.05f;

	EStrikeReaction Reaction = EStrikeReaction::Automatic;
};

/**
 * Shared base for heroes and enemies: health, defense, stun and knockback.
 * Damage after defense = Damage * 100 / (100 + Defense).
 */
UCLASS(Abstract)
class HEROVERSE_API ACombatCharacter : public ACharacter
{
	GENERATED_BODY()

public:
	ACombatCharacter();
	/** Hides the body while the camera is inside it. */
	void SetInLens(bool bInside);
	bool bInLens = false;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Combat")
	float MaxHealth = 100.f;

	UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category = "Combat")
	float Health = 100.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Combat")
	float Defense = 0.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Combat")
	ECombatTeam Team = ECombatTeam::Heroes;

	/** Applies a hit from Source. Returns the damage actually dealt (0 when ignored). */
	virtual float ReceiveHit(const FCombatHit& Hit, AActor* Source);

	bool IsDead() const { return Health <= 0.f; }
	/** Too big to be thrown, pulled or lifted. */
	virtual bool IsMassive() const { return false; }
	bool IsStunned() const;
	bool IsInvulnerable() const;
	void SetInvulnerable(float Seconds);
	float GetLastDamageTime() const { return LastDamageTime; }

	/** The hit landed by this character (for combo counting, rage, ultimate charge). */
	virtual void OnDealtDamage(float Amount, ACombatCharacter* Victim) {}

protected:
	virtual void BeginPlay() override;
	virtual void OnDied(AActor* Killer) {}
	/** Lets subclasses reduce damage (blocking, shields). Return the damage to apply. */
	virtual float ModifyIncomingDamage(float Damage, const FCombatHit& Hit, AActor* Source) { return Damage; }

	float StunUntil = 0.f;
	float InvulnerableUntil = 0.f;
	float LastDamageTime = -100.f;

private:
	FTimerHandle HitStopTimer;
	void ApplyHitStop(float Seconds, ACombatCharacter* Other);
};
