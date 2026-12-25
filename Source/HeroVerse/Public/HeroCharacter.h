#pragma once

#include "CoreMinimal.h"
#include "CombatCharacter.h"
#include "HeroCharacter.generated.h"

class UAnimSequence;
class UCameraComponent;
class USpringArmComponent;
class UTexture2D;

/** Per-hero data that survives switching. The world only ever holds the active hero; benched heroes live here. */
USTRUCT(BlueprintType)
struct FHeroState
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Hero")
	float Health = 100.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Hero")
	float Energy = 100.f;

	/** World time each ability slot was last used, so switching doesn't reset cooldowns. */
	UPROPERTY(BlueprintReadWrite, Category = "Hero")
	TArray<float> AbilityLastUsed;

	UPROPERTY(BlueprintReadWrite, Category = "Hero")
	float UltimateCharge = 0.f;

	/** Knocked out until this world time; can't be switched to meanwhile. */
	UPROPERTY(BlueprintReadWrite, Category = "Hero")
	float DownedUntil = 0.f;
};

/** One button on the Q/E/R/T ability bar. */
USTRUCT(BlueprintType)
struct FHeroAbility
{
	GENERATED_BODY()

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Ability")
	FText Name;

	/** Short text drawn on the button when no Icon is set. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Ability")
	FString Glyph;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Ability")
	TObjectPtr<UTexture2D> Icon = nullptr;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Ability")
	float Cooldown = 1.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Ability")
	float EnergyCost = 0.f;

	/** Ultimates fill from damage dealt instead of costing energy. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Ability")
	bool bUltimate = false;

	/** Group shown in the power menu ("WEB", "TIME", "FORM"...). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Ability")
	FString Category;

	/** One line for the power menu. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Ability")
	FString Description;

	float LastUsedTime = -1000.f;
};

/**
 * Base class for every playable hero. The player controller owns input and forwards
 * it here, so swapping heroes never needs to rebind anything.
 */
UCLASS(Abstract)
class HEROVERSE_API AHeroCharacter : public ACombatCharacter
{
	GENERATED_BODY()

public:
	AHeroCharacter();

	virtual void Tick(float DeltaSeconds) override;
	/** Below the map's kill height an actor is destroyed, and the player with it. The controller puts the hero back instead. */
	virtual void FellOutOfWorld(const UDamageType& Cause) override {}

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Hero")
	FText HeroName;

	/** UI accent color for this hero. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Hero")
	FLinearColor HeroColor = FLinearColor::White;

	/** Portrait for the HUD. Without one the HUD draws an emblem from HeroColor and the name's initials. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Hero")
	TObjectPtr<UTexture2D> Portrait;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Hero")
	float MaxEnergy = 100.f;

	UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category = "Hero")
	float Energy = 100.f;

	UPROPERTY(EditDefaultsOnly, Category = "Hero")
	float EnergyRegenPerSecond = 10.f;

	/** What the HUD calls the resource bar ("ENERGY", "RAGE"). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Hero")
	FText ResourceName = NSLOCTEXT("Heroes", "Energy", "ENERGY");

	/** Builds from damage dealt; the ultimate (T) needs it full. */
	UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category = "Hero")
	float UltimateCharge = 0.f;

	/** Multiplies all outgoing damage. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Hero|Combat")
	float AttackPower = 1.f;

	/** Light-attack combo damage, one entry per hit. */
	UPROPERTY(EditDefaultsOnly, Category = "Hero|Combat")
	TArray<float> ComboDamage = { 10.f, 12.f, 18.f };

	UPROPERTY(EditDefaultsOnly, Category = "Hero|Combat")
	float MeleeReach = 150.f;

	UPROPERTY(EditDefaultsOnly, Category = "Hero|Combat")
	float MeleeRadius = 110.f;

	UPROPERTY(EditDefaultsOnly, Category = "Hero|Combat")
	float DodgeSpeed = 1800.f;

