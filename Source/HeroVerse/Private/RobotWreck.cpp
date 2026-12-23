#include "RobotWreck.h"

#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HeroFX.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	struct FWreckPiece
	{
		const TCHAR* Name;
		const TCHAR* Bone;
	};

	// Matches CHUNKS in blender_build_hero_armor.py: each mesh has its origin on this bone.
	const FWreckPiece WreckPieces[] = {
		{ TEXT("Head"), TEXT("head") }, { TEXT("Torso"), TEXT("spine_04") }, { TEXT("Waist"), TEXT("pelvis") },
		{ TEXT("Shoulder_l"), TEXT("upperarm_l") }, { TEXT("Shoulder_r"), TEXT("upperarm_r") },
		{ TEXT("Forearm_l"), TEXT("lowerarm_l") }, { TEXT("Forearm_r"), TEXT("lowerarm_r") },
		{ TEXT("Thigh_l"), TEXT("thigh_l") }, { TEXT("Thigh_r"), TEXT("thigh_r") },
		{ TEXT("Shin_l"), TEXT("calf_l") }, { TEXT("Shin_r"), TEXT("calf_r") } };

	constexpr int32 MaxWrecks = 8;
	constexpr float WreckLife = 9.f;
	constexpr float ShrinkTime = 0.8f;
	constexpr float FlashTime = 0.4f;
}

ARobotWreck::ARobotWreck()
{
	PrimaryActorTick.bCanEverTick = true;
	Flash = CreateDefaultSubobject<UPointLightComponent>(TEXT("Flash"));
	RootComponent = Flash;
	Flash->SetMobility(EComponentMobility::Movable);
	Flash->SetCastShadows(false);
	Flash->SetLightColor(FLinearColor(1.f, 0.45f, 0.12f));
	Flash->SetAttenuationRadius(1400.f);
	Flash->SetIntensity(0.f);

	for (const FWreckPiece& Piece : WreckPieces)
	{
		ConstructorHelpers::FObjectFinder<UStaticMesh> Mesh(*FString::Printf(TEXT("/Game/Characters/Apex/Wreck/SM_Wreck_%s"), Piece.Name));
		PieceMeshes.Add(Mesh.Object);
	}
}

