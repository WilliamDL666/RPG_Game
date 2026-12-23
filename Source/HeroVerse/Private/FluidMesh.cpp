#include "FluidMesh.h"

#include "Animation/AnimSequenceBase.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "HAL/IConsoleManager.h"

static TAutoConsoleVariable<int32> CVarFluidLog(TEXT("hv.FluidLog"), 0, TEXT("Log how far the pose would have jumped at each cut, and how far it did."));

namespace
{
	enum EPart : uint8 { Other, Lower, Waist, Chest, Neck, Head };

	/** One exact step of a critically damped spring towards zero. */
	template <typename T>
	void Settle(T& X, T& V, float HalfLife, float Dt)
	{
		const float Y = 1.3862944f / FMath::Max(0.001f, HalfLife);
		const float E = FMath::Exp(-Y * Dt);
		const T J = V + X * Y;
		X = (X + J * Dt) * E;
		V = (V - J * (Y * Dt)) * E;
	}

	FVector3f AsVector(FQuat Q)
	{
		Q.EnforceShortestArcWith(FQuat::Identity);
		return FVector3f(Q.ToRotationVector());
	}
}

void UFluidMesh::GiveLegs()
{
	if (Twin || !GetOwner())
	{
		return;
	}
	Twin = NewObject<USkeletalMeshComponent>(GetOwner(), TEXT("Legs"), RF_Transient);
	Twin->SetupAttachment(this);
	Twin->SetSkeletalMeshAsset(GetSkeletalMeshAsset());
	Twin->SetAnimInstanceClass(AnimClass);
	Twin->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Twin->SetHiddenInGame(true);
	Twin->SetCastShadow(false);
	Twin->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	Twin->RegisterComponent();
	AddTickPrerequisiteComponent(Twin);
}

void UFluidMesh::PrepareBones(int32 Num)
{
	PreparedFor = GetSkeletalMeshAsset();
	const FReferenceSkeleton& Ref = GetSkeletalMeshAsset()->GetRefSkeleton();
	Part.Init(Other, Num);
	Hip = Ref.FindBoneIndex(TEXT("pelvis"));
	const int32 Spine = Ref.FindBoneIndex(TEXT("spine_01"));
	for (int32 i = 0; i < Num; ++i)
	{
		const int32 Parent = Ref.GetParentIndex(i);
		// Everything that does not hang off the spine walks: hips, legs, and the ik and root bones.
		const bool bUpper = i == Spine || (Parent != INDEX_NONE && Part[Parent] != Lower);
		Part[i] = bUpper ? Other : Lower;
	}
	const TPair<const TCHAR*, EPart> Named[] = { {TEXT("spine_01"), Waist}, {TEXT("spine_03"), Chest}, {TEXT("neck_01"), Neck}, {TEXT("head"), Head} };
	for (const auto& Name : Named)
	{
		if (const int32 i = Ref.FindBoneIndex(Name.Key); i != INDEX_NONE && i < Num) { Part[i] = Name.Value; }
	}
	Shown.Reset();
	Turn.Init(FVector3f::ZeroVector, Num);
	TurnRate.Init(FVector3f::ZeroVector, Num);
	LastTurn.Init(FVector3f::ZeroVector, Num);
	Settling = 0.f;
}

void UFluidMesh::FinalizeBoneTransform()
{
	if (bNeedToFlipSpaceBaseBuffers)
	{
		Refine();
	}
	Super::FinalizeBoneTransform();
}

