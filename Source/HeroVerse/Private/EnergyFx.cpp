#include "EnergyFx.h"

#include "Camera/PlayerCameraManager.h"
#include "CityClock.h"
#include "Components/DecalComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "ProceduralMeshComponent.h"
#include "SceneManagement.h"
#include "SceneView.h"
#include "SceneViewExtension.h"
#include "TimeStop.h"

namespace
{
	const TCHAR* const EnLooks[] = { TEXT("M_EnDust"), TEXT("M_EnVeil"), TEXT("M_EnBeam"), TEXT("M_EnAir"), TEXT("M_EnPlate"), TEXT("M_EnRubble"),
		TEXT("M_EnPhase"), TEXT("M_EnShell"), TEXT("M_EnBlade"), TEXT("M_EnBed"), TEXT("M_EnHot") };

	template<class T> T* EnAsset(const TCHAR* Name)
	{
		return LoadObject<T>(nullptr, *FString::Printf(TEXT("/Game/HeroVerse/Cinema/%s.%s"), Name, Name));
	}
	FColor EnPack(const FLinearColor& C, float A)
	{
		return FLinearColor(FMath::Min(C.R, 1.f), FMath::Min(C.G, 1.f), FMath::Min(C.B, 1.f), FMath::Clamp(A, 0.f, 1.f)).ToFColor(false);
	}
	constexpr int32 EnMaxClouds = 7; // ray-marched dust in the whole world at once
	int32 EnLiveClouds = 0;

	/** Overhears how far the player's eye is open, so that a flash is as strong at night as at noon and never floods a street. */
	class FEnEye : public FSceneViewExtensionBase
	{
	public:
		FEnEye(const FAutoRegister& Register) : FSceneViewExtensionBase(Register) {}
		virtual void SetupView(FSceneViewFamily& Family, FSceneView& View) override
		{
			if (View.bIsSceneCapture || !View.State) { return; }
			if (const float Now = View.State->GetLastEyeAdaptationExposure(); Now > 0.f) { Exposure = Now; }
		}
		float Exposure = 1.f;
	};
	TSharedPtr<FEnEye, ESPMode::ThreadSafe> EnEye;
}

// ---- batches ----------------------------------------------------------------------------------------------------------------------------------------

void FEnBatch::Reset()
{
	V.Reset(); N.Reset(); UV.Reset(); Kind.Reset(); Gain.Reset(); C.Reset();
}

void FEnBatch::Flush(UProceduralMeshComponent* Mesh, int32 Section)
{
	if (V.IsEmpty() && Cap == 0) { return; }
	const int32 Quads = V.Num() / 4;
	const bool bGrow = Quads > Cap;
	if (bGrow)
	{
		Cap = Align(Quads, 64);
		I.Reset(Cap * 6);
		for (int32 Q = 0; Q < Cap; ++Q) { const int32 K = Q * 4; I.Append({ K, K + 1, K + 2, K, K + 2, K + 3 }); }
	}
	// Spare quads sit folded up on the last real point.
	const FVector Last = V.IsEmpty() ? FVector::ZeroVector : V.Last();
	const int32 Want = Cap * 4, Extra = Want - V.Num();
	for (int32 K = 0; K < Extra; ++K) { V.Add(Last); }
	if (!N.IsEmpty()) { N.SetNumZeroed(Want); }
	UV.SetNumZeroed(Want); Kind.SetNumZeroed(Want); Gain.SetNumZeroed(Want); C.SetNumZeroed(Want);
	if (bGrow) { Mesh->CreateMeshSection(Section, V, I, N, UV, Kind, Gain, {}, C, {}, false); }
	else { Mesh->UpdateMeshSection(Section, V, N, UV, Kind, Gain, {}, C, {}); }
}

// ---- life --------------------------------------------------------------------------------------------------------------------------------------------

AEnergyFx::AEnergyFx()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostUpdateWork;
	Skin = CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("Skin"));
	SetRootComponent(Skin);
	Slabs = CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("Slabs"));
	Slabs->SetupAttachment(Skin);
	for (UProceduralMeshComponent* Part : { Skin.Get(), Slabs.Get() })
	{
		Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Part->SetCanEverAffectNavigation(false);
		Part->SetReceivesDecals(false);
	}
	Skin->SetCastShadow(false);
	Skin->SetBoundsScale(1.3f);
}

TArray<UMaterialInterface*> AEnergyFx::Materials()
{
	TArray<UMaterialInterface*> All;
	for (const TCHAR* Name : EnLooks) { if (UMaterialInterface* Look = EnAsset<UMaterialInterface>(Name)) { All.Add(Look); } }
	return All;
}

