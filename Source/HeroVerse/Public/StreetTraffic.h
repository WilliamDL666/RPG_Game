#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "StreetTraffic.generated.h"

class ACombatCharacter;
class UBoxComponent;
class UInstancedStaticMeshComponent;
class UStaticMesh;
class UStaticMeshComponent;

/** One kind of vehicle: what it measures and how it drives. The table is at the top of StreetTraffic.cpp. */
struct FCarModel
{
	const TCHAR* Name;
	FVector Size;                // length, width, height
	float AxleFront, AxleRear;   // along X from the middle
	float TrackFront, TrackRear; // wheel centres this far left and right of the middle
	float WheelRadius;
	float Mass;                  // kg
	float Health;
	float Pace;                  // of the speed limit
	float Pull;                  // acceleration, cm/s2
	int32 Moving;                // how many of them drive at once
};

/** A stretch of a road that cars do not use. */
USTRUCT(BlueprintType)
struct FRoadGap
{
	GENERATED_BODY()

	/** An avenue runs along Y, a street along X. */
	UPROPERTY(EditAnywhere, Category = "Traffic") bool bAvenue = false;
	UPROPERTY(EditAnywhere, Category = "Traffic") float Centre = 0.f;
	UPROPERTY(EditAnywhere, Category = "Traffic") float From = 0.f;
	UPROPERTY(EditAnywhere, Category = "Traffic") float To = 0.f;
	/** False where there is no road at all, so nobody walks there either. */
	UPROPERTY(EditAnywhere, Category = "Traffic") bool bWalkable = true;
};

USTRUCT(BlueprintType)
struct FParkedCar
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, Category = "Traffic") FTransform Where;
	UPROPERTY(EditAnywhere, Category = "Traffic") int32 Model = 1;
	UPROPERTY(EditAnywhere, Category = "Traffic") FLinearColor Paint = FLinearColor(0.02f, 0.02f, 0.025f);
};

/** A way for pedestrians off the street grid: a plaza, a side street. */
USTRUCT(BlueprintType)
struct FFootpath
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, Category = "Traffic") FVector A = FVector::ZeroVector;
	UPROPERTY(EditAnywhere, Category = "Traffic") FVector B = FVector::ZeroVector;
	UPROPERTY(EditAnywhere, Category = "Traffic") float HalfWidth = 170.f;
};

/** A stretch of pavement between two corners, or the crossing between them. */
struct FSidewalk
{
	FVector2D A, B;
	int32 CornerA = INDEX_NONE, CornerB = INDEX_NONE;
	float Half = 170.f;
	int32 Node = INDEX_NONE; // crossings only: the junction
	int8 Across = -1;        // crossings only: the traffic they cut, 0 along X, 1 along Y
	// Surveyed once at the start: which of the five files side by side are clear every Step, and how high the ground is.
	static constexpr int32 Files = 5;
	float Step = 200.f;
	TArray<uint8> Clear;
	TArray<float> Height;

	float Length() const { return FVector2D::Distance(A, B); }
	FVector2D Way() const { return (B - A).GetSafeNormal(); }
	/** Sideways offset of a file, to the right when going from A to B. */
	float FileAt(int32 File) const { return Half * 0.88f * (File * 0.5f - 1.f); }
	/** Nearest clear file to the one wanted, Along cm from A and on to Until; INDEX_NONE where nobody gets through. */
	int32 ClearFile(float Along, int32 Wanted, float Until = -1.f) const;
	float HeightAt(float Along) const;
};

/**
 * A car torn out of the traffic: a physics body that flies, takes damage, sparks, burns and blows up.
 * Made by AStreetTraffic, which allows a handful at a time.
 */
UCLASS(NotPlaceable, Transient)
class HEROVERSE_API AStreetCar : public AActor
{
	GENERATED_BODY()

public:
	AStreetCar();
	/** Pose is where the car stood: the middle of its wheels, on the road. */
	void Dress(int32 InModel, const FLinearColor& InPaint, float InHealth, const FTransform& Pose, float Speed);
	/** A blow: Kick is a change of speed in cm/s, felt where it lands. */
	void Take(const FVector& At, const FVector& Kick, float Damage);
	virtual void Tick(float DeltaSeconds) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

