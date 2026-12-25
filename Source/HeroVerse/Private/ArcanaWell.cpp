#include "ArcanaKit.h"
#include "PowerCanvas.h"
#include "GroundScar.h"
#include "HeroCinema.h"

#include "Components/DecalComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Materials/MaterialInstanceDynamic.h"

// The gravity well: a small black hole over the street, and what happens when it lets go.

namespace
{
	/** A sheet of paper, bent a little, always showing one of its sides. */
	void Sheet(const FPowerCanvas& C, const FVector& At, float Size, float Turn, int32 Seed)
	{
		const FQuat Spin(FVector(PowerArt::Rnd(Seed) - .5f, PowerArt::Rnd(Seed + 1) - .5f, .3f).GetSafeNormal(), Turn);
		const FVector X = Spin.GetAxisX() * Size, Y = Spin.GetAxisY() * (Size * .7f), Z = Spin.GetAxisZ() * (Size * .22f);
		const FVector Behind = At + (At - C.Eye).GetSafeNormal() * 100.f;
		const FColor Tone = FPowerCanvas::Color(FLinearColor(.56f, .54f, .49f) * (.8f + .3f * PowerArt::Rnd(Seed + 2)), 0.f);
		C.Face(At - X - Y, At + X - Y + Z, At + X + Y, Tone, .2f, .5f, .8f, Behind);
		C.Face(At - X - Y, At + X + Y, At - X + Y - Z, Tone, .2f, .8f, .5f, Behind);
	}
}

FVector APowerEffect::WellAxis(const FPowerCanvas& C)
{
	// Chosen once, when it opens: tilted a little towards the camera and to one side, so the disc is seen as a thin ellipse.
	if (Direction.Z < 10.)
	{
		const FVector To = (C.Eye - C.Origin).GetSafeNormal2D();
		Direction = (PowerArt::Up + To * .13 + C.Right * .24).GetSafeNormal() * 100.;
	}
	return Direction.GetSafeNormal();
}