void UFluidMesh::Refine()
{
	const USkeletalMesh* Model = GetSkeletalMeshAsset();
	TArray<FTransform>& Pose = GetEditableComponentSpaceTransforms();
	const int32 Num = Pose.Num();
	if (!Model || !GetWorld() || Num == 0 || Num != Model->GetRefSkeleton().GetNum() || IsAnySimulatingPhysics())
	{
		Shown.Reset();
		return;
	}
	if (PreparedFor.Get() != Model || Part.Num() != Num)
	{
		PrepareBones(Num);
	}
	const double Now = GetWorld()->GetTimeSeconds();
	const float Dt = FMath::Clamp(float(Now - LastTime), 0.f, 0.1f);
	LastTime = Now;

	// What is playing, and did it just change?
	UAnimSingleNodeInstance* Node = GetSingleNodeInstance();
	const UObject* Clip = Node ? static_cast<const UObject*>(Node->GetCurrentAsset()) : nullptr;
	const float Position = Node ? Node->GetCurrentTime() : 0.f;
	const bool bCut = Clip != LastClip.Get() || (Node && !Node->IsLooping() && Position < LastPosition - 0.08f);
	LastClip = Clip;
	LastPosition = Position;

	const float Ease = 1.f - FMath::Exp(-11.f * Dt);
	Legs = Twin ? Legs + ((Clip ? WantLegs : 0.f) - Legs) * Ease : 0.f;
	Free += ((Twin && !Clip ? 1.f : 0.f) - Free) * Ease;
	Lean += (WantLean - Lean) * (Ease * 0.6f);
	Look += (WantLook - Look) * (Ease * 0.8f);
	const bool bTwin = Twin && Twin->GetComponentSpaceTransforms().Num() == Num && (!Clip || Legs > 0.01f);

	const bool bFlow = Shown.Num() == Num;
	if (!bTwin && !bCut && !(bPinHips && Clip) && Settling <= 0.f && Free < 0.01f)
	{
		// Nothing to add: just remember the pose.
		const FReferenceSkeleton& Ref = Model->GetRefSkeleton();
		Shown.SetNum(Num);
		for (int32 i = 0; i < Num; ++i)
		{
			const int32 Parent = Ref.GetParentIndex(i);
			const FTransform Local = Parent == INDEX_NONE ? Pose[i] : Pose[i].GetRelativeTransform(Pose[Parent]);
			if (bFlow && Dt > 0.f)
			{
				LastTurn[i] = AsVector(Local.GetRotation() * Shown[i].GetRotation().Inverse()) / Dt;
				if (i == Hip) { HipSpeed = (Local.GetTranslation() - Shown[i].GetTranslation()) / Dt; }
			}
			Shown[i] = Local;
		}
		return;
	}

	if (bCut && bFlow)
	{
		// Into a clip: quick, so blows keep their snap. Back to walking: let the arms come down.
		HalfLife = Clip ? 0.05f : 0.1f;
		Settling = HalfLife * 9.f;
	}
	Settling -= Dt;

	const FReferenceSkeleton& Ref = Model->GetRefSkeleton();
	static thread_local TArray<FTransform> Raw;
	Raw = Pose;
	const TArray<FTransform>* Walk = bTwin ? &Twin->GetComponentSpaceTransforms() : nullptr;
	Shown.SetNum(Num);
	float Jump = 0.f, Moved = 0.f;
	for (int32 i = 0; i < Num; ++i)
	{
		const int32 Parent = Ref.GetParentIndex(i);
		FTransform Local = Parent == INDEX_NONE ? Raw[i] : Raw[i].GetRelativeTransform(Raw[Parent]);
		if (i == Hip && Clip && bPinHips)
		{
			const FVector At = Local.GetTranslation();
			const float* Rise = HipRise.Find(Clip);
			Local.SetTranslation(FVector(At.X * 0.12, At.Y * 0.12, Rise ? 95. + (At.Z - 95.) * *Rise : At.Z));
		}
		if (Walk)
		{
			const FTransform Step = Parent == INDEX_NONE ? (*Walk)[i] : (*Walk)[i].GetRelativeTransform((*Walk)[Parent]);
			if (!Clip)
			{
				Local = Step; // the twin never stops, so its stride is already right when a clip ends
			}
			else if (Part[i] == Lower)
			{
				Local.BlendWith(Step, Legs);
			}
			else if (Part[i] == Waist && Parent != INDEX_NONE)
			{
				// The chest keeps aiming where the clip aims it, whatever the hips are doing.
				const FQuat Aim = Pose[Parent].GetRotation().Inverse() * Raw[i].GetRotation();
				Local.SetRotation(FQuat::Slerp(Local.GetRotation(), Aim, Legs));
			}
		}
		if (bCut && bFlow)
		{
			Turn[i] = AsVector(Shown[i].GetRotation() * Local.GetRotation().Inverse());
			Jump = FMath::Max(Jump, FMath::RadiansToDegrees(Turn[i].Size()));
			TurnRate[i] = (LastTurn[i] * 0.6f).GetClampedToMaxSize(9.f);
			if (i == Hip)
			{
				Shift = (Shown[i].GetTranslation() - Local.GetTranslation()).GetClampedToMaxSize(90.);
				ShiftRate = (HipSpeed * 0.5).GetClampedToMaxSize(250.);
			}
		}
		if (Settling > 0.f && bFlow)
		{
			Settle(Turn[i], TurnRate[i], HalfLife, Dt);
			Local.SetRotation((FQuat::MakeFromRotationVector(FVector(Turn[i])) * Local.GetRotation()).GetNormalized());
			if (i == Hip)
			{
				Settle(Shift, ShiftRate, HalfLife, Dt);
				Local.AddToTranslation(Shift);
			}
		}
		if (bFlow && Dt > 0.f)
		{
			LastTurn[i] = AsVector(Local.GetRotation() * Shown[i].GetRotation().Inverse()) / Dt;
			if (i == Hip) { HipSpeed = (Local.GetTranslation() - Shown[i].GetTranslation()) / Dt; }
		}
		if (bCut && bFlow)
		{
			Moved = FMath::Max(Moved, FMath::RadiansToDegrees(float(Local.GetRotation().AngularDistance(Shown[i].GetRotation()))));
		}
		Shown[i] = Local;
		Pose[i] = Parent == INDEX_NONE ? Local : Local * Pose[Parent];

		// Leaning and looking are laid on top and not remembered. The mannequin faces +Y with X to its left.
		const float Tilt = Part[i] == Waist ? 0.6f : Part[i] == Chest ? 0.4f : 0.f;
		const float Gaze = Part[i] == Chest ? 0.3f : Part[i] == Neck ? 0.3f : Part[i] == Head ? 0.4f : 0.f;
		if (Free > 0.01f && (Tilt > 0.f || Gaze > 0.f))
		{
			const FVector Side(1., 0., 0.), Front(0., 1., 0.);
			const FQuat Extra = FQuat(FVector::UpVector, FMath::DegreesToRadians(Look.X * Gaze * Free))
				* FQuat(Side, FMath::DegreesToRadians((Look.Y * Gaze - Lean.Y * Tilt) * Free))
				* FQuat(Front, FMath::DegreesToRadians(Lean.X * Tilt * Free));
			Pose[i].SetRotation((Extra * Pose[i].GetRotation()).GetNormalized());
		}
	}
	if (bCut && bFlow && CVarFluidLog.GetValueOnGameThread() > 0)
	{
		UE_LOG(LogTemp, Log, TEXT("HeroVerse: pose %s -> %s would jump %.0f deg, moved %.1f deg in %.0f ms"), *GetNameSafe(GetOwner()), *GetNameSafe(Clip), Jump, Moved, Dt * 1000.f);
	}
}
