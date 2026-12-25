#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "HeroCharacter.h"
#include "HeroPlayerController.generated.h"

class UInputAction;
class AHero_Flyer;
class AHero_Prime;
class ACameraActor;
class UInputMappingContext;
struct FInputActionValue;

/**
 * Owns the hero, power loadout and boarding sequence. The pilot survives while driving.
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
	bool SummonMech();
	FString MechPrompt() const;
	bool InTransfer() const;
	UFUNCTION(Exec) void HvBoard();
	UFUNCTION(Exec) void HvApproach();
	UFUNCTION(Exec) void HvAngle(float Yaw, float Distance, float Height, float AimDistance);
	UFUNCTION(Exec) void HvFold();
	UFUNCTION(Exec) void HvWalk(float Seconds);
	UFUNCTION(Exec) void HvMechDown();
	UFUNCTION(Exec) void HvInspect(float Angle, float Distance, float Height);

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
	/** Experience: missions and destroyed robots. Each rank adds 2% attack, up to rank 25. */
	void MissionDone(int32 Pay);
	void RobotsDestroyed(int32 Count);
	int32 GetRank() const;
	/** 0..1 of the way to the next rank. */
	float GetRankProgress() const;
	/** Debug: start a mission here. 0 rescue, 1 chase, 2 hold, 3 boss. */
	UFUNCTION(Exec)
	void HvMission(int32 Kind);
	void SaveProgress();

	/** The pause menu: rows drawn by the HUD, worked with the mouse, the arrow keys or the pad. */
	struct FPauseRow { FString Label, Value; bool bChange = false; };
	/** 1 while the city is still being lit behind the title card, then down to 0. */
	float GetCurtain() const { return Curtain; }
	float GetCurtainProgress() const { return CurtainProgress; }
	bool IsPauseOpen() const { return bPauseOpen; }
	bool IsKeyPage() const { return bKeyPage; }
	const TArray<FPauseRow>& GetPauseRows() const { return PauseRows; }
	int32 PauseRow = 0;
	/** The key bound to one of the four power slots, for the HUD. */
	FString SlotKey(int32 Slot) const;
	virtual bool InputKey(const FInputKeyEventArgs& Params) override;
	/** Debug: weather 1 clear, 2 rain, 3 fog; and the pause menu, optionally on its key page. */
	UFUNCTION(Exec)
	void HvWeather(int32 Sky);
	/** Debug: one robot of each kind, standing still in front of the camera. */
	UFUNCTION(Exec)
	void HvLineup();
	UFUNCTION(Exec)
	void HvPause(int32 Page);
	int32 GetSuit() const { return SuitIndex; }
	void ChooseSuit(int32 Index);
	/** Next suit (B). */
	UFUNCTION(Exec)
	void HvSuit(int32 Index = -1) { ChooseSuit(Index); }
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
	void HvShot(const FString& ShotName);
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
	/** Debug: stand in front of the Index-th actor tagged Tag (city dressing: HoloSign, Kiosk, HoloScreen...), looking at it. */
	UFUNCTION(Exec)
	void HvGoto(const FString& Tag, int32 Index = 0, float Distance = 700.f);
	/** Debug: move the hero to a world position (cm) and point the camera with yaw/pitch, for screenshots. */
	UFUNCTION(Exec)
	void HvTp(float X, float Y, float Z, float Yaw = 0.f, float Pitch = -10.f);
	/** Test runs only: stands any static mesh in the street, to judge a new model in the game's own light. */
	UFUNCTION(Exec)
	void HvPlace(const FString& MeshPath, float X, float Y, float Z, float Yaw = 0.f);
	/** Test runs only: four copies side by side, each turned a quarter further, to see all sides of a building in one picture. */
	UFUNCTION(Exec)
	void HvFaces(const FString& MeshPath, float X, float Y, float Z, float Step = 4200.f);
	/** Test runs only: measures where the house walls stand along a street that runs in X; the result goes to Saved/Probe.csv. */
	UFUNCTION(Exec)
	void HvProbe(float X0, float X1, float Y);
	/** Test runs only: looks at the city from a fixed point instead of over the hero's shoulder. */
	UFUNCTION(Exec)
	void HvEye(float X, float Y, float Z, float Yaw, float Pitch, float Fov = 60.f);
	UFUNCTION(Exec)
	void HvLang() { OnLanguage(); }
	/** Debug: jump to an hour of the day (0-24); a negative value presses the N key. */
	UFUNCTION(Exec)
	void HvTime(float Hour);
	/** Debug: time the next frames by the wall clock and log average, slowest 5% and GPU time. */
	UFUNCTION(Exec)
	void HvPerf(const FString& Label, int32 Frames = 90);

	/** Lists what is on screen and not Nanite by mesh: how many, at which detail level, how many triangles, whether it casts a shadow. */
	UFUNCTION(Exec)
	void HvMeshes(int32 Lines = 25);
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
	void OnTimeSkip();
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
	enum class EBoardPhase : uint8 { Absent, Incoming, Parked, Boarding, Driving, Leaving, Departing };
	EBoardPhase Phase = EBoardPhase::Absent;
	float PhaseTime = 0.f;
	FVector LandingPoint = FVector::ZeroVector;
	FVector FootPoint = FVector::ZeroVector;
	TWeakObjectPtr<AHero_Flyer> Machine;
	TWeakObjectPtr<AHero_Prime> Pilot;
	TWeakObjectPtr<ACameraActor> DetailView;
	bool bWalkingToMech = false;
	bool bMechDown = false; // it has hit the street
	float WalkTest = 0.f;
	bool bHatchClosing = false;
	bool bActorInSeat = false;
	bool CanBoard() const;
	void TickMech(float DeltaTime);
	void EndRide(bool bEjected);
	void MovePilot(float Time, bool bIn);
	void UseDetailView(FVector Eye, FVector Aim);
	void EndDetailView();
	bool FindStandingSpot(AHeroCharacter* Body, const FVector& Seed, const FVector& Facing, float Range, FVector& Out, bool bSky) const;
	UPROPERTY() TObjectPtr<UInputAction> BoardAction;
	UPROPERTY() TObjectPtr<UInputAction> ConvertAction;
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
	UPROPERTY() TObjectPtr<UInputAction> SuitAction;
	void OnSuit() { ChooseSuit(-1); }
	int32 SuitIndex = 0;
	struct FBinding { const TCHAR* Label; const TCHAR* Id; TWeakObjectPtr<UInputAction> Action; FKey Key; };
	TArray<FBinding> Bindings;
	TArray<FPauseRow> PauseRows;
	float Curtain = 1.f, CurtainProgress = 0.f;
	double CurtainStart = 0., CurtainFrame = 0.;
	int32 SteadyFrames = 0;
	void TickCurtain();
	bool bPauseOpen = false, bKeyPage = false, bAwaitKey = false;
	void SetPauseOpen(bool bOpen);
	void FillPauseRows();
	void ChangePauseRow(int32 Row, int32 Step);
	void LoadBindings();
	void Rebind(int32 Index, const FKey& Key);
	UPROPERTY() TObjectPtr<class UHeroSave> Save;
	void LoadProgress();
	void AddXP(int32 Amount);
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	float NextSave = 30.f;
	bool bKeepSave = true, bTestRun = false;
	UPROPERTY() TObjectPtr<UInputAction> MenuAction;
	UPROPERTY() TObjectPtr<UInputAction> LanguageAction;
	UPROPERTY() TObjectPtr<UInputAction> TimeAction;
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
	float TransferAt = 0.f;

	bool bMenuOpen = false;
	int32 MenuSelection = INDEX_NONE;
	TArray<int32> Loadout;
	bool bLoadoutLoaded = false;

	/** -HvScript="6=HvMenu|9=HvPower 1": console commands run at the given seconds, for automated checks. */
	TArray<TPair<float, FString>> DebugScript;
	bool bTestClock = false;
	float TestTime = 0.f;
	/** Seconds a free test camera has already waited for materials. */
	float EyeWait = 0.f;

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
