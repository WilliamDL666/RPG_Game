#include "CityBlocks.h"

#include "Components/BoxComponent.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"

ACityBlocks::ACityBlocks()
{
	PrimaryActorTick.bCanEverTick = false;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent->SetMobility(EComponentMobility::Static);
}

const ACityBlocks* ACityBlocks::Get(const UWorld* World)
{
	TActorIterator<ACityBlocks> It(World);
	return It ? *It : nullptr;
}

void ACityBlocks::BeginPlay()
{
	Super::BeginPlay();
	if (!Playable.IsValid) { return; }
	// Four unseen walls round the city and a floor under all of it: nobody leaves the map and nobody falls out of it.
	const FBox City = Playable.ExpandBy(FVector(Margin, Margin, 0.f));
	const FVector Middle = City.GetCenter(), Half = City.GetExtent();
	constexpr float Thick = 1000.f, Tall = 60000.f;
	const auto Wall = [this](const FVector& Centre, const FVector& Extent)
	{
		UBoxComponent* Box = NewObject<UBoxComponent>(this);
		Box->SetBoxExtent(Extent);
		Box->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
		Box->SetCollisionObjectType(ECC_WorldStatic);
		Box->SetCollisionResponseToAllChannels(ECR_Ignore);
		Box->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
		Box->SetCollisionResponseToChannel(ECC_PhysicsBody, ECR_Block);
		Box->SetCanEverAffectNavigation(false);
		Box->SetWorldLocation(Centre);
		Box->RegisterComponent();
	};
	Wall(FVector(City.Min.X - Thick, Middle.Y, 0.f), FVector(Thick, Half.Y + Thick * 2.f, Tall));
	Wall(FVector(City.Max.X + Thick, Middle.Y, 0.f), FVector(Thick, Half.Y + Thick * 2.f, Tall));
	Wall(FVector(Middle.X, City.Min.Y - Thick, 0.f), FVector(Half.X + Thick * 2.f, Thick, Tall));
	Wall(FVector(Middle.X, City.Max.Y + Thick, 0.f), FVector(Half.X + Thick * 2.f, Thick, Tall));
	Wall(FVector(Middle.X, Middle.Y, -400.f), FVector(Half.X + Thick * 2.f, Half.Y + Thick * 2.f, 340.f));
}

int32 ACityBlocks::AddBatch(FName Group, UStaticMesh* Mesh, const TArray<FTransform>& Where, const TArray<UMaterialInterface*>& Materials, bool bSolid, float CullDistance, bool bShadow)
{
	if (!Mesh || Where.IsEmpty()) { return INDEX_NONE; }
	Modify();
	// Nanite culls every instance by itself; anything else needs the engine's cluster tree for that.
	UClass* Kind = Mesh->HasValidNaniteData() ? UInstancedStaticMeshComponent::StaticClass() : UHierarchicalInstancedStaticMeshComponent::StaticClass();
	UInstancedStaticMeshComponent* Batch = NewObject<UInstancedStaticMeshComponent>(this, Kind, MakeUniqueObjectName(this, Kind, *FString::Printf(TEXT("%s_%s"), *Group.ToString(), *Mesh->GetName())), RF_Transactional);
	Batch->SetMobility(EComponentMobility::Static);
	Batch->SetStaticMesh(Mesh);
	for (int32 i = 0; i < Materials.Num(); ++i)
	{
		if (Materials[i]) { Batch->SetMaterial(i, Materials[i]); }
	}
	Batch->SetCollisionProfileName(bSolid ? TEXT("BlockAll") : TEXT("NoCollision"));
	Batch->SetCastShadow(bShadow);
	Batch->bUseDefaultCollision = false;
	if (CullDistance > 0.f) { Batch->SetCullDistances(FMath::RoundToInt(CullDistance * 0.9f), FMath::RoundToInt(CullDistance)); }
	Batch->SetupAttachment(RootComponent);
	AddInstanceComponent(Batch);
	Batch->RegisterComponent();
	Batch->AddInstances(Where, false, true);
	Batches.Add(Batch);
	Groups.Add(Group);
	return Batches.Num() - 1;
}

void ACityBlocks::SetBatchData(int32 Batch, const TArray<float>& Values, int32 Count)
{
	if (!Batches.IsValidIndex(Batch) || !Batches[Batch] || Count < 1 || Values.Num() != Batches[Batch]->GetInstanceCount() * Count) { return; }
	Batches[Batch]->SetNumCustomDataFloats(Count);
	for (int32 i = 0; i < Batches[Batch]->GetInstanceCount(); ++i)
	{
		Batches[Batch]->SetCustomData(i, MakeArrayView(Values.GetData() + i * Count, Count), i == Batches[Batch]->GetInstanceCount() - 1);
	}
}

void ACityBlocks::ClearGroup(FName Group)
{
	Modify();
	for (int32 i = Batches.Num() - 1; i >= 0; --i)
	{
		if (Groups[i] != Group) { continue; }
		if (Batches[i])
		{
			RemoveInstanceComponent(Batches[i]);
			Batches[i]->DestroyComponent();
		}
		Batches.RemoveAt(i);
		Groups.RemoveAt(i);
	}
}
