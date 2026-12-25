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
	Twin->RemoveTickPrerequisiteComponent(this); // hanging it on the body made it wait for the body, which waits for it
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
		Extend();
	}
	Super::FinalizeBoneTransform();
}

void UFluidMesh::Reach(int32 Hand, const FVector& At, float Stretch)
{
	FReach& R = Arms[Hand & 1];
	R.At = At;
	R.Stretch = Stretch;
	R.Frame = GFrameCounter;
}

void UFluidMesh::Extend()
{
	const USkeletalMesh* Model = GetSkeletalMeshAsset();
	TArray<FTransform>& Pose = GetEditableComponentSpaceTransforms();
	if (!Model || !GetWorld() || Pose.Num() != Model->GetRefSkeleton().GetNum() || IsAnySimulatingPhysics()) { return; }
	const float Dt = FMath::Clamp(GetWorld()->GetDeltaSeconds(), 0.f, 0.1f);
	const FReferenceSkeleton& Ref = Model->GetRefSkeleton();
	for (int32 Hand = 0; Hand < 2; ++Hand)
	{
		FReach& R = Arms[Hand];
		const bool bWanted = R.Frame + 2 >= GFrameCounter && R.Frame > 0;
		R.Amount += ((bWanted ? 1.f : 0.f) - R.Amount) * (1.f - FMath::Exp((bWanted ? -26.f : -11.f) * Dt));
		if (R.Amount < 0.01f) { R.Amount = 0.f; continue; }
		static const FName Names[2][3] = { { TEXT("upperarm_r"), TEXT("lowerarm_r"), TEXT("hand_r") }, { TEXT("upperarm_l"), TEXT("lowerarm_l"), TEXT("hand_l") } };
		const int32 U = Ref.FindBoneIndex(Names[Hand][0]), L = Ref.FindBoneIndex(Names[Hand][1]), H = Ref.FindBoneIndex(Names[Hand][2]);
		if (U == INDEX_NONE || L <= U || H <= L) { continue; }
		const FVector S = Pose[U].GetTranslation(), E = Pose[L].GetTranslation(), W = Pose[H].GetTranslation();
		const double A = FVector::Dist(S, E), B = FVector::Dist(E, W);
		if (bWanted)
		{
			// A new aim is swept to, not jumped to.
			const FVector Way = (GetComponentTransform().InverseTransformPosition(R.At) - S).GetSafeNormal(SMALL_NUMBER, FVector::YAxisVector);
			const float Sweep = 1.f - FMath::Exp(-24.f * Dt);
			const bool bFresh = R.Amount < 0.4f;
			R.Way = bFresh ? Way : FQuat::Slerp(FQuat::Identity, FQuat::FindBetweenNormals(R.Way, Way), Sweep).RotateVector(R.Way).GetSafeNormal(SMALL_NUMBER, Way);
			R.Bent = bFresh ? R.Stretch : FMath::Lerp(R.Bent, R.Stretch, Sweep);
		}
		const double D = FMath::Clamp(double(R.Bent), 0.35, 0.985) * (A + B), X = (A * A - B * B + D * D) / (2. * D);
		// The elbow hangs down and out. The mannequin faces +Y with X to its left.
		const FVector Hang = FVector::VectorPlaneProject(FVector(Hand ? 0.55 : -0.55, -0.35, -0.8), R.Way).GetSafeNormal(SMALL_NUMBER, -FVector::UpVector);
		const FVector Elbow = S + R.Way * X + Hang * FMath::Sqrt(FMath::Max(0., A * A - X * X)), Wrist = S + R.Way * D;
		const FQuat Upper = FQuat::FindBetweenVectors(E - S, Elbow - S) * Pose[U].GetRotation(), Lower = FQuat::FindBetweenVectors(W - E, Wrist - Elbow) * Pose[L].GetRotation();
		// Everything that hangs on the arm comes with it.
		static thread_local TArray<FTransform> Was;
		static thread_local TBitArray<> Moved;
		Was = Pose;
		Moved.Init(false, Pose.Num());
		Moved[U] = true;
		Pose[U].SetRotation(FQuat::Slerp(Was[U].GetRotation(), Upper, R.Amount).GetNormalized());
		for (int32 i = U + 1; i < Pose.Num(); ++i)
		{
			const int32 Parent = Ref.GetParentIndex(i);
			if (Parent == INDEX_NONE || !Moved[Parent]) { continue; }
			Moved[i] = true;
			Pose[i] = Was[i].GetRelativeTransform(Was[Parent]) * Pose[Parent];
			if (i == L) { Pose[i].SetRotation(FQuat::Slerp(Pose[i].GetRotation(), Lower, R.Amount).GetNormalized()); }
		}
	}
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
