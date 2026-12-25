#pragma once

#include "CoreMinimal.h"
#include "CombatCharacter.h"
#include "Components/MeshComponent.h"
#include "GameFramework/Actor.h"
#include "FiberLine.generated.h"

class ACharacter;
class AFiberLoom;
class AHero_Swinger;
struct FFiberFrame;
struct FFiberPen;
struct FFiberSpine;

/** Where one end of a line sits: a bone, a component, a place along another line, or a fixed point. */
struct FFiberEnd
{
	TWeakObjectPtr<const USceneComponent> Part;
	FName Bone;
	FVector At = FVector::ZeroVector; // in the space of the part, or the world without one
	int32 Line = 0;                   // hangs on this line instead, Along 0..1 of its length
	float Along = 1.f;
	bool bHeld = false;

	static FFiberEnd World(const FVector& Point);
	/** Sticks to a component (and one of its bones) at a point given in the world. */
	static FFiberEnd On(const USceneComponent* Part, FName Bone, const FVector& Point);
	static FFiberEnd OnLine(int32 Id, float Along);
	/** The part has gone, or a robot has burst and is hidden. */
	bool IsLost() const;
	FTransform Frame() const;
};

/** One line to be fired. */
struct FFiberShot
{
	FFiberEnd From, To;
	FVector Normal = FVector::UpVector; // of the surface it hits, in the world
	float Delay = 0.f;
	float Flight = 0.f;  // seconds to get there; 0 works it out from the distance
	float Thick = 1.f;   // 1 is a bundle of 8 cm
	float Roots = 34.f;  // how far the end frays out over the surface; 0 for none
	float Curve = 0.f;   // radius of the body it sticks to; 0 for a flat wall
	float Hold = 0.f;    // lets go this long after contact; 0 holds until Release
	float Load = 0.7f;   // 0..1.5: tension, seen as light running along it
	bool bFine = true;   // full detail; false for the many lines of a burst
};

/** A strand wound round a body. Heights run from 0 at the feet to 1 at the crown. */
struct FFiberWrap
{
	const ACharacter* Body = nullptr;
	float From = 0.3f, To = 0.6f;
	float Turns = 1.75f;
	float Phase = 0.f, Sense = 1.f;
	float Delay = 0.f, Seconds = 0.16f;
	float Thick = 0.9f; // 1 is a band 10 cm wide
	bool bFine = true;
};

/**
 * The one mesh all nanofibre is drawn with. Its buffers are made once at full size and refilled, so a frame of lines costs
 * a copy and two draw calls, and nothing is allocated while they move.
 */
UCLASS()
class HEROVERSE_API UFiberMesh : public UMeshComponent
{
	GENERATED_BODY()
public:
	UFiberMesh();
	/** A frame the renderer has finished reading, or null if it is still behind. */
	FFiberFrame* Open();
	bool Submit(FFiberFrame* Frame, const FBox& Box);
	virtual FPrimitiveSceneProxy* CreateSceneProxy() override;
	virtual int32 GetNumMaterials() const override { return 2; }
	virtual FBoxSphereBounds CalcBounds(const FTransform& LocalToWorld) const override;
private:
	TSharedPtr<FFiberFrame, ESPMode::ThreadSafe> Frames[3];
	FBox Extent = FBox(FVector(-100.), FVector(100.));
};

/**
 * Spins, moves and draws every nanofibre line in the world: braided bundles that fly out whipping, snap taut, sag, hum under
 * load, and recoil and fray apart when they are let go. Lines are addressed by the number Shoot and Wrap return.
 */
UCLASS(NotPlaceable, Transient)
class HEROVERSE_API AFiberLoom : public AActor
{
	GENERATED_BODY()
public:
	AFiberLoom();
	/** The loom of this world. It takes the caster as its owner, so a stopped clock does not stop their lines. */
	static AFiberLoom* Get(AActor* Caster);
	/** The fibre material and its glow, for loading them before the first cast. */
	static void Materials(TArray<UMaterialInterface*>& Into);

