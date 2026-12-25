#include "EnergyFx.h"

#include "Components/DecalComponent.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "HeroCinema.h"
#include "HeroVisuals.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "ProceduralMeshComponent.h"

// One hue per power: the repulsor pale blue, the blink deep blue, the disc hot steel, telekinesis a trace of ice. Cores are white.

namespace
{
	const FLinearColor EnBolt(.30f, .58f, 1.f), EnDeep(.16f, .36f, 1.f), EnEmber(1.f, .40f, .12f), EnTeal(.36f, .82f, .86f), EnDirt(.215f, .197f, .175f);

	float EnHiss(float T, float Seed) { return FMath::PerlinNoise1D(T * 23.f + Seed) + .6f * FMath::PerlinNoise1D(T * 61.f + Seed * 3.f); }
	UMaterialInterface* EnLook(const TCHAR* Name) { return LoadObject<UMaterialInterface>(nullptr, *FString::Printf(TEXT("/Game/HeroVerse/Cinema/%s.%s"), Name, Name)); }
}

// ---- repulsor ----------------------------------------------------------------------------------------------------------------------------------------

AEnergyFx* AEnergyFx::Charge(AActor* Hero, float Seconds)
{
	if (!IsValid(Hero)) { return nullptr; }
	AEnergyFx* Fx = Make(EKind::Charge, Hero->GetWorld(), Hero->GetActorLocation(), Hero, Seconds + .05f);
	if (Fx) { Fx->Scale = Seconds; }
	return Fx;
}

void AEnergyFx::TickCharge()
{
	const float Q = Ramp(0.f, Scale, Age), Off = 1.f - Ramp(Scale, Life, Age);
	const FVector Palm = Hand();
	const FVector Way = Source.IsValid() ? Source->GetActorForwardVector() : FVector::ForwardVector;
	Glint(Palm, 46.f + 74.f * Q, EnBolt, (.35f + 1.1f * Q * Q) * Off);
	for (int32 K = 0; K < 30; ++K)
	{
		// Light falling into the hand, faster the nearer it gets.
		const float Seed = FMath::Frac(K * .618034f), U = FMath::Frac(Seed + Age * 5.2f), R = FMath::Square(1.f - U) * (62.f + 74.f * FMath::Frac(K * .377f)) + 3.f;
		const FVector Dir = (FVector(FMath::Cos(K * 2.4f), FMath::Sin(K * 2.4f), FMath::Frac(K * .73f) * 2.f - 1.f) + Way * .5).GetSafeNormal();
		const FVector A = Palm + Dir.RotateAngleAxis(R * .9f, Way) * R, B = Palm + Dir.RotateAngleAxis(R * 1.3f + 9.f, Way) * (R * 1.32f + 5.f);
		Line(B, A, 4.5f, EnBolt, 1.1f * Q * Off, 5, 0.f, 0.f, U * (1.f - Ramp(.86f, 1.f, U)));
	}
	Lamp(0, Palm + Way * 12. + FVector(0, 0, 6), FLinearColor(.55f, .76f, 1.f), 1.5f * Q * Q * Off, 290.f);
}

AEnergyFx* AEnergyFx::Beam(AActor* Hero, const FVector& End, const FVector& Normal, USceneComponent* Struck, bool bHit)
{
	if (!IsValid(Hero)) { return nullptr; }
	AEnergyFx* Fx = Make(EKind::Beam, Hero->GetWorld(), Hero->GetActorLocation(), Hero, bHit ? 6.5f : 1.6f);
	if (!Fx) { return nullptr; }
	Fx->Start = Fx->Hand();
	Fx->Goal = End;
	Fx->Facing = Normal.GetSafeNormal(SMALL_NUMBER, FVector::UpVector);
	Fx->bHit = bHit;
	Fx->Target = Struck;
	FVector Floor, Up;
	const FVector Way = (End - Fx->Start).GetSafeNormal();
	// The muzzle's pressure kicks the dirt off the street in front of the shooter.
	const FVector Kick = Hero->GetActorLocation() + Way.GetSafeNormal2D() * 130.;
	if (Fx->Ground(Kick, 40.f, 230.f, Floor, Up)) { Fx->AddDust(Floor, Up, false, 420.f, EnDirt, Way.GetSafeNormal2D() * .62); Fx->bGrounded = true; }
	else { Fx->AddDust(FVector(0, 0, -1e5), FVector::UpVector, false, 10.f, FLinearColor::Black); }
	Fx->FloorZ = Fx->Ground(End + Fx->Facing * 30., 20.f, 1500.f, Floor, Up) ? Floor.Z : End.Z - 1500.;
	if (!bHit) { return Fx; }
	const FVector Bounce = (Way - Fx->Facing * (2. * Way.Dot(Fx->Facing)));
	Fx->Sparks(End, Bounce * .7 + Fx->Facing, Fx->Facing, 120, 160.f, 1500.f, 1.5f, 1.05f, 1.15f);
	const USkeletalMeshComponent* Body = Cast<USkeletalMeshComponent>(Struck);
	Fx->Stain = Fx->Mark(TEXT("M_EnHot"), End, Fx->Facing, Body ? 24.f : 44.f, Body ? 34.f : 26.f, Struck, Fx->MarkLook);
	Fx->Drift = Struck ? Struck->GetComponentTransform().InverseTransformPosition(End) : End;
	Fx->AddDust(End, FVector::UpVector, true, 100.f, FLinearColor(.055f, .05f, .047f));
	for (int32 K = 0; K < 16; ++K)
	{
		const FVector Dir = (Bounce * .5 + Fx->Facing + Fx->RandDir() * .95).GetSafeNormal();
		Fx->Rock(End + Dir * 6., Dir * Fx->Rand(170.f, 640.f) + FVector(0, 0, Fx->Rand(20.f, 260.f)), 1.6f + 4.6f * FMath::Square(Fx->Rand(0.f, 1.f)), Fx->Rand(.55f, 1.f), .15f, Fx->Rand(0.f, .16f));
	}
	AHeroCinema::Impact(Hero, End, .42f);
	return Fx;
}