	UPrimitiveComponent* GetBody() const;
	/** Called every frame while the hero carries it: brushing against things does not wreck it, or them, until he lets go. */
	void Carry();
	/** Burnt out. */
	bool IsWreck() const { return bWreck; }
	/** Seconds since anything happened to it. */
	float GetIdle() const { return Idle; }
	int32 GetModel() const { return Model; }
	/** Where the car would stand if it were on its wheels. */
	FTransform GetPose() const;

private:
	UFUNCTION()
	void OnBump(UPrimitiveComponent* Mine, AActor* Other, UPrimitiveComponent* OtherPart, FVector NormalImpulse, const FHitResult& Hit);
	void Ignite(float Seconds);
	void Explode();
	void PlaceWheels();

	UPROPERTY() TObjectPtr<UBoxComponent> Body;
	UPROPERTY() TObjectPtr<UBoxComponent> Cabin;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Shell;
	UPROPERTY() TObjectPtr<UInstancedStaticMeshComponent> Wheels;
	/** Wheels thrown clear by the explosion: they hop down the road by themselves, no physics body needed. */
	struct FFlung { TWeakObjectPtr<UStaticMeshComponent> Part; FVector Speed; FRotator Spin; int32 Hops; };
	TArray<FFlung> Flung;
	TWeakObjectPtr<class APowerEffect> Fire;

	int32 Model = 1;
	FLinearColor Paint = FLinearColor::Black;
	float Health = 100.f, Fuse = 0.f;
	float Idle = 0.f, Calm = 0.f, NextSpark = 0.f, NextScrape = 0.f, NextHurt = 0.f, Carried = -1.f;
	float Roll = 0.f, RollSpeed = 0.f;
	FVector LastVelocity = FVector::ZeroVector, Spot = FVector::ZeroVector;
	bool bBurning = false, bWreck = false;
	uint8 WheelsLeft = 0xF;
};

/**
 * The street traffic: right-hand, two driving lanes each way, with signals, and parked cars at the kerb.
 * The city hands it a grid of avenues and streets (Scripts/build_manhattan.py) that is saved with the level.
 * Cars are rows in an array drawn as instanced meshes, kept in a circle round the player; they become real physics
 * bodies (AStreetCar) only when something hits them. Pedestrians read the pavements and the signals from here too.
 */
UCLASS()
class HEROVERSE_API AStreetTraffic : public AActor
{
	GENERATED_BODY()

public:
	AStreetTraffic();
	static AStreetTraffic* Get(const UWorld* World);

	// --- The city, set from Python ---

	/** Avenues run along Y at these X, streets along X at these Y. HalfWidth is the kerb's distance from the centre line. */
	UFUNCTION(BlueprintCallable, Category = "Traffic")
	void SetGrid(const TArray<float>& InAvenueX, const TArray<float>& InStreetY, float InHalfWidth = 900.f);
	/** No cars between From and To on the road at Centre; whole stretches between junctions close. */
	UFUNCTION(BlueprintCallable, Category = "Traffic")
	void CloseSegment(bool bAvenue, float Centre, float From, float To, bool bWalkable = true);
	/** Model is an index into the car table: 0 Taxi, 1 Sedan, 2 SUV, 3 Van, 4 Pickup, 5 Bus, 6 Truck. */
	UFUNCTION(BlueprintCallable, Category = "Traffic")
	void AddParked(const FTransform& Where, int32 Model, FLinearColor Paint);
	/** Lines the kerbs of every open road with parked cars. Fill 0..1 is how many places are taken. Returns the number of cars. */
	UFUNCTION(BlueprintCallable, Category = "Traffic")
	int32 ParkAlong(float Fill = 0.75f, int32 Seed = 3);
	UFUNCTION(BlueprintCallable, Category = "Traffic")
	void ClearParked();
	/** A way for pedestrians that is not beside a road of the grid. */
	UFUNCTION(BlueprintCallable, Category = "Traffic")
	void AddFootpath(FVector A, FVector B, float PathHalfWidth = 170.f);

