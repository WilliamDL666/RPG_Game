#pragma once

#include "CoreMinimal.h"
#include "HeroCharacter.h"
#include "Hero_Swinger.generated.h"

class AFiberLoom;

/**
 * Web-swinger. Hold RMB to attach a web line to a building and swing.
 * Push into any wall to run up it; Space jumps off, topping out vaults onto the roof.
 * Middle mouse: web zip to the crosshair. X: dive. Hitting a side wall fast runs along it.
 * Q: web pull, E: web dash, R: web bind, T (ultimate): web burst.
 */
UCLASS()
class HEROVERSE_API AHero_Swinger : public AHeroCharacter
{
	GENERATED_BODY()
	friend class AFiberCast; // moves and poses the hero while a filament power plays out (FiberCast.cpp)

public:
	AHero_Swinger();

	virtual void Tick(float DeltaSeconds) override;

	virtual void HandleMove(const FVector2D& Input) override;
	virtual void HandleJumpPressed() override;
	virtual void HandleAbilityPressed() override;
	virtual void HandleAbilityReleased() override;
	virtual FString GetStatusText() const override;
	virtual void HandleZip() override;
	virtual void HandleDive(bool bPressed) override;
	virtual FVector GetSwitchSafetyOffset() const override;
	/** Debug (HvAct wall): stick to the nearest wall, wherever it is. */
	bool DebugClimbAhead();
	virtual FString GetTraversalHint() const override { return TEXT("Hold: web swing  |  Push into walls to climb"); }

protected:
	virtual void BeginPlay() override;
	virtual bool PerformAbility(int32 Slot) override;
	void ReleaseTraversal();

	// --- Swing ---
	UPROPERTY(EditDefaultsOnly, Category = "Hero|Swing")
	float MaxRopeLength = 4500.f;

	/** Anchor must be at least this far above the hero. */
	UPROPERTY(EditDefaultsOnly, Category = "Hero|Swing")
	float MinAnchorHeight = 400.f;

	/** How hard a stretched line pulls back toward rope length. */
	UPROPERTY(EditDefaultsOnly, Category = "Hero|Swing")
	float RopeStiffness = 6.f;

	/** The line slowly reels in, which keeps swings from sagging into the street. */
	UPROPERTY(EditDefaultsOnly, Category = "Hero|Swing")
	float ReelInSpeed = 120.f;

	UPROPERTY(EditDefaultsOnly, Category = "Hero|Swing")
	float SwingAcceleration = 1400.f;

	UPROPERTY(EditDefaultsOnly, Category = "Hero|Swing")
	float MaxSwingSpeed = 4200.f;

	UPROPERTY(EditDefaultsOnly, Category = "Hero|Swing")
	float ReleaseForwardBoost = 500.f;

	UPROPERTY(EditDefaultsOnly, Category = "Hero|Swing")
	float ReleaseUpBoost = 650.f;

	// --- Wall climb ---
	UPROPERTY(EditDefaultsOnly, Category = "Hero|Climb")
	float ClimbSpeed = 500.f;

	/** Holding sprint on a wall turns climbing into a wall run. */
	UPROPERTY(EditDefaultsOnly, Category = "Hero|Climb")
	float WallRunSpeed = 1100.f;

	UPROPERTY(EditDefaultsOnly, Category = "Hero|Climb")
	float WallJumpOutSpeed = 700.f;

	UPROPERTY(EditDefaultsOnly, Category = "Hero|Climb")
	float WallJumpUpSpeed = 750.f;

	UPROPERTY(EditDefaultsOnly, Category = "Hero|Climb")
	TObjectPtr<UAnimSequence> WallIdleAnim;

	UPROPERTY(EditDefaultsOnly, Category = "Hero|Climb")
	TObjectPtr<UAnimSequence> WallMoveAnim;

	/** Hanging from the line: web arm up, legs tucked (blender_build_traversal_anims.py). */
	UPROPERTY(EditDefaultsOnly, Category = "Hero|Swing")
	TObjectPtr<UAnimSequence> SwingAnim;

	/** Whole-body poses for the filament powers: on guard, leaning back into the line, low with the feet wide. */
	UPROPERTY() TArray<TObjectPtr<UAnimSequence>> Stances;

	/** Bone the line shoots from. */
	UPROPERTY(EditDefaultsOnly, Category = "Hero|Swing")
	FName WebHandBone = TEXT("hand_r");

private:
	bool TryAttach();
	void StopSwing(bool bBoost);
	void TickSwing(float DeltaSeconds);

	void CheckForWall(float DeltaSeconds);
	void StartClimb(const FHitResult& WallHit);
	void StopClimb();
	void TickClimb(float DeltaSeconds);
	void JumpOffWall();

	/** Fires a line from the wrist to a place in the city. Hold: lets go this long after it bites; 0 holds on. */
	int32 FireLine(const FHitResult& At, float Hold, FName Hand);
	/** Lets go of the swing and zip lines: they recoil and fray away. */
	void DropLines();
	int32 SwingLine = 0, ZipLine = 0, ZipLine2 = 0; // numbers in the loom; a zip has one from each hand
	FVector ZipPoint = FVector::ZeroVector, ZipSide = FVector::ZeroVector; // between the two, and from there to the right one
	float ZipLeft = 0.f;
	float Sidestep = 0.f, Slid = 0.f; // how far the camera is asked to stand to the right of its place, and how far it does
	FVector BoomHome = FVector::ZeroVector;

	bool bWantsSwing = false;
	bool bSwinging = false;
	FVector Anchor = FVector::ZeroVector;
	float RopeLength = 0.f;
	float NextAttachAttemptTime = 0.f;

	bool bClimbing = false;
	/** Climbing variant: running sideways along a wall after hitting it at speed. */
	bool bWallRunH = false;
	FVector WallRunDir = FVector::ForwardVector;
	float SideRunSpeed = 0.f;
	float WallRunTime = 0.f;
	bool bDiving = false;
	float LastZipTime = -100.f;

	void CheckForSideWall();
	void StartWallRun(const FHitResult& WallHit, const FVector& Direction, float Speed);
	FVector WallNormal = FVector::ForwardVector;
	FVector ClimbFacing = FVector::UpVector;
	float WallPushTime = 0.f;
	float NoClimbUntil = 0.f;
};