void AEnergyFx::TickBeam(float Dt)
{
	const float T = Age;
	const FVector From = T < .5f ? Hand() : Start;
	if (T < .5f) { Start = From; }
	const FVector To = bHit && Target.IsValid() && Cast<USkeletalMeshComponent>(Target.Get()) ? FMath::Lerp(Goal, Target->GetComponentTransform().TransformPosition(Drift), .85) : Goal;
	const FVector Way = (To - From).GetSafeNormal();
	const double Long = FVector::Dist(From, To);
	const float Reach = FMath::Min(1.f, .25f + T * 14.f);
	const float Burn = Ramp(-.01f, .035f, T) * (1.f - Ramp(.30f, .43f, T)), On = Burn * (1.f + .16f * EnHiss(T, 3.f));
	const FVector Tip = From + Way * (Long * Reach);
	if (On > .01f)
	{
		const float Wide = .45f + .55f * Burn;
		Line(From + Way * 5., Tip, 34.f * Wide, EnBolt, 1.05f * On, 0);
		// Two sheaths out of step, so the filaments cross each other.
		const float Metres = float(Long) * .01f * Reach;
		Line(From + Way * 14., Tip, 27.f * Wide, EnBolt, 1.5f * On, 1, .13f, .75f, 1.f, 0.f, Metres);
		Line(From + Way * 24., Tip, 46.f * Wide, EnBolt, .75f * On, 1, .57f, .35f, .9f, 1.7f, Metres * .8f + 1.7f);
		Glint(From + Way * 7., 84.f * Wide, EnBolt, 1.1f * On);
	}
	if (T < .17f)
	{
		// Torn wisps leaving the palm sideways.
		for (int32 K = 0; K < 5; ++K)
		{
			const FVector Out = Way.RotateAngleAxis(90.f, (Way ^ FVector::UpVector).GetSafeNormal()).RotateAngleAxis(K * 72.f + 50.f * FMath::Frac(K * .618f), Way);
			const float R = (9.f + 26.f * FMath::Frac(K * .73f)) * Ramp(0.f, .09f, T);
			Line(From + Way * 4. + Out * 4., From + Way * (4. + R * 1.3) + Out * R, 12.f, EnBolt, .8f * (1.f - Ramp(.05f, .16f, T)), 1, FMath::Frac(K * .41f), .8f, 0.f, K * 1.3f, K * 1.3f + .8f);
		}
	}
	// The air it burnt through keeps shaking for a while.
	const float Shimmer = (T < .3f ? Ramp(0.f, .05f, T) : 1.f - Ramp(.3f, 1.35f, T)) * .055f;
	if (Shimmer > .001f) { Air(From, To, 26.f, 64.f + 30.f * T, Shimmer, .5f, 1.f, 0.f, float(Long) * .01f); }
	if (T < .3f)
	{
		const float Run = 1.f - FMath::Exp(-T / .085f);
		AirRing(From + Way * (16. + 50. * Run), Way, 12.f + 170.f * Run, 9.f + 26.f * Run, .027f * (1.f - Ramp(.05f, .28f, T)), -PI * .35f);
	}
	if (T < 1.5f) { SetDust(0, 30.f + 330.f * (1.f - FMath::Exp(-T / .2f)), 100.f + 120.f * Ramp(0.f, .5f, T), 17.f + 24.f * Ramp(0.f, .5f, T), T, bGrounded ? .024f * (1.f - Ramp(.2f, 1.4f, T)) : 0.f, .42f + .55f * Ramp(.1f, 1.2f, T)); }
	const float Glare = On * (1.f + .22f * EnHiss(T, 11.f));
	Lamp(0, From + Way * FMath::Min(Long * .5, 300.), FLinearColor(.52f, .74f, 1.f), 1.25f * Glare, 430.f + FMath::Min(float(Long), 600.f) * .5f, false, Way * FMath::Min(Long * .9, 540.));
	if (!bHit) { return; }

	// Where it lands.
	if (T < .31f) { Sparks(To, (Facing + Way * -.35 + FVector(0, 0, .25)).GetSafeNormal(), Facing, FMath::RoundToInt(Dt * 520.f), 220.f, 1250.f, 1.25f, .95f, 1.f); }
	Glint(To + Facing * 6., 96.f + 20.f * EnHiss(T, 5.f), EnBolt, 1.2f * On);
	const float Heat = T < .3f ? Ramp(0.f, .07f, T) : FMath::Exp(-(T - .3f) / 1.25f);
	if (MarkLook)
	{
		MarkLook->SetScalarParameterValue(TEXT("Heat"), Heat);
		MarkLook->SetScalarParameterValue(TEXT("Fade"), Ramp(0.f, .04f, T) * Ramp(0.f, 1.4f, Life - Age));
	}
	const FLinearColor Glow = FMath::Lerp(FLinearColor(1.f, .36f, .10f), FLinearColor(.62f, .80f, 1.f), Burn);
	Lamp(1, To + Facing * 34. + FVector(0, 0, 8), Glow, 2.1f * Glare + .55f * Heat * (1.f - Burn), 330.f + 420.f * Burn, true);
	if (T > .05f && T < 4.2f)
	{
		const float U = T - .05f;
		SetDust(1, 7.f + 7.f * Ramp(0.f, 2.6f, U), 82.f, 40.f + 150.f * Ramp(0.f, 2.f, U), U, .055f * Ramp(0.f, .25f, U) * (1.f - Ramp(.9f, 4.1f, U)), .34f + .5f * Ramp(.5f, 3.8f, U));
	}
	if (Heat > .12f) { if (AHeroCinema* Cam = AHeroCinema::Get(this)) { Cam->Heat(To + FVector(0, 0, 40), 90.f, .34f * Heat); } }
}

