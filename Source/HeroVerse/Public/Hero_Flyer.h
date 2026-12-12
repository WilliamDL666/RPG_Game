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

	virtual void HandleMove(const FVector2D& Input) override;
	virtual void HandleJumpPressed() override;
	virtual void HandleJumpReleased() override;
	virtual void HandleDescend(bool bPressed) override;
	virtual void HandleAbilityPressed() override;
	virtual void HandleAttack() override;
	virtual FString GetStatusText() const override;
	virtual FString GetTraversalHint() const override { return TEXT("Toggle flight  |  MMB arm cannons  |  X stomp / air slam"); }
	virtual void OnSwitchedIn(const FHeroState& State, const FVector& InheritedVelocity, bool bWasAirborne) override;
	virtual void PlayTransformIn(int32 FromForm) override;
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

	/** Seconds for one armor piece to fly in, and the gap between pieces. */
	UPROPERTY(EditDefaultsOnly, Category = "Hero|Mech")
	float PlateTravelTime = 0.45f;

	UPROPERTY(EditDefaultsOnly, Category = "Hero|Mech")
	float PlateStagger = 0.045f;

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
	/**
	 * Suit-up: one piece per bone flies in from around the hero and locks on, then the armor is on.
	 * A modelled mech drops in as static meshes /Game/Characters/Mech/SM_Mech_<bone> (see Docs/MechModelSpec.md):
	 * those pieces fly in instead of the placeholder plates and stay attached.
	 */
	struct FArmorPlate
	{
		TObjectPtr<UStaticMeshComponent> Part;
		/** Where the piece sits once locked on, relative to its bone. */
		FVector Rest;
		FVector StartOffset;
		FRotator StartRotation;
		float Delay;
		bool bLanded;
	};

	bool bCockpit = false;
	void ApplyView();

	/**
	 * True when the modelled mech (/Game/Characters/Mech, made by Scripts/import_hero.py from the delivered FBX)
	 * is in use; it has its own skeleton, so bone names and animations differ from the block placeholder.
	 */
	bool bModelledMech = false;
	FName HeadBone = TEXT("head");
	/** The head piece, hidden from the pilot's own eyes. */
	UPROPERTY()
	TObjectPtr<UStaticMeshComponent> HeadPiece;
	TArray<FArmorPlate> Plates;
	bool bAssembling = false;
	float AssembleTime = 0.f;
	UPROPERTY()
	TArray<TObjectPtr<UMaterialInterface>> ArmorMaterials;
	void TickAssembly(float DeltaSeconds);
	void FinishAssembly();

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
	/** Where missiles leave the hull. */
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

	UPROPERTY()
	TObjectPtr<UStaticMeshComponent> ShieldBubble;
	bool bDescending = false;
	FQuat LeanQuat = FQuat::Identity;
	float FlightTime = 0.f;
	float BaseArmLength = 0.f;

	UPROPERTY()
	TArray<TObjectPtr<UStaticMeshComponent>> Thrusters;

	UPROPERTY()
	TArray<TObjectPtr<UPointLightComponent>> ThrusterLights;
};
