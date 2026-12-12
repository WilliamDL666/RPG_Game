#pragma once

#include "CoreMinimal.h"
#include "Hero_Swinger.h"
#include "Hero_Prime.generated.h"

class AHeroShield;

/**
 * The one playable hero. Keeps the web-slinger's traversal (swing, wall climb, zip) and owns the whole
 * power pool; the player picks four of them for Q/E/R/T in the power menu (Tab).
 * Two of the powers are transformations handled by the player controller: Titan Form and Mech Armor.
 */
UCLASS()
class HEROVERSE_API AHero_Prime : public AHero_Swinger
{
	GENERATED_BODY()

public:
	AHero_Prime();

	// Indices into Abilities. 0-3 are the web powers inherited from AHero_Swinger.
	enum EPower : int32
	{
		WebPull, WebDash, WebBind, WebBurst,
		TimeStop, TitanForm, MechArmor, EnergyDisc, Shockwave, Blink, Repulsor,
		PowerCount
	};

	virtual void Tick(float DeltaSeconds) override;
	virtual void PlayTransformIn(int32 FromForm) override;
	virtual FString GetStatusText() const override;

	/** Seconds the world stays frozen. */
	UPROPERTY(EditDefaultsOnly, Category = "Hero|Powers")
	float TimeStopSeconds = 5.f;

	UPROPERTY(EditDefaultsOnly, Category = "Hero|Powers")
	float BlinkDistance = 1400.f;

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual bool PerformAbility(int32 Slot) override;

private:
	UPROPERTY()
	TObjectPtr<AHeroShield> Disc;
};