AEnergyFx* AEnergyFx::Make(EKind Kind, UWorld* World, const FVector& At, AActor* Causer, float Seconds)
{
	if (!World || World->GetNetMode() == NM_DedicatedServer) { return nullptr; }
	AEnergyFx* Fx = World->SpawnActor<AEnergyFx>(At, FRotator::ZeroRotator);
	if (!Fx) { return nullptr; }
	Fx->Mode = Kind;
	Fx->Source = Causer;
	Fx->Life = Seconds > 0.f ? Seconds : BIG_NUMBER;
	Fx->Start = Fx->Goal = At;
	Fx->Dice.Initialize(FMath::Rand());
	Fx->Skin->SetMaterial(S_Veil, EnAsset<UMaterialInterface>(TEXT("M_EnVeil")));
	Fx->Skin->SetMaterial(S_Beam, EnAsset<UMaterialInterface>(TEXT("M_EnBeam")));
	Fx->Skin->SetMaterial(S_Air, EnAsset<UMaterialInterface>(TEXT("M_EnAir")));
	Fx->Slabs->SetMaterial(0, EnAsset<UMaterialInterface>(TEXT("M_EnPlate")));
	if (!EnEye) { EnEye = FSceneViewExtensions::NewExtension<FEnEye>(); }
	return Fx;
}

void AEnergyFx::Finish(float Seconds)
{
	if (EndAge >= 0.f) { return; }
	EndAge = Age;
	EndTime = FMath::Max(.02f, Seconds);
	Life = FMath::Min(Life, Age + EndTime + (Mode == EKind::Lift ? 1.6f : 0.f));
}

void AEnergyFx::EndPlay(const EEndPlayReason::Type Reason)
{
	EnLiveClouds = FMath::Max(0, EnLiveClouds - Clouds.Num());
	Straighten();
	if (bVanished)
	{
		bVanished = false;
		if (ACharacter* Hero = Cast<ACharacter>(Source.Get())) { Hero->SetActorHiddenInGame(false); }
	}
	Super::EndPlay(Reason);
}

void AEnergyFx::Tick(float Dt)
{
	Super::Tick(Dt);
	if (const UTimeStop* Stop = GetWorld()->GetSubsystem<UTimeStop>(); Stop && Stop->IsActive() && Mode != EKind::Blink && Mode != EKind::Charge) { return; }
	Age += Dt;
	const bool bFollows = Mode == EKind::Lift || Mode == EKind::Fling || Mode == EKind::Wake;
	if (Age >= Life || (bFollows && EndAge < 0.f && !Target.IsValid())) { Destroy(); return; }
	const APlayerCameraManager* Cam = UGameplayStatics::GetPlayerCameraManager(this, 0);
	if (!Cam) { return; }
	const FRotationMatrix Basis(Cam->GetCameraRotation());
	Eye = Cam->GetCameraLocation();
	ViewRight = Basis.GetUnitAxis(EAxis::Y);
	ViewUp = Basis.GetUnitAxis(EAxis::Z);
	Beams.Reset(); Airs.Reset(); VeilQuads.Reset();
	switch (Mode)
	{
	case EKind::Charge: TickCharge(); break;
	case EKind::Beam: TickBeam(Dt); break;
	case EKind::Quake: TickQuake(); break;
	case EKind::Front: TickFront(); break;
	case EKind::Blink: TickBlink(Dt); break;
	case EKind::Lift: TickLift(Dt); break;
	case EKind::Fling: TickFling(Dt); break;
	case EKind::Crash: TickCrash(); break;
	case EKind::Wake: TickWake(); break;
	case EKind::Spray: TickSpray(); break;
	case EKind::Dust: TickDust(); break;
	case EKind::Warm: TickWarm(Basis.GetUnitAxis(EAxis::X)); break;
	}
	StepSparks(Dt);
	StepRocks(Dt);
	VeilQuads.Flush(Skin, S_Veil);
	Beams.Flush(Skin, S_Beam);
	Airs.Flush(Skin, S_Air);
}

bool AEnergyFx::Ground(const FVector& Near, float Up, float Down, FVector& Out, FVector& Normal) const
{
	FHitResult Floor;
	if (!GetWorld()->LineTraceSingleByObjectType(Floor, Near + FVector(0, 0, Up), Near - FVector(0, 0, Down), FCollisionObjectQueryParams(ECC_WorldStatic),
		FCollisionQueryParams(SCENE_QUERY_STAT(EnergyGround), false)) || Floor.bStartPenetrating || Floor.ImpactNormal.Z < .6f) { return false; }
	Out = Floor.ImpactPoint;
	Normal = Floor.ImpactNormal;
	return true;
}

