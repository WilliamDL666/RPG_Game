#include "CityInfo.h"

#include "CityBlocks.h"
#include "CityGenerator.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"

void UCityInfo::Scan()
{
	if (bScanned)
	{
		return;
	}
	bScanned = true;
	UWorld* World = GetWorld();

	for (TActorIterator<ACityGenerator> It(World); It; ++It)
	{
		Generator = *It;
		Buildings = It->GetBuildingBounds();
		TallestRoof = It->GetTallestRoof();
		const float Half = It->GetCityHalfSize();
		Bounds = FBox(FVector(-Half, -Half, 0.f), FVector(Half, Half, 30000.f)).ShiftBy(It->GetActorLocation());
		return;
	}

	float BestTop = -BIG_NUMBER;
	if (const ACityBlocks* Blocks = ACityBlocks::Get(World); Blocks && !Blocks->Buildings.IsEmpty())
	{
		// The city's own list, written when it was built.
		Buildings = Blocks->Buildings;
		Bounds = Blocks->Playable;
		for (const FBox& Box : Buildings)
		{
			if (Box.Max.Z > BestTop)
			{
				BestTop = Box.Max.Z;
				TallestRoof = FVector(Box.GetCenter().X, Box.GetCenter().Y, Box.Max.Z);
			}
		}
		UE_LOG(LogTemp, Log, TEXT("HeroVerse: %d buildings, playable %s"), Buildings.Num(), *Bounds.ToString());
		return;
	}

	// An authored city: treat tall, wide static meshes as buildings.
	for (TActorIterator<AStaticMeshActor> It(World); It; ++It)
	{
		if (It->ActorHasTag(TEXT("Backdrop")) || It->ActorHasTag(TEXT("HiTech")))
		{
			continue; // scenery outside the playable city, and the city's light dressing
		}
		FVector Origin, Extent;
		It->GetActorBounds(false, Origin, Extent);
		if (Extent.GetMax() > 50000.f)
		{
			continue; // sky domes and backdrops, not part of the playable city
		}
		Bounds += FBox(Origin - Extent, Origin + Extent);
		if (Extent.Z > 500.f && Extent.X > 250.f && Extent.Y > 250.f && Extent.X < 20000.f && Extent.Y < 20000.f)
		{
			const FBox Box(Origin - Extent, Origin + Extent);
			Buildings.Add(Box);
			if (Box.Max.Z > BestTop)
			{
				BestTop = Box.Max.Z;
				TallestRoof = FVector(Origin.X, Origin.Y, Box.Max.Z);
			}
		}
	}
	UE_LOG(LogTemp, Log, TEXT("HeroVerse: city scan found %d buildings, bounds %s"), Buildings.Num(), *Bounds.ToString());
}

bool UCityInfo::IsProceduralCity()
{
	Scan();
	return Generator.IsValid();
}

const TArray<FBox>& UCityInfo::GetBuildings()
{
	Scan();
	return Buildings;
}

bool UCityInfo::GetTallestRoof(FVector& Out)
{
	Scan();
	Out = TallestRoof;
	return Buildings.Num() > 0;
}

FBox UCityInfo::GetCityBounds()
{
	Scan();
	return Bounds;
}

FString UCityInfo::GetDistrictName(const FVector& Location)
{
	Scan();
	if (Generator.IsValid())
	{
		return Generator->GetDistrictName(Location);
	}
	if (!Bounds.IsValid)
	{
		return TEXT("THE CITY");
	}
	// Authored map: name the quarters around the middle.
	const FVector Local = Location - Bounds.GetCenter();
	const FVector Half = Bounds.GetExtent();
	if (FMath::Abs(Local.X) < Half.X * 0.3f && FMath::Abs(Local.Y) < Half.Y * 0.3f)
	{
		return TEXT("MIDTOWN");
	}
	if (Local.X >= 0.f)
	{
		return Local.Y >= 0.f ? TEXT("HARBOR DISTRICT") : TEXT("LOWER EAST SIDE");
	}
	return Local.Y >= 0.f ? TEXT("UPTOWN") : TEXT("BRIDGE QUARTER");
}

FVector UCityInfo::PickGroundPoint(const FVector& Around, float MinDist, float MaxDist, FRandomStream& Rng)
{
	UWorld* World = GetWorld();
	FCollisionQueryParams Params(SCENE_QUERY_STAT(PickGround), false);
	for (int32 Try = 0; Try < 40; ++Try)
	{
		const float Angle = Rng.FRandRange(0.f, 2.f * PI);
		const float Dist = Rng.FRandRange(MinDist, MaxDist);
		const FVector Probe = Around + FVector(FMath::Cos(Angle), FMath::Sin(Angle), 0.f) * Dist;
		if (Bounds.IsValid && !Generator.IsValid() && !Bounds.IsInsideXY(Probe)) { continue; }
		FHitResult Hit;
		// Drop from well above; the first hit must be open ground near the reference height, not a roof.
		if (World->LineTraceSingleByChannel(Hit, Probe + FVector(0.f, 0.f, 8000.f), Probe - FVector(0.f, 0.f, 8000.f), ECC_Visibility, Params)
			&& Hit.ImpactNormal.Z > 0.85f && FMath::Abs(Hit.ImpactPoint.Z - Around.Z) < 500.f)
		{
			return Hit.ImpactPoint + FVector(0.f, 0.f, 120.f);
		}
	}
	return Around;
}
