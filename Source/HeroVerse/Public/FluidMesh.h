#pragma once

#include "CoreMinimal.h"
#include "Components/SkeletalMeshComponent.h"
#include "FluidMesh.generated.h"

/**
 * A skeletal mesh that never snaps between animations.
 *
 * Clips here are started with PlayAnimation, which cuts straight to the new pose. This component notices the cut and
 * carries the difference (and its speed) over as an offset that a critically damped spring lets go of: the body flows out of the old
 * motion into the new one, and the new clip still plays at full strength with its timing untouched.
 *
 * With a locomotion twin (heroes only) it can also run on its own legs while the upper body casts, and leans into turns.
 */
UCLASS()
class HEROVERSE_API UFluidMesh : public USkeletalMeshComponent
{
	GENERATED_BODY()

public:
	virtual void FinalizeBoneTransform() override;

	/** Makes the hidden twin that keeps walking and running underneath whatever clip plays on top. */
	void GiveLegs();

	/** Keep the hips over the feet capsule during clips that travel: the game moves the character, not the clip. */
	UPROPERTY() bool bPinHips = false;
	/** Clips authored as whole jumps, and how much of their own height to keep: the character is already in the air. */
	UPROPERTY() TMap<TObjectPtr<const UObject>, float> HipRise;
	/** 0..1: how much of the lower body should follow the twin while a clip plays. Eased inside. */
	float WantLegs = 0.f;
	/** Degrees, in the direction the body faces: X rolls to its right, Y pitches forward. Eased inside; only shown while the anim blueprint is in charge. */
	FVector2D WantLean = FVector2D::ZeroVector;
	/** Degrees the head looks away from the chest: X yaw to the right, Y pitch up. */
	FVector2D WantLook = FVector2D::ZeroVector;
	/**
	 * Points an arm at a place in the world, over whatever clip plays. Hand 0 is the right one. Stretch 1 is a straight arm, 0.5 a hand
	 * held close to the shoulder. Call it every tick; the arm eases there, and back into the clip once the calls stop.
	 */
	void Reach(int32 Hand, const FVector& At, float Stretch = 1.f);

private:
	void Refine();
	void Extend();
	void PrepareBones(int32 Num);

	UPROPERTY(Transient) TObjectPtr<USkeletalMeshComponent> Twin;

	TArray<FTransform> Shown;         // last displayed pose, bone space
	TArray<FVector3f> Turn, TurnRate; // rotation still to let go of, as rotation vectors
	TArray<FVector3f> LastTurn;       // per-frame rotation of the displayed pose, for its speed
	TArray<uint8> Part;               // per bone, see EPart
	FVector Shift = FVector::ZeroVector, ShiftRate = FVector::ZeroVector, HipSpeed = FVector::ZeroVector;
	TWeakObjectPtr<const UObject> LastClip;
	TWeakObjectPtr<const USkeletalMesh> PreparedFor;
	double LastTime = 0.;
	float LastPosition = 0.f, Settling = 0.f, HalfLife = 0.06f, Legs = 0.f, Free = 0.f;
	FVector2D Lean = FVector2D::ZeroVector, Look = FVector2D::ZeroVector;
	int32 Hip = INDEX_NONE;

	struct FReach { FVector At = FVector::ZeroVector, Way = FVector::ZeroVector; float Stretch = 1.f, Bent = 1.f, Amount = 0.f; uint64 Frame = 0; };
	FReach Arms[2];
};