void APowerEffect::DrawWell(FPowerCanvas& C)
{
	using namespace PowerArt;
	UArcanaKit& K = Tools();
	const float T = C.T;
	const FVector P = C.Origin, Axis = WellAxis(C);
	FVector X = (Axis ^ C.Right).GetSafeNormal(), Y = Axis ^ X;
	if (K.Parts.IsEmpty())
	{
		K.AddPart(TEXT("SM_FxShell"), K.Dye(TEXT("M_ArWell")));
		FVector Floor = P - Up * 170.f;
		K.Ground(P, 0.f, 900.f, Floor);
		K.Spots.Add(Floor);
		K.AddMark(K.Dye(TEXT("M_ArShade")), Floor, 820.f, 160.f);
	}
	const FVector Floor = K.Spots[0];
	// It opens with a jolt, breathes, and in the last quarter of a second falls in on itself.
	const float Birth = Ease(T / .34f), Left = Clamp01((Lifetime - Age) / .26f), Shut = FMath::Pow(Left, .7f);
	const float Rs = 38.f * Birth * (1.f + .35f * FMath::Exp(-T * 6.f) * FMath::Sin(T * 21.f) + .02f * FMath::Sin(T * 3.1f)) * Shut;
	constexpr float Shell = 12.f;
	K.Parts[0]->SetWorldTransform(FTransform(FQuat::Identity, P, FVector(FMath::Max(.001f, Rs * Shell / 50.f))));
	if (UMaterialInstanceDynamic* Look = K.Looks[0])
	{
		Look->SetVectorParameterValue(TEXT("Hole"), FLinearColor(P.X, P.Y, P.Z, FMath::Max(.05f, Rs)));
		const FVector Tilt = Axis.RotateAngleAxis(3.f * FMath::Sin(T * .9f), C.Right);
		Look->SetVectorParameterValue(TEXT("Disc"), FLinearColor(Tilt.X, Tilt.Y, Tilt.Z, 2.2f + 4.4f * Ease((T - .1f) / .6f)));
		Look->SetScalarParameterValue(TEXT("Clock"), T * (1.f + .5f * (1.f - Shut)));
		Look->SetScalarParameterValue(TEXT("Bright"), (.40f + 1.3f * FMath::Exp(-T * 5.f) + 2.6f * (1.f - Shut)) * Birth);
		Look->SetScalarParameterValue(TEXT("Shell"), Shell);
	}
	const float Pull = Birth * Ease(Left * 1.5f);
	if (UMaterialInstanceDynamic* Shade = K.Looks[1]) { Shade->SetScalarParameterValue(TEXT("Strength"), .85f * Pull); }
	// The street gives up its light.
	K.Mood(1.f - .24f * Pull);

	// Everything loose spirals in: along the ground at first, then up into the plane of the disc, faster and faster, drawn thin at the end.
	const float Hole = FMath::Max(8.f, Rs * 2.4f);
	auto Fall = [&](int32 I, float U)
	{
		const float From = 420.f + 330.f * Rnd(I * 3), D = FMath::Lerp(From, Hole, FMath::Pow(U, 1.7f));
		const float A = I * 2.39996f + 1.2f * Rnd(I) + 2.2f * U + 5.f * U * U * U * U;
		const float In = Ease(U * 1.35f - .15f);
		const FVector Low = Floor + Circle(A) * D + Up * (10.f + 150.f * U * Rnd(I + 8));
		const FVector High = P + Plane(A, X, Y) * D + Axis * (14.f * (Rnd(I + 5) - .5f));
		return FMath::Lerp(Low, High, double(In));
	};
	for (int32 I = 0; I < 54; ++I)
	{
		const float Pace = .42f + .4f * Rnd(I + 2), Run = T * Pace + Rnd(I * 7), U = FMath::Frac(Run);
		const int32 Id = I + 54 * FMath::FloorToInt(Run);
		if (Run - T * Pace < 1.f && U > T * Pace + .4f) { continue; } // nothing starts half way in
		const FVector At = Fall(Id, U);
		const float In = Ease(U / .08f) * Pull, Thin = 1.f - .8f * Ease((U - .75f) / .25f);
		if (I % 5 == 0) { Sheet(C, At + Up * (24.f * FMath::Sin(T * 5.f + I)), 13.f * In * Thin, T * (3.f + 4.f * Rnd(I)) + I, I); }
		else { C.Rock(At, (I % 7 == 1 ? 13.f + 9.f * Rnd(I) : 2.f + 6.f * FMath::Square(Rnd(I + 6))) * In * Thin, I, T * (4.f + 5.f * U), .7f * Ease((U - .8f) / .2f)); }
		if (U > .72f) { C.Thread(At, Fall(Id, U - .035f), 1.3f, FLinearColor(1.f, .74f, .42f), .8f * Ease((U - .72f) / .2f) * Pull, .9f); }
	}
	// Dust drawn off the asphalt in long arms.
	for (int32 I = 0; I < 11; ++I)
	{
		const float Turn = I * .5712f * 2.f - T * -1.5f;
		C.Strip(K.Cloth[UArcanaKit::Wisps], 30, 13.f, FLinearColor(.30f, .27f, .23f), .055f * Pull, [&](float V)
		{
			const float D = Hole * 1.1f + (610.f + 120.f * Rnd(I)) * FMath::Pow(V, 1.6f), A = Turn - 3.1f * (1.f - FMath::Square(1.f - V)) + .1f * FMath::Sin(V * 9.f + I + T * 2.f);
			const FVector Low = Floor + Circle(A) * D + Up * (16.f + 60.f * (1.f - V)), High = P + Plane(A, X, Y) * D;
			return FMath::Lerp(High, Low, double(Ease(V * 1.7f - .2f)));
		}, -4.2f);
	}
	for (int32 I = 0; I < 10; ++I)
	{
		const float U = FMath::Frac(T * .55f + Rnd(I)), D = FMath::Lerp(560.f, 120.f, U);
		K.Roll(C, Floor + Circle(I * .628f + 1.9f * U + T * .6f) * D, 74.f - 34.f * U, .20f + .5f * U, .30f * FMath::Sin(PI * U) * Pull, .85f, I);
	}
	Glow(P + (C.Eye - P).GetSafeNormal() * 60.f - Up * 20.f, FLinearColor(1.f, .74f, .46f), (3.f + 6.f * (1.f - Shut) + 4.f * FMath::Exp(-T * 6.f)) * Birth, 820.f);
}

