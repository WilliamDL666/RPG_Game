#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "SkyTraffic.generated.h"

class UStaticMesh;
class UStaticMeshComponent;

/**
 * Air traffic over the city: air cars and delivery drones flying along straight lanes. Lanes are picked at
 * BeginPlay and kept only if a sphere sweep along their whole length hits nothing, so traffic threads between the
 * towers instead of through them. Height bands: hover cars just over the street, drones over the street, drones
 * between the towers, air cars mid-height, and a skyway above every roof.
 * Vehicles wrap from one end of their lane to the other out past the city edge.
 */
UCLASS()
class HEROVERSE_API ASkyTraffic : public AActor
{
	GENERATED_BODY()

public:
	ASkyTraffic();

	virtual void Tick(float DeltaSeconds) override;

	UPROPERTY(EditAnywhere, Category = "Traffic")
	int32 MaxLanes = 36;

	UPROPERTY(EditAnywhere, Category = "Traffic")
	int32 MaxVehicles = 120;

protected:
	virtual void BeginPlay() override;

private:
	struct FLane
	{
		FVector Start;
		FVector Dir;
		float Length = 0.f;
	};
	struct FVehicle
	{
		TObjectPtr<UStaticMeshComponent> Body;
		int32 Lane = 0;
		float Along = 0.f;
		float Speed = 0.f;
		float Phase = 0.f;
		float Sway = 0.f;
	};

	bool FindLane(FRandomStream& Rng, const FBox& City, float Height, float Clearance, FLane& Out) const;
	UStaticMeshComponent* MakeVehicle(UStaticMesh* Mesh, float Scale);

	UPROPERTY()
	TObjectPtr<UStaticMesh> AirCar;

	UPROPERTY()
	TObjectPtr<UStaticMesh> Drone;

	UPROPERTY()
	TArray<TObjectPtr<UStaticMeshComponent>> Bodies;

	TArray<FLane> Lanes;
	TArray<FVehicle> Vehicles;
	float Clock = 0.f;
};