FVector AEnergyFx::Hand() const
{
	const ACharacter* Hero = Cast<ACharacter>(Source.Get());
	if (Hero && Hero->GetMesh() && Hero->GetMesh()->DoesSocketExist(TEXT("hand_r")))
	{
		// The socket is the wrist: go on to the middle of the palm.
		const FTransform Wrist = Hero->GetMesh()->GetSocketTransform(TEXT("hand_r"));
		const FVector Knuckle = Hero->GetMesh()->DoesSocketExist(TEXT("middle_01_r")) ? Hero->GetMesh()->GetSocketLocation(TEXT("middle_01_r")) : Wrist.GetLocation();
		return FMath::Lerp(Wrist.GetLocation(), Knuckle, .7);
	}
	return Source.IsValid() ? Source->GetActorLocation() : Start;
}

// ---- light and bent air ------------------------------------------------------------------------------------------------------------------------------

void AEnergyFx::Line(const FVector& A, const FVector& B, float Half, const FLinearColor& Tint, float Bright, int32 Look, float Seed, float FadeA, float FadeB, float U0, float U1)
{
	const FVector Middle = (A + B) * .5;
	const float Far = FVector::Dist(Middle, Eye);
	// Never thinner than a pixel and a half: dimmer instead.
	const float Least = Far * (Look == 0 ? .0055f : Look == 5 ? .0028f : .0011f);
	if (Half < Least) { Bright *= Half / Least; Half = Least; }
	const float Lens = Ramp(30.f, 160.f, Far);
	if (Bright * Lens < .002f) { return; }
	FVector Side = (B - A) ^ (Eye - Middle);
	if (!Side.Normalize()) { return; }
	Side *= Half;
	const FVector O = GetActorLocation();
	Beams.V.Append({ A - O - Side, B - O - Side, B - O + Side, A - O + Side });
	Beams.UV.Append({ FVector2D(U0, 0), FVector2D(U1, 0), FVector2D(U1, 1), FVector2D(U0, 1) });
	const FVector2D K(Look, Seed), G(Bright * Lens, 0);
	Beams.Kind.Append({ K, K, K, K });
	Beams.Gain.Append({ G, G, G, G });
	const FColor CA = EnPack(Tint, FadeA), CB = EnPack(Tint, FadeB);
	Beams.C.Append({ CA, CB, CB, CA });
}

void AEnergyFx::Glint(const FVector& At, float Radius, const FLinearColor& Tint, float Bright)
{
	const float Lens = Ramp(40.f, 200.f, FVector::Dist(At, Eye));
	if (Bright * Lens < .003f || Radius < .5f) { return; }
	const FVector O = At - GetActorLocation() + (Eye - At).GetSafeNormal() * FMath::Min(Radius * .25f, 30.f), X = ViewRight * Radius, Y = ViewUp * Radius;
	Beams.V.Append({ O - X - Y, O + X - Y, O + X + Y, O - X + Y });
	Beams.UV.Append({ FVector2D(0, 0), FVector2D(1, 0), FVector2D(1, 1), FVector2D(0, 1) });
	const FVector2D K(2, 0), G(Bright * Lens, 0);
	Beams.Kind.Append({ K, K, K, K });
	Beams.Gain.Append({ G, G, G, G });
	const FColor C = EnPack(Tint, 1.f);
	Beams.C.Append({ C, C, C, C });
}

void AEnergyFx::Air(const FVector& A, const FVector& B, float HalfA, float HalfB, float Strength, float FadeA, float FadeB, float U0, float U1)
{
	FVector Side = (B - A) ^ (Eye - (A + B) * .5);
	if (!Side.Normalize() || Strength < .0005f) { return; }
	const FVector O = GetActorLocation();
	Airs.V.Append({ A - O - Side * HalfA, B - O - Side * HalfB, B - O + Side * HalfB, A - O + Side * HalfA });
	Airs.UV.Append({ FVector2D(U0, 0), FVector2D(U1, 0), FVector2D(U1, 1), FVector2D(U0, 1) });
	const FVector2D K(1, Strength);
	Airs.Kind.Append({ K, K, K, K });
	const FColor CA = EnPack(FLinearColor::White, FadeA), CB = EnPack(FLinearColor::White, FadeB);
	Airs.C.Append({ CA, CB, CB, CA });
	const FVector N = (Eye - A).GetSafeNormal();
	Airs.N.Append({ N, N, N, N });
}

