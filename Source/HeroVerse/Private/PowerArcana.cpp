#include "PowerCanvas.h"
#include "GroundScar.h"
#include "HeroCinema.h"

#include "Components/StaticMeshComponent.h"
#include "GameFramework/Character.h"

void APowerEffect::DrawArcana(FPowerCanvas& C)
{
	using namespace PowerArt;
	const float T = C.T;
	const FVector P = C.Origin;
	const FVector Body = Source.IsValid() ? Source->GetActorLocation() : P;

	if (Mode == EPowerEffect::Bolt)
	{
		if (Target.IsValid()) { EndPoint = Target->GetComponentLocation(); }
		const FVector A = Scale < 0.f ? Socket(TEXT("hand_r")) : P;
		const FVector B = EndPoint;
		const FVector Fwd = (B - A).GetSafeNormal();
		const FVector Y = (Up ^ Fwd).GetSafeNormal(SMALL_NUMBER, C.Right), Z = Fwd ^ Y;
		const float Long = FVector::Dist(A, B);
		// A new shape every 45 ms: lightning re-strikes, it doesn't slide.
		const int32 Beat = FMath::FloorToInt(T / 0.045f);
		const float K = (1.f - Ease((T - 0.2f) / 0.24f)) * (0.72f + 0.28f * Rnd(Beat));
		constexpr int32 Nodes = 15;
		auto Jag = [&](int32 Strand, float Amp)
		{
			return [&, Strand, Amp](float U)
			{
				auto Kink = [&](int32 I)
				{
					const float Hold = FMath::Sin(PI * FMath::Clamp(I / float(Nodes), 0.f, 1.f));
					return Plane(2.f * PI * Rnd(I * 3 + Strand * 41 + Beat * 17), Y, Z) * (Amp * Hold * (0.3f + 0.7f * Rnd(I + Strand * 7 + Beat * 5)));
				};
				const float X = U * Nodes;
				const int32 I = FMath::Min(Nodes - 1, FMath::FloorToInt(X));
				return FMath::Lerp(A, B, U) + FMath::Lerp(Kink(I), Kink(I + 1), X - I);
			};
		};
		const float Amp = FMath::Clamp(Long * 0.055f, 14.f, 85.f);
		C.Flow(60, 70.f, Azure, 0.7f * K, Jag(0, Amp), 0.f);
		C.Curve(60, 24.f, Azure, K, Jag(0, Amp));
		C.Curve(60, 11.f, Ice, K, Jag(0, Amp));
		C.Curve(60, 4.f, FLinearColor::White, K, Jag(0, Amp));
		C.Curve(60, 6.5f, Azure, 0.9f * K, Jag(1, Amp * 1.9f));
		C.Curve(60, 5.f, Ice, 0.75f * K, Jag(2, Amp * 2.6f));
		C.Curve(60, 3.6f, Azure, 0.7f * K, Jag(3, Amp * 3.4f));
		// Forks that die in the air.
		const auto Main = Jag(0, Amp);
		for (int32 I = 0; I < 11; ++I)
		{
			const FVector Root = Main((I + 1 + Rnd(I + Beat)) / 13.f);
			const FVector Reach = (Plane(2.f * PI * Rnd(I * 11 + Beat), Y, Z) + Fwd * 0.6f) * (Amp * (1.2f + 2.f * Rnd(I + Beat * 3)));
			const FVector Elbow = Root + Reach * 0.45f + Plane(6.f * Rnd(I + Beat * 9), Y, Z) * Amp * 0.5f;
			C.Thread(Root, Elbow, 6.f, Ice, 0.85f * K, 0.3f);
			C.Thread(Elbow, Root + Reach, 4.2f, Azure, 0.8f * K, 0.95f);
		}
		C.Flare(A, 85.f, Ice, K);
		C.Flare(B, 165.f, Azure, K);
		C.Flare(B, 95.f, FLinearColor::White, 0.8f * K);
		C.Streak(B, 620.f, Azure, K);
		C.Embers(B, 40, 900.f, T, FLinearColor(0.62f, 0.86f, 1.f), Up * 0.5f, B.Z - 95.f, Beat & 1, 0.6f);
		// Arcs that crawl to the ground around whoever was struck.
		for (int32 I = 0; I < 5; ++I)
		{
			const FVector Foot = B + Circle(I * 1.257f + Rnd(Beat + I)) * (90.f + 130.f * Rnd(I * 3 + Beat)) - Up * 92.f;
			const FVector Knee = (B + Foot) * 0.5f + Circle(6.f * Rnd(I + Beat * 7)) * 46.f;
			C.Thread(B, Knee, 5.f, Ice, 0.9f * K, 0.2f);
			C.Thread(Knee, Foot, 4.f, Azure, 0.85f * K, 0.6f);
			C.Flare(Foot, 34.f, Azure, 0.7f * K);
		}
		for (int32 I = 0; I < 3; ++I) { C.Blaze(B + Circle(I * 2.1f) * 34.f + Up * (40.f * T + 20.f * I), 85.f + 90.f * T, 0.3f + T, 0.f, 0.3f * (1.f - Ease(T / 0.46f)), 0.45f, I * 2.f, 1, I & 1); }
		if (!bMarked)
		{
			bMarked = true;
			AGroundScar::Leave(GetWorld(), B - Up * 60.f, 150.f, 7.f, FLinearColor(0.12f, 0.5f, 1.f));
			AHeroCinema::Impact(this, B, 0.45f);
		}
		Glow(B, Ice, 15.f * K, 900.f);
		return;
	}

	if (Mode == EPowerEffect::Meteor)
	{
		const FVector Path = EndPoint - P;
		const FVector Back = Path.GetSafeNormal();
		if (T < MeteorFall)
		{
			const float U = FMath::Pow(T / MeteorFall, 1.35f);
			const FVector At = FMath::Lerp(EndPoint, P, U);
			Core->SetVisibility(true);
			Core->SetWorldLocationAndRotation(At, FRotator(T * 900.f, T * 500.f, 0.f));
			Core->SetWorldScale3D(FVector(0.8f, 0.68f, 0.74f) * Scale);
			const FVector Y = (Back ^ C.Right).GetSafeNormal(), Z = Back ^ Y;
			const float Tail = FMath::Min(1500.f, FVector::Dist(At, EndPoint));
			C.Flow(26, 74.f * Scale, Amber, 0.8f, [&](float V) { return At + Back * (V * Tail); }, 0.86f);
			C.Flow(20, 40.f * Scale, Sun, 0.8f, [&](float V) { return At + Back * (V * Tail * 0.5f); }, 0.9f);
			// Fire torn off the rock, cooling into a rope of smoke behind it.
			for (int32 I = 0; I < 17; ++I)
			{
				const float V = (I + FMath::Frac(T * 9.f)) / 17.f;
				C.Blaze(At + Back * (V * V * Tail * 1.15f) + Plane(I * 2.4f, Y, Z) * (30.f * Scale * V), (88.f + 120.f * V) * Scale, 0.1f + 0.5f * V, 1.f - 0.8f * V, 0.85f * (1.f - V * 0.7f), 0.1f, I * 1.7f, 0, I & 1);
			}
			C.Embers(At, 22, 520.f * Scale, FMath::Fmod(T, 0.3f), Gold, Back * 1.6f, P.Z, FMath::FloorToInt(T / 0.3f) * 5, 0.5f);
			C.Flare(At, 230.f * Scale, Amber, 0.6f);
			C.Streak(At, 720.f * Scale, Sun, 0.35f * U);
			// Where it is going to land.
			const float Warn = Ease(T / 0.15f);
			for (int32 J = 0; J < 2; ++J)
			{
				const float Ring = 330.f * Scale * (J ? 1.f - 0.8f * U : 1.f);
				C.Curve(48, 4.f, Amber, 0.75f * Warn, [&](float V) { return P + Circle(V * 2.f * PI) * Ring + Up * 9.f; });
			}
			Glow(At, Amber, 11.f, 1300.f);
			return;
		}
		Core->SetVisibility(false);
		const float Q = T - MeteorFall;
		if (!bMarked)
		{
			bMarked = true;
			AGroundScar::Leave(GetWorld(), P, 330.f * Scale, 14.f, FLinearColor(1.f, 0.24f, 0.03f));
			AHeroCinema::Impact(this, P + Up * 60.f, 0.75f + 0.45f * Scale);
		}
		Burst(C, P, 250.f * Scale, Q, EBlastHue::Fire, true, FMath::RoundToInt(Scale * 40.f));
		// Flames that keep licking out of the crater after the ball has gone.
		for (int32 I = 0; I < 6; ++I)
		{
			const float V = FMath::Frac(Q * 1.6f + Rnd(I));
			C.Blaze(P + Circle(I * 2.4f) * (120.f * Scale * Rnd(I + 3)) + Up * (30.f + 130.f * V) * Scale, (55.f + 45.f * V) * Scale, 0.1f + 0.32f * V, 0.8f * Ease(Q / 0.4f), 0.4f * FMath::Sin(PI * V), 0.1f, I * 1.3f, 0, I & 1);
		}
		return;
	}

	if (Mode == EPowerEffect::Blades)
	{
		const float Birth = Ease(T / 0.35f);
		const float Fling = bEnding ? 1.f - Clamp01((Lifetime - Age) / FadeTime) : 0.f;
		const FLinearColor Edge = FMath::Lerp(AuraHue, FLinearColor::White, 0.35f);
		for (int32 I = 0; I < 7; ++I)
		{
			const float A = T * 5.2f + I * 2.f * PI / 7.f;
			const float Tilt = 0.32f * FMath::Sin(T * 1.7f + I);
			const float R = 168.f * Birth + 420.f * Fling;
			auto Orbit = [&](float Q) { return Body + Circle(Q) * R + Up * (22.f + 34.f * FMath::Sin(Q * 1.f + I * 0.4f) + 60.f * Tilt); };
			const FVector At = Orbit(A);
			const FVector Along = (Circle(A + HALF_PI) + Circle(A) * 0.22f + Up * Tilt).GetSafeNormal();
			const FVector Wide = (Circle(A) - Along * Circle(A).Dot(Along)).GetSafeNormal();
			const FVector Tip = At + Along * 78.f * Birth, Heel = At - Along * 34.f * Birth;
			const FVector Belly = At + Wide * 15.f, Spine = At - Wide * 5.f;
			C.Thread(Heel, Tip, 13.f, AuraHue, 0.55f, 0.9f);
			C.Thread(Heel, Tip, 4.6f, FLinearColor::White, 0.95f, 0.8f);
			for (const FVector& Mid : { Belly, Spine }) { C.Thread(Heel, Mid, 2.4f, Edge, 0.95f); C.Thread(Mid, Tip, 2.4f, Edge, 0.95f, 0.4f); }
			C.Glint(Tip, 24.f, Edge, 0.8f);
			// The arc each one has just cut.
			C.Flow(20, 25.f, AuraHue, 0.62f, [&](float U) { return Orbit(A - U * 0.82f) - Along * 20.f * (1.f - U); }, 0.95f);
			C.Curve(20, 2.6f, Edge, 0.8f, [&](float U) { return Orbit(A - U * 0.95f) + Wide * 12.f; }, 0.98f);
		}
		C.Curve(64, 1.8f, AuraHue, 0.32f * Birth, [&](float U) { return Body + Circle(U * 2.f * PI) * (150.f * Birth) - Up * 78.f; });
		Glow(Body + Up * 20.f, AuraHue, 1.6f * Birth, 420.f);
		return;
	}

	if (Mode == EPowerEffect::Aegis)
	{
		const float Birth = Ease(T / 0.28f);
		const float R = 178.f * Birth * (1.f + 0.05f * FMath::Sin(T * 3.f));
		const FVector Centre = Body + Up * 6.f;
		const float Warn = Lifetime - Age < 1.f ? 0.55f + 0.45f * FMath::Sin(Age * 26.f) : 1.f; // flickers before it drops
		Core->SetWorldLocationAndRotation(Centre, FRotator(0.f, T * 9.f, 0.f));
		Core->SetWorldScale3D(FVector(FMath::Max(0.01f, R / 50.f)));
		CoreLook->SetVectorParameterValue(TEXT("Hue"), FLinearColor(AuraHue.R, AuraHue.G, AuraHue.B, 0.85f * Warn * C.Fade));
		const FVector HitLocal = Core->GetComponentTransform().InverseTransformVectorNoScale(StruckDir);
		CoreLook->SetVectorParameterValue(TEXT("Hit"), FLinearColor(HitLocal.X, HitLocal.Y, HitLocal.Z, FMath::Min(StruckAge * 1.4f, 9.f)));
		if (StruckAge < 0.4f)
		{
			const FVector Spot = Centre + StruckDir * R;
			C.Flare(Spot, 120.f, AuraHue, 1.f - StruckAge / 0.4f);
			C.Embers(Spot, 16, 520.f, StruckAge, FMath::Lerp(AuraHue, FLinearColor::White, 0.4f), StruckDir, Body.Z - 92.f, 3, 0.5f);
		}
		// Where it meets the street.
		C.Flow(64, 26.f, AuraHue, 0.75f * Warn, [&](float U) { return Body - Up * 88.f + Circle(U * 2.f * PI) * R * 0.86f; }, 0.f);
		C.Flare(Centre, 330.f, AuraHue, 0.75f * (1.f - Ease(T / 0.3f)));
		Glow(Centre + Up * 40.f, AuraHue, 1.7f * Birth * Warn, 480.f);
		return;
	}

	if (Mode == EPowerEffect::Frost)
	{
		// Scale is the radius. The small version closes round one frozen enemy instead of spreading over the ground.
		const bool bCage = Scale < 200.f;
		const float Reach = Scale;
		const int32 Count = bCage ? 11 : 66;
		const float Shatter = 1.f - C.Fade;
		for (int32 I = 0; I < Count; ++I)
		{
			const float A = bCage ? I * 2.f * PI / Count : I * 2.39996f;
			const float D = bCage ? Reach * (0.8f + 0.3f * Rnd(I)) : Reach * (0.2f + 0.8f * FMath::Sqrt((I + 0.5f) / Count));
			const float Grow = Ease((T - (bCage ? 0.12f + 0.02f * I : D / 2100.f)) / 0.16f);
			if (Grow <= 0.f) { continue; }
			const FVector F = Circle(A), Side = Up ^ F;
			const FVector Base = P + F * D - Up * 5.f;
			const float High = (bCage ? 105.f + 85.f * Rnd(I + 4) : 60.f + 190.f * Rnd(I * 3) * (0.55f + 0.45f * D / Reach)) * Grow;
			const float Girth = (bCage ? 15.f : 20.f + 24.f * Rnd(I + 8)) * Grow;
			const FVector Tip = Base + Up * High + F * (bCage ? -Reach * 0.42f * Grow : High * (0.18f + 0.45f * Rnd(I + 2))) + Up * Shatter * -30.f;
			C.Crystal(Base, Tip, Girth, I);
			// Smaller crystals lean out of the same root.
			if (I % 2) { C.Crystal(Base, Base + (F * 0.7f + Side * 0.5f + Up) * High * 0.42f, Girth * 0.55f, I + 40); }
			if (I % 3 == 0) { C.Crystal(Base + Side * Girth, Base + Side * Girth + (F * 0.2f - Side * 0.8f + Up) * High * 0.33f, Girth * 0.45f, I + 90); }
			if (I % 4 == 0) { C.Glint(Tip, 20.f, Ice, 0.6f * (0.6f + 0.4f * FMath::Sin(T * 9.f + I))); }
			if (Shatter > 0.f) { C.Chip(Base + Up * High * 0.5f + (F + Up * 0.4f) * (Shatter * 140.f), 9.f, I + Shatter * 6.f, Ice, 0.8f, true); }
		}
		if (!bCage)
		{
			const float Wave = 1.f - FMath::Square(1.f - Clamp01(T / 0.36f));
			const float Cold = 1.f - Ease((T - 0.2f) / 0.5f);
			for (int32 J = 0; J < 3; ++J)
			{
				C.Flow(72, 34.f - 9.f * J, J == 1 ? Ice : Azure, 0.85f * Cold, [&](float U)
				{
					return P + Circle(U * 2.f * PI) * (Reach * 1.08f * Wave - J * 32.f + 10.f * FMath::Sin(U * 63.f + J)) + Up * (14.f + 24.f * J);
				}, 0.f);
			}
			C.Flare(P + Up * 60.f, 420.f, Ice, 1.f - Ease(T / 0.26f));
			if (!bMarked)
			{
				bMarked = true;
				AGroundScar::Leave(GetWorld(), P + Up * 20.f, Reach * 1.15f, 9.f, FLinearColor::Black, true);
				AHeroCinema::Impact(this, P + Up * 60.f, 0.8f);
			}
			C.Streak(P + Up * 60.f, 1300.f, Azure, 1.f - Ease(T / 0.35f));
			C.Embers(P + Up * 50.f, 46, 1500.f, T, FLinearColor(0.7f, 0.92f, 1.f), Up * 0.4f, P.Z + 3.f, 7, 1.f);
			for (int32 I = 0; I < 16; ++I)
			{
				// Freezing air rolling outwards along the ground.
				const float V = Clamp01(T / (1.3f + 0.7f * Rnd(I)));
				C.Blaze(P + Circle(I * 0.3927f) * (Reach * (0.3f + 0.85f * Wave) * (0.8f + 0.3f * Rnd(I))) + Up * (40.f + 60.f * V), 130.f + 170.f * V, 0.35f + 0.6f * V, 0.f, 0.5f * (1.f - Ease(V)), 1.f, I * 1.9f, 4, I & 1);
			}
			for (int32 I = 0; I < 6; ++I)
			{
				const float V = Clamp01(T / 1.9f);
				C.Fog(P + Circle(I * 2.4f) * (Reach * (0.25f + 0.75f * Rnd(I)) * Wave) + Up * (24.f + 52.f * V), 110.f + 90.f * V, FLinearColor(0.32f, 0.5f, 0.62f), 0.32f * (1.f - V), I, 0.5f);
			}
			for (int32 I = 0; I < 40; ++I)
			{
				const float V = FMath::Frac(T * (0.3f + 0.3f * Rnd(I)) + Rnd(I * 7));
				C.Glint(P + Circle(I * 2.4f + V) * (Reach * Rnd(I + 3) * Wave) + Up * (V * 230.f), 7.f, Silk, 0.75f * FMath::Sin(PI * V));
			}
			Glow(P + Up * 120.f, Ice, 5.f * Cold + 0.9f, 1200.f);
		}
		return;
	}

	// SuitUp: scan rings run up the body while plates fly in and lock on.
	const float K = 1.f - Ease((T - 0.55f) / 0.4f);
	const FVector Feet = Body - Up * 92.f;
	for (int32 J = 0; J < 4; ++J)
	{
		const float U = Clamp01((T - 0.09f * J) / 0.52f);
		if (U <= 0.f || U >= 1.f) { continue; }
		const float R = 58.f + 22.f * FMath::Sin(PI * U) + 8.f * J;
		C.Flow(40, 15.f, AuraHue, 0.9f * K, [&](float V) { return Feet + Up * (U * 200.f) + Circle(V * 2.f * PI) * R; }, 0.f);
		C.Curve(40, 2.8f, FLinearColor::White, 0.9f * K, [&](float V) { return Feet + Up * (U * 200.f) + Circle(V * 2.f * PI) * R; });
	}
	for (int32 I = 0; I < 44; ++I)
	{
		const float U = Clamp01((T - 0.3f * Rnd(I)) / 0.36f);
		if (U <= 0.f || U >= 1.f) { continue; }
		const FVector F = Circle(I * 2.4f + 1.6f * (1.f - U));
		const FVector At = Feet + Up * (18.f + 172.f * Rnd(I + 7)) + F * FMath::Lerp(240.f, 30.f, Ease(U));
		C.Chip(At, 7.f + 11.f * Rnd(I), I + U * 5.f, AuraHue, 0.85f, true);
		C.Thread(At, At + F * (46.f * (1.f - U) + 8.f), 2.f, AuraHue, 0.8f, 0.95f);
	}
	for (int32 I = 0; I < 14; ++I)
	{
		const FVector Root = Feet + Circle(I * 0.4488f) * 66.f;
		C.Thread(Root, Root + Up * (240.f * Ease(T / 0.3f)), 3.f, AuraHue, 0.5f * K, 0.96f);
	}
	const float Lock = FMath::Exp(-FMath::Square((T - 0.56f) * 9.f));
	C.Flare(Body, 260.f, AuraHue, 0.95f * Lock);
	C.Flare(Body + Up * 10.f, 120.f, FLinearColor::White, 0.55f * Lock);
	Glow(Body + Up * 30.f, AuraHue, 3.f * FMath::Max(Lock, 0.5f * K), 480.f);
}