	/** Every power this hero knows. The Q/E/R/T keys fire the ones picked in Loadout. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Hero")
	TArray<FHeroAbility> Abilities;

	/** Index into Abilities for each of Q, E, R, T (INDEX_NONE = empty key). Defaults to the first four. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Hero")
	TArray<int32> Loadout;

	/** Ability index bound to a key slot, or INDEX_NONE. */
	int32 GetLoadoutAbility(int32 Slot) const;
	void SetLoadout(const TArray<int32>& InLoadout);
	/** Puts on a suit from HeroSuits::All() and applies its bonuses. bShow plays the assembly effect. */
	void WearSuit(int32 Index, bool bShow);
	int32 GetSuit() const { return SuitIndex; }
	void PlayPose(UAnimSequence* Clip, bool bLoop);
	void ResumeLocomotion();
	void CameraKick(float Strength) { AddCameraShake(Strength); }

	UPROPERTY(EditDefaultsOnly, Category = "Hero|Movement")
	float WalkSpeed = 600.f;

	UPROPERTY(EditDefaultsOnly, Category = "Hero|Movement")
	float SprintSpeed = 1200.f;

	// Suit colors applied to the mannequin until real hero models exist.
	UPROPERTY(EditDefaultsOnly, Category = "Hero|Suit")
	FLinearColor SuitPrimary = FLinearColor::White;   // head and legs

	UPROPERTY(EditDefaultsOnly, Category = "Hero|Suit")
	FLinearColor SuitSecondary = FLinearColor::White; // torso

	UPROPERTY(EditDefaultsOnly, Category = "Hero|Suit")
	FLinearColor SuitEmblem = FLinearColor::Black;    // chest logo

	UPROPERTY(EditDefaultsOnly, Category = "Hero|Suit")
	float SuitEmblemGlow = 0.f;

	UPROPERTY(EditDefaultsOnly, Category = "Hero|Suit")
	float SuitMetallic = 0.f;

	/** Tint the mannequin with the Suit colors. Off for heroes that have their own textured model. */
	UPROPERTY(EditDefaultsOnly, Category = "Hero|Suit")
	bool bTintSuit = true;

	// Input, forwarded from AHeroPlayerController.
	virtual void HandleMove(const FVector2D& Input);
	virtual void HandleJumpPressed();
	virtual void HandleJumpReleased();
	virtual void HandleSprint(bool bPressed);
	virtual void HandleAbilityPressed() {}
	virtual void HandleAbilityReleased() {}
	/** Ctrl: dodge by default; the flyer uses it to descend while flying. */
	virtual void HandleDescend(bool bPressed);
	/** Left mouse. */
	virtual void HandleAttack();
	/** X: Spider-Man's dive. */
	virtual void HandleDive(bool bPressed) {}
	/** C: the mech switches between the chase camera and the cockpit. */
	virtual void HandleViewToggle() {}
	virtual bool InPoweredFlight() const { return false; }
	virtual bool IsCockpitView() const { return false; }
	/** Middle mouse: Spider-Man's web zip. */
	virtual void HandleZip() {}
	/** Extra spawn offset when switching away mid-move (e.g. off a wall). */
	virtual FVector GetSwitchSafetyOffset() const { return FVector::ZeroVector; }
	virtual float ReceiveHit(const FCombatHit& Hit, AActor* Source) override;
	virtual void OnDealtDamage(float Amount, ACombatCharacter* Victim) override;
	static constexpr int32 UltimateSlot = 3;

	/** Q/E/R/T key slot. Checks cooldown and energy of the power bound to it, then calls PerformAbility. */
	bool TryActivateAbility(int32 Slot);
	/** These two take an index into Abilities, not a key slot. */
	float GetAbilityCooldownRemaining(int32 Index) const;
	bool CanAffordAbility(int32 Index) const;

	/** Played right after this hero replaces another form (FromForm = roster index of the old one). */
	virtual void PlayTransformIn(int32 FromForm);

	/** Short line shown on the HUD, e.g. "Swinging". */
	virtual FString GetStatusText() const;
	/** What the right mouse button does for this hero. */
	virtual FString GetTraversalHint() const { return FString(); }