void AEnergyFx::AirRing(const FVector& At, const FVector& Axis, float Radius, float Thick, float Strength, float From)
{
	// Bending the picture by more than the ring is wide folds it: poles look snapped.
	Strength = FMath::Min(Strength, Thick * .0007f);
	if (Strength < .0008f || Radius < 2.f) { return; }
const FVector X = FVector::CrossProduct(FMath::Abs(Axis.Z) > .9f ? FVector(0, 1, 0) : FVector(0, 0, 1), Axis).GetSafeNormal(), Y = Axis ^ X, O = At - GetActorLocation();
	const int32 Round = FMath::Clamp(int32(Radius * .16f) + 20, 24, 64), Profile = 7;
	auto Point = [&](int32 I, int32 J, FVector& P, FVector& N)
	{
		float S, C, Sv, Cv;
		FMath::SinCos(&S, &C, I * 2.f * PI / Round);
		const FVector Out = X * C + Y * S;
		// The front leans over: steep outside, a long back.
		FMath::SinCos(&Sv, &Cv, FMath::Lerp(From, PI, float(J) / Profile));
		N = Out * Cv + Axis * Sv;
		P = O + Out * (Radius + Thick * Cv * (Cv < 0.f ? 1.7f : 1.f)) + Axis * (Thick * 1.15f * Sv);
	};
	const FVector2D K(0, Strength);
	const FColor C = EnPack(FLinearColor::White, 1.f);
	for (int32 I = 0; I < Round; ++I)
	{
		for (int32 J = 0; J < Profile; ++J)
		{
			FVector P[4], N[4];
			Point(I, J, P[0], N[0]); Point(I + 1, J, P[1], N[1]); Point(I + 1, J + 1, P[2], N[2]); Point(I, J + 1, P[3], N[3]);
			const float V0 = float(J) / Profile, V1 = float(J + 1) / Profile;
			Airs.V.Append(P, 4); Airs.N.Append(N, 4);
			Airs.UV.Append({ FVector2D(0, V0), FVector2D(1, V0), FVector2D(1, V1), FVector2D(0, V1) });
			Airs.Kind.Append({ K, K, K, K });
			Airs.C.Append({ C, C, C, C });
		}
	}
}

void AEnergyFx::Lamp(int32 Index, const FVector& At, const FLinearColor& Tint, float Power, float Radius, bool bShadow, const FVector& Along)
{
	while (Lamps.Num() <= Index)
	{
		UPointLightComponent* Fresh = NewObject<UPointLightComponent>(this);
		Fresh->SetupAttachment(Skin);
		Fresh->SetUsingAbsoluteLocation(true);
		Fresh->SetUsingAbsoluteRotation(true);
		Fresh->SetCastShadows(bShadow);
		Fresh->bUseInverseSquaredFalloff = false;
		Fresh->LightFalloffExponent = 2.f;
		Fresh->SetIntensity(0.f);
		Fresh->RegisterComponent();
		Lamps.Add(Fresh);
	}
	UPointLightComponent* Bulb = Lamps[Index];
	Bulb->SetVisibility(Power > .004f);
	if (Power <= .004f) { return; }
	Bulb->SetWorldLocation(At);
	Bulb->SetLightColor(Tint);
	Bulb->SetAttenuationRadius(Radius);
	Bulb->SetIntensity(Power * PI / FMath::Max(EnEye ? EnEye->Exposure : 1.f, .0001f));
	if (!Along.IsNearlyZero())
	{
		Bulb->SetWorldRotation(FRotationMatrix::MakeFromZ(Along).Rotator());
		Bulb->SetSourceLength(Along.Size());
	}
	for (UMaterialInstanceDynamic* Cloud : Clouds)
	{
		if (!Cloud || Index != 0) { continue; }
		Cloud->SetVectorParameterValue(TEXT("LampAt"), FLinearColor(At.X, At.Y, At.Z, Radius));
		Cloud->SetVectorParameterValue(TEXT("LampCol"), Tint * (Power * .45f));
	}
}

// ---- dust --------------------------------------------------------------------------------------------------------------------------------------------

