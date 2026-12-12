#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "HeroCharacter.h"
#include "HeroPlayerController.generated.h"

class UInputAction;
class UInputMappingContext;
struct FInputActionValue;

/**
 * Owns all input, the hero's forms and the power loadout. There is one hero; Titan Form and Mech Armor
 * swap the pawn for another class in place (velocity, camera and health carry over) and V swaps back.
 * Tab opens the power menu, where four powers from the hero's pool are bound to Q/E/R/T.
 */
UCLASS()
class HEROVERSE_API AHeroPlayerController : public APlayerController
{
	GENERATED_BODY()

public:
	AHeroPlayerController();

	/** Roster indices. */
	enum EForm : int32 { FormBase = 0, FormMech = 1, FormTitan = 2 };

	/** The hero's forms: base, mech, titan. */
	UPROPERTY(EditDefaultsOnly, Category = "Heroes")
	TArray<TSubclassOf<AHeroCharacter>> Roster;

	UPROPERTY(EditDefaultsOnly, Category = "Heroes")
	float SwitchCooldown = 0.35f;

	/** Debug (-StartHero=N): jump straight to a form. */
	void SwitchToHero(int32 Index);

	/** Queues a transformation for the next tick (powers call this mid-activation). False if it can't happen now. */
	bool RequestTransform(int32 Form);
	/** V: back to the base form. */
	void RevertForm();

	/** Called by the hero when health hits zero: back to the start in base form. */
	void OnHeroDowned(AHeroCharacter* Hero);

	/** Health regenerates at this fraction of max per second after a few seconds without taking damage. */
	UPROPERTY(EditDefaultsOnly, Category = "Heroes")
	float RegenPerSecond = 0.03f;

	UPROPERTY(EditDefaultsOnly, Category = "Heroes")
	float RegenDelay = 6.f;

	/** Inherited speed is capped on transformation so the new form never spawns at flight speed. */
	UPROPERTY(EditDefaultsOnly, Category = "Heroes")
	float MaxInheritedSpeed = 2500.f;

	int32 GetCurrentHeroIndex() const { return CurrentHeroIndex; }
	float GetLastSwitchTime() const { return LastSwitchTime; }

	// --- Power menu ---
	bool IsPowerMenuOpen() const { return bMenuOpen; }
	void TogglePowerMenu();
	/** Power picked in the menu, waiting for a key to be bound to (INDEX_NONE = none). */
	int32 GetMenuSelection() const { return MenuSelection; }
	/** Base-form power index on each of Q/E/R/T. */
	const TArray<int32>& GetLoadout() const { return Loadout; }
	/** Binds a base-form power to a key; a power already on another key swaps places. */
	void AssignPower(int32 Slot, int32 AbilityIndex);
	/** The base form's defaults, for listing powers while transformed. */
	const AHeroCharacter* GetBaseHeroDefaults() const;

	/** Debug: fire the power on key slot 0-3, as if the key was pressed. */
	UFUNCTION(Exec)
	void HvPower(int32 Slot);
	UFUNCTION(Exec)
	void HvMenu() { TogglePowerMenu(); }
	UFUNCTION(Exec)
	void HvAssign(int32 Slot, int32 AbilityIndex) { AssignPower(Slot, AbilityIndex); }
	UFUNCTION(Exec)
	void HvRevert() { RevertForm(); }
	/** Debug: press a button by name: attack, dive, zip, move (RMB), jump, charge (fills the ultimate). */
	UFUNCTION(Exec)
	void HvAct(const FString& What);
	/** Debug: chase camera distance, for close-up screenshots. */
	UFUNCTION(Exec)
	void HvArm(float Length);
	UFUNCTION(Exec)
	void HvLang() { OnLanguage(); }
	UFUNCTION(Exec)
	void HvView() { OnViewToggle(); }
	/** Debug: turn the camera by this many degrees. */
	UFUNCTION(Exec)
	void HvLook(float Yaw, float Pitch) { SetControlRotation(GetControlRotation() + FRotator(Pitch, Yaw, 0.f)); }

