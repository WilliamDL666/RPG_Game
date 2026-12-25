#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "CityBlocks.generated.h"

class UInstancedStaticMeshComponent;
class UMaterialInterface;
class UStaticMesh;

/**
 * The fabric of the city: every road slab, facade piece, building and street lamp, held as instances instead of
 * one actor each. Filled in the editor by Scripts/build_manhattan.py and saved with the level.
 */
UCLASS()
class HEROVERSE_API ACityBlocks : public AActor
{
	GENERATED_BODY()

public:
	ACityBlocks();

	/** Adds one mesh at many places. Group names a build stage, so a script can redo its own part. Empty Materials keeps the mesh's own. */
	UFUNCTION(BlueprintCallable, Category = "City")
	int32 AddBatch(FName Group, UStaticMesh* Mesh, const TArray<FTransform>& Where, const TArray<UMaterialInterface*>& Materials, bool bSolid = true, float CullDistance = 0.f, bool bShadow = true);

	/** Per-instance numbers for the batch AddBatch just returned (paint colours, sign choice): Count floats for each instance. */
	UFUNCTION(BlueprintCallable, Category = "City")
	void SetBatchData(int32 Batch, const TArray<float>& Values, int32 Count);

	UFUNCTION(BlueprintCallable, Category = "City")
	void ClearGroup(FName Group);

	/** Footprints for the minimap, missions and rooftop dressing; written by the build script, which knows what is a building. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "City")
	TArray<FBox> Buildings;

	/** The ground the player may walk on. Beyond it stands only scenery. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "City")
	FBox Playable = FBox(ForceInit);

	/** Heads of the street lamps, for the pool of real lights at night. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "City")
	TArray<FVector> Lamps;

	/** Elevated railways that run down the middle of a street, as pairs: beam top at one end, beam top at the other. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "City")
	TArray<FVector> Rails;

	/** Where the legs of those railways stand, measured from the middle of the street: on the kerbs, clear of the traffic. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "City")
	float RailLegs = 985.f;

	/** Kerb room the plan has kept free for them: under every frame, and under the middle of every station (beam top, over the street's middle). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "City")
	TArray<FVector> RailFrames;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "City")
	TArray<FVector> RailStops;

	/** How far past Playable the hero can still go (over the last row of houses) before the invisible wall. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "City")
	float Margin = 4600.f;

	static const ACityBlocks* Get(const UWorld* World);

protected:
	virtual void BeginPlay() override;

private:
	UPROPERTY(VisibleAnywhere, Category = "City")
	TArray<TObjectPtr<UInstancedStaticMeshComponent>> Batches;

	/** Which build stage made each batch. */
	UPROPERTY()
	TArray<FName> Groups;
};
