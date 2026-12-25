#pragma once

#include "CoreMinimal.h"
#include "CombatCharacter.h"
#include "EnemyCharacter.generated.h"

class UAnimSequence;

UENUM(BlueprintType)
enum class EEnemyKind : uint8
{
	Soldier,   // melee, fast
	Gunner,    // ranged hitscan, keeps distance
	Heavy,     // slow, armored, area slam
	Boss,      // the Colossus: ground slam up close, shell barrage from afar, calls for help at half health
};

UENUM(BlueprintType)
enum class EEnemyState : uint8
{
	Patrol,
	Chase,
	WindUp,    // telegraphing an attack: the HUD shows the warning
	Recover,
	Dead,
};

/**
 * APEX robot. A small state machine instead of a behavior tree: patrol around home, chase the player
 * on sight, wind up (telegraphed), strike, recover. Melee kinds stop chasing a hero who is out of reach
 * (on a wall or in the air); gunners keep shooting.
 */
UCLASS()
class HEROVERSE_API AEnemyCharacter : public ACombatCharacter
{
	GENERATED_BODY()

public:
	AEnemyCharacter();

	static AEnemyCharacter* Spawn(UWorld* World, EEnemyKind Kind, const FVector& Location);

	virtual float ReceiveHit(const FCombatHit& Hit, AActor* Source) override;

	virtual void Tick(float DeltaSeconds) override;
	virtual bool IsMassive() const override { return Kind == EEnemyKind::Boss; }
	/** Goes straight for the player, wherever they are. */
	void Hunt();

	EEnemyKind GetKind() const { return Kind; }
	EEnemyState GetState() const { return State; }
	bool IsAggro() const { return State == EEnemyState::Chase || State == EEnemyState::WindUp || State == EEnemyState::Recover; }
	/** 0→1 over the wind-up; the HUD grows the warning with it. */
	float GetWindUpAlpha() const;
	/** Web bind and similar: frozen in place for Seconds. */
	void Bind(float Seconds);
	bool IsBound() const;

protected:
	virtual void BeginPlay() override;
	virtual void OnDied(AActor* Killer) override;

	/** Core overload after death: the lights pulse faster and brighter, then the robot bursts into wreckage. */
	void TickOverload(float DeltaSeconds);
	bool bBurst = false;
	/** Varies per robot so a squad goes off in a ripple instead of all in one frame. */
	float FuseScale = 1.f;

private:
	void Configure(EEnemyKind InKind);
	/** Bolts on the hardware that tells the kinds apart (blender_build_apex_gear.py). */
	void Dress();
	void BossStrike(ACombatCharacter* Target);
	bool bEnraged = false;
	ACombatCharacter* GetTarget() const;
	bool CanSee(const ACombatCharacter* Target) const;
	void FaceTowards(const FVector& Point, float DeltaSeconds);
	void Strike(ACombatCharacter* Target);
	void PlayOneShot(UAnimSequence* Anim);

	EEnemyKind Kind = EEnemyKind::Soldier;
	EEnemyState State = EEnemyState::Patrol;
	float StateTime = 0.f;
	float NextAttackTime = 0.f;
	FVector Home = FVector::ZeroVector;
	FVector PatrolPoint = FVector::ZeroVector;
	float BoundUntil = 0.f;

	// Tuning, set by Configure.
	float AttackDamage = 8.f;
	float AttackRange = 170.f;
	float WindUpTime = 0.45f;
	float RecoverTime = 0.5f;
	float AttackCooldown = 1.4f;
	float SightRange = 2500.f;
	float MoveSpeed = 420.f;

	/** The APEX shell (/Game/Characters/Apex/SKM_ApexArmor), following the body's pose. */
	UPROPERTY(VisibleAnywhere)
	TObjectPtr<USkeletalMeshComponent> Shell;

	UPROPERTY()
	TArray<TObjectPtr<UStaticMesh>> Gear;

	UPROPERTY()
	TObjectPtr<UAnimSequence> AttackAnim;

	UPROPERTY()
	TObjectPtr<UAnimSequence> HeavyAttackAnim;

	UPROPERTY()
	TArray<TObjectPtr<UAnimSequence>> HitAnims;

	UPROPERTY()
	TArray<TObjectPtr<UAnimSequence>> FallAnims;

	/** How to get up again after the fall of the same number: a robot on its back must not rise from its face. */
	UPROPERTY()
	TArray<TObjectPtr<UAnimSequence>> RiseAnims;

	UPROPERTY()
	TArray<TObjectPtr<UAnimSequence>> DeathAnims;

	void PlayClip(UAnimSequence* Anim, float Rate, float BackToBlueprintAfter);
	FTimerHandle ClipTimer;
	FTimerHandle RiseTimer;
};