// ---- blink -------------------------------------------------------------------------------------------------------------------------------------------

AEnergyFx* AEnergyFx::Blink(ACharacter* Hero, const FVector& From, const FVector& To)
{
	if (!IsValid(Hero) || !Hero->GetMesh()) { return nullptr; }
	AEnergyFx* Fx = Make(EKind::Blink, Hero->GetWorld(), From, Hero, 3.4f);
	if (!Fx) { return nullptr; }
	Fx->Goal = To;
	const FVector Way = (To - From).GetSafeNormal(), Flat = Way.GetSafeNormal2D();
	Fx->Drift = Flat;
	FVector Floor, Up;
	Fx->bGrounded = Fx->Ground(From, 20.f, 260.f, Floor, Up);
	Fx->FloorZ = Fx->bGrounded ? Floor.Z : From.Z - 2000.;
	if (Fx->bGrounded) { Fx->AddDust(Floor, Up, false, 300.f, EnDirt); }
	if (Fx->Ground(To, 20.f, 260.f, Floor, Up) && Fx->bGrounded) { Fx->AddDust(Floor, Up, false, 420.f, EnDirt, Flat * .5); }

	// Where the body is made of light: its joints, padded out to its own thickness.
	static const TPair<const TCHAR*, float> Joints[] = { { TEXT("head"), 10.f }, { TEXT("neck_01"), 8.f }, { TEXT("spine_03"), 17.f }, { TEXT("spine_04"), 18.f }, { TEXT("spine_05"), 18.f }, { TEXT("spine_01"), 14.f },
		{ TEXT("pelvis"), 15.f }, { TEXT("upperarm_l"), 9.f }, { TEXT("upperarm_r"), 9.f }, { TEXT("lowerarm_l"), 7.f }, { TEXT("lowerarm_r"), 7.f }, { TEXT("hand_l"), 6.f }, { TEXT("hand_r"), 6.f },
		{ TEXT("thigh_l"), 11.f }, { TEXT("thigh_r"), 11.f }, { TEXT("calf_l"), 9.f }, { TEXT("calf_r"), 9.f }, { TEXT("foot_l"), 7.f }, { TEXT("foot_r"), 7.f } };
	USkeletalMeshComponent* Body = Hero->GetMesh();
	const FVector Now = Hero->GetActorLocation();
	for (int32 K = 0; K < 460; ++K)
	{
		const auto& Joint = Joints[K % UE_ARRAY_COUNT(Joints)];
		if (!Body->DoesSocketExist(Joint.Key)) { continue; }
		const FVector Off = Body->GetSocketLocation(Joint.Key) - Now + Fx->RandDir() * Joint.Value * Fx->Rand(.5f, 1.25f) - FVector(0, 0, Joint.Value * .4f);
		Fx->Slivers.Add({ Off, 9.f + 46.f * FMath::Square(Fx->Rand(0.f, 1.f)), Fx->Rand(1.2f, 2.5f), Fx->Rand(0.f, .10f), Fx->Rand(-1.f, 1.f), Fx->Rand(0.f, 1.f) });
	}
	for (int32 K = 0; K < 17 && Fx->bGrounded; ++K)
	{
		const FVector P = FMath::Lerp(From, To, Fx->Rand(-.05f, .8f)) + (Flat ^ FVector::UpVector) * Fx->Rand(-150.f, 150.f) + FVector(0, 0, Fx->Rand(-82.f, 10.f));
		Fx->Papers.Add({ P, Flat * Fx->Rand(260.f, 820.f) + FVector(0, 0, Fx->Rand(60.f, 420.f)) + Fx->RandDir() * 120., FQuat(Fx->RandDir(), Fx->Rand(0.f, 6.f)), Fx->RandDir(), Fx->Rand(4.f, 13.f), Fx->Rand(9.f, 14.f), Fx->Rand(.05f, .95f) });
	}

	// Two bodies cut into upright slices: one stays behind and comes apart, the other gathers on the hero.
	UMaterialInterface* Cut = EnLook(TEXT("M_EnPhase"));
	if (Cut)
	{
		for (int32 K = 0; K < 2; ++K)
		{
			UMaterialInstanceDynamic* Glass = UMaterialInstanceDynamic::Create(Cut, Fx);
			Glass->SetVectorParameterValue(TEXT("Way"), FLinearColor(Flat * (K ? -1. : 1.)));
			Glass->SetScalarParameterValue(TEXT("Cut"), K ? 1.f : 0.f);
			Fx->PhaseLooks.Add(Glass);
		}
		TInlineComponentArray<USkeletalMeshComponent*> Parts(Hero);
		for (USkeletalMeshComponent* Part : Parts)
		{
			if (!Part->GetSkeletalMeshAsset() || !Part->IsVisible() || Part->bHiddenInGame || Fx->Come.Num() >= 3) { continue; }
			UPoseableMeshComponent* Ghost = NewObject<UPoseableMeshComponent>(Fx);
			Ghost->SetSkinnedAssetAndUpdate(Part->GetSkeletalMeshAsset());
			Ghost->SetupAttachment(Fx->Skin);
			Ghost->SetUsingAbsoluteScale(true);
			Ghost->RegisterComponent();
			FTransform Then = Part->GetComponentTransform();
			Then.AddToTranslation(From - Now);
			Ghost->SetWorldTransform(Then);
			Ghost->CopyPoseFromSkeletalComponent(Part);
			USkeletalMeshComponent* Shape = NewObject<USkeletalMeshComponent>(Fx);
			Shape->SetSkeletalMesh(Part->GetSkeletalMeshAsset());
			Shape->SetupAttachment(Part);
			Shape->RegisterComponent();
			Shape->SetLeaderPoseComponent(Body, true);
			for (USkinnedMeshComponent* One : { Cast<USkinnedMeshComponent>(Ghost), Cast<USkinnedMeshComponent>(Shape) })
			{
				One->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				One->SetCastShadow(false);
				One->SetBoundsScale(8.f);
				for (int32 S = 0; S < One->GetNumMaterials(); ++S) { One->SetMaterial(S, Fx->PhaseLooks[One == Ghost ? 0 : 1]); }
			}
			Fx->Left.Add(Ghost);
			Fx->Come.Add(Shape);
		}
		if (!Hero->IsHidden()) { Hero->SetActorHiddenInGame(true); Fx->bVanished = true; }
	}
	AHeroCinema::Impact(Hero, To, .32f);
	return Fx;
}

