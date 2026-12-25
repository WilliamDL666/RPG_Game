#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "CityLandmarks.generated.h"

class UInstancedStaticMeshComponent;
class USkeletalMeshComponent;
class UStaticMesh;
class UStaticMeshComponent;

/**
 * Builds the high-tech layer of whatever city is loaded, by probing it: maglev lines down the longest clear streets
 * with trains shuttling between two stations, landing pads, gardens and radars on flat roofs, charging posts and
 * planters along the pavements, and a statue of the hero near the start.
 * Where the level names its railways itself (ACityBlocks::Rails) they are built as steel elevated lines instead.
 * Meshes come from Scripts/blender_build_landmarks.py and blender_build_elevated.py. Spawned before ASkyTraffic, so its lanes avoid all this.
 */
UCLASS()
class HEROVERSE_API ACityLandmarks : public AActor
{
	GENERATED_BODY()

public:
	ACityLandmarks();
	virtual void Tick(float DeltaSeconds) override;

protected:
	virtual void BeginPlay() override;

private:
	struct FLine
	{
		FVector Start = FVector::ZeroVector;
		FVector Dir = FVector::ForwardVector;
		float Length = 0.f;
		/** Above zero the beam rests on portals with a leg this far out on either side, so that traffic passes below. */
		float Portal = 0.f;
	};
	struct FTrain
	{
		FLine Line;
		TArray<TObjectPtr<UStaticMeshComponent>> Cars;
		float From = 0.f, To = 0.f;
		float At = 0.f, Speed = 0.f, Wait = 0.f;
		bool bForward = true;
	};
	/** The cabin of a station's lift with the two leaves of each landing. Foot turns +Y to the lower doorway, -Y to the bridge. */
	struct FLift
	{
		FTransform Foot;
		float Rise = 0.f;
		TObjectPtr<UStaticMeshComponent> Cabin;
		TArray<TObjectPtr<UStaticMeshComponent>> Doors;
		float At = 0.f, Speed = 0.f, Wait = 0.f, Open = 0.f;
		bool bUp = false;
	};

	UStaticMesh* Mesh(const TCHAR* Name) const;
	/** One draw per mesh and material, however many are placed. */
	void Place(const TCHAR* Name, const FTransform& Where);
	UStaticMeshComponent* AddMoving(const TCHAR* Name, const FTransform& Where, bool bSolid);
	void Paint(UStaticMeshComponent* Component);

	bool IsClear(const FVector& Centre, const FVector& HalfSize, const FQuat& Rotation) const;
	/** Height of whatever is under a point, or false. */
	bool Below(const FVector& From, float Depth, FVector& Out) const;
	/** Finds a level patch of the given half size with nothing standing on it. */
	bool IsFlat(const FVector& Centre, const FVector2D& Half, float Yaw, float Tolerance, FVector& Out) const;

	FLine FindLine(const FBox& City, bool bAlongX, float Height) const;
	void FindLines(const FBox& City, float Street);
	void BuildLine(const FLine& Line);
	/** One support of a line over traffic: legs on both kerbs, a beam across. False where a leg finds no free ground. */
	bool BuildPortal(const FVector& Top, const FQuat& Turn, float Reach);
	/** The steel elevated railway of a planned city (Scripts/blender_build_elevated.py): frames over the traffic, stations with a lift. */
	void BuildElevated(const FLine& Line);
	/** Where a frame's two feet stand, if both find free pavement. */
	bool FrameFeet(const FVector& Top, const FQuat& Turn, float Reach, FVector (&Feet)[2]) const;
	void PlaceFrame(const FVector& Top, const FQuat& Turn, const FVector (&Feet)[2]);
	/** Takes away the city's trees whose crowns reach into a round space of the given radius. */
	void FellTrees(const FVector& Centre, float Reach, float HalfHigh);
	void AddLift(const FVector& Foot, const FQuat& Stand, float Rise);
	void MoveLift(FLift& Lift, float DeltaSeconds);
	float StreetLevel = 0.f;
	void BuildRoofs(const TArray<FBox>& Buildings);
	void BuildStreets();
	void BuildStatue(const FVector& Around);

	UPROPERTY() TArray<TObjectPtr<UStaticMesh>> Meshes;
	UPROPERTY() TMap<FName, TObjectPtr<UInstancedStaticMeshComponent>> Batches;
	UPROPERTY() TMap<FName, TObjectPtr<UMaterialInterface>> Paints;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Moving;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Dishes;
	UPROPERTY() TObjectPtr<USkeletalMeshComponent> Figure;
	UPROPERTY() TObjectPtr<USkeletalMeshComponent> FigureArmor;
	/** The planned city's trees, only while a railway is being built through them. */
	UPROPERTY() TArray<TObjectPtr<UInstancedStaticMeshComponent>> Foliage;
	int32 Felled = 0;
	TArray<FTrain> Trains;
	TArray<FLift> Lifts;
	float Clock = 0.f;
};
