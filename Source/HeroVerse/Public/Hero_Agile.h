#pragma once

#include "CoreMinimal.h"
#include "HeroCharacter.h"
#include "Hero_Agile.generated.h"

class AHeroShield;

/**
 * Super-soldier with a shield. Fast runner, double jump, Ctrl rolls. Hold RMB to block: blocking just
 * before a hit (within 0.3 s) is a perfect block that cancels it and staggers the attacker.
 * Q: shield throw (bounces between enemies), E: shield charge, R: shield slam, T (ultimate): shield storm.
 */
UCLASS()
class HEROVERSE_API AHero_Agile : public AHeroCharacter
{
	GENERATED_BODY()

public:
	AHero_Agile();

	virtual void HandleAbilityPressed() override;
	virtual void HandleAbilityReleased() override;
	bool IsBlocking() const { return bBlocking; }
	/** True for a moment after a perfect block, for the HUD. */
	bool JustParried() const;
	virtual FString GetStatusText() const override;
	virtual FString GetTraversalHint() const override { return TEXT("Hold: block (tap just before a hit to parry)  |  Ctrl roll"); }

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual bool PerformAbility(int32 Slot) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual float ModifyIncomingDamage(float Damage, const FCombatHit& Hit, AActor* Source) override;
	virtual void ApplySpeed() override;

private:
	UPROPERTY()
	TObjectPtr<AHeroShield> Shield;

	bool bBlocking = false;
	float BlockStartTime = -100.f;
	float LastParryTime = -100.f;
	float ChargeUntil = 0.f;
	TArray<TWeakObjectPtr<AActor>> ChargeVictims;
};
