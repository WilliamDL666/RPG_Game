#pragma once

#include "CoreMinimal.h"
#include "HeroCharacter.h"
#include "Hero_Flyer.generated.h"

class UPointLightComponent;
class UStaticMeshComponent;

/**
 * Armored flyer. RMB toggles flight; Space/Ctrl rise and sink, Shift boosts (drains energy).
 * The capsule always stays upright; only the mesh leans into the direction of travel.
 * Left mouse in flight: repulsor. Q: missiles, E: thrust dash, R: energy shield, T (ultimate): unibeam.
 */
UCLASS()
class HEROVERSE_API AHero_Flyer : public AHeroCharacter
{
	GENERATED_BODY()

public:
	AHero_Flyer();

	virtual void Tick(float DeltaSeconds) override;

	virtual bool InPoweredFlight() const override { return IsFlying(); }
	virtual void HandleMove(const FVector2D& Input) override;
	virtual void HandleJumpPressed() override;
	virtual void HandleJumpReleased() override;
	virtual void HandleDescend(bool bPressed) override;
	virtual void HandleAbilityPressed() override;
	virtual void HandleAttack() override;
	virtual FString GetStatusText() const override;
	virtual FString GetTraversalHint() const override { return bJet ? TEXT("VTOL  |  Space / Ctrl altitude  |  Shift boost  |  G unfold") : TEXT("Toggle flight  |  MMB arm cannons  |  X stomp / air slam"); }
	virtual void OnSwitchedIn(const FHeroState& State, const FVector& InheritedVelocity, bool bWasAirborne) override;
	virtual void CalcCamera(float DeltaTime, FMinimalViewInfo& OutResult) override;
	void SetParked(bool bOnPad, bool bJets = false);
	void Hatch(bool bOpen);
	void Convert();
	bool IsJet() const { return bJet; }
	bool Converting() const { return FoldTime > 0.f; }
	void SetPilot(AHeroCharacter* InPilot);
	FTransform SeatTransform() const;
	void AnimatePilot(AHeroCharacter* Who, bool bSeat);
	void TouchDown();
	/** The pose of the arrival, Seconds after the soles hit (negative: still falling): a landing on one knee and one fist, held, then up. */
	void PoseArrival(float Seconds, float Rise);
	virtual void HandleViewToggle() override;
	/** X: in the air, dive into a ground slam; on the ground, stomp. */
	virtual void HandleDive(bool bPressed) override;
	/** Middle mouse: a three-round burst from the arm cannons. */
	virtual void HandleZip() override;
	virtual void OnDealtDamage(float Amount, ACombatCharacter* Victim) override;
	virtual bool IsCockpitView() const override { return bCockpit; }
	virtual void Landed(const FHitResult& Hit) override;

	/** How many times the hero's size the mech is. */
	static constexpr float MechScale = 4.f;

	/** Chase camera distance, in world units. */
	UPROPERTY(EditDefaultsOnly, Category = "Hero|Mech")
	float ChaseArmLength = 1700.f;

protected:
	virtual void BeginPlay() override;
	virtual bool PerformAbility(int32 Slot) override;
	virtual float ModifyIncomingDamage(float Damage, const FCombatHit& Hit, AActor* Source) override;
	virtual void ApplySpeed() override;

	UPROPERTY(EditDefaultsOnly, Category = "Hero|Flight")
	float FlySpeed = 2400.f;

	UPROPERTY(EditDefaultsOnly, Category = "Hero|Flight")
	float BoostFlySpeed = 6000.f;

	UPROPERTY(EditDefaultsOnly, Category = "Hero|Flight")
	float BoostEnergyPerSecond = 25.f;

	/** Maximum forward lean at full speed, in degrees. */
	UPROPERTY(EditDefaultsOnly, Category = "Hero|Flight")
	float MaxLeanAngle = 75.f;

	/** Pose held while flying. Arms-at-sides idle reads as the classic thruster pose once leaned forward. */
	UPROPERTY(EditDefaultsOnly, Category = "Hero|Flight")
	TObjectPtr<UAnimSequence> FlightAnim;

	/** Palms then boots: where the thruster glows attach. */
	UPROPERTY(EditDefaultsOnly, Category = "Hero|Flight")
	TArray<FName> ThrusterBones = { TEXT("hand_l"), TEXT("hand_r"), TEXT("foot_l"), TEXT("foot_r") };

	/** Unibeam origin. */
	UPROPERTY(EditDefaultsOnly, Category = "Hero|Flight")
	FName ChestBone = TEXT("spine_05");

private:
	bool bParked = false;
	bool bJet = false;
	bool bVerticalLaunch = false;
	bool bCockpit = false;
	float FoldTime = 0.f;
	float LastFoldFX = 0.f;
	TWeakObjectPtr<AHeroCharacter> Driver;
	UPROPERTY() TObjectPtr<UAnimSequence> OpenClip;
	UPROPERTY() TObjectPtr<UAnimSequence> ShutClip;
	UPROPERTY() TObjectPtr<UAnimSequence> FoldClip;
	UPROPERTY() TObjectPtr<UAnimSequence> UnfoldClip;
	UPROPERTY() TObjectPtr<UAnimSequence> CruiseClip;
	UPROPERTY() TObjectPtr<UAnimSequence> SeatedClip;
	UPROPERTY() TObjectPtr<UAnimSequence> LeapClip;
	void ApplyView();
	bool IsFlying() const;
	void StartFlying();
	void StopFlying();
	void UpdateFlightPose(float DeltaSeconds);
	void SetThrustersVisible(bool bVisible);

	// --- Extra moves and their effects ---
	UPROPERTY()
	TObjectPtr<UAnimSequence> StompAnim;
	UPROPERTY()
	TObjectPtr<UAnimSequence> CannonAnim;
	UPROPERTY()
	TObjectPtr<UAnimSequence> BeamAnim;
	UPROPERTY()
	TObjectPtr<UAnimSequence> RamAnim;
	/** World position of a launch tube; even indices are the left pod. */
	FVector MissileTube(int32 Index) const;
	/** Where missiles leave the hull if the mesh has no pods. */
	TArray<FName> ShoulderBones = { TEXT("clavicle_l"), TEXT("clavicle_r") };

	FVector GetFeet() const;
	/** Ground pound around the feet; Power 1 is a heavy landing. */
	void Stomp(float Power);
	void FireCannonRound(int32 Round);
	void FireUnibeam();
	/** Footfalls, thruster trails, the ram during a thrust: everything that runs every frame for show. */
	void TickEffects(float DeltaSeconds);

	bool bSlamming = false;
	float LastStompTime = -100.f;
	float LastCannonTime = -100.f;
	float StrideDistance = 0.f;
	bool bLeftFootNext = true;
	float NextTrailTime = 0.f;
	float NextSonicTime = 0.f;
	float RamUntil = 0.f;
	float NextTrampleTime = 0.f;
	TArray<TWeakObjectPtr<ACombatCharacter>> RamVictims;

	bool bAscending = false;
	float ShieldUntil = 0.f;
	float LastRepulsorTime = -100.f;

	bool bDescending = false;
	FQuat LeanQuat = FQuat::Identity;
	float FlightTime = 0.f;
	float BaseArmLength = 0.f;

	UPROPERTY()
	TArray<TObjectPtr<UStaticMeshComponent>> Thrusters;

	UPROPERTY()
	TArray<TObjectPtr<UPointLightComponent>> ThrusterLights;
};