int32 AEnergyFx::AddDust(const FVector& At, const FVector& Normal, bool bPlume, float Reach, const FLinearColor& Tone, const FVector& Lean)
{
	UMaterialInterface* Base = EnAsset<UMaterialInterface>(TEXT("M_EnDust"));
	if (!Base || Clouds.Num() >= 4 || EnLiveClouds >= EnMaxClouds) { return INDEX_NONE; }
	++EnLiveClouds;
	const int32 Index = Clouds.Num();
	UMaterialInstanceDynamic* Look = UMaterialInstanceDynamic::Create(Base, this);
	Clouds.Add(Look);
	DustAt.Add(At);
	DustUp.Add(Normal);
	DustPlume.Add(bPlume);
	Skin->SetMaterial(S_Dust + Index, Look);
	const FVector X = FVector::CrossProduct(FMath::Abs(Normal.Z) > .9f ? FVector(0, 1, 0) : FVector(0, 0, 1), Normal).GetSafeNormal(), Y = Normal ^ X;
	Look->SetVectorParameterValue(TEXT("At"), FLinearColor(At.X, At.Y, At.Z, FMath::Atan2(float(Lean.Dot(Y)), float(Lean.Dot(X)))));
	Look->SetVectorParameterValue(TEXT("Nrm"), FLinearColor(Normal.X, Normal.Y, Normal.Z, FMath::Min(1.f, float(Lean.Size()))));
	Look->SetVectorParameterValue(TEXT("Tone"), FLinearColor(Tone.R, Tone.G, Tone.B, Reach));
	FVector Toward(0, 0, 1);
	FLinearColor Shine(1, 1, 1), Sky(.3f, .3f, .3f);
	if (const ACityClock* Clock = ACityClock::Get(GetWorld()); Clock && Clock->GetSun(Toward, Shine, Sky))
	{
		Look->SetVectorParameterValue(TEXT("SunDir"), FLinearColor(Toward));
		Look->SetVectorParameterValue(TEXT("SunCol"), Shine);
		const FCollisionQueryParams Query(SCENE_QUERY_STAT(EnergySun), false, Source.Get());
		auto Lit = [&](const FVector& P) { return GetWorld()->LineTraceTestByChannel(P, P + Toward * 60000., ECC_Visibility, Query) ? .03f : 1.f; };
		const bool bWide = Reach > 330.f;
		const float One = bWide ? 1.f : Lit(At + Normal * 60.);
		for (int32 Row = 0; Row < 4; ++Row)
		{
			float S[4] = { One, One, One, One };
			for (int32 Col = 0; bWide && Col < 4; ++Col) { S[Col] = Lit(At + X * ((Col / 1.5f - 1.f) * Reach) + Y * ((Row / 1.5f - 1.f) * Reach) + Normal * 70.); }
			Look->SetVectorParameterValue(*FString::Printf(TEXT("Shade%d"), Row), FLinearColor(S[0], S[1], S[2], S[3]));
		}
	}
	return Index;
}

void AEnergyFx::SetDust(int32 Index, float R, float W, float H, float Time, float Density, float Erode)
{
	if (!Clouds.IsValidIndex(Index) || !Clouds[Index]) { return; }
	if (Density < .0006f) { Skin->ClearMeshSection(S_Dust + Index); return; }
	const bool bPlume = DustPlume[Index];
	Clouds[Index]->SetVectorParameterValue(TEXT("Form"), FLinearColor(R, W, H, Time));
	Clouds[Index]->SetVectorParameterValue(TEXT("Look"), FLinearColor(Density, Erode, FMath::Frac(Start.X * .0137 + Index * .31), bPlume ? 1.f : 0.f));
	// The box round it, turned inside out so it still draws with the camera inside.
	const float Out = bPlume ? R * 1.9f + H * .35f : R + W * .75f, Top = H * (bPlume ? 1.1f : 1.8f);
	const FVector Z = DustUp[Index], X = FVector::CrossProduct(FMath::Abs(Z.Z) > .9f ? FVector(0, 1, 0) : FVector(0, 0, 1), Z).GetSafeNormal() * Out, Y = (Z ^ X), O = DustAt[Index] - GetActorLocation();
	TArray<FVector> V;
	for (int32 K = 0; K < 8; ++K) { V.Add(O + X * (K & 1 ? 1. : -1.) + Y * (K & 2 ? 1. : -1.) + Z * (K & 4 ? Top : -1.f)); }
	static const TArray<int32> Faces = { 0,3,1, 0,2,3,  4,5,7, 4,7,6,  0,1,5, 0,5,4,  2,7,3, 2,6,7,  0,6,2, 0,4,6,  1,3,7, 1,7,5 };
	const FProcMeshSection* Old = Skin->GetProcMeshSection(S_Dust + Index);
	if (Old && Old->ProcVertexBuffer.Num() == 8) { Skin->UpdateMeshSection(S_Dust + Index, V, {}, {}, TArray<FColor>(), {}); }
	else { Skin->CreateMeshSection(S_Dust + Index, V, Faces, {}, {}, TArray<FColor>(), {}, false); }
}

