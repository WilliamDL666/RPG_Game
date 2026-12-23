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
 * Meshes come from Scripts/blender_build_landmarks.py. Spawned before ASkyTraffic, so its lanes avoid all this.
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
	};
	struct FTrain
	{
		FLine Line;
		TArray<TObjectPtr<UStaticMeshComponent>> Cars;
		float From = 0.f, To = 0.f;
		float At = 0.f, Speed = 0.f, Wait = 0.f;
		bool bForward = true;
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
	void BuildLine(const FLine& Line);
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
	TArray<FTrain> Trains;
	float Clock = 0.f;
};