void AEnergyFx::TraceTube(float Radius, float Strength)
{
	if (Strength < .001f) { return; }
	const FVector Way = Goal - Start, Z = Way.GetSafeNormal(), X = (Z ^ FVector::UpVector).GetSafeNormal(), Y = Z ^ X, O = GetActorLocation();
	const FVector2D K(0, Strength);
	const FColor White(255, 255, 255, 255);
	constexpr int32 Along = 14, Round = 18;
	for (int32 I = 0; I < Along; ++I)
	{
		for (int32 J = 0; J < Round; ++J)
		{
			const double U[2] = { double(I) / Along, double(I + 1) / Along };
			FVector P[4], N[4];
			for (int32 C = 0; C < 4; ++C)
			{
				const double V = U[C == 1 || C == 2], A = (J + (C >= 2 ? 1 : 0)) * 2. * PI / Round;
				N[C] = X * FMath::Cos(A) + Y * FMath::Sin(A);
				P[C] = Start - O + Way * V + N[C] * (Radius * (.72 + .28 * FMath::Sin(V * 9. - Age * 30.)));
			}
			Airs.V.Append(P, 4); Airs.N.Append(N, 4);
			Airs.UV.Append({ FVector2D(0, U[0]), FVector2D(0, U[1]), FVector2D(1, U[1]), FVector2D(1, U[0]) });
			Airs.Kind.Append({ K, K, K, K });
			Airs.C.Append({ White, White, White, White });
		}
	}
}

void AEnergyFx::TickBlink(float Dt)
{
	const float T = Age, Flight = .19f;
	ACharacter* Hero = Cast<ACharacter>(Source.Get());
	if (Hero) { Goal = Hero->GetActorLocation(); }
	if (bVanished && T > .20f) { bVanished = false; if (Hero) { Hero->SetActorHiddenInGame(false); } }
	const FVector Across = Drift ^ FVector::UpVector;
	if (PhaseLooks.Num() == 2)
	{
		UMaterialInstanceDynamic* Out = PhaseLooks[0];
		UMaterialInstanceDynamic* In = PhaseLooks[1];
		Out->SetVectorParameterValue(TEXT("At"), FLinearColor(Start));
		Out->SetScalarParameterValue(TEXT("Cut"), .92f * Ramp(-.02f, .16f, T) + .08f * Ramp(.2f, .42f, T));
		Out->SetScalarParameterValue(TEXT("Drag"), 260.f * Ramp(0.f, .2f, T));
		Out->SetScalarParameterValue(TEXT("Light"), .9f * (1.f - Ramp(.12f, .42f, T)));
		Out->SetScalarParameterValue(TEXT("Ink"), .85f * (1.f - Ramp(.0f, .3f, T)));
		In->SetVectorParameterValue(TEXT("At"), FLinearColor(Goal));
		In->SetScalarParameterValue(TEXT("Cut"), 1.f - Ramp(.07f, .22f, T));
		In->SetScalarParameterValue(TEXT("Drag"), 190.f * (1.f - Ramp(.06f, .2f, T)));
		In->SetScalarParameterValue(TEXT("Light"), .95f * (1.f - Ramp(.18f, .42f, T)));
		In->SetScalarParameterValue(TEXT("Ink"), bVanished ? .9f : 0.f);
		for (USkinnedMeshComponent* Ghost : Left) { Ghost->SetVisibility(T < .42f); }
		for (USkinnedMeshComponent* Ghost : Come) { Ghost->SetVisibility(T > .06f && T < .42f); }
	}
	auto At = [&](const FSliver& S, float A)
	{
		const float U = FMath::Clamp(A / Flight, 0.f, 1.f), E = U < .5f ? 2.f * U * U : 1.f - 2.f * FMath::Square(1.f - U), Loose = FMath::Sin(PI * U);
		return FMath::Lerp(Start, Goal, E) + S.Off * (1.f - .2f * Loose) + Across * (S.Side * 46.f * Loose) + FVector(0, 0, (S.Seed - .5f) * 40.f * Loose);
	};
	if (T < .4f)
	{
		for (const FSliver& S : Slivers)
		{
			const float A = T - S.Delay;
			const float Bright = Ramp(0.f, .02f, A) * (1.f - Ramp(Flight, Flight + .09f, A));
			if (Bright < .01f) { continue; }
			const FVector P = At(S, A), Before = At(S, A - .02f);
			const float Tall = S.Tall * (1.f + 1.1f * FMath::Sin(PI * FMath::Clamp(A / Flight, 0.f, 1.f)));
			const FVector Half(0, 0, Tall * .5f);
			// They pass the lens: thin them out there, or the picture goes white.
			const float Clear = Ramp(150.f, 460.f, FVector::Dist(P, Eye));
			Line(P - Half, P + Half, S.Wide, EnDeep, (.4f + .75f * S.Seed) * Bright * Clear, 3, S.Seed);
			// One in fourteen leaves a thin streak along the way.
			if (S.Seed > .93f) { Line(Before - (P - Before) * .9, P, 4.f, EnDeep, .42f * Bright * Clear, 0, 0.f, 0.f, 1.f); }
		}
	}
	TraceTube(98.f, .046f * Ramp(0.f, .04f, T) * (1.f - Ramp(.12f, .48f, T)));
	if (T < .36f) { AirRing(Goal, Drift, 34.f + 190.f * (1.f - FMath::Exp(-FMath::Max(0.f, T - .1f) / .1f)), 26.f, .045f * Ramp(.09f, .13f, T) * (1.f - Ramp(.14f, .35f, T)), -PI * .4f); }
	// Air falls into the hole he left, then spills forward where he comes out.
	const float In = Ramp(0.f, .26f, T);
	if (T < 1.7f)
	{
		SetDust(0, FMath::Lerp(250.f, 46.f, In) + 60.f * Ramp(.26f, 1.2f, T), 120.f, 16.f + 40.f * In, -T, .022f * Ramp(0.f, .08f, T) * (1.f - Ramp(.3f, 1.6f, T)), .44f + .5f * Ramp(.2f, 1.4f, T));
		const float U = FMath::Max(0.f, T - .13f);
		SetDust(1, 26.f + 300.f * (1.f - FMath::Exp(-U / .22f)), 90.f + 120.f * Ramp(0.f, .5f, U), 16.f + 20.f * Ramp(0.f, .4f, U), U, U > 0.f ? .021f * (1.f - Ramp(.2f, 1.4f, U)) : 0.f, .44f + .5f * Ramp(.1f, 1.2f, U));
	}
	DrawPapers(Dt);
	const float E = Ramp(0.f, .2f, T);
	Lamp(0, FMath::Lerp(Start, Goal, E) + FVector(0, 0, 20), FLinearColor(.36f, .56f, 1.f), 1.1f * Ramp(0.f, .03f, T) * (1.f - Ramp(.16f, .42f, T)), 460.f);
}

