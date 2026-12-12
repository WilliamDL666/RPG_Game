#include "HeroVisuals.h"

#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"

namespace
{
	template <typename T>
	T* LoadCached(TWeakObjectPtr<T>& Cache, const TCHAR* Path)
	{
		if (!Cache.IsValid())
		{
			Cache = LoadObject<T>(nullptr, Path);
			if (!Cache.IsValid())
			{
				UE_LOG(LogTemp, Warning, TEXT("HeroVisuals: missing %s (run Scripts/create_materials.py)"), Path);
			}
		}
		return Cache.Get();
	}

	UMaterialInstanceDynamic* MakeColored(UObject* Outer, UMaterialInterface* Parent, const FLinearColor& Color)
	{
		if (!Parent)
		{
			return nullptr;
		}
		UMaterialInstanceDynamic* MID = UMaterialInstanceDynamic::Create(Parent, Outer);
		MID->SetVectorParameterValue(TEXT("Color"), Color);
		return MID;
	}
}

namespace HeroVisuals
{
	UStaticMesh* Cube()
	{
		static TWeakObjectPtr<UStaticMesh> Cache;
		return LoadCached(Cache, TEXT("/Engine/BasicShapes/Cube.Cube"));
	}

	UStaticMesh* Cylinder()
	{
		static TWeakObjectPtr<UStaticMesh> Cache;
		return LoadCached(Cache, TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	}

	UStaticMesh* Sphere()
	{
		static TWeakObjectPtr<UStaticMesh> Cache;
		return LoadCached(Cache, TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	}

	UStaticMesh* ChamferCube()
	{
		static TWeakObjectPtr<UStaticMesh> Cache;
		return LoadCached(Cache, TEXT("/Game/LevelPrototyping/Meshes/SM_ChamferCube.SM_ChamferCube"));
	}

	UMaterialInstanceDynamic* MakeGlow(UObject* Outer, const FLinearColor& Color, float Intensity)
	{
		static TWeakObjectPtr<UMaterialInterface> Cache;
		UMaterialInstanceDynamic* MID = MakeColored(Outer, LoadCached(Cache, TEXT("/Game/HeroVerse/Materials/M_Glow.M_Glow")), Color);
		if (MID)
		{
			MID->SetScalarParameterValue(TEXT("Intensity"), Intensity);
		}
		return MID;
	}

	UMaterialInstanceDynamic* MakeGlowAdditive(UObject* Outer, const FLinearColor& Color, float Intensity)
	{
		static TWeakObjectPtr<UMaterialInterface> Cache;
		UMaterialInstanceDynamic* MID = MakeColored(Outer, LoadCached(Cache, TEXT("/Game/HeroVerse/Materials/M_GlowAdditive.M_GlowAdditive")), Color);
		if (MID)
		{
			MID->SetScalarParameterValue(TEXT("Intensity"), Intensity);
		}
		return MID;
	}

	UMaterialInstanceDynamic* MakeSolid(UObject* Outer, const FLinearColor& Color, float Metallic, float Roughness)
	{
		static TWeakObjectPtr<UMaterialInterface> Cache;
		UMaterialInstanceDynamic* MID = MakeColored(Outer, LoadCached(Cache, TEXT("/Game/HeroVerse/Materials/M_Solid.M_Solid")), Color);
		if (MID)
		{
			MID->SetScalarParameterValue(TEXT("Metallic"), Metallic);
			MID->SetScalarParameterValue(TEXT("Roughness"), Roughness);
		}
		return MID;
	}

	UStaticMeshComponent* AddPart(AActor* Owner, USceneComponent* Parent, FName Socket, UStaticMesh* Mesh,
		const FVector& Location, const FRotator& Rotation, const FVector& Scale, UMaterialInterface* Material)
	{
		UStaticMeshComponent* Part = NewObject<UStaticMeshComponent>(Owner);
		Part->SetStaticMesh(Mesh);
		Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Part->SetCastShadow(true);
		Part->SetupAttachment(Parent, Socket);
		Part->SetRelativeLocationAndRotation(Location, Rotation);
		Part->SetRelativeScale3D(Scale);
		if (Material)
		{
			Part->SetMaterial(0, Material);
		}
		Part->RegisterComponent();
		return Part;
	}
}
