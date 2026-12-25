#include "PowerEffect.h"

#include "PowerCanvas.h"
#include "GameFramework/Character.h"

// What goes with the nanofibre lines (FiberLine.cpp): dust torn off the street, air dragged along by a body, and the light of a loaded web.

void APowerEffect::DrawFiber(FPowerCanvas& C)
{
	using namespace PowerArt;
	const FVector P = C.Origin;
	const float T = C.T;
	const FLinearColor Cool(.38f, .74f, 1.f);
	if (Target.IsValid()) { EndPoint = Target->GetComponentLocation(); }

	if (Mode == EPowerEffect::Pull)
	{
		// Two furrows of dust from the heels, for as long as they touch the ground.
		const FVector Back = (P - EndPoint).GetSafeNormal2D(), Side = Up ^ Back;
		if (T < .16f) { Direction = P - Back * float(FVector::Dist2D(P, EndPoint)); }
		const FVector Last(Direction.X, Direction.Y, P.Z);
		for (int32 I = 0; I < 18; ++I)
		{
			const float Born = .011f * I, U = (T - Born) / (.6f + .5f * Rnd(I));
			if (U <= 0.f || U >= 1.f) { continue; }
			const FVector At = FMath::Lerp(P, Last, Clamp01(Born / .16f)) + Side * ((I & 1 ? 17.f : -17.f) + 26.f * U * (Rnd(I * 3) - .5f));
			const float R = (13.f + 46.f * FMath::Pow(U, .6f)) * (.7f + .6f * Rnd(I + 5));
			C.Puff(At + Up * (R * .45f + 34.f * U) + Back * (55.f * U * Rnd(I + 9)), R, .05f + .9f * FMath::Pow(U, .6f), .34f * (1.f - Ease((U - .15f) / .85f)), .4f + .3f * Rnd(I + 7), (Rnd(I + 9) - .5f) * .7f, I & 1);
		}
		if (T < .2f) { C.Embers(P + Up * 4, 12, 420.f, T, Sun, -Back * .7f + Up * .5f, P.Z, 3, .35f); }
		return;
	}
	if (Mode == EPowerEffect::Dash && Source.IsValid())
	{
		// Thin air torn past him, close to the body.
		const FVector Body = Source->GetActorLocation(), V = Source->GetVelocity();
		const float Rush = Ease((float(V.Size()) - 900.f) / 1500.f);
		if (T > .5f) { Finish(.3f); }
		if (Rush > .02f)
		{
			const FVector Way = V.GetSafeNormal(), X = (Way ^ Up).GetSafeNormal(SMALL_NUMBER, FVector::RightVector), Y = X ^ Way;
			for (int32 I = 0; I < 22; ++I)
			{
				// Each streak slides back past him and starts again somewhere else round the body.
				const float Run = T * (5.5f + 3.f * Rnd(I)) + Rnd(I * 3);
				const int32 Lap = FMath::FloorToInt(Run);
				const float U = Run - Lap;
				const FVector Off = Plane(6.283f * Rnd(I * 7 + Lap * 31), X, Y) * (48.f + 105.f * Rnd(I * 5 + Lap * 17));
				const FVector At = Body + Off + Way * (150.f - 420.f * U);
				C.Thread(At, At - Way * (70.f + 130.f * Rnd(I + Lap)), .75f + .8f * Rnd(I + 2), Silk, .5f * Rush * FMath::Sin(PI * U), .9f);
			}
		}
		Glow(Body + Up * 20, Cool, 1.1f * Rush, 330.f);
		return;
	}
	if (Mode == EPowerEffect::Bind)
	{
		// The coils light him faintly each time he strains.
		if (!Target.IsValid()) { Finish(); }
		const float Close = 1.f - Ease((T - .3f) / .4f), Beat = FMath::Pow(.5f + .5f * FMath::Sin(T * 10.f), 3.f);
		Glow(EndPoint + Up * 30, Cool, 1.7f * Close * Ease(T / .1f) + .55f * Beat * Ease(T / .6f), 300.f);
		for (int32 I = 0; I < 12; ++I)
		{
			// Where each pin bites: a puff off the pavement.
			const float U = (T - .36f - .045f * (I / 2)) / (.7f + .4f * Rnd(I));
			if (U <= 0.f || U >= 1.f) { continue; }
			const FVector Way = Circle((I / 2) * 1.05f + .5f);
			const float R = (10.f + 30.f * FMath::Sqrt(U)) * (.8f + .5f * Rnd(I * 3));
			C.Puff(FVector(EndPoint.X, EndPoint.Y, P.Z) + Way * (160.f + 26.f * U) + Up * (R * .5f + 20.f * U), R, .05f + .9f * U, .3f * (1.f - Ease(U)), .5f, (Rnd(I + 9) - .5f) * .7f, I & 1);
		}
		return;
	}
	if (Mode == EPowerEffect::WebField)
	{
		// EndPoint carries the two moments that matter: X the break, Y the jerk.
		const float Snap = T - float(EndPoint.X), Haul = T - float(EndPoint.Y);
		const FVector Heart = Source.IsValid() ? Source->GetActorLocation() + Up * 25 : P + Up * 110;
		const float Hum = Ease(Haul / .9f) * (Snap < 0.f ? 1.f : 0.f);
		const float Shot = 1.f - Ease(T / .22f), Flash = Snap < 0.f ? 0.f : 1.f - Ease(Snap / .2f);
		Glow(Heart, Cool, 3.2f * Shot + (1.1f + .5f * FMath::Sin(T * 38.f)) * Hum + 7.f * Flash, 950.f);
		for (int32 Hand = 0; Hand < 2; ++Hand)
		{
			const FVector At = Socket(Hand ? TEXT("hand_l") : TEXT("hand_r"));
			C.Flare(At, 46.f, Cool, .8f * Shot + .4f * Hum * (.75f + .25f * FMath::Sin(T * 41.f + Hand)) + .9f * Flash);
			C.Flare(At, 15.f, FLinearColor(.8f, .94f, 1.f), .9f * Shot + .55f * Hum + Flash);
			C.Streak(At, 230.f, Cool, .55f * Shot + .7f * Flash);
		}
		if (Haul > 0.f && Haul < 1.5f)
		{
			// Dust is dragged in along the street towards him, low and fast, and left hanging.
			for (int32 I = 0; I < 26; ++I)
			{
				const float U = Haul / (.9f + .6f * Rnd(I * 3));
				if (U >= 1.f) { continue; }
				const float D = Scale * (.42f + .5f * Rnd(I + 3)) * (1.f - .45f * Ease(U * 1.5f)), R = (34.f + 74.f * FMath::Sqrt(U)) * (.7f + .6f * Rnd(I + 8));
				C.Puff(P + Circle(I * 2.4f) * D + Up * (R * .42f), R, .06f + .88f * FMath::Pow(U, .7f), .3f * FMath::Sin(PI * FMath::Pow(U, .5f)), .4f + .3f * Rnd(I), (Rnd(I + 9) - .5f) * .7f, I & 1);
			}
		}
		if (Flash > 0.f)
		{
			C.Flare(Heart, 330.f, Cool, .5f * Flash);
			C.Embers(Heart, 34, 1500.f, Snap, FLinearColor(.6f, .85f, 1.f), Up * .3f, P.Z, 11, .5f);
		}
	}
}