// ---- telekinesis -------------------------------------------------------------------------------------------------------------------------------------

AEnergyFx* AEnergyFx::Lift(AActor* Hero, USceneComponent* Held, float Radius)
{
	if (!IsValid(Hero) || !Held) { return nullptr; }
	AEnergyFx* Fx = Make(EKind::Lift, Hero->GetWorld(), Held->Bounds.Origin, Hero, 0.f);
	if (!Fx) { return nullptr; }
	Fx->Target = Held;
	Fx->Range = Radius;
	Fx->Rag = Cast<ACharacter>(Held->GetOwner());
	Fx->SpinAxis = (Hero->GetActorRightVector() + Fx->RandDir() * .5).GetSafeNormal();
	FVector Floor, Up;
	const FVector At = Held->Bounds.Origin;
	Fx->bGrounded = Fx->Ground(At, 20.f, 600.f, Floor, Up);
	Fx->FloorZ = Fx->bGrounded ? Floor.Z : At.Z - 600.;
	Fx->AddDust(Fx->bGrounded ? Floor : At, FVector::UpVector, false, 260.f, EnDirt);
	Fx->AddDust(At, -FVector::UpVector, true, 200.f, FLinearColor(.33f, .29f, .24f));
	for (int32 K = 0; K < 34; ++K)
	{
		// Loose bits off the street under it.
		const float A = K * 2.39996f, R = Radius * Fx->Rand(.35f, 1.8f);
		Fx->Rock(FVector(At.X + FMath::Cos(A) * R, At.Y + FMath::Sin(A) * R, Fx->FloorZ + 3.), Fx->RandDir() * 40., 2.2f + 9.f * FMath::Pow(Fx->Rand(0.f, 1.f), 2.8f), 0.f, Fx->Rand(.2f, .9f));
		Fx->Rocks.Last().Spin = Fx->Rand(.3f, 1.8f);
	}
	Fx->Shell = NewObject<UStaticMeshComponent>(Fx);
	Fx->Shell->SetupAttachment(Fx->Skin);
	Fx->Shell->SetStaticMesh(HeroVisuals::Sphere());
	Fx->Shell->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Fx->Shell->SetCastShadow(false);
	Fx->Shell->SetUsingAbsoluteLocation(true);
	Fx->PhaseLooks.Add(UMaterialInstanceDynamic::Create(EnLook(TEXT("M_EnShell")), Fx));
	Fx->Shell->SetMaterial(0, Fx->PhaseLooks[0]);
	Fx->Shell->RegisterComponent();
	return Fx;
}