	int32 Shoot(const FFiberShot& Shot);
	int32 Wrap(const FFiberWrap& Wrap);
	/** Lets go: the hand's end flies, or with bHandHolds the far one. The line recoils, frays and drifts away over Life. Clears the id. */
	void Release(int32& Id, float Life = 0.95f, bool bHandHolds = false, const FVector& Kick = FVector::ZeroVector);
	/** Breaks at both ends. */
	void Tear(int32& Id, const FVector& Kick, float Life = 0.9f);
	void SetLoad(int32 Id, float Load);
	/** Centimetres of line paid out beyond the straight distance: it sags by as much as that needs. */
	void SetSlack(int32 Id, float Centimetres);
	/** Sets it vibrating. */
	void Pluck(int32 Id, float Amplitude);
	/** Has it reached its target? */
	bool HasStruck(int32 Id) const;
	/** The far end as last drawn. */
	FVector GetTip(int32 Id) const;
	/** Loose threads thrown from a point. */
	void Fray(const FVector& At, const FVector& Way, int32 Count, float Speed, float Length = 22.f);

	virtual void Tick(float DeltaSeconds) override;

	static constexpr int32 MaxNodes = 60;

private:
	struct FStrand
	{
		int32 Id = 0; // 0 is a free slot
		FFiberEnd From, To;
		FVector Normal = FVector::UpVector; // in the frame of the far end
		float Age = 0.f, Flight = 0.1f, Hold = 0.f;
		float Thick = 1.f, Roots = 0.f, Curve = 0.f;
		float Load = 0.f, WantLoad = 0.f, Slack = 0.f, WantSlack = 0.f;
		float Shake = 0.f, ShakeTime = 0.f;
		float Loose = -1.f, Life = 1.f; // seconds since it was let go; below zero while it holds
		bool bKeepNear = false, bKeepFar = false, bStruck = false, bFine = true;
		// Coils only.
		TWeakObjectPtr<const ACharacter> Body;
		bool bCoil = false;
		float Low = 0.f, High = 1.f, Turns = 1.f, Phase = 0.f, Sense = 1.f;
		FVector Core = FVector::ZeroVector, Axis = FVector::UpVector; // of the body it lies on
		int32 Seed = 0, Nodes = 0;
		FVector A = FVector::ZeroVector, B = FVector::ZeroVector;
		FVector P[MaxNodes], Q[MaxNodes]; // where the nodes are and were
		float Rest[MaxNodes];
		/** Let go at the far end only: the hand takes it back in. */
		bool IsReeled() const { return Loose >= 0.f && bKeepNear && !bKeepFar && !bCoil; }
	};
	/** The frayed end left stuck to a surface. */
	struct FRoot
	{
		FFiberEnd At;
		FVector Normal, Pull;
		float Size = 0.f, Curve = 0.f, Age = 0.f, Left = 1.f, Thick = 1.f;
		int32 Line = 0, Seed = 0;
		bool bFine = true;
	};
	struct FThread
	{
		FVector At, Speed, Way;
		float Age = 0.f, Life = 0.f, Length = 20.f;
		int32 Seed = 0;
	};
	/** The outline of a standing body, from its bones: strands pulled tight lie on it. */
	struct FHull
	{
		TWeakObjectPtr<const ACharacter> Body;
		FVector Root, X, Y, Z;
		float Bottom = 0.f, Top = 180.f;
		float Loose = 34.f; // joints further out than this are not tied in
		FVector4f Knob[24]; // x, y, height, radius
		int32 Num = 0;
		float Reach(float Angle, float Height) const;
	};

	FStrand* Find(int32 Id);
	const FStrand* Find(int32 Id) const;
	FStrand* Take();
	FVector Place(const FFiberEnd& End) const;
	const FHull* Outline(const ACharacter* Body);
	void Strike(FStrand& L);
	void Span(FStrand& L) const;
	void Wind(FStrand& L, const FHull& H) const;
	void Fall(FStrand& L, float Dt) const;
	void Reel(FStrand& L) const;
	void LetGo(FStrand& L, float Life, bool bNear, bool bFar, const FVector& Kick);
	bool Draw();
	bool Trace(const FStrand& L, FFiberSpine& S, const FFiberPen& Pen) const;
	void Weave(const FStrand& L, FFiberPen& Pen) const;
	void Fringe(const FRoot& R, FFiberPen& Pen) const;