AEnergyFx* AEnergyFx::Dust(UWorld* World, const FVector& At, float Size, const FVector& Normal)
{
	// Scuffs never take the last places: the big blow that follows them needs one.
	if (Size < 5.f || EnLiveClouds >= (Size < 150.f ? EnMaxClouds - 3 : EnMaxClouds)) { return nullptr; }
	AEnergyFx* Fx = Make(EKind::Dust, World, At, nullptr, 2.4f);
	if (!Fx) { return nullptr; }
	const FLinearColor Tone(.215f, .197f, .175f);
	Fx->Facing = Normal.GetSafeNormal(SMALL_NUMBER, FVector::UpVector);
	Fx->Range = Size;
	Fx->AddDust(At, Fx->Facing, false, Size * 1.2f, Tone);
	if (Size > 300.f) { Fx->AddDust(At, Fx->Facing, true, Size * .5f, Tone); }
	return Fx;
}

void AEnergyFx::TickDust()
{
	// Runs out fast, stands, thins from the edges. A small puff is as thick to look at as a large one, so it is denser.
	const float T = Age, Run = 1.f - FMath::Exp(-T / (.13f + Range * .0004f)), Thick = .032f * FMath::Clamp(FMath::Sqrt(200.f / Range), .5f, 1.6f);
	SetDust(0, Range * (.1f + .8f * Run), Range * (.34f + .3f * Run), Range * (.14f + .13f * Run), T, Thick * (1.f - Ramp(.2f, 2.2f, T)), .4f + .56f * Ramp(.12f, 1.8f, T));
	if (Clouds.Num() > 1) { SetDust(1, Range * (.06f + .06f * Run), 82.f, Range * (.12f + .4f * Run), T, Thick * 1.1f * (1.f - Ramp(.3f, 2.3f, T)), .36f + .55f * Ramp(.3f, 2.f, T)); }
}

// ---- metal and stone --------------------------------------------------------------------------------------------------------------------------------

void AEnergyFx::Sparks(const FVector& At, const FVector& Way, const FVector& Normal, int32 Count, float Slow, float Fast, float Lasting, float Size, float Spread)
{
	for (int32 K = 0; K < Count && Hot.Num() < 420; ++K)
	{
		// Most of a shower is slow and short; a few drops go far.
		const float Luck = FMath::Square(Rand(0.f, 1.f));
		FVector Dir = (Way + RandDir() * Spread * Rand(.25f, 1.f)).GetSafeNormal();
		if (Dir.Dot(Normal) < .04) { Dir = (Dir - Normal * (1.7 * Dir.Dot(Normal)) + Normal * .06).GetSafeNormal(); }
		Hot.Add({ At + Dir * Rand(0.f, 9.f), Dir * FMath::Lerp(Slow, Fast, Luck), 0.f, Lasting * Rand(.35f, 1.f) * (.7f + .5f * Luck), Size * Rand(.6f, 1.35f), Rand(.72f, 1.f) });
	}
}

void AEnergyFx::StepSparks(float Dt)
{
	const float Exposure = .021f; // half a film frame of motion blur
	for (int32 K = Hot.Num() - 1; K >= 0; --K)
	{
		FEnSpark& S = Hot[K];
		S.Age += Dt;
		if (S.Age >= S.Life) { Hot.RemoveAtSwap(K, 1, EAllowShrinking::No); continue; }
		S.V *= FMath::Max(0.f, 1.f - Dt * .9f);
		S.V.Z -= 980. * Dt;
		S.P += S.V * Dt;
		if (S.P.Z < FloorZ + 1. && S.V.Z < 0.)
		{
			S.P.Z = FloorZ + 1.;
			S.V.Z *= -.42;
			S.V *= .62;
			S.V += FVector(Rand(-1.f, 1.f), Rand(-1.f, 1.f), Rand(0.f, .7f)) * (S.V.Size() * .25);
			S.Life -= .08f;
		}
		const float U = S.Age / S.Life, Temper = S.Heat * (1.f - .78f * FMath::Pow(U, 1.35f));
		const FVector Tail = S.P - S.V.GetClampedToMaxSize(2300.) * FMath::Min(Exposure, S.Age + .004f) - ViewUp * .4;
		Line(Tail, S.P, S.Size, FLinearColor(Temper, 0, 0), 1.f, 4, 0.f, 1.f, 1.f - Ramp(.82f, 1.f, U));
	}
}