void AEnergyFx::TickLift(float Dt)
{
	const float T = Age, Gone = EndAge < 0.f ? 0.f : Ramp(0.f, EndTime, Age - EndAge), On = Ramp(0.f, .35f, T) * (1.f - Gone);
	const FVector At = Target.IsValid() && EndAge < 0.f ? Target->Bounds.Origin : Goal;
	const float Strain = Ramp(.3f, 5.f, T);
	if (EndAge < 0.f)
	{
		Goal = At;
		// Heavy at first, then it turns over slowly and starts to tremble.
		Tumble(Dt, 34.f * Ramp(.12f, 1.3f, T));
		if (ACharacter* Body = Rag.Get(); Body && Body->GetMesh())
		{
			Body->GetMesh()->AddRelativeLocation(FVector(EnHiss(T, 1.f), EnHiss(T, 9.f), EnHiss(T, 17.f)) * (.5 + 2.4 * Strain));
		}
		for (int32 K = 0; K < Rocks.Num(); ++K)
		{
			FEnRock& R = Rocks[K];
			const float Late = .05f + .5f * FMath::Frac(K * .618034f), Up = Ramp(Late, Late + .9f, T), A = K * 2.39996f + T * (.16f + .22f * FMath::Frac(K * .37f)) * (K & 1 ? 1.f : -1.f);
			const float Out = Range * (1.f + .75f * FMath::Frac(K * .754877f)), High = (FMath::Frac(K * .569840f) * 2.f - 1.15f) * Range * 1.15f;
			const FVector Want = At + FVector(FMath::Cos(A) * Out, FMath::Sin(A) * Out, High + 5.f * FMath::Sin(T * 1.7f + K)) + FVector(EnHiss(T, K), EnHiss(T, K + 40.f), 0) * (2.6 * Strain);
			// Small bits follow at once, big ones drag behind.
			const FVector Pull = (Want - R.P) * (Up * FMath::Lerp(30.f, 11.f, FMath::Min(1.f, R.Size * 9.f)));
			R.V = (R.V + Pull * Dt) * FMath::Max(0.f, 1.f - Dt * 5.2f);
			R.P += R.V * Dt;
			R.P.Z = FMath::Max(R.P.Z, FloorZ + 2.);
		}
	}
	else if (Rag.IsValid())
	{
		// Let go without a throw: it rights itself as it drops.
		Turn = FQuat::Slerp(Turn, FQuat::Identity, FMath::Min(1.f, Dt * 9.f));
		if (Turn.GetAngle() < .06) { Straighten(); }
		else { Tumble(Dt, 0.f); }
	}
	if (T < 1.8f && Clouds.Num() > 0) { SetDust(0, 24.f + 190.f * (1.f - FMath::Exp(-T / .3f)), 110.f, 20.f + 30.f * Ramp(0.f, .5f, T), T, .024f * (1.f - Ramp(.25f, 1.7f, T)), .42f + .5f * Ramp(.15f, 1.5f, T)); }
	if (Clouds.IsValidIndex(1) && Clouds[1])
	{
		// Dust keeps running off it.
		DustAt[1] = At - FVector(0, 0, Range * .2f);
		Clouds[1]->SetVectorParameterValue(TEXT("At"), FLinearColor(DustAt[1].X, DustAt[1].Y, DustAt[1].Z, 0));
		const float Reach = FMath::Clamp(float(At.Z - FloorZ), 60.f, 260.f);
		SetDust(1, Range * .42f, 120.f, Reach, T, .017f * On * (1.f - .72f * Ramp(.8f, 3.4f, T)), .55f);
	}
	if (Shell)
	{
		const float Breath = 1.f + .022f * FMath::Sin(T * 5.f) + .02f * Strain * EnHiss(T, 30.f);
		Shell->SetWorldLocation(At);
		Shell->SetWorldScale3D(FVector(Range * 1.62f * Breath * (.7f + .3f * Ramp(0.f, .3f, T) + .5f * Gone) / 50.f));
		Shell->SetVisibility(On > .01f);
		PhaseLooks[0]->SetScalarParameterValue(TEXT("Power"), On * (.85f + .4f * Strain));
	}
	const FVector Palm = Hand();
	if (On > .02f)
	{
		const FVector Way = At - Palm, Z = Way.GetSafeNormal(), X = (Z ^ FVector::UpVector).GetSafeNormal(), Y = Z ^ X;
		for (int32 K = 0; K < 4; ++K)
		{
			// Threads barely seen but for a pulse that runs along each now and then.
			auto Where = [&](float U)
			{
				const float A = K * 1.5708f + T * .4f + U * .7f, Bow = FMath::Sin(PI * U);
				const FVector Edge = (X * FMath::Cos(A) + Y * FMath::Sin(A)) * (3.f + Range * .55f * U * U);
				return Palm + Way * U * (1. - .16 * U) + Edge + (X * (9.f * FMath::PerlinNoise1D(T * .9f + K * 7.3f)) + Y * (9.f * FMath::PerlinNoise1D(T * .7f + K * 3.1f)) - FVector::UpVector * (9.f + 3.f * K)) * Bow;
			};
			FVector Last = Where(0.f);
			for (int32 J = 1; J <= 24; ++J)
			{
				const float U = J / 24.f, Pulse = FMath::Exp(-FMath::Square((FMath::Frac(T * .8f + K * .37f) * 1.4f - .2f - U) / .09f));
				const FVector Next = Where(U);
				Line(Last, Next, 3.6f, EnTeal, (.16f + .8f * Pulse + .14f * Strain) * On * (1.f - .55f * U), 5);
				Last = Next;
			}
		}
		Glint(Palm, 34.f, EnTeal, .22f * On);
	}
	Lamp(0, At - (At - Eye).GetSafeNormal() * Range + FVector(0, 0, Range * .6f), FLinearColor(.58f, .90f, .94f), .34f * On, Range * 3.4f);
}