ARobotWreck* ARobotWreck::Burst(USkeletalMeshComponent* Body, const FVector& Push, float Power, const FLinearColor& Eye)
{
	if (!Body || !Body->GetWorld() || !Body->GetSkeletalMeshAsset())
	{
		return nullptr;
	}
	UWorld* World = Body->GetWorld();

	// Keep the physics cost bounded when a whole squad goes at once: the oldest wreck gives way.
	ARobotWreck* Oldest = nullptr;
	int32 Count = 0;
	for (TActorIterator<ARobotWreck> It(World); It; ++It)
	{
		++Count;
		if (!Oldest || It->Age > Oldest->Age) { Oldest = *It; }
	}
	if (Count >= MaxWrecks) { Oldest->Destroy(); }

	const FVector Core = Body->GetBoneLocation(TEXT("spine_04"));
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	ARobotWreck* Wreck = World->SpawnActor<ARobotWreck>(Core, FRotator::ZeroRotator, Params);
	if (!Wreck)
	{
		return nullptr;
	}
	Wreck->FlashPeak = 60000.f * Power;
	Wreck->PieceScale = Body->GetComponentScale().X;

	const FReferenceSkeleton& Skeleton = Body->GetSkeletalMeshAsset()->GetRefSkeleton();
	const FQuat BodyRotation = Body->GetComponentQuat();
	for (int32 i = 0; i < UE_ARRAY_COUNT(WreckPieces); ++i)
	{
		const int32 Bone = Skeleton.FindBoneIndex(WreckPieces[i].Bone);
		if (!Wreck->PieceMeshes[i] || Bone == INDEX_NONE)
		{
			continue;
		}
		// The piece was modelled in the rest pose: turn it by however far the bone has moved from there.
		FQuat Rest = FQuat::Identity;
		for (int32 b = Bone; b != INDEX_NONE; b = Skeleton.GetParentIndex(b))
		{
			Rest = Skeleton.GetRefBonePose()[b].GetRotation() * Rest;
		}
		const FTransform Now = Body->GetSocketTransform(WreckPieces[i].Bone);
		const FQuat Turn = Now.GetRotation() * Rest.Inverse();

		UStaticMeshComponent* Part = NewObject<UStaticMeshComponent>(Wreck);
		Part->SetStaticMesh(Wreck->PieceMeshes[i]);
		Part->SetWorldTransform(FTransform(Turn, Now.GetLocation(), FVector(Wreck->PieceScale)));
		Part->SetCollisionProfileName(TEXT("PhysicsActor"));
		// Debris rolls on the world and nothing else: it never blocks heroes, aiming or the camera.
		Part->SetCollisionResponseToAllChannels(ECR_Ignore);
		Part->SetCollisionResponseToChannel(ECC_WorldStatic, ECR_Block);
		Part->SetGenerateOverlapEvents(false);
		Part->SetCanEverAffectNavigation(false);
		Part->RegisterComponent();
		for (int32 Slot = 0; Slot < Part->GetNumMaterials(); ++Slot)
		{
			if (Part->GetMaterialSlotNames()[Slot].ToString().StartsWith(TEXT("Glow")))
			{
				if (UMaterialInstanceDynamic* MID = Part->CreateDynamicMaterialInstance(Slot))
				{
					MID->SetVectorParameterValue(TEXT("Color"), Eye);
				}
			}
		}
		Part->SetSimulatePhysics(true);
		Part->SetLinearDamping(0.15f);
		Part->SetAngularDamping(0.8f);
		const FVector Out = (Part->Bounds.Origin - Core).GetSafeNormal() + FMath::VRand() * 0.45f + FVector(0.f, 0.f, 0.55f);
		Part->SetPhysicsLinearVelocity(Push * 0.6f + Out * FMath::FRandRange(260.f, 620.f) * Power);
		Part->SetPhysicsAngularVelocityInDegrees(FMath::VRand() * FMath::FRandRange(180.f, 620.f));
		Wreck->Pieces.Add(Part);
	}

	// A quick orange fireball rather than the stock white one, so the flying pieces stay readable.
	AHeroFX::Pattern(World, Core, 150.f * Power, FLinearColor(1.f, 0.33f, 0.06f), 0.38f, EPowerShape::Flare);
	AHeroFX::Pattern(World, Core, 85.f * Power, FLinearColor(1.f, 0.7f, 0.3f), 0.22f, EPowerShape::Flare, FMath::VRand());
	AHeroFX::Sparks(World, Core, ESpark::Burst, 1.3f * Power);
	AHeroFX::SpawnShockwave(World, Core - FVector(0.f, 0.f, 40.f), 260.f * Power, FLinearColor(1.f, 0.4f, 0.1f), 0.3f);
	AHeroFX::Sound(World, Core, EHeroCue::Rupture, FMath::FRandRange(0.92f, 1.08f) / FMath::Sqrt(Power));
	UE_LOG(LogTemp, Log, TEXT("HeroVerse: wreck of %d pieces at %s"), Wreck->Pieces.Num(), *Core.ToString());
	return Wreck;
}

void ARobotWreck::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	Age += DeltaSeconds;

	const float Lit = FMath::Square(FMath::Clamp(1.f - Age / FlashTime, 0.f, 1.f));
	Flash->SetIntensity(FlashPeak * Lit);

	// Shorted wiring: the pieces spit sparks less and less often as they cool, and the eye dies out.
	if (Age > NextSpark && Age < 4.f && Pieces.Num() > 0)
	{
		NextSpark = Age + FMath::FRandRange(0.2f, 0.45f) * (1.f + Age);
		if (const UStaticMeshComponent* Part = Pieces[FMath::RandRange(0, Pieces.Num() - 1)])
		{
			AHeroFX::Sparks(GetWorld(), Part->Bounds.Origin, ESpark::Vent, 0.35f, (FMath::VRand() + FVector::UpVector).GetSafeNormal());
		}
	}
	const float Power = Age < 3.f ? 4.f * (1.f - Age / 3.f) * (FMath::FRand() < 0.2f ? 0.15f : 1.f) : 0.f;
	for (UStaticMeshComponent* Part : Pieces)
	{
		for (int32 Slot = 0; Slot < Part->GetNumMaterials(); ++Slot)
		{
			if (UMaterialInstanceDynamic* MID = Cast<UMaterialInstanceDynamic>(Part->GetMaterial(Slot)))
			{
				MID->SetScalarParameterValue(TEXT("Intensity"), Power);
			}
		}
	}

	if (Age > WreckLife - ShrinkTime)
	{
		const float Left = FMath::Clamp((WreckLife - Age) / ShrinkTime, 0.f, 1.f);
		for (UStaticMeshComponent* Part : Pieces)
		{
			Part->SetSimulatePhysics(false);
			Part->SetWorldScale3D(FVector(FMath::Max(0.01f, PieceScale * Left)));
		}
		if (Age >= WreckLife) { Destroy(); }
	}
}