void AEnergyFx::Rock(const FVector& At, const FVector& Speed, float Size, float Heat, float Pale, float Delay)
{
	Rocks.Add({ At, Speed, RandDir(), FQuat(RandDir(), Rand(0.f, 6.f)), FMath::Clamp(float(Speed.Size()) * .02f, 1.f, 14.f) * Rand(.5f, 1.4f), Size * .01f, Heat, Pale, Delay, Dice.RandHelper(4), false });
}

void AEnergyFx::StepRocks(float Dt)
{
	if (Rocks.IsEmpty()) { return; }
	if (Piles.IsEmpty())
	{
		UMaterialInterface* Look = EnAsset<UMaterialInterface>(TEXT("M_EnRubble"));
		for (int32 K = 0; K < 4; ++K)
		{
			UInstancedStaticMeshComponent* Pile = NewObject<UInstancedStaticMeshComponent>(this);
			Pile->SetupAttachment(Skin);
			Pile->SetStaticMesh(EnAsset<UStaticMesh>(*FString::Printf(TEXT("SM_EnRubble%d"), K)));
			Pile->SetMaterial(0, Look);
			Pile->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Pile->SetCanEverAffectNavigation(false);
			Pile->SetAffectDistanceFieldLighting(false);
			Pile->SetNumCustomDataFloats(2);
			Pile->RegisterComponent();
			Piles.Add(Pile);
		}
	}
	const float Leave = Ramp(0.f, 1.f, (Life - Age) / 1.2f);
	bool bMoving = bRocksMoved || Leave < 1.f;
	TArray<FTransform, TInlineAllocator<64>> Where[4];
	TArray<float, TInlineAllocator<128>> Data[4];
	const FVector O = GetActorLocation();
	for (FEnRock& R : Rocks)
	{
		R.Delay -= Dt;
		if (!R.bRest && R.Delay <= 0.f)
		{
			bMoving = true;
			if (Mode != EKind::Lift || EndAge >= 0.f)
			{
				R.V.Z -= 1080. * Dt;
				R.P += R.V * Dt;
				const float Deep = FloorZ + R.Size * 17.f;
				if (R.P.Z < Deep && R.V.Z < 0.)
				{
					R.P.Z = Deep;
					R.V = FVector(R.V.X * .62, R.V.Y * .62, R.V.Z * -.31);
					R.Spin *= .6f;
					R.Axis = (R.Axis + RandDir() * .5).GetSafeNormal();
					if (R.V.SizeSquared() < 2600.) { R.bRest = true; }
				}
			}
			R.Q = FQuat(R.Axis, R.Spin * Dt) * R.Q;
		}
		if (R.Heat > 0.f) { R.Heat = FMath::Max(0.f, R.Heat - Dt * (.25f + .5f * R.Heat)); bMoving = true; }
		Where[R.Kind].Add(FTransform(R.Q, R.P - O - FVector(0, 0, (1.f - Leave) * 14.f), FVector(R.Delay > 0.f ? .0001f : R.Size * (.35f + .65f * Leave))));
		Data[R.Kind].Append({ R.Heat, R.Pale });
	}
	bRocksMoved = false;
	if (!bMoving) { return; }
	for (int32 K = 0; K < 4; ++K)
	{
		UInstancedStaticMeshComponent* Pile = Piles[K];
		if (Where[K].IsEmpty()) { continue; }
		while (Pile->GetInstanceCount() < Where[K].Num()) { Pile->AddInstance(Where[K][Pile->GetInstanceCount()]); }
		for (int32 J = 0; J < Where[K].Num(); ++J) { Pile->SetCustomData(J, MakeArrayView(&Data[K][J * 2], 2), false); }
		Pile->BatchUpdateInstancesTransforms(0, TArray<FTransform>(Where[K]), false, true, false);
	}
}

