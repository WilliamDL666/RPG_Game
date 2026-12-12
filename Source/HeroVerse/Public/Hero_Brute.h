#pragma once

#include "CoreMinimal.h"
#include "HeroCharacter.h"
#include "Hero_Brute.generated.h"

/**
 * Heavy hitter. RMB: hold on the ground to charge a huge leap; press mid-air to slam down.
 * Rage fills from dealing and taking damage. Q: ground smash, E: charge, R: thunderclap, T (ultimate): rage mode.
 */
UCLASS()
class HEROVERSE_API AHero_Brute : public AHeroCharacter
{
	GENERATED_BODY()

public:
	AHero_Brute();

	virtual void Tick(float DeltaSeconds) override;
	virtual void Landed(const FHitResult& Hit) override;

	virtual void HandleAbilityPressed() override;
	virtual void HandleAbilityReleased() override;
	virtual FString GetStatusText() const override;
	virtual FString GetTraversalHint() const override { return TEXT("Hold: charge leap  |  In air: slam down"); }
	virtual void PlayTransformIn(int32 FromForm) override;

protected:
	UPROPERTY(EditDefaultsOnly, Category = "Hero|Leap")
	float MaxChargeTime = 1.2f;

	UPROPERTY(EditDefaultsOnly, Category = "Hero|Leap")
	float LeapForwardSpeed = 3200.f;

	UPROPERTY(EditDefaultsOnly, Category = "Hero|Leap")
	float LeapUpSpeed = 2600.f;

	UPROPERTY(EditDefaultsOnly, Category = "Hero|Leap")
	float SlamSpeed = 4000.f;

	UPROPERTY(EditDefaultsOnly, Category = "Hero|Leap")
	float SlamRadius = 800.f;

	/** Launch speed given to physics objects caught in a slam. */
	UPROPERTY(EditDefaultsOnly, Category = "Hero|Leap")
	float SlamPushSpeed = 1800.f;

	virtual void ApplySpeed() override;
	virtual bool PerformAbility(int32 Slot) override;

private:
	void DoSlamImpact();

	UPROPERTY()
	TObjectPtr<UAnimSequence> StompAnim;

	bool bCharging = false;
	float ChargeRushUntil = 0.f;
	float RageModeUntil = 0.f;
	TArray<TWeakObjectPtr<AActor>> ChargeVictims;
	float ChargeTime = 0.f;
	bool bLeaping = false;
	bool bSlamming = false;
};
