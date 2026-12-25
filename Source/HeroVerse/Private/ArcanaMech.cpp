#include "ArcanaKit.h"
#include "PowerCanvas.h"
#include "HeroCinema.h"

#include "Components/DecalComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/Character.h"
#include "Materials/MaterialInstanceDynamic.h"

// The mech coming down: a streak from the sky, a crater, a ring of dust that opens on a kneeling machine, its eyes, its steam.

void APowerEffect::DrawArrival(FPowerCanvas& C)
{
	using namespace PowerArt;
	UArcanaKit& K = Tools();
	const float T = C.T, S = T - MechHit; // seconds since it hit the street
	const FVector P = C.Origin;
	const ACharacter* Machine = Cast<ACharacter>(Source.Get());
	USkeletalMeshComponent* Hull = Machine ? Machine->GetMesh() : nullptr;
	const FVector Body = Machine ? Machine->GetActorLocation() : P + Up * 360.f;

	// Its own paint, with the lamps on a dimmer; the original goes back on once it stands and is cold.
	if (Hull && K.Worn.IsEmpty() && K.Settled < 0.f)
	{
		for (int32 I = 0; I < Hull->GetNumMaterials(); ++I)
		{
			UMaterialInterface* Paint = Hull->GetMaterial(I);
			const bool bAlloy = Paint && Paint->GetName().Contains(TEXT("Vanguard"));
			K.Worn.Add(bAlloy ? Paint : nullptr);
			if (bAlloy) { Hull->SetMaterial(I, K.Dye(TEXT("M_ArHull"))); }
		}
		if (K.Worn.IsEmpty()) { K.Worn.Add(nullptr); }
	}
	const float Wake = T - (MechRise - .22f);
	const float Lamps = Wake <= 0.f ? 0.f : Wake < .05f ? 1.6f : Wake < .10f ? .1f : Wake < .13f ? 1.2f : Wake < .19f ? .25f : 1.f + 2.6f * FMath::Exp(-(Wake - .19f) * 3.f);
	for (UMaterialInstanceDynamic* Look : K.Looks)
	{
		Look->SetScalarParameterValue(TEXT("Power"), Lamps);
		Look->SetScalarParameterValue(TEXT("Heat"), S < 0.f ? .62f : (S < 3.f && K.Settled < 0.f) ? .80f * FMath::Exp(-S * 1.5f) : FMath::Exp(-S * .8f));
	}
	if (Hull && K.Settled < 0.f && S > 4.f)
	{
		K.Settled = T;
		for (int32 I = 0; I < K.Worn.Num(); ++I) { if (K.Worn[I]) { Hull->SetMaterial(I, K.Worn[I]); } }
	}

	// Coming down: a white-hot needle, the vapour it tears out of the air, and a cone where it breaks the sound barrier.
	const float Fall = Clamp01((T - (MechHit - MechFall)) / MechFall);
	// A new star straight overhead: the first thing the lens finds.
	if (S < 0.f && Fall <= 0.f)
	{
		const float Kindle = Ease((T - .10f) / .34f);
		C.Flare(Body, 260.f + 520.f * Kindle, FLinearColor(1.f, .80f, .56f), Kindle);
		C.Flare(Body, 130.f + 200.f * Kindle, FLinearColor::White, Kindle);
		C.Streak(Body, 2600.f * Kindle, FLinearColor(1.f, .84f, .62f), .8f * Kindle);
	}
	const FVector Sole = S < 0.f ? Body - Up * 330.f : P;
	if (Fall > 0.f && S < 1.6f)
	{
		const float Needle = S < 0.f ? 1.f : FMath::Exp(-S * 9.f);
		const FVector Top = P + Up * FMath::Min(double(MechSky), Body.Z - P.Z + 5200.);
		const FVector Root = S < 0.f ? Body + Up * 390.f : P + Up * 60.f; // from its back upwards: the machine stays dark in front of the light
		C.Strip(K.Cloth[UArcanaKit::Bolts], 24, 80.f, FLinearColor(1.f, .72f, .42f), .95f * Needle, [&](float U) { return FMath::Lerp(Root, Top, double(U * U)); }, .55f);
		const float Hang = S < 0.f ? Ease(Fall * 4.f) : 1.f - Ease(S / 1.6f);
		for (int32 J = 0; J < 3; ++J)
		{
			C.Strip(K.Cloth[UArcanaKit::Wisps], 34, 70.f + 40.f * J + 130.f * FMath::Max(0.f, S), FLinearColor(.95f, .96f, 1.f), .62f * Hang, [&](float U)
			{
				const FVector At = FMath::Lerp(Root, P + Up * MechSky, double(U));
				return At + Circle(J * 2.1f + U * 13.f) * (24.f + 70.f * FMath::Max(0.f, S) * (1.f + U));
			}, 0.f);
		}
		for (int32 J = 0; J < 1; ++J)
		{
			const float High = 3600.f, Since = T - (MechHit - MechFall * FMath::Pow(High / MechSky, 1.f / 1.15f));
			if (Since < 0.f || Since > .7f) { continue; }
			const float Wide = 220.f + 900.f * (1.f - FMath::Exp(-6.f * Since));
			C.Strip(K.Cloth[UArcanaKit::Wisps], 40, 130.f + 260.f * Since, FLinearColor::White, .42f * (1.f - Since / .7f), [&](float U) { return P + Circle(U * 2.f * PI) * Wide + Up * (High + 160.f * Since); }, 0.f);
		}
	}
	if (S < 0.f)
	{
		if (Fall > 0.f)
		{
			// Air pushed ahead of the soles, already burning, and the street lighting up under it.
			C.Flare(Sole, 210.f, FLinearColor(1.f, .60f, .28f), .34f);
			// The machine itself has to be seen: fire only licks up past its flanks, and long hot threads show the speed.
			for (int32 I = 0; I < 4; ++I) { C.Flame(Sole + Circle(I * 1.571f + .6f) * 190.f, Up, 300.f + 160.f * Rnd(I), T * 3.f, .30f, .10f, I); }
			for (int32 I = 0; I < 22; ++I)
			{
				const FVector From = Sole + Circle(I * 2.39996f) * (110.f + 130.f * Rnd(I)) + Up * (520.f * Rnd(I + 3));
				C.Thread(From, From + Up * (500.f + 1100.f * Rnd(I + 5 + FMath::FloorToInt(T * 24.f))), 5.f + 5.f * Rnd(I + 9), FLinearColor(1.f, .74f, .46f), .75f * Fall, .95f);
			}
			Glow(Sole - Up * 60.f, FLinearColor(1.f, .72f, .42f), 1.3f * Fall, 2600.f);
			for (int32 I = 0; I < 14; ++I)
			{
				const float U = Ease((Fall - .72f) / .28f);
				K.Roll(C, P + Circle(I * .449f) * (220.f + 380.f * U), 70.f + 60.f * U, .1f + .2f * U, .30f * U, .85f, I);
			}
		}
		return;
	}

	// The blow. Plates of asphalt tip up around it and stay.
	if (!bMarked)
	{
		bMarked = true;
		bShadows = true;
		UMaterialInstanceDynamic* Pit = K.Dye(TEXT("M_ArCrater"));
		if (Pit) { Pit->SetScalarParameterValue(TEXT("Seed"), 1.f + 7.f * Rnd(int32(P.X + P.Y))); }
		K.AddMark(Pit, P, 640.f, 46.f, 40.f * Rnd(int32(P.X)));
		UMaterialInterface* Stone = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/HeroVerse/Cinema/M_ArSlab.M_ArSlab"));
		for (const TCHAR* Name : { TEXT("SM_FxSlabA"), TEXT("SM_FxSlabB"), TEXT("SM_FxSlabC"), TEXT("SM_FxSlabD") }) { K.AddHerd(Name, Stone, true); }
		for (int32 I = 0; I < 25; ++I)
		{
			const bool bInner = I < 11;
			const float Way = bInner ? (I + .5f * (Rnd(I) - .5f)) * 2.f * PI / 11 : (I + .7f * (Rnd(I) - .5f)) * 2.f * PI / 14 + .2f;
			FArcanaPiece Piece;
			FVector At = P + Circle(Way) * (bInner ? 265.f + 40.f * Rnd(I + 3) : 420.f + 70.f * Rnd(I + 3)), Floor;
			if (!K.Ground(At, 80.f, 120.f, Floor)) { continue; }
			Piece.At = Floor;
			Piece.Kind = bInner ? I & 1 : 2 + (I & 1);
			Piece.Size = bInner ? .80f + .30f * Rnd(I + 5) : .75f + .45f * Rnd(I + 5);
			Piece.Turn = FRotator((bInner ? 17.f : 9.f) + 15.f * Rnd(I + 7), FMath::RadiansToDegrees(Way) + 26.f * (Rnd(I + 8) - .5f), 18.f * (Rnd(I + 9) - .5f));
			Piece.Start = bInner ? 0.f : .05f;
			K.Pieces.Add(Piece);
		}
		AHeroCinema::Impact(this, P + Up * 60.f, 1.f);
	}
	const float Gone = Ease((T - (Lifetime - 1.6f)) / 1.5f);
	if (S < .8f || Gone > 0.f)
	{
		for (TArray<FTransform>& List : K.Scratch) { List.Reset(); }
		for (const FArcanaPiece& Q : K.Pieces)
		{
			const float U = Clamp01((S - Q.Start) / .16f), Kick = 1.f + .55f * FMath::Sin(PI * Clamp01((S - Q.Start) / .34f));
			const FRotator Turn(Q.Turn.Pitch * U * Kick, Q.Turn.Yaw, Q.Turn.Roll * U);
			K.Scratch[Q.Kind].Add(FTransform(Turn, Q.At + Up * (-3.f + 11.f * U + 16.f * (Kick - 1.f) - 60.f * Gone), FVector(Q.Size)));
		}
		for (int32 I = 0; I < 4; ++I) { K.Place(K.Herds[I], K.Scratch[I]); }
	}
	if (UMaterialInstanceDynamic* Pit = K.Marks.IsEmpty() ? nullptr : Cast<UMaterialInstanceDynamic>(K.Marks[0]->GetDecalMaterial()))
	{
		Pit->SetScalarParameterValue(TEXT("Heat"), FMath::Exp(-S * .75f));
		Pit->SetScalarParameterValue(TEXT("Fade"), Ease(S / .05f) * (1.f - Gone));
	}
	if (S > 6.f)
	{
		if (Light) { Glow(P, FLinearColor::Black, 0.f, 10.f); }
		return;
	}

	const float Flash = FMath::Exp(-S * 11.f);
	C.Flare(P + Up * 70.f, 420.f, FLinearColor(1.f, .74f, .42f), Flash);
	C.Streak(P + Up * 90.f, 1300.f, FLinearColor(1.f, .80f, .55f), .9f * Flash);
	C.Embers(P + Up * 30.f, 120, 2600.f, S, FLinearColor(1.f, .70f, .36f), Up * .35f, P.Z + 3.f, 4, 1.5f);
	for (int32 I = 0; I < 70; ++I)
	{
		const float Air = .8f + .9f * Rnd(I + 3), U = S / Air;
		if (U >= 1.25f) { continue; }
		const FVector Way = Circle(I * 2.39996f);
		const float Peak = 90.f + 620.f * FMath::Square(Rnd(I + 5)), W = FMath::Min(U, 1.f);
		C.Rock(P + Way * (170.f + (260.f + 700.f * Rnd(I + 1)) * W) + Up * (4.f + 4.f * Peak * W * (1.f - W)), (I % 6 == 0 ? 20.f + 20.f * Rnd(I) : 3.f + 9.f * Rnd(I + 6)) * (1.f - Ease((U - 1.f) / .25f)), I, W * 8.f, .5f * FMath::Exp(-S * 4.f));
	}
	// The ring of dust runs outwards and leaves the middle clear. Whatever would hang between the lens and the machine thins out first.
	const FVector Heart = P + Up * 260.f, Sight = Heart - C.Eye;
	const float Range = Sight.Size(), Roll = 1.f - FMath::Exp(-2.5f * S);
	auto Clear = [&](const FVector& At, float R)
	{
		const float Along = float((At - C.Eye).Dot(Sight)) / FMath::Max(1.f, Range * Range);
		const float Off = FMath::PointDistToSegment(At, C.Eye, Heart);
		const float Veil = Along < 1.05f ? Ease((Off - 90.f) / (R + 260.f)) : 1.f;
		return FMath::Lerp(1.f, Veil, Ease(S / .30f)) * Ease((float(FVector::Dist(At, C.Eye)) - 160.f) / 300.f);
	};
	for (int32 I = 0; I < 54; ++I)
	{
		const bool bRim = I < 36;
		const float Last = bRim ? 2.6f + 1.4f * Rnd(I) : 1.1f + .6f * Rnd(I), V = Clamp01(S / Last);
		if (V >= 1.f) { continue; }
		const float R = bRim ? 95.f + 235.f * Roll : 80.f + 120.f * Roll;
		const FVector At = P + Circle(I * (bRim ? .17453f : .349f) + .2f * Rnd(I)) * (bRim ? (330.f + 1050.f * Roll) * (.80f + .32f * Rnd(I + 2)) : 210.f + 260.f * Roll);
		K.Roll(C, At, R, .06f + .74f * V, (bRim ? .62f : .38f) * Ease(S / .05f) * FMath::Pow(1.f - V, 1.4f) * Clear(At + Up * (R * .5f), R), .85f, I);
	}
	for (int32 I = 0; I < 18; ++I)
	{
		// Streaks of grit along the street, faster than the cloud.
		const float V = Clamp01(S / .75f), Way = I * .349f + .2f * Rnd(I + 7);
		if (V >= 1.f) { continue; }
		const float Head = 240.f + (900.f + 700.f * Rnd(I)) * (1.f - FMath::Exp(-4.f * S));
		C.Strip(K.Cloth[UArcanaKit::Wisps], 10, 34.f + 60.f * V, FLinearColor(.50f, .46f, .40f), .55f * (1.f - V), [&](float U) { return P + Circle(Way + .05f * FMath::Sin(U * 5.f)) * FMath::Lerp(Head, 230.f + 400.f * V, U) + Up * (20.f + 26.f * U); }, 0.f);
	}
	// Steam: first from the hot soles, then in jets from the back and shoulders until it is ready.
	if (Hull && S < 4.f)
	{
		static const FName Vents[] = { TEXT("mech_pack_l"), TEXT("mech_pack_r"), TEXT("clavicle_l"), TEXT("clavicle_r"), TEXT("calf_l"), TEXT("calf_r") };
		const FVector Ahead = Machine->GetActorForwardVector(), Aside = Machine->GetActorRightVector();
		for (int32 V = 0; V < 6; ++V)
		{
			const float Open = V < 2 ? .35f : V < 4 ? .62f : .15f, Shut = V < 2 ? 2.5f : V < 4 ? 1.9f : 1.2f;
			const FVector From = Hull->GetSocketLocation(Vents[V]);
			const FVector Out = (Aside * (V & 1 ? 1. : -1.) * (V < 2 ? .75 : 1.) - Ahead * (V < 2 ? .55 : .1) + Up * (V < 2 ? .62 : V < 4 ? .25 : -.1)).GetSafeNormal();
			for (int32 I = 0; I < 7; ++I)
			{
				const float Cycle = .62f, Run = (S - Open) / Cycle + I / 7.f, U = FMath::Frac(Run), Born = S - U * Cycle;
				if (Born < Open || Born > Shut) { continue; }
				K.Cloud(C, From + Out * (30.f + 330.f * (1.f - FMath::Square(1.f - U))) + Up * (70.f * U * U), 22.f + 112.f * U, .22f + .6f * U, .40f * Ease(U / .08f) * FMath::Square(1.f - U), 1.f, I * 2.1f + V, (I + V) & 1);
			}
		}
	}
	// The eyes.
	const FVector Eyes = Hull ? Hull->GetSocketLocation(TEXT("head")) + (Machine ? Machine->GetActorForwardVector() * 75.f : FVector::ZeroVector) - Up * 4.f : Heart;
	const float Stare = Wake > 0.f ? FMath::Min(1.5f, Lamps * .6f) * (1.f - Ease((Wake - .8f) / 1.4f)) : 0.f;
	C.Flare(Eyes, 80.f, FLinearColor(.45f, .85f, 1.f), .34f * Stare);
	C.Streak(Eyes, 420.f, FLinearColor(.40f, .80f, 1.f), .42f * Stare);
	if (Wake > 0.f) { Glow(Eyes + (Machine ? Machine->GetActorForwardVector() * 230.f : FVector::ZeroVector), FLinearColor(.45f, .82f, 1.f), .9f * Lamps * (1.f - Ease((S - 3.f) / 2.5f)), 700.f); }
	else { Glow(P + Up * 130.f, FLinearColor(1.f, .70f, .40f), 15.f * Flash + 2.4f * FMath::Exp(-S * 1.8f), 2000.f); }
}
