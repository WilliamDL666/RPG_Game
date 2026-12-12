#pragma once

#include "CoreMinimal.h"
#include "CombatCharacter.h"
#include "Subsystems/WorldSubsystem.h"
#include "HeroCombat.generated.h"

class ACombatCharacter;

/** A floating damage number for the HUD. */
struct FDamagePopup
{
	FVector Location;
	float Amount = 0.f;
	float Time = 0.f;
	bool bOnEnemy = true;
};

/** Per-world combat feed: damage numbers and the player's combo counter, read by the HUD. */
UCLASS()
class HEROVERSE_API UCombatFeed : public UWorldSubsystem
{
	GENERATED_BODY()

public:
	TArray<FDamagePopup> Popups;
	int32 Combo = 0;
	int32 BestCombo = 0;
	float LastComboTime = -100.f;
	int32 EnemiesDefeated = 0;

	/** Seconds without landing a hit before the combo resets. */
	static constexpr float ComboWindow = 3.f;

	void AddPopup(const FVector& Location, float Amount, bool bOnEnemy, float Now);
	void AddComboHit(float Now);
	int32 GetCombo(float Now) const { return Now - LastComboTime < ComboWindow ? Combo : 0; }
};

/** Area and line attacks shared by heroes and enemies. */
namespace HeroCombat
{
	/** Hits every living character of the other team within Radius; knockback points away from Center. */
	HEROVERSE_API int32 HitSphere(ACombatCharacter* Attacker, const FVector& Center, float Radius, const FCombatHit& Hit, float KnockSpeed = 0.f, float KnockUp = 0.f);

	/** First enemy of Attacker along Start→End (pawns only, walls block). */
	HEROVERSE_API ACombatCharacter* TraceEnemy(ACombatCharacter* Attacker, const FVector& Start, const FVector& End, float Radius = 40.f);

	/** Living enemies of Attacker within Radius, nearest first, optionally inside a cone around Facing. */
	HEROVERSE_API TArray<ACombatCharacter*> FindEnemies(const ACombatCharacter* Attacker, const FVector& Center, float Radius, const FVector& Facing = FVector::ZeroVector, float MinDot = -1.f);

	HEROVERSE_API void RecordDamage(UWorld* World, const FVector& Location, float Amount, bool bOnEnemy);

	/** Constructor-only: a martial-arts clip retargeted to the UE5 mannequin (/Game/MartialArtsFightGame/UE5/<Name>_UE5). */
	HEROVERSE_API class UAnimSequence* FindMartialAnim(const TCHAR* Name);
}