AEnergyFx* AEnergyFx::Fling(AActor* Hero, USceneComponent* Thrown, const FVector& Way, float Radius)
{
	if (!IsValid(Hero) || !Thrown) { return nullptr; }
	AEnergyFx* Fx = Make(EKind::Fling, Hero->GetWorld(), Thrown->Bounds.Origin, Hero, 0.f);
	if (!Fx) { return nullptr; }
	Fx->Target = Thrown;
	Fx->Range = FMath::Clamp(Radius, 24.f, 118.f);
	Fx->Facing = Way.GetSafeNormal(SMALL_NUMBER, FVector::ForwardVector);
	Fx->Rag = Cast<ACharacter>(Thrown->GetOwner());
	Fx->SpinAxis = (Fx->Facing ^ FVector::UpVector).GetSafeNormal(SMALL_NUMBER, FVector::RightVector);
	for (TActorIterator<AEnergyFx> It(Hero->GetWorld()); It && Fx->Rag.IsValid(); ++It)
	{
		// Carry on turning from where the lift had it.
		if (*It != Fx && It->Mode == EKind::Lift && It->Rag == Fx->Rag) { Fx->Turn = It->Turn; It->Rag.Reset(); }
	}
	FVector Floor, Up;
	Fx->FloorZ = Fx->Ground(Fx->Start, 10.f, 900.f, Floor, Up) ? Floor.Z : Fx->Start.Z - 900.;
	for (int32 K = 0; K < 18; ++K)
	{
		Fx->Rock(Fx->Start + Fx->RandDir() * Fx->Range * 1.3, Fx->Facing * Fx->Rand(300.f, 1500.f) + Fx->RandDir() * 260. + FVector(0, 0, 120), 2.f + 6.f * FMath::Square(Fx->Rand(0.f, 1.f)), 0.f, Fx->Rand(.2f, .9f));
	}
	AHeroCinema::Impact(Hero, Fx->Start, .5f);
	return Fx;
}

void AEnergyFx::TickFling(float Dt)
{
	const float T = Age, Gone = EndAge < 0.f ? 0.f : Ramp(0.f, EndTime, Age - EndAge), Run = 1.f - FMath::Exp(-T / .07f);
	if (Target.IsValid() && EndAge < 0.f)
	{
		Tumble(Dt, 520.f);
		Path.Add({ Target->Bounds.Origin, FVector::ZeroVector, T });
	}
	else { Straighten(); }
	if (T < .26f)
	{
		AirRing(Start - Facing * 10., Facing, 20.f + (Range * 1.4f + 170.f) * Run, 16.f + 34.f * Run, .065f * (1.f - Ramp(.04f, .24f, T)), -PI * .4f);
		AirRing(Start + Facing * (Range + 60. * Run), Facing, 10.f + (Range + 70.f) * Run, 12.f + 20.f * Run, .05f * (1.f - Ramp(.03f, .2f, T)), -PI * .4f);
	}
	while (Path.Num() && T - Path[0].Time > .30f) { Path.RemoveAt(0, 1, EAllowShrinking::No); }
	double Long = 0.;
	for (int32 K = 1; K < Path.Num(); ++K)
	{
		const FVector A = Path[K - 1].P, B = Path[K].P;
		const float FA = 1.f - (T - Path[K - 1].Time) / .30f, FB = 1.f - (T - Path[K].Time) / .30f, Next = float(Long + FVector::Dist(A, B) * .01);
		Air(A, B, Range * (1.35f - .3f * FA), Range * (1.35f - .3f * FB), .060f * (1.f - Gone), FA * .9f, FB * .9f, float(Long), Next);
		Long = Next;
	}
}

// ---- disc --------------------------------------------------------------------------------------------------------------------------------------------

AEnergyFx* AEnergyFx::Wake(AActor* Disc)
{
	if (!IsValid(Disc)) { return nullptr; }
	AEnergyFx* Fx = Make(EKind::Wake, Disc->GetWorld(), Disc->GetActorLocation(), Disc, 0.f);
	if (Fx) { Fx->Target = Disc->GetRootComponent(); }
	return Fx;
}

void AEnergyFx::Trace(const FVector& P, const FVector& Side) { Path.Add({ P, Side, Age }); }

void AEnergyFx::TickWake()
{
	const float T = Age, On = EndAge < 0.f ? 1.f : 1.f - Ramp(0.f, EndTime, Age - EndAge);
	while (Path.Num() && T - Path[0].Time > .30f) { Path.RemoveAt(0, 1, EAllowShrinking::No); }
	double Long = 0.;
	for (int32 K = 1; K < Path.Num(); ++K)
	{
		const FTrace& A = Path[K - 1];
		const FTrace& B = Path[K];
		const float TA = T - A.Time, TB = T - B.Time;
		auto Fade = [&](float Old, float Keep) { return FMath::Square(FMath::Clamp(1.f - Old / Keep, 0.f, 1.f)); };
		const float Next = float(Long + FVector::Dist(A.P, B.P) * .01);
		Air(A.P, B.P, 36.f + 60.f * TA, 36.f + 60.f * TB, .034f * On, Fade(TA, .3f), Fade(TB, .3f), float(Long), Next);
		// The two edges draw hot wires; between them the blade is a smear.
		for (double S : { -1., 1. })
		{
			const FVector EA = A.P + A.Side * S * (1. + .5 * TA), EB = B.P + B.Side * S * (1. + .5 * TB);
			Line(EA, EB, 7.f, EnEmber, 2.2f * On, 0, 0.f, Fade(TA, .26f), Fade(TB, .26f));
		}
		Line(A.P, B.P, 34.f, EnEmber, .34f * On, 0, 0.f, Fade(TA, .16f), Fade(TB, .16f));
		Long = Next;
	}
	if (Target.IsValid()) { Lamp(0, Target->GetComponentLocation() + FVector(0, 0, 10), FLinearColor(1.f, .56f, .26f), .75f * On, 260.f); }
}