void APowerEffect::DrawRupture(FPowerCanvas& C)
{
	using namespace PowerArt;
	UArcanaKit& K = Tools();
	const float T = C.T;
	const FVector P = C.Origin, Axis = WellAxis(C);
	const FLinearColor Hot(1.f, .86f, .64f), Warm(1.f, .62f, .30f);
	if (!bMarked)
	{
		bMarked = true;
		bShadows = true;
		FVector Floor = P - Up * 170.f;
		K.Ground(P, 0.f, 900.f, Floor);
		K.Spots.Add(Floor);
		AHeroCinema::Impact(this, P, .42f);
		AGroundScar::Leave(GetWorld(), Floor + Up * 20.f, 330.f, 11.f, FLinearColor(1.f, .55f, .22f));
	}
	const FVector Floor = K.Spots[0];
	// Everything it swallowed comes back at once: a point, a blade of light along the old disc, then the shell of air.
	const float Point = FMath::Exp(-T * 15.f);
	C.Flare(P, 260.f, Hot, Point);
	C.Flare(P, 95.f, FLinearColor::White, FMath::Min(1.f, 2.f * Point));
	C.Streak(P, 950.f, Hot, Point);
	const float Out = 1.f - FMath::Exp(-4.6f * T);
	K.Ring(C, P, Axis, 700.f * Out * .82f, 700.f * Out, Clamp01(T / .30f), Warm, .40f);
	K.Ring(C, P, Axis, 330.f * Out * .6f, 330.f * Out, Clamp01(T / .22f), Hot, .9f);
	for (int32 I = 0; I < 26; ++I)
	{
		// Jets along the axis, short and thin.
		const FVector Way = (Axis * (I & 1 ? 1. : -1.) + Circle(I * 2.4f) * (.05 + .16 * Rnd(I))).GetSafeNormal();
		const float Head = (420.f + 420.f * Rnd(I + 3)) * (1.f - FMath::Exp(-7.f * T));
		C.Thread(P + Way * Head, P + Way * (Head * (.35f + .6f * Clamp01(T * 3.f))), 2.f, Hot, FMath::Exp(-T * 6.5f), .8f);
	}
	C.Embers(P, 110, 2900.f, T, Hot, Up * .12f, Floor.Z + 2.f, 2, 1.2f);
	for (int32 I = 0; I < 46; ++I)
	{
		const float Last = .7f + .9f * Rnd(I + 4), U = T / Last;
		if (U >= 1.f) { continue; }
		const FVector Way = (Circle(I * 2.39996f) + Up * (.15f + .7f * Rnd(I))).GetSafeNormal();
		const float Go = (380.f + 620.f * Rnd(I + 7)) * (1.f - FMath::Exp(-2.4f * T)) / .9f;
		FVector At = P + Way * Go - Up * (430.f * T * T);
		if (At.Z < Floor.Z + 5.f) { At.Z = Floor.Z + 5.f + .15f * (Floor.Z - At.Z) * (1.f - U); }
		const float Shrink = 1.f - Ease((U - .85f) / .15f);
		if (I % 5 == 0) { Sheet(C, P + Way * (Go * .7f) + Circle(T * 4.f + I) * 30.f - Up * (90.f * T), 13.f * Shrink, T * 9.f + I, I); }
		else { C.Rock(At, (I % 6 == 1 ? 15.f + 10.f * Rnd(I) : 3.f + 7.f * Rnd(I + 6)) * Shrink, I, T * 9.f, .4f * FMath::Exp(-T * 5.f)); }
	}
	// The street answers a beat later: a ring of dust running out along the ground, and a thinner cloud in the middle.
	const float V = Clamp01(T / 1.6f), Roll = 1.f - FMath::Exp(-3.1f * T);
	for (int32 I = 0; I < 30; ++I)
	{
		const bool bRim = I < 22;
		const FVector At = Floor + Circle(I * (bRim ? .2856f : .7854f) + .3f * Rnd(I)) * ((bRim ? 210.f + 760.f * Roll : 60.f + 200.f * Roll) * (.8f + .35f * Rnd(I + 1)));
		const float R = (bRim ? 70.f : 90.f) + 150.f * Roll, Clear = Ease((float(FVector::Dist(At, C.Eye)) - 200.f) / 320.f);
		K.Roll(C, At, R, .08f + .7f * V, (bRim ? .52f : .34f) * Clear * Ease(T / .06f) * FMath::Square(1.f - V), bRim ? .85f : .6f, I);
	}
	if (T < .05f) { K.Mood(.7f); }
	Glow(P, FMath::Lerp(Warm, Hot, Point), 24.f * FMath::Exp(-T * 7.f) + 2.f * FMath::Exp(-T * 2.5f), 1700.f);
}
