#include "PowerCanvas.h"
#include "GroundScar.h"
#include "HeroCinema.h"

#include "Components/PointLightComponent.h"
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
		const float Long = FVector::Dist(A, B);
		// Lightning strikes several times down one channel: each stroke is over in a few hundredths, and the path glows between them.
		static constexpr float Strokes[] = { 0.f, .075f, .15f, .27f }, Power[] = { 1.f, .6f, .9f, .5f };
		float K = 0.f;
		int32 Beat = 0;
		for (int32 I = 0; I < 4; ++I)
		{
			if (T >= Strokes[I]) { K = FMath::Max(K, Power[I] * FMath::Exp(-(T - Strokes[I]) / .06f)); Beat = I; }
		}
		const float After = .34f * (1.f - Ease((T - .2f) / .26f));
		const int32 Shape = FMath::Abs(int32(P.X * .13f + P.Y * .07f)) % 97;
		const FLinearColor Sheath(.20f, .42f, 1.f), Dim(.36f, .30f, 1.f);
		TArray<FVector> Main, Limb, Twig;
		FPowerCanvas::Fork(Main, A, B, .085f, Shape, 6, Beat);
		C.Arc(Main, 15.f, Sheath, FMath::Max(K, After));
		C.Curve(64, 110.f, Sheath, .2f * K, [&](float U) { return FMath::Lerp(A, B, U); });
		// Branches leave at an angle, thinner and dimmer each time, and most die in the air.
		const float Leader = Beat == 0 || Beat == 2 ? 1.f : .35f;
		for (int32 I = 0; I < 9; ++I)
		{
			const int32 Knot = 3 + FMath::FloorToInt(Rnd(Shape + I * 5 + Beat) * (Main.Num() - 10));
			const FVector Root = Main[Knot], Along = (Main[Knot + 4] - Root).GetSafeNormal();
			const FVector X = (Along ^ FVector(.3, .2, .93)).GetSafeNormal(SMALL_NUMBER, C.Right), Y = Along ^ X;
			const float Reach = FMath::Max(120.f, Long * (.16f + .36f * Rnd(I * 3 + Shape)));
			const FVector End = Root + (Along * .7f + Plane(2.f * PI * Rnd(I * 11 + Shape), X, Y) * (.6f + .6f * Rnd(I + Shape))).GetSafeNormal() * Reach;
			FPowerCanvas::Fork(Limb, Root, End, .11f, Shape + I * 3 + 7, 4, Beat);
			C.Arc(Limb, 7.5f, Sheath, FMath::Max(.9f * K * Leader, .6f * After), .75f);
			for (int32 J = 0; J < 2; ++J)
			{
				const int32 At = 4 + J * 5;
				FPowerCanvas::Fork(Twig, Limb[At], Limb[At] + (Limb[At + 2] - Limb[At]).GetSafeNormal() * (Reach * .25f) + Plane(6.f * Rnd(I + J * 7 + Beat), X, Y) * (Reach * .22f), .13f, Shape + I * 7 + J, 3, Beat);
				C.Arc(Twig, 4.2f, Dim, .7f * K * Leader, .9f);
			}
		}
		// It crawls over whatever it hit and jumps to the street, somewhere else every few frames.
		const int32 Crawl = FMath::FloorToInt(T / .05f);
		const float Loose2 = FMath::Max(K, .55f * (1.f - Ease(T / .42f)));
		for (int32 I = 0; I < 7; ++I)
		{
			if (Rnd(I * 5 + Crawl) < .3f) { continue; }
			const FVector Skin = B + Circle(6.28f * Rnd(I + Crawl * 3)) * 34.f + Up * (130.f * Rnd(I * 3 + Crawl) - 60.f);
			const FVector To = I < 4 ? B + Circle(I * 1.6f + 3.f * Rnd(Crawl + I)) * (80.f + 190.f * Rnd(I + Crawl * 7)) - Up * 92.f : B + Circle(6.28f * Rnd(I + Crawl * 3) + 1.4f) * 36.f + Up * (130.f * Rnd(I * 7 + Crawl) - 60.f);
			FPowerCanvas::Fork(Twig, Skin, To, .16f, I * 9 + 3, 4, Crawl);
			C.Arc(Twig, 4.2f, Sheath, .9f * Loose2, .35f);
			if (I < 4) { C.Flare(To, 26.f, Sheath, .6f * Loose2); }
		}
		C.Flare(A, 46.f, Sheath, .8f * K);
		C.Flare(B, 105.f, Sheath, .75f * K);
		C.Flare(B, 36.f, FLinearColor::White, K);
		C.Streak(B, 420.f, Sheath, .45f * K);
		// Molten metal, not magic dust.
		C.Embers(B, 46, 1050.f, T, FLinearColor(1.f, .74f, .42f), Up * .5f, B.Z - 95.f, 3, .9f);
		for (int32 I = 0; I < 4; ++I)
		{
			const float V = Clamp01(T / .8f);
			C.Puff(B + Circle(I * 1.6f) * (30.f + 40.f * V) + Up * (90.f * V + 18.f * I - 20.f), 50.f + 95.f * V, .08f + .7f * V, .5f * (1.f - Ease(V)), .25f, I * 2.f, I & 1);
		}
		if (!bMarked)
		{
			bMarked = true;
			AGroundScar::Leave(GetWorld(), B - Up * 60.f, 150.f, 7.f, FLinearColor(0.12f, 0.5f, 1.f));
			AHeroCinema::Impact(this, B, 0.45f);
		}
		Glow(FMath::Lerp(B, C.Eye, .08), FLinearColor(.58f, .74f, 1.f), 3.6f * K + .8f * Loose2, 1100.f);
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
			// A sheath of burning air in front, flames torn back along the path, then a rope of smoke that stays in the sky.
			for (int32 I = 0; I < 6; ++I)
			{
				const float Wide = .75f + .5f * Rnd(I + 4);
				C.Flame(At - Back * (46.f * Scale) + Plane(I * 1.047f + T * 3.f, Y, Z) * (26.f * Scale), Back + Plane(I * 1.047f, Y, Z) * .1f, (330.f + 260.f * Wide) * Scale, T * 2.6f, 1.f, .5f, I);
			}
			for (int32 I = 0; I < 5; ++I)
			{
				C.Blaze(At + Plane(I * 1.26f + T * 7.f, Y, Z) * (22.f * Scale), 74.f * Scale, .06f + .05f * FMath::Frac(T * 6.f + I * .2f), 1.f, .5f, .05f, I * 1.3f + T * 4.f, 0, I & 1);
			}
			const float Flown = FVector::Dist(At, EndPoint);
			for (int32 I = 1; I <= 22; ++I)
			{
				const float D = I * 85.f * Scale;
				if (D > Flown) { break; }
				const float V = I / 22.f;
				const int32 Knot = FMath::FloorToInt(Flown / (85.f * Scale)) - I; // smoke stays where it was left
				const FVector Left = EndPoint - Back * ((Knot + .5f) * 85.f * Scale);
				C.Blaze(Left + Plane(Knot * 2.4f, Y, Z) * (34.f * Scale * V), (62.f + 95.f * V) * Scale, .14f + .5f * V, .75f * FMath::Square(1.f - V), .8f * (1.f - .8f * V), .1f, Knot * 1.7f, 0, Knot & 1);
			}
			C.Embers(At, 26, 520.f * Scale, FMath::Fmod(T, 0.3f), FLinearColor(1.f, .55f, .2f), Back * 1.6f, P.Z, FMath::FloorToInt(T / 0.3f) * 5, 0.5f);
			C.Flare(At, 170.f * Scale, FLinearColor(1.f, .5f, .18f), 0.45f);
			// Where it is going to land.
			const float Warn = Ease(T / 0.15f);
			for (int32 J = 0; J < 2; ++J)
			{
				const float Ring = 330.f * Scale * (J ? 1.f - 0.8f * U : 1.f);
				C.Curve(48, 2.4f, Amber, 0.4f * Warn, [&](float V) { return P + Circle(V * 2.f * PI) * Ring + Up * 9.f; });
			}
			Glow(At - Back * 60.f, FLinearColor(1.f, .55f, .2f), 7.f * (.85f + .15f * FMath::Sin(T * 60.f)), 1300.f);
			return;
		}
		Core->SetVisibility(false);
		if (!bMarked)
		{
			bMarked = true;
			AGroundScar::Leave(GetWorld(), P, 330.f * Scale, 14.f, FLinearColor(1.f, 0.24f, 0.03f));
			AHeroCinema::Impact(this, P + Up * 60.f, 0.75f + 0.45f * Scale);
			Blast(GetWorld(), P, 260.f * Scale);
		}
		if (Light) { Light->SetIntensity(0.f); }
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
		const int32 Count = bCage ? 15 : 92;
		const float Shatter = 1.f - C.Fade;
		for (int32 I = 0; I < Count; ++I)
		{
			const float A = bCage ? I * 2.f * PI / Count : I * 2.39996f;
			const float D = bCage ? Reach * (0.8f + 0.3f * Rnd(I)) : Reach * (0.2f + 0.8f * FMath::Sqrt((I + 0.5f) / Count));
			const float Grow = Ease((T - (bCage ? 0.12f + 0.02f * I : D / 2100.f)) / 0.16f);
			if (Grow <= 0.f) { continue; }
			const FVector F = Circle(A), Side = Up ^ F;
			const FVector Base = P + F * D - Up * 5.f;
			const float High = (bCage ? 95.f + 105.f * Rnd(I + 4) : 34.f + 235.f * FMath::Pow(Rnd(I * 3), 2.2f) * (0.45f + 0.55f * D / Reach)) * Grow;
			const float Girth = (bCage ? 13.f : 7.f + High * .11f + 7.f * Rnd(I + 8)) * Grow;
			const FVector Tip = Base + Up * High + F * (bCage ? -Reach * 0.42f * Grow : High * (0.25f + 0.75f * Rnd(I + 2))) + Side * (High * .5f * (Rnd(I + 6) - .5f)) + Up * Shatter * -30.f;
			C.Crystal(Base, Tip, Girth, I);
			// Smaller crystals lean out of the same root.
			if (I % 2) { C.Crystal(Base, Base + (F * 0.7f + Side * 0.5f + Up) * High * 0.42f, Girth * 0.55f, I + 40); }
			if (I % 3 == 0) { C.Crystal(Base + Side * Girth, Base + Side * Girth + (F * 0.2f - Side * 0.8f + Up) * High * 0.33f, Girth * 0.45f, I + 90); }
			if (I % 7 == 0) { C.Glint(Tip, 11.f, Silk, 0.45f * FMath::Square(FMath::Max(0.f, FMath::Sin(T * 5.f + I * 2.f)))); }
			if (Shatter > 0.f) { C.Chip(Base + Up * High * 0.5f + (F + Up * 0.4f) * (Shatter * 140.f), 9.f, I + Shatter * 6.f, Ice, 0.8f, true); }
		}
		if (!bCage)
		{
			const float Wave = 1.f - FMath::Square(1.f - Clamp01(T / 0.36f));
			const float Cold = 1.f - Ease((T - 0.2f) / 0.5f);
			for (int32 J = 0; J < 3; ++J)
			{
				C.Flow(72, 30.f - 8.f * J, FLinearColor(.45f, .75f, 1.f), 0.32f * Cold, [&](float U)
				{
					return P + Circle(U * 2.f * PI) * (Reach * 1.08f * Wave - J * 32.f + 10.f * FMath::Sin(U * 63.f + J)) + Up * (14.f + 24.f * J);
				}, 0.f);
			}
			C.Flare(P + Up * 60.f, 300.f, FLinearColor(.5f, .8f, 1.f), .55f * (1.f - Ease(T / 0.2f)));
			if (!bMarked)
			{
				bMarked = true;
				AGroundScar::Leave(GetWorld(), P + Up * 20.f, Reach * 1.15f, 9.f, FLinearColor::Black, true);
				AHeroCinema::Impact(this, P + Up * 60.f, 0.8f);
			}
			C.Streak(P + Up * 60.f, 900.f, FLinearColor(.4f, .7f, 1.f), .5f * (1.f - Ease(T / 0.25f)));
			C.Embers(P + Up * 50.f, 46, 1500.f, T, FLinearColor(0.7f, 0.92f, 1.f), Up * 0.4f, P.Z + 3.f, 7, 1.f);
			for (int32 I = 0; I < 26; ++I)
			{
				// Freezing air is heavy: it pours outwards along the ground and lies there.
				const float V = Clamp01(T / (1.7f + 0.9f * Rnd(I)));
				const float R = 105.f + 190.f * V;
				C.Puff(P + Circle(I * 0.2417f * 3.f) * (Reach * (I < 16 ? 0.25f + 0.85f * Wave : .5f * Wave) * (0.8f + 0.3f * Rnd(I))) + Up * (R * .3f + 22.f * V), R, 0.32f + 0.6f * V, 0.34f * Ease(V / .08f) * (1.f - Ease((V - .1f) / .9f)), 1.f, (Rnd(I + 2) - .5f) * .6f, I & 1);
			}
			for (int32 I = 0; I < 40; ++I)
			{
				const float V = FMath::Frac(T * (0.3f + 0.3f * Rnd(I)) + Rnd(I * 7));
				C.Glint(P + Circle(I * 2.4f + V) * (Reach * Rnd(I + 3) * Wave) + Up * (V * 230.f), 7.f, Silk, 0.75f * FMath::Sin(PI * V));
			}
			Glow(P + Up * 150.f, FLinearColor(.5f, .78f, 1.f), 3.f * Cold + 0.35f, 1200.f);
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