AEnergyFx* AEnergyFx::Spray(UWorld* World, const FVector& At, const FVector& Way, const FVector& Normal, float Power)
{
	AEnergyFx* Fx = Make(EKind::Spray, World, At, nullptr, 2.2f);
	if (!Fx) { return nullptr; }
	Fx->Scale = Power;
	Fx->Facing = Normal.GetSafeNormal(SMALL_NUMBER, FVector::UpVector);
	FVector Floor, Up;
	Fx->FloorZ = Fx->Ground(At + Fx->Facing * 20., 10.f, 1500.f, Floor, Up) ? Floor.Z : At.Z - 1500.;
	const FVector Dir = Way.GetSafeNormal(SMALL_NUMBER, Fx->Facing);
	// A hard narrow fan along the cut, and a loose handful all round.
	Fx->Sparks(At, Dir, Fx->Facing, FMath::RoundToInt(95.f * Power), 380.f, 1900.f, 1.1f, 1.05f, .42f);
	Fx->Sparks(At, Fx->Facing, Fx->Facing, FMath::RoundToInt(45.f * Power), 90.f, 700.f, 1.4f, .9f, 1.3f);
	for (int32 K = 0; K < FMath::RoundToInt(5.f * Power); ++K) { Fx->Rock(At + Fx->Facing * 4., (Dir + Fx->RandDir() * .8).GetSafeNormal() * Fx->Rand(160.f, 520.f), Fx->Rand(1.4f, 3.6f), Fx->Rand(.4f, .9f), .2f); }
	return Fx;
}

void AEnergyFx::TickSpray()
{
	const float Flash = 1.f - Ramp(.015f, .13f, Age);
	Glint(Start + Facing * 5., 92.f * FMath::Sqrt(Scale), EnEmber, 1.6f * Flash);
	Lamp(0, Start + Facing * 24., FLinearColor(1.f, .66f, .34f), 1.7f * Scale * Flash + .14f * Scale * (1.f - Ramp(.1f, .7f, Age)), 380.f);
}

void AEnergyFx::Warm(UWorld* World)
{
	Make(EKind::Warm, World, FVector::ZeroVector, nullptr, 12.f);
}

void AEnergyFx::TickWarm(const FVector& Ahead)
{
	SetActorLocation(Eye + Ahead * 170.);
	const FVector O = GetActorLocation();
	if (Stage == 0)
	{
		const ACharacter* Hero = Cast<ACharacter>(UGameplayStatics::GetPlayerPawn(this, 0));
		if (!Hero || !Hero->GetMesh()) { return; }
		Stage = 1;
		AddDust(O, FVector::UpVector, false, 50.f, FLinearColor::Black);
		for (int32 K = 0; K < 24; ++K) { Rock(O, FVector::ZeroVector, .02f, .5f, .5f); Rocks.Last().bRest = true; }
		Slabs->SetCastShadow(false);
		Slabs->CreateMeshSection(0, { FVector(0, 0, 0), FVector(0, .02, 0), FVector(0, .02, .02) }, { 0, 1, 2, 0, 2, 1 }, {}, {}, TArray<FColor>(), {}, false);
		TObjectPtr<UMaterialInstanceDynamic> Unused;
		for (const TCHAR* Look : { TEXT("M_EnBed"), TEXT("M_EnHot") })
		{
			if (UDecalComponent* Patch = Mark(Look, O, FVector::UpVector, .02f, .02f, nullptr, Unused)) { Patch->SetFadeScreenSize(0.f); }
		}
		auto Speck = [&](UStaticMesh* Shape, const TCHAR* Look)
		{
			UStaticMeshComponent* Part = NewObject<UStaticMeshComponent>(this);
			Part->SetupAttachment(Skin);
			Part->SetStaticMesh(Shape);
			if (Look) { Part->SetMaterial(0, EnLook(Look)); }
			Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Part->SetCastShadow(false);
			Part->SetRelativeScale3D(FVector(.0004));
			Part->RegisterComponent();
		};
		Speck(HeroVisuals::Sphere(), TEXT("M_EnShell"));
		Speck(LoadObject<UStaticMesh>(nullptr, TEXT("/Game/HeroVerse/Cinema/SM_EnDisc.SM_EnDisc")), nullptr);
		USkeletalMeshComponent* Body = NewObject<USkeletalMeshComponent>(this);
		Body->SetSkeletalMesh(Hero->GetMesh()->GetSkeletalMeshAsset());
		Body->SetupAttachment(Skin);
		Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Body->SetCastShadow(false);
		Body->SetRelativeScale3D(FVector(.0004));
		for (int32 K = 0; K < Body->GetNumMaterials(); ++K) { Body->SetMaterial(K, EnLook(TEXT("M_EnPhase"))); }
		Body->RegisterComponent();
	}
	DustAt[0] = O;
	SetDust(0, .02f, .02f, .02f, 0.f, .01f, 1.f);
	Line(O, O + ViewRight * .02, .02f, FLinearColor::White, .003f, 0);
	Air(O, O + ViewRight * .02, .02f, .02f, .001f, 1.f, 1.f, 0.f, 1.f);
	VeilQuads.V.Append({ FVector::ZeroVector, ViewRight * .02, (ViewRight + ViewUp) * .02, ViewUp * .02 });
	VeilQuads.UV.Append({ FVector2D(0, 0), FVector2D(1, 0), FVector2D(1, 1), FVector2D(0, 1) });
	for (int32 K = 0; K < 4; ++K) { VeilQuads.Kind.Add(FVector2D::ZeroVector); VeilQuads.Gain.Add(FVector2D::ZeroVector); VeilQuads.C.Add(FColor(0, 0, 0, 0)); }
}