	UPROPERTY(EditAnywhere, Category = "Traffic") TArray<float> AvenueX;
	UPROPERTY(EditAnywhere, Category = "Traffic") TArray<float> StreetY;
	UPROPERTY(EditAnywhere, Category = "Traffic") float HalfWidth = 900.f;
	UPROPERTY(EditAnywhere, Category = "Traffic") TArray<FRoadGap> Closed;
	UPROPERTY(EditAnywhere, Category = "Traffic") TArray<FParkedCar> Parked;
	UPROPERTY(EditAnywhere, Category = "Traffic") TArray<FFootpath> Footpaths;
	/** Height of the road and of the pavement. */
	UPROPERTY(EditAnywhere, Category = "Traffic") float RoadZ = 0.f;
	UPROPERTY(EditAnywhere, Category = "Traffic") float PavementZ = 15.f;
	/** How much lower the road is at the kerb than along its middle. */
	UPROPERTY(EditAnywhere, Category = "Traffic") float Camber = 6.f;
	/** How far cars go on past the outermost junctions, where there is road. */
	UPROPERTY(EditAnywhere, Category = "Traffic") float Beyond = 24000.f;

	// --- What powers do to it ---

	/**
	 * A heavy blow. Every car within Radius of At is torn loose, damaged and thrown with Impulse (a change of speed in cm/s;
	 * straight up or down means outwards from At, at that speed). Returns false if there was no car to hit.
	 */
	bool Strike(const FVector& At, float Radius, const FVector& Impulse, float Damage);
	/** The same for a push that fades with distance, as AHeroCharacter::ApplyRadialPush has it. Weak ones only rock the cars. */
	int32 Shove(const FVector& Center, float Radius, float Speed, float UpBias);
	/** Tears the cars within reach off the road without a kick, for the gravity well. */
	int32 Loosen(const FVector& At, float Radius);
	/** The car nearest to the line of sight that scores better than Best (as telekinesis rates its targets), torn loose. */
	UPrimitiveComponent* Lift(const FVector& Eye, const FVector& Way, float Range, float Best, const AActor* Hero);

	// --- What pedestrians ask ---

	const TArray<FSidewalk>& GetSidewalks() const { return Walks; }
	/** Where to go on from a corner; stays on the kerb (INDEX_NONE) when the only way on is a red crossing. */
	int32 NextSidewalk(int32 From, int32 Corner, FRandomStream& Rng) const;
	/** A crossing may be started now. */
	bool MayCross(const FSidewalk& Walk) const;
	/** Seconds until the traffic over a crossing gets green again. */
	float TimeToCross(const FSidewalk& Walk) const;
	/** A spot on a pavement MinDist..MaxDist from Around. */
	bool PickSidewalk(const FVector& Around, float MinDist, float MaxDist, FRandomStream& Rng, int32& OutWalk, FVector& Out) const;
	/** The pavement at or beside a point. */
	int32 FindSidewalk(const FVector& At, float Range) const;
	/** On the part of a road that belongs to cars. */
	bool OnRoad(const FVector& At, float Margin = 0.f) const;