	FHeroState SaveState() const;
	virtual void OnSwitchedIn(const FHeroState& State, const FVector& InheritedVelocity, bool bWasAirborne);

	USpringArmComponent* GetCameraBoom() const { return CameraBoom; }
	UCameraComponent* GetFollowCamera() const { return FollowCamera; }

protected:
	virtual void BeginPlay() override;
	virtual void OnDied(AActor* Killer) override;

	/** Pushes physics props and damages enemies in one go. */
	int32 HitArea(const FVector& Center, float Radius, float Damage, float KnockSpeed = 600.f, float KnockUp = 200.f, float Stun = 0.4f);
	FCombatHit MakeHit(float Damage, float Stun = 0.3f) const;
	/** Nearest living enemy within Range in front of the camera (cone given by MinDot), or null. */
	ACombatCharacter* FindTargetInFront(float Range, float MinDot = 0.5f) const;
	/** Plays an animation once over the anim blueprint, then hands back. */
	/** bUpper: the arms do the work, so the legs may keep running underneath. */
	void PlayOneShot(UAnimSequence* Anim, float Rate = 1.f, bool bUpper = false, float From = 0.f, float To = 0.f);
	/** A somersault, for the second jump and for letting go of a line. No-op for bodies without the clips. */
	void AirFlip(bool bBack);
	UPROPERTY() TArray<TObjectPtr<UAnimSequence>> FlipAnims; // forward, backward
	UPROPERTY() TObjectPtr<UAnimSequence> HeroLandingAnim;
	UPROPERTY() TObjectPtr<UAnimSequence> RollAnim;
	float FlipUntil = -1.f;
	/** Lean into turns, look where the camera looks, and keep running while casting. */
	void UpdateBodyLanguage(float DeltaSeconds);
	float LastBodyYaw = 0.f;
	bool bFootUp[2] = { false, false };
	bool bWasFalling = false;
	bool bUpperShot = false;
	/** Short slow motion when a dodge beats a telegraphed attack (spider-sense). */
	void TryPerfectDodgeSlowMo();
	bool IsBusyMoving() const;

	int32 ComboIndex = 0;
	float LastAttackTime = -100.f;
	float LastDodgeTime = -100.f;
	/** Hulk: the resource bar is rage, filled by fighting instead of regenerating. */
	bool bRageResource = false;

	/** One clip per combo hit (martial-arts pack); falls back to the mannequin's own attacks. */
	UPROPERTY(EditDefaultsOnly, Category = "Hero|Combat")
	TArray<TObjectPtr<UAnimSequence>> AttackAnims;

	/** Played for a light attack while airborne. */
	UPROPERTY(EditDefaultsOnly, Category = "Hero|Combat")
	TObjectPtr<UAnimSequence> AirAttackAnim;

	/** Martial-arts clips are long; play them faster so the combo stays snappy. */
	UPROPERTY(EditDefaultsOnly, Category = "Hero|Combat")
	float AttackPlayRate = 1.7f;

	/** Front, back, left, right. */
	UPROPERTY(EditDefaultsOnly, Category = "Hero|Combat")
	TArray<TObjectPtr<UAnimSequence>> DodgeAnims;

	UPROPERTY(EditDefaultsOnly, Category = "Hero|Combat")
	TObjectPtr<UAnimSequence> HitReactAnim;

	UPROPERTY(EditDefaultsOnly, Category = "Hero|Combat")
	TObjectPtr<UAnimSequence> HeavyHitReactAnim;

	/** Constructor-only: combo clips by martial-arts pack name, plus matching damage per hit. */
	void SetCombo(const TArray<const TCHAR*>& Clips, const TArray<float>& Damage);

	/** Override to implement the powers; Slot is the index into Abilities. Return false if nothing happened (no cooldown or energy is spent). */
	virtual bool PerformAbility(int32 Slot) { return false; }