	// Free-roam objectives shown on the HUD.
	/** How many different powers have been used this session. */
	int32 GetPowersUsedCount() const;
	float GetDistanceTravelled() const { return DistanceTravelled; }
	bool HasReachedTallestTower() const { return bReachedTower; }
	/** Roof of the tallest building, the free-roam waypoint. */
	bool GetTowerWaypoint(FVector& OutLocation) const;

protected:
	virtual void BeginPlay() override;
	virtual void SetupInputComponent() override;
	virtual void OnPossess(APawn* InPawn) override;
	virtual void PlayerTick(float DeltaTime) override;

private:
	void CreateInputAssets();
	AHeroCharacter* GetHero() const;

	void OnMove(const FInputActionValue& Value);
	void OnLook(const FInputActionValue& Value);
	void OnJumpStarted();
	void OnJumpCompleted();
	void OnSprintStarted();
	void OnSprintCompleted();
	void OnAbilityStarted();
	void OnAbilityCompleted();
	void OnDescendStarted();
	void OnDescendCompleted();
	void OnRevert() { RevertForm(); }
	void OnLanguage();
	void OnViewToggle();
	void OnMenu() { TogglePowerMenu(); }
	void OnAttack();
	void OnDiveStarted();
	void OnDiveCompleted();
	void OnZip();
	void DoSwitch(int32 Index, bool bForced);
	void Respawn();
	void LoadLoadout();
	void RunDebugScript();
	void OnAbility1() { ActivateAbility(0); }
	void OnAbility2() { ActivateAbility(1); }
	void OnAbility3() { ActivateAbility(2); }
	void OnAbility4() { ActivateAbility(3); }
	void ActivateAbility(int32 Slot);
	void UpdateObjectives();

	// Input assets are built in code so the project needs no input .uasset files yet.
	UPROPERTY() TObjectPtr<UInputMappingContext> MappingContext;
	UPROPERTY() TObjectPtr<UInputAction> MoveAction;
	UPROPERTY() TObjectPtr<UInputAction> LookAction;
	UPROPERTY() TObjectPtr<UInputAction> JumpAction;
	UPROPERTY() TObjectPtr<UInputAction> SprintAction;
	UPROPERTY() TObjectPtr<UInputAction> AbilityAction;
	UPROPERTY() TObjectPtr<UInputAction> DescendAction;
	UPROPERTY() TObjectPtr<UInputAction> RevertAction;
	UPROPERTY() TObjectPtr<UInputAction> MenuAction;
	UPROPERTY() TObjectPtr<UInputAction> LanguageAction;
	UPROPERTY() TObjectPtr<UInputAction> ViewAction;
	UPROPERTY() TArray<TObjectPtr<UInputAction>> HeroAbilityActions;
	UPROPERTY() TObjectPtr<UInputAction> AttackAction;
	UPROPERTY() TObjectPtr<UInputAction> DiveAction;
	UPROPERTY() TObjectPtr<UInputAction> ZipAction;

	TArray<FHeroState> HeroStates;
	int32 CurrentHeroIndex = 0;
	float LastSwitchTime = -100.f;

	/** -StartHero=N on the command line switches to hero N (1-based) once play starts; handy for testing. */
	int32 PendingStartHero = INDEX_NONE;

	int32 PendingForm = INDEX_NONE;

	bool bMenuOpen = false;
	int32 MenuSelection = INDEX_NONE;
	TArray<int32> Loadout;
	bool bLoadoutLoaded = false;

	/** -HvScript="6=HvMenu|9=HvPower 1": console commands run at the given seconds, for automated checks. */
	TArray<TPair<float, FString>> DebugScript;

	uint64 PowersUsedMask = 0;
	float DistanceTravelled = 0.f;
	bool bReachedTower = false;
	FVector LastPawnLocation = FVector::ZeroVector;
	bool bHasLastPawnLocation = false;

	/** Falling into the river or off the map edge puts the hero back on the last solid street they stood on. */
	void UpdateFallRecovery();
	FVector LastSafeGround = FVector::ZeroVector;
	bool bHasSafeGround = false;
	float NextSafeGroundSample = 0.f;
	float StreetZ = 0.f;
};