	virtual void Tick(float DeltaSeconds) override;
	static const FCarModel& Table(int32 Model);
	static int32 TableNum();
	UStaticMesh* BodyMesh(int32 Model) const;
	UStaticMesh* WheelMesh(int32 Model) const;
	/** True while the real car models are not there and the air car stands in for them. */
	bool IsStandIn(int32 Model) const;
	/** Middle of a wheel, 0 front left, 1 front right, 2 rear left, 3 rear right, from the middle of the car on the road. */
	static FVector Hub(int32 Model, int32 Wheel);
	void Forget(AStreetCar* Car) { Wild.Remove(Car); }
	/** The city as planned, for trying things out on a level that has no traffic saved with it. */
	static AStreetTraffic* SpawnDefault(UWorld* World, bool bParked = true, bool bMainStreet = false);

protected:
	virtual void BeginPlay() override;

private:
	/** A lane between two junctions, or a path across one. */
	struct FTrack
	{
		FVector2D From, Dir, Out;       // Out: the way it leaves
		float Lead = 0.f, Radius = 0.f, Length = 0.f; // straight for Lead, then a quarter circle
		int32 Node = INDEX_NONE;        // the junction a lane runs into, or the one a turn crosses
		int32 Beside = INDEX_NONE;      // the other lane the same way
		int8 Turn = 0;                  // -1 left, 1 right
		uint8 Axis = 0;                 // 0 along X, 1 along Y, on entering
		bool bLane = true;
		bool bShut = false;             // built over: both lanes this way
		bool bThrough = true;           // straight on and on until out of town
		TArray<int32, TInlineAllocator<3>> Next;
		TArray<FVector2f> Blocked;      // from, to: a pillar or a kiosk stands there
	};
	struct FNode
	{
		FVector2D At;
		int32 Arms = 0;
		bool Arm[4] = {};               // +X, +Y, -X, -Y
		float Offset = 0.f;
		uint8 Light[2] = { 2, 2 };      // 0 red, 1 amber, 2 green
		TArray<int32> Heads[2];         // signal heads facing the traffic along X and along Y
		TArray<int32> Walkers[2];       // pedestrian signals of the crossings over the traffic along X and along Y
		uint8 Walk[2] = { 9, 9 };       // what they show: 0 hand, 1 blinking hand, 2 walk
		TArray<int32, TInlineAllocator<8>> In; // lanes that end here
	};
	struct FCar
	{
		int32 Model = 0, Slot = 0;
		int32 Track = INDEX_NONE, Next = INDEX_NONE, Prev = INDEX_NONE;
		float S = 0.f, V = 0.f, A = 0.f;
		float Shift = 0.f, ShiftFrom = 0.f, ShiftAge = 1.f, ShiftLength = 1000.f; // sideways, while changing lanes; Length is the way it takes
		float Pace = 1.f;
		float Pitch = 0.f, PitchV = 0.f, Roll = 0.f, RollV = 0.f, Bounce = 0.f, BounceV = 0.f;
		float Spin = 0.f, Steer = 0.f, Yaw = 0.f;
		float Brake = 0.f, Shown = -1.f;
		float GlowRear = 0.f;           // red light on the road behind it
		float Health = 100.f, Wait = 0.f, Stood = 0.f, NextThink = 0.f, NextHorn = 0.f, NextBlow = 0.f;
		double Entered = 0.;            // when it drove into the junction
		FLinearColor Paint;
		FVector At = FVector::ZeroVector;
		FTransform Pose, Old;
		bool bLive = false, bFresh = true, bPainted = false;
		bool bHeld = false;             // by something that will not move away by itself
	};
	/** Something standing in the road, for cars to stop for. */
	struct FThing
	{
		TWeakObjectPtr<AActor> Who;
		TWeakObjectPtr<UPrimitiveComponent> Part; // of a wreck in pieces
		FVector2D At, Half;             // Half: from the middle to one end, for cars
		FVector2D Speed;
		float Radius = 40.f;
		bool bPerson = true;
	};
	struct FStill                       // the state of a parked car
	{
		FTransform Pose;
		float Health = 100.f, Rock = 0.f, RockV = 0.f, Side = 1.f, NextBlow = 0.f;
		int32 Slot = INDEX_NONE;
		bool bGone = false, bRocking = false;
	};
	struct FSolid                       // one box of the collision pool
	{
		TObjectPtr<UBoxComponent> Box;
		int32 Car = INDEX_NONE;         // moving cars from 0, parked ones from Cars.Num()
	};

	void Rebuild();
	void BuildTracks();
	void BuildWalks();
	void Survey();
	/** What stands in the lanes themselves, found once. */
	void SurveyRoads();
	int32 AddWalk(int32 CornerA, int32 CornerB, float Half, int32 Node = INDEX_NONE, int8 Across = -1);
	/** The corner at a point; joins a pavement in the middle by splitting it. */
	int32 Join(const FVector2D& At);
	float UntilGreen(const FNode& Node, int32 Axis) const;
	bool HasRoad(const FVector2D& A, const FVector2D& B) const;
	void BuildSignals();
	void BuildMeshes();
	const FRoadGap* Gap(bool bAvenue, float Centre, float From, float To) const;
	void TickSignals();
	void LookAround();
	void Populate();
	bool Place(FCar& Car, bool bAnywhere);
	bool InView(const FVector& At, float Size) const;
	void Drive(float Dt);
	void Think(FCar& Car);
	float Ahead(const FCar& Car, float Reach, FVector2D& OutSpeed, bool& bPerson) const;
	/** Sideways offset of a car changing lanes, Ahead cm further on. */
	/** The shortest way in which this model changes lanes. */
	static float SharpestShift(int32 Model);
	static float ShiftAt(const FCar& Car, float Ahead);
	/** Beginning of the next thing built in the lane; far away if there is none. */
	static float NextBlock(const FTrack& Lane, float S);
	void Follow(const FTrack& Track, float S, FVector2D& At, FVector2D& Way) const;
	void Locate(const FCar& Car, float Offset, FVector2D& At, FVector2D& Way) const;
	int32 ChooseTurn(int32 Lane, int32 Model);
	void Move(FCar& Car, float Dt);
	void Draw(float Dt);
	void Shine(float Dt);
	void TickSolids();
	void Trample();
	void Horn(FCar& Car, bool bLong);
	/** Distance from a point to a car's body. */
	static float Reach(const FTransform& Pose, int32 Model, const FVector& At);
	const FTransform& PoseOf(int32 Any) const;
	int32 ModelOf(int32 Any) const;
	bool Exists(int32 Any) const;
	/** Swaps car Any for a physics body. */
	AStreetCar* TearLoose(int32 Any);
	void Hide(int32 Any);
	/** Puts parked cars that were wrecked back in their places, far from the player. */
	void Mend();
	void Rock(int32 Any, const FVector& From, float Speed);
	template <class T> void Each(const FVector& At, float Radius, T Visit);