	/** Mesh scale pulse used by transformations: the body goes from StartScale x normal to normal. */
	void StartScalePulse(float StartScale, float Duration);
	float PulseStartScale = 1.f;
	float PulseDuration = 0.f;
	float PulseTime = 0.f;
	FVector MeshBaseScale = FVector::OneVector;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Camera")
	TObjectPtr<USpringArmComponent> CameraBoom;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Camera")
	TObjectPtr<UCameraComponent> FollowCamera;

	bool bSprinting = false;
	FVector2D LastMoveInput = FVector2D::ZeroVector;
	float BaseFieldOfView = 90.f;

	/** Camera-relative forward; flattened to the ground plane unless bFlatten is false. */
	FVector GetCameraForward(bool bFlatten = true) const;
	FVector GetCameraRight() const;
	/** World-space direction of the current stick/WASD input, or zero. */
	FVector GetMoveDirection() const;
	/** Camera aim point: what's under the crosshair, or a point MaxDistance away. */
	FVector GetAimPoint(float MaxDistance, FHitResult* OutHit = nullptr) const;

	bool ConsumeEnergy(float Amount);

	virtual void ApplySpeed();
	void SetQuinnMesh();

	/**
	 * Constructor-only: use the cartoon model for this hero (/Game/Characters/Toon/SKM_Toon_<Hero>), built by
	 * Scripts/blender_build_toon_hero.py on the mannequin skeleton, so the stock anim blueprint and bone names
	 * keep working. Returns false and keeps the mannequin if it's missing.
	 */
	bool UseToonModel(const FString& Hero);

	/**
	 * Constructor-only: keep the UE5 mannequin and dress it in the hero's painted suit
	 * (/Game/Characters/Suits/MI_Suit_<Hero>_0 and _1, from blender_paint_suits.py + import_suits.py).
	 */
	bool UseSuit(const FString& Hero);

	/**
	 * Constructor-only: hard armour worn over the suit, a skeletal mesh on the mannequin skeleton that copies the
	 * body's pose. Loads every suit in HeroSuits::All() (blender_build_hero_armor.py + import_hero_armor.py).
	 */
	bool UseArmor();

	UPROPERTY(VisibleAnywhere, Category = "Hero|Suit")
	TObjectPtr<USkeletalMeshComponent> Armor;

	UPROPERTY()
	TArray<TObjectPtr<USkeletalMesh>> SuitMeshes;
	int32 SuitIndex = 0;

	/** Constructor-only: HUD portrait /Game/UI/Portraits/T_Portrait_<Hero> and icons /Game/UI/Icons/T_Icon_<Name>, one per ability. */
	void SetUIArt(const FString& Hero, const TArray<FString>& IconNames);

	/** Camera kick: adds to a shake that decays over a few tenths of a second. */
	void AddCameraShake(float Strength);

	/**
	 * Constructor-only: swap the mannequin for an imported hero model made by Scripts/import_hero.py
	 * (/Game/Characters/<Hero>/SKM_<Hero> + ABP_Unarmed_<Hero>). Returns false and keeps the mannequin if missing.
	 */
	bool UseImportedModel(const FString& Hero);
	/** Constructor-only: a retargeted animation from /Game/Characters/<Hero>/Anims. */
	static UAnimSequence* FindImportedAnim(const FString& Hero, const FString& MannequinAnimName);
	void ApplySuit();

	/** Plays a single looping animation instead of the anim blueprint (for poses the ABP doesn't have). */
	void PlayOverrideAnim(UAnimSequence* Anim);
	void ClearOverrideAnim();

	/** Puts the mesh back to its normal place under the capsule after a custom pose. */
	void ResetMeshTransform();

	/** Pushes simulating physics bodies away from Center. Returns how many were hit. */
	int32 ApplyRadialPush(const FVector& Center, float Radius, float Speed, float UpBias = 0.3f) const;

private:
	UPROPERTY()
	TObjectPtr<UAnimSequence> CurrentOverrideAnim;
	FTimerHandle OneShotTimer;

	FVector MeshBaseLocation = FVector::ZeroVector;
	FRotator MeshBaseRotation = FRotator::ZeroRotator;
};