UDecalComponent* AEnergyFx::Mark(const TCHAR* Look, const FVector& At, const FVector& Normal, float Radius, float Depth, USceneComponent* On, TObjectPtr<UMaterialInstanceDynamic>& Glass)
{
	UMaterialInterface* Base = EnAsset<UMaterialInterface>(Look);
	if (!Base) { return nullptr; }
	Glass = UMaterialInstanceDynamic::Create(Base, this);
	Glass->SetScalarParameterValue(TEXT("Seed"), Rand(0.f, 1.f));
	UDecalComponent* Patch = NewObject<UDecalComponent>(this);
	Patch->DecalSize = FVector(Depth, Radius, Radius);
	Patch->SetDecalMaterial(Glass);
	Patch->SetFadeScreenSize(.002f);
	Patch->SetupAttachment(Skin);
	Patch->SetWorldLocationAndRotation(At, FRotationMatrix::MakeFromX(-Normal).Rotator());
	Patch->RegisterComponent();
	if (On)
	{
		// On a body the mark rides the nearest bone.
		const USkeletalMeshComponent* Body = Cast<USkeletalMeshComponent>(On);
		Patch->AttachToComponent(On, FAttachmentTransformRules::KeepWorldTransform, Body ? Body->FindClosestBone(At) : NAME_None);
	}
	return Patch;
}

void AEnergyFx::DrawPapers(float Dt)
{
	if (Papers.IsEmpty()) { return; }
	Tops.Reset();
	const float Leave = Ramp(0.f, 1.f, (Life - Age) / .5f);
	for (FPaper& S : Papers)
	{
		// A sheet falls slowly, slides along its own plane and flips now and then.
		const FVector Flat = S.Q.GetUpVector();
		const double Push = S.V.Dot(Flat);
		S.V -= Flat * (Push * FMath::Min(1.f, Dt * 7.f)) + S.V * (Dt * .8f);
		S.V.Z -= 520. * Dt;
		S.P += S.V * Dt;
		if (S.P.Z < FloorZ + 1.6) { S.P.Z = FloorZ + 1.6; S.V *= FMath::Max(0.f, 1.f - Dt * 9.f); S.V.Z = 0.; S.Spin *= FMath::Max(0.f, 1.f - Dt * 9.f); S.Q = FQuat::Slerp(S.Q, FQuat(FVector::UpVector, S.Shade * 6.f), FMath::Min(1.f, Dt * 8.f)); }
		else { S.Q = FQuat(S.Axis, S.Spin * Dt) * S.Q; }
		const FVector X = S.Q.GetForwardVector() * S.Size * .7 * Leave, Y = S.Q.GetRightVector() * S.Size * Leave, N = S.Q.GetUpVector(), O = S.P - GetActorLocation(), Curl = N * (S.Size * .22f);
		const FVector2D U(.5f, S.Shade);
		const FColor C = EnPack(FLinearColor(.5f, S.Shade, 0), 1.f);
		for (int32 Half = 0; Half < 2; ++Half)
		{
			const double A = Half - 1., B = Half;
			Tops.V.Append({ O - X + Y * A + Curl * FMath::Abs(A), O - X + Y * B + Curl * FMath::Abs(B), O + X + Y * B + Curl * FMath::Abs(B), O + X + Y * A + Curl * FMath::Abs(A) });
			Tops.N.Append({ N, N, N, N });
			const double VA = Half * .5, VB = VA + .5;
			Tops.UV.Append({ FVector2D(0, VA), FVector2D(0, VB), FVector2D(1, VB), FVector2D(1, VA) });
			Tops.C.Append({ C, C, C, C });
		}
	}
	Tops.Flush(Slabs, 0);
}

// ---- a body turning over in mid-air -----------------------------------------------------------------------------------------------------------------

void AEnergyFx::Tumble(float Dt, float Speed)
{
	ACharacter* Body = Rag.Get();
	if (!Body || !Body->GetMesh()) { return; }
	// The axis itself wanders, so it never looks like a spit roast.
	SpinAxis = (SpinAxis + FVector(FMath::Sin(Age * 1.3f), FMath::Cos(Age * .9f), .5 * FMath::Sin(Age * .7f)) * (Dt * .8f)).GetSafeNormal();
	Turn = FQuat(SpinAxis, FMath::DegreesToRadians(Speed) * Dt) * Turn;
	Turn.Normalize();
	Body->GetMesh()->SetRelativeLocationAndRotation(Turn.RotateVector(Body->GetBaseTranslationOffset()), Turn * Body->GetBaseRotationOffset());
}

void AEnergyFx::Straighten()
{
	if (ACharacter* Body = Rag.Get(); Body && Body->GetMesh()) { Body->GetMesh()->SetRelativeLocationAndRotation(Body->GetBaseTranslationOffset(), Body->GetBaseRotationOffset()); }
	Rag.Reset();
}