	TArray<FTrack> Tracks;
	TArray<FNode> Nodes;
	TArray<FSidewalk> Walks;
	struct FCorner { FVector2D At; TArray<int32, TInlineAllocator<4>> Walks; };
	TArray<FCorner> Corners;            // where pavements and crossings meet
	TArray<FCar> Cars;
	TArray<FStill> Still;
	TArray<FThing> Things;
	TArray<FSolid> Solids;
	TArray<TWeakObjectPtr<AStreetCar>> Wild;
	TArray<int32> Order, Lanes, Near;
	TArray<int32> Sliding;              // cars still partly in the lane they are leaving
	TArray<int32> Begging;              // cars whose lane ends, waiting to be let into the other
	TArray<int32> Tail;                 // the last car on each track
	TArray<TArray<int32>> Boxed;        // the cars inside each junction
	TArray<TArray<int32>> Members;      // the cars of each model, by slot

	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMesh>> BodyMeshes;
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMesh>> WheelMeshes;
	UPROPERTY(Transient) TArray<TObjectPtr<UInstancedStaticMeshComponent>> Moving;
	UPROPERTY(Transient) TArray<TObjectPtr<UInstancedStaticMeshComponent>> MovingWheels;
	UPROPERTY(Transient) TArray<TObjectPtr<UInstancedStaticMeshComponent>> Standing;
	UPROPERTY(Transient) TArray<TObjectPtr<UInstancedStaticMeshComponent>> StandingWheels;
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> Masts;
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> Heads;
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> Hands;
	UPROPERTY(Transient) TArray<TObjectPtr<UBoxComponent>> Boxes;
	UPROPERTY(Transient) TObjectPtr<class USoundWave> HornClip;
	/** Headlights and tail lights on the road at night: material and maths in Scripts/build_traffic_lights.py. */
	UPROPERTY(Transient) TObjectPtr<UInstancedStaticMeshComponent> Glow;
	UPROPERTY(Transient) TArray<TObjectPtr<class USpotLightComponent>> Beams;
	UPROPERTY(Transient) TObjectPtr<class UMaterialParameterCollection> CityParams;
	TArray<int32> BeamCar;
	TArray<float> BeamOn, BeamWant;
	TArray<FTransform> Now, Was, WheelNow, WheelWas, GlowNow;

	FRandomStream Rng;
	FVector Eye = FVector::ZeroVector, Look = FVector::ForwardVector, Middle = FVector::ZeroVector;
	float HalfView = 0.9f;
	float Clock = 0.f, NextLook = 0.f, NextNear = 0.f, NextSolids = 0.f, NextBeams = 0.f, NearLength = 0.f, NextHonk = 0.f;
	bool bFill = true;
	bool bStale = true;                 // the city has changed since it was last surveyed
	int32 GridNodes = 0;                // the junctions proper; after them come the ends of the roads
	int32 Traces = 0;
	float LastFall = 0.f;

public:
	/** Average cost of a tick in ms since the last call, for measuring. */
	double TakeCost();
	FString Report() const;

private:
	double Cost = 0.;
	int32 CostFrames = 0;
};
