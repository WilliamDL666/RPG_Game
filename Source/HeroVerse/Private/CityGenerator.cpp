#include "CityGenerator.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"
#include "UObject/ConstructorHelpers.h"

ACityGenerator::ACityGenerator()
{
	PrimaryActorTick.bCanEverTick = false;

	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent->SetMobility(EComponentMobility::Static);

	// Engine cube is 100 cm, centered on its pivot.
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cube(TEXT("/Engine/BasicShapes/Cube.Cube"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> BuildingMat(TEXT("/Game/LevelPrototyping/Materials/MI_PrototypeGrid_Gray.MI_PrototypeGrid_Gray"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> GroundMat(TEXT("/Game/LevelPrototyping/Materials/MI_PrototypeGrid_TopDark.MI_PrototypeGrid_TopDark"));

	Ground = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Ground"));
	Ground->SetupAttachment(RootComponent);
	Ground->SetMobility(EComponentMobility::Static);
	Ground->SetCollisionProfileName(UCollisionProfile::BlockAll_ProfileName);

	Buildings = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Buildings"));
	Buildings->SetupAttachment(RootComponent);
	Buildings->SetMobility(EComponentMobility::Static);
	Buildings->SetCollisionProfileName(UCollisionProfile::BlockAll_ProfileName);
	// UE 5.6 hits an instance-id ensure when the nav system gathers freshly added instances.
	// No AI yet, so keep the buildings out of navigation for now.
	Buildings->SetCanEverAffectNavigation(false);

	if (Cube.Succeeded())
	{
		Ground->SetStaticMesh(Cube.Object);
		Buildings->SetStaticMesh(Cube.Object);
	}
	if (GroundMat.Succeeded())
	{
		Ground->SetMaterial(0, GroundMat.Object);
	}
	if (BuildingMat.Succeeded())
	{
		Buildings->SetMaterial(0, BuildingMat.Object);
	}
}

void ACityGenerator::BeginPlay()
{
	Super::BeginPlay();
	CacheBuildingData();
}

void ACityGenerator::CacheBuildingData()
{
	BuildingBounds.Reset();
	TallestRoof = GetActorLocation();
	const FBox UnitCube(FVector(-50.f), FVector(50.f));
	for (int32 i = 0; i < Buildings->GetInstanceCount(); ++i)
	{
		FTransform Instance;
		Buildings->GetInstanceTransform(i, Instance, true);
		const FBox Box = UnitCube.TransformBy(Instance);
		BuildingBounds.Add(Box);
		if (Box.Max.Z > TallestRoof.Z)
		{
			TallestRoof = FVector(Box.GetCenter().X, Box.GetCenter().Y, Box.Max.Z);
		}
	}
}

float ACityGenerator::GetCityHalfSize() const
{
	return BlocksPerSide * (BlockSize + StreetWidth) * 0.5f;
}

FString ACityGenerator::GetDistrictName(const FVector& Location) const
{
	const FVector Local = Location - GetActorLocation();
	const float Half = GetCityHalfSize();
	if (FVector2D(Local).Size() < Half * 0.35f)
	{
		return TEXT("MIDTOWN");
	}
	if (FMath::Abs(Local.X) > Half || FMath::Abs(Local.Y) > Half)
	{
		return TEXT("CITY OUTSKIRTS");
	}
	if (Local.X >= 0.f)
	{
		return Local.Y >= 0.f ? TEXT("RIVERFRONT PLAZA") : TEXT("FINANCIAL DISTRICT");
	}
	return Local.Y >= 0.f ? TEXT("OLD HARBOR") : TEXT("UPTOWN HEIGHTS");
}

void ACityGenerator::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	Rebuild();
}

void ACityGenerator::Rebuild()
{
	Buildings->ClearInstances();

	const float Cell = BlockSize + StreetWidth;
	const int32 Half = BlocksPerSide / 2;
	const float CitySize = BlocksPerSide * Cell;

	// Ground slab with a margin so you can't run off the edge right away. Top surface sits at Z = 0.
	const float GroundSize = CitySize + 2.f * Cell;
	Ground->SetRelativeLocation(FVector(0.f, 0.f, -50.f));
	Ground->SetRelativeScale3D(FVector(GroundSize / 100.f, GroundSize / 100.f, 1.f));

	FRandomStream Rng(Seed);
	TArray<FTransform> Instances;
	const float LotSize = (BlockSize - LotGap * (LotsPerSide - 1)) / LotsPerSide;

	for (int32 BX = -Half; BX < BlocksPerSide - Half; ++BX)
	{
		for (int32 BY = -Half; BY < BlocksPerSide - Half; ++BY)
		{
			// Street centerlines sit on multiples of Cell; the block fills the space between them.
			const float BlockMinX = BX * Cell + StreetWidth * 0.5f;
			const float BlockMinY = BY * Cell + StreetWidth * 0.5f;

			// Buildings get taller toward the center, like a downtown.
			const float CenterDist = FVector2D(BX + 0.5f, BY + 0.5f).Size() / FMath::Max(Half, 1);
			const float Downtown = FMath::Clamp(1.f - CenterDist, 0.f, 1.f);

			for (int32 LX = 0; LX < LotsPerSide; ++LX)
			{
				for (int32 LY = 0; LY < LotsPerSide; ++LY)
				{
					if (Rng.FRand() < PlazaChance)
					{
						continue;
					}

					const float Width = LotSize * Rng.FRandRange(0.75f, 1.f);
					const float Depth = LotSize * Rng.FRandRange(0.75f, 1.f);
					float Height = FMath::Lerp(MinHeight, MaxHeight, FMath::Clamp(Rng.FRand() * 0.6f + Downtown * 0.6f, 0.f, 1.f));
					if (Rng.FRand() < SkyscraperChance * (0.5f + Downtown))
					{
						Height = Rng.FRandRange(MaxHeight, SkyscraperHeight);
					}

					const FVector Center(
						BlockMinX + LX * (LotSize + LotGap) + LotSize * 0.5f,
						BlockMinY + LY * (LotSize + LotGap) + LotSize * 0.5f,
						Height * 0.5f);
					const FVector Scale(Width / 100.f, Depth / 100.f, Height / 100.f);
					Instances.Emplace(FRotator::ZeroRotator, Center, Scale);
				}
			}
		}
	}

	// One batched add: per-instance adds trigger a navigation update each time.
	Buildings->AddInstances(Instances, false);
	CacheBuildingData();
}