	UPROPERTY() TObjectPtr<UFiberMesh> Mesh;
	TArray<FStrand> Strands;
	TArray<FRoot> Fringes;
	TArray<FThread> Threads;
	TArray<FHull> Hulls;
	int32 Issued = 0, NextThread = 0;
	int32 WarmUp = 240; // frames left in which an empty mesh is drawn, to have its shaders and pipeline made
	bool bEmpty = true;
};

/**
 * One cast of a filament power, from the shot to the last thread: the lines, what they do to whoever they catch, and the
 * dust, blows and camera that go with it.
 */
UCLASS(NotPlaceable, Transient)
class HEROVERSE_API AFiberCast : public AActor
{
	GENERATED_BODY()
public:
	AFiberCast();
	/** Hauls a robot or a loose prop off its feet to land in front of the hero. */
	static void Pull(AHero_Swinger* Hero, ACombatCharacter* Enemy, UPrimitiveComponent* Prop, const FCombatHit& Blow);
	/** Reels the hero in along a taut line and ends in a blow. */
	static void Dash(AHero_Swinger* Hero, ACombatCharacter* Enemy, const FCombatHit& Blow);
	/** Winds a robot up and pins it to the ground for Seconds. */
	static void Bind(AHero_Swinger* Hero, ACombatCharacter* Enemy, const FCombatHit& Blow, float Seconds);
	/** Lines in every direction; whoever they catch is hauled in, held up, and dropped when it all snaps. OnSnap deals the blow. */
	static void Burst(AHero_Swinger* Hero, float Radius, TFunction<void()> OnSnap);

	virtual void Tick(float DeltaSeconds) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
	enum class EAct : uint8 { Pull, Dash, Bind, Burst };
	struct FCatch
	{
		TWeakObjectPtr<ACombatCharacter> Who;
		TWeakObjectPtr<UPrimitiveComponent> Prop;
		TArray<int32, TInlineAllocator<6>> Lines, Coils, Pins;
		FVector Spot = FVector::ZeroVector;
		float Turn = 0.f;
		FQuat Upright = FQuat::Identity; // how his body sat before he was tied
		bool bTied = false;
		float Lift = 0.f; // how far his body is held up out of the street
	};
	/** Whole-body stances: on guard, leaning back into the line, and low with the feet wide. */
	enum class EStance : uint8 { Guard, Haul, Wide };
	static AFiberCast* Begin(AHero_Swinger* Hero, EAct Act);
	void TickPull(float Dt);
	void TickDash(float Dt);
	void TickBind(float Dt);
	void TickBurst(float Dt);
	/** Winds a body: Count strands, one after the other. */
	void Cocoon(FCatch& C, int32 Count, float Delay, float Gap);
	/** Lines from the coils to the ground round the body. */
	void PinDown(FCatch& C, int32 Count, float Delay);
	void TearLoose(FCatch& C, float Strength);
	void Stand(EStance Stance, float Seconds);
	/** Points one of the hero's arms (0 is the right); it returns by itself when this is not called again. */
	void Arm(int32 Hand, const FVector& At, float Stretch = 1.f) const;
	/** Straps a robot's arms to his sides and has him throw himself against the lines. Strain 0..1, Time drives it. */
	void Strap(FCatch& C, float Strain, float Time);
	void Untie(FCatch& C);
	/** The tumble of a thrown robot is made for a deeper drop than the street: what would go through the pavement is held above it. */
	void HoldAbove(FCatch& C, float Dt, bool bOver = false);
	/** Leans the hero back from the ankles, in degrees, and turns his shoulders. */
	void Brace(float Back, float Twist);
	void Kick();
	bool Passed(float When, float Dt) const { return Age >= When && Age - Dt < When; }
	FVector HandAt(int32 Hand) const;

	EAct Act = EAct::Pull;
	TWeakObjectPtr<AHero_Swinger> Hero;
	TWeakObjectPtr<AFiberLoom> Loom;
	TArray<FCatch> Catches;
	TArray<int32> Web;
	FCombatHit Hit;
	TFunction<void()> Snap;
	float Age = 0.f, Span = 1.f, Mark = 0.f;
	int32 Step = 0;
	bool bBraced = false, bRiding = false;
	FVector Aim = FVector::ZeroVector;
};
