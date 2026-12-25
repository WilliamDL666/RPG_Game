#pragma once

#include "CoreMinimal.h"
#include "Hero_Swinger.h"
#include "Hero_Prime.generated.h"

class AEnergyDisc;
class AEnergyFx;
class APowerEffect;

/**
 * The one playable hero. Keeps the web-slinger's traversal (swing, wall climb, zip) and owns the whole
 * power pool; the player picks four of them for Q/E/R/T in the power menu (Tab).
 * Titan swaps the pawn. Vanguard preserves this pawn as the seated pilot.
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
		Telekinesis, FreeFlight, GravityWell,
		LightningChain, MeteorFall, BladeOrbit, Aegis, FrostNova, PowerCount
	};

	virtual void Tick(float DeltaSeconds) override;
	virtual bool InPoweredFlight() const override { return bInFlight; }
	virtual void HandleAttack() override;
	virtual void HandleMove(const FVector2D& Input) override;
	virtual void HandleJumpPressed() override;
	virtual void Landed(const FHitResult& Hit) override;
	virtual void HandleJumpReleased() override;
	virtual void HandleDescend(bool bPressed) override;
	virtual void HandleAbilityPressed() override;
	virtual void HandleZip() override;
	virtual void HandleDive(bool bPressed) override;
	virtual FString GetTraversalHint() const override;
	void ReleasePowers();
	virtual void PlayTransformIn(int32 FromForm) override;
	virtual float ReceiveHit(const FCombatHit& Hit, AActor* Source) override;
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
	bool ExecutePower(int32 Slot);
	void ShowCast(int32 Slot);
	void ReleaseCast(int32 Slot);
	bool ToggleLift();
	void DropLift(bool bThrow, bool bSlam=false);

	struct FThrownObject
	{
		TWeakObjectPtr<UPrimitiveComponent> Body;
		TWeakObjectPtr<AEnergyFx> Trail;
		FVector Previous;
		FVector Aim;
		float Radius=0.f;
		float Height=0.f;
		float Time=0.f;
		bool bSlam=false;
	};
	TArray<FThrownObject> Thrown;
	void LaunchHeld(UPrimitiveComponent* Body, bool bSlam);
	void TickThrown(float Dt);
	void KineticHit(FThrownObject& Shot, FVector Point, FVector Normal, ACombatCharacter* Direct);
	void StopThrown();
	void ToggleFlight();
	void TickPowers(float DeltaSeconds);
	void TickWell(float DeltaSeconds);

	// Hero_Arcana.cpp
	void CastChain();
	void CastMeteors();
	void CastFrost();
	void StartBlades();
	void StartAegis();
	void TickArcana(float DeltaSeconds);
	void EndArcana();
	TWeakObjectPtr<APowerEffect> BladeAura;
	TWeakObjectPtr<APowerEffect> AegisAura;
	float BladesRemaining = 0.f;
	float BladeTick = 0.f;
	float AegisRemaining = 0.f;
	float AegisTick = 0.f;

	void LoadStrikes();
	void StartStrike(int32 Move);
	void AdvanceStrike(float DeltaSeconds);
	void ConnectStrike();
	void CancelStrike(bool bBreakChain=true);
	UPROPERTY() TArray<TObjectPtr<UAnimSequence>> Strikes;
	TWeakObjectPtr<APowerEffect> Swipe;
	TWeakObjectPtr<ACombatCharacter> StrikeFocus;
	int32 ActiveStrike=INDEX_NONE;
	float StrikeFrame=0.f;
	float QueuedUntil=-1.f;
	float ZoomPulse=0.f;
	float ZoomPeak=0.f;
	bool bConnected=false;
	bool bLaunchConnected=false;
	bool bSwung=false;
	bool bAirStrikeUsed=false;
	/** Which stretch of a borrowed clip a cast uses: first frame, last frame (at 60 per second), speed. */
	TArray<FVector3f> CastCuts;
	FVector StrikeDir=FVector::ForwardVector;

	UPROPERTY() TArray<TObjectPtr<UAnimSequence>> Casts;
	TWeakObjectPtr<UPrimitiveComponent> HeldBody;
	TWeakObjectPtr<ACombatCharacter> HeldEnemy;
	TWeakObjectPtr<AEnergyFx> LiftAura;
	FVector HoldVelocity = FVector::ZeroVector;
	/** Seconds left of the repulsor's kick through the body. */
	float Recoil = 0.f;
	void PoseRecoil(float Dt);
	TWeakObjectPtr<APowerEffect> FlightWake;
	TWeakObjectPtr<APowerEffect> WellAura;
	float HoldTime = 0.f;
	bool bInFlight = false;
	/** How the flying body is held: pitch forward, roll into turns. Eased, so it never snaps. */
	FVector2D FlightTilt = FVector2D::ZeroVector;
	float FlightYaw = 0.f, FlightTime = 0.f;
	void PoseFlight(float Dt);
	bool bRise = false;
	bool bSink = false;
	float WellRemaining = 0.f;
	float WellTick = 0.f;
	FVector WellCenter = FVector::ZeroVector;

	UPROPERTY()
	TObjectPtr<AEnergyDisc> Disc;
};
