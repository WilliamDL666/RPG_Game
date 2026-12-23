#include "PowerCanvas.h"

#include "Components/StaticMeshComponent.h"
#include "GameFramework/Character.h"

namespace
{
	/** Edges of an icosphere (one subdivision): the panel lines of the Aegis dome. */
	const TArray<TPair<FVector, FVector>>& DomeEdges()
	{
		static TArray<TPair<FVector, FVector>> Edges;
		if (Edges.Num()) { return Edges; }
		const float G = 1.618034f;
		const FVector V[12] = { {-1,G,0},{1,G,0},{-1,-G,0},{1,-G,0},{0,-1,G},{0,1,G},{0,-1,-G},{0,1,-G},{G,0,-1},{G,0,1},{-G,0,-1},{-G,0,1} };
		const int32 F[20][3] = { {0,11,5},{0,5,1},{0,1,7},{0,7,10},{0,10,11},{1,5,9},{5,11,4},{11,10,2},{10,7,6},{7,1,8},
			{3,9,4},{3,4,2},{3,2,6},{3,6,8},{3,8,9},{4,9,5},{2,4,11},{6,2,10},{8,6,7},{9,8,1} };
		auto Add = [&](const FVector& A, const FVector& B)
		{
			for (const auto& E : Edges)
			{
				if ((E.Key.Equals(A, 0.001) && E.Value.Equals(B, 0.001)) || (E.Key.Equals(B, 0.001) && E.Value.Equals(A, 0.001))) { return; }
			}
			Edges.Emplace(A, B);
		};
		for (const auto& T : F)
		{
			const FVector A = V[T[0]].GetSafeNormal(), B = V[T[1]].GetSafeNormal(), C = V[T[2]].GetSafeNormal();
			const FVector AB = (A + B).GetSafeNormal(), BC = (B + C).GetSafeNormal(), CA = (C + A).GetSafeNormal();
			Add(A, AB); Add(AB, B); Add(B, BC); Add(BC, C); Add(C, CA); Add(CA, A);
			Add(AB, BC); Add(BC, CA); Add(CA, AB);
		}
		return Edges;
	}
}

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
		C.Flow(60, 34.f, Azure, 0.75f * K, Jag(0, Amp), 0.f);
		C.Curve(60, 10.f, Ice, K, Jag(0, Amp));
		C.Curve(60, 4.f, FLinearColor::White, K, Jag(0, Amp));
		C.Curve(60, 3.4f, Azure, 0.9f * K, Jag(1, Amp * 1.9f));
		C.Curve(60, 2.8f, Ice, 0.75f * K, Jag(2, Amp * 2.6f));
		// Forks that die in the air.
		const auto Main = Jag(0, Amp);
		for (int32 I = 0; I < 7; ++I)
		{
			const FVector Root = Main((I + 1 + Rnd(I + Beat)) / 9.f);
			const FVector Reach = (Plane(2.f * PI * Rnd(I * 11 + Beat), Y, Z) + Fwd * 0.6f) * (Amp * (1.2f + 2.f * Rnd(I + Beat * 3)));
			const FVector Elbow = Root + Reach * 0.45f + Plane(6.f * Rnd(I + Beat * 9), Y, Z) * Amp * 0.5f;
			C.Thread(Root, Elbow, 3.2f, Ice, 0.85f * K, 0.3f);
			C.Thread(Elbow, Root + Reach, 2.2f, Azure, 0.8f * K, 0.95f);
		}
		C.Flare(A, 85.f, Ice, K);
		C.Flare(B, 165.f, Azure, K);
		C.Flare(B, 95.f, FLinearColor::White, 0.8f * K);
		C.Scatter(B, T / 0.44f, 260.f, 34, Ice);
		Glow(B, Ice, 5.f * K, 620.f);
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
			C.Flow(26, 105.f * Scale, Amber, 0.95f, [&](float V) { return At + Back * (V * Tail); }, 0.86f);
			C.Flow(20, 56.f * Scale, Sun, 0.95f, [&](float V) { return At + Back * (V * Tail * 0.6f); }, 0.9f);
			for (int32 I = 0; I < 7; ++I)
			{
				C.Curve(22, 4.5f * Scale, I % 2 ? Gold : Amber, 0.85f, [&](float V)
				{
					return At + Back * (V * Tail * (0.5f + 0.4f * Rnd(I))) + Plane(I * 0.9f + V * 9.f - T * 20.f, Y, Z) * (46.f * Scale * (0.6f + V));
				}, 0.95f);
			}
			for (int32 I = 0; I < 12; ++I)
			{
				const float V = (I + 0.5f) / 12.f;
				C.Fog(At + Back * (V * Tail * 1.1f) + Plane(I * 2.4f, Y, Z) * 34.f * Scale, (45.f + 95.f * V) * Scale, Dust, 0.5f * (1.f - V), I * 1.3f);
			}
			C.Flare(At, 210.f * Scale, Amber, 0.95f);
			C.Flare(At - Back * 30.f, 120.f * Scale, Sun, 0.95f);
			// Where it is going to land.
			const float Warn = Ease(T / 0.15f);
			for (int32 J = 0; J < 2; ++J)
			{
				const float Ring = 330.f * Scale * (J ? 1.f - 0.8f * U : 1.f);
				C.Curve(48, 4.f, Amber, 0.75f * Warn, [&](float V) { return P + Circle(V * 2.f * PI) * Ring + Up * 9.f; });
			}
			Glow(At, Amber, 5.f, 900.f);
			return;
		}
		Core->SetVisibility(false);
		const float Q = T - MeteorFall;
		const float Flash = 1.f - Ease(Q / 0.24f), Fire = 1.f - Ease(Q / 0.62f);
		const float R = 330.f * Scale;
		const float Wave = 1.f - FMath::Square(1.f - Clamp01(Q / 0.4f));
		C.Flare(P + Up * 60.f, R * 1.5f, Sun, Flash);
		C.Flare(P + Up * 90.f, R * (0.8f + 0.7f * Wave), Amber, Fire);
		for (int32 J = 0; J < 2; ++J)
		{
			C.Flow(64, 30.f - 12.f * J, J ? Sun : Amber, Fire, [&](float V)
			{
				return P + Circle(V * 2.f * PI) * (R * (1.15f - 0.12f * J) * Wave + 9.f * FMath::Sin(V * 57.f)) + Up * (12.f + 22.f * J);
			}, 0.f);
		}
		for (int32 I = 0; I < 13; ++I)
		{
			const float A = 2.f * PI * I / 13.f + Rnd(I) * 0.3f;
			const FVector F = Circle(A), Side = Up ^ F;
			// Molten cracks that cool, and fire licking up out of the crater.
			C.Curve(9, 5.f, Amber, 1.f - Ease((Q - 0.35f) / 0.75f), [&](float V)
			{
				return P + Up * 7.f + F * (R * 0.95f * V * Wave) + Side * (14.f * FMath::Sin(V * 17.f + I));
			}, 0.9f);
			C.Flow(12, 34.f * Scale, I % 3 ? Amber : Sun, 0.9f * Fire, [&](float V)
			{
				return P + F * (R * (0.18f + 0.22f * V) * (0.4f + Wave)) + Up * (V * (170.f + 230.f * Rnd(I + 5)) * Scale * Wave) + Side * (22.f * FMath::Sin(V * 6.f + T * 13.f + I));
			}, 0.95f);
			const float V = Clamp01(Q / 1.05f);
			C.Fog(P + F * (R * (0.35f + 0.5f * V) * (0.6f + 0.5f * Rnd(I))) + Up * (30.f + V * (120.f + 150.f * Rnd(I + 9))), (70.f + 150.f * V) * Scale, Dust, 0.62f * (1.f - V), I, 0.8f);
		}
		for (int32 I = 1; I < 46; ++I)
		{
			const float U = Clamp01(Q / (0.55f + 0.5f * Rnd(I)));
			if (U >= 1.f) { continue; }
			const FVector E = P + Circle(2.4f * I) * (R * (0.2f + 0.95f * Rnd(I * 5)) * U) + Up * (U * (1.f - U) * (380.f + 900.f * Rnd(I + 3)) * Scale);
			if (I % 2) { C.Chip(E, (5.f + 13.f * Rnd(I)) * Scale, I + U * 9.f, Rock, 0.95f); }
			else { C.Thread(E, E - Up * 30.f, 3.4f, Gold, 0.9f * (1.f - U), 0.9f); }
		}
		Glow(P + Up * 130.f, Amber, 7.f * Fire, 1000.f);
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
		const FVector View = (C.Eye - Centre).GetSafeNormal();
		const float Band = FMath::Fmod(T * 0.75f, 1.f) * 2.6f - 1.3f;
		const float Warn = Lifetime - Age < 1.f ? 0.55f + 0.45f * FMath::Sin(Age * 26.f) : 1.f; // flickers before it drops
		const FQuat Spin(Up, T * 0.35f);
		for (const auto& Link : DomeEdges())
		{
			const FVector A = Spin.RotateVector(Link.Key), B = Spin.RotateVector(Link.Value);
			const FVector M = (A + B) * 0.5f;
			// Bright at the silhouette, nearly clear in front of the hero, with a scan line running up it.
			const float Rim = FMath::Pow(1.f - FMath::Abs(float(View.Dot(M.GetSafeNormal()))), 1.6f);
			const float Scan = FMath::Exp(-FMath::Square((float(M.Z) - Band) * 5.f));
			C.Thread(Centre + A * R, Centre + B * R, 2.4f + 3.f * Scan, Scan > 0.4f ? FMath::Lerp(AuraHue, FLinearColor::White, 0.5f) : AuraHue, (0.13f + 0.7f * Rim + 0.7f * Scan) * Warn);
			if (Scan > 0.35f) { C.Glint(Centre + A * R, 13.f, AuraHue, Scan * 0.7f * Warn); }
		}
		const FVector X = (Up ^ View).GetSafeNormal(SMALL_NUMBER, C.Right), Y = View ^ X;
		C.Flow(72, 24.f, AuraHue, 0.6f * Warn, [&](float U) { return Centre + Plane(U * 2.f * PI, X, Y) * R * 1.01f; }, 0.f);
		C.Curve(72, 3.4f, FMath::Lerp(AuraHue, FLinearColor::White, 0.6f), 0.8f * Warn, [&](float U) { return Centre + Plane(U * 2.f * PI, X, Y) * R * 1.02f; });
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
			// Six-sided shard: bright edges, a pale body and one glinting facet.
			FVector Ring[4];
			for (int32 K = 0; K < 4; ++K) { Ring[K] = Base + Plane(K * HALF_PI + I, F, Side) * Girth; }
			const FVector Neck = FMath::Lerp(Base, Tip, 0.72f);
			C.Thread(Base, Neck, Girth * 1.7f, Azure, 0.6f, 0.2f);
			C.Thread(Base, Neck, Girth * 0.7f, Ice, 0.5f, 0.1f);
			C.Thread(Neck, Tip, Girth * 0.8f, Ice, 0.62f, 0.98f);
			for (int32 K = 0; K < 4; ++K)
			{
				const FVector Shoulder = Neck + (Ring[K] - Base) * 0.72f;
				C.Thread(Ring[K], Shoulder, 1.5f, Silk, 0.85f);
				C.Thread(Shoulder, Tip, 1.6f, FLinearColor::White, 0.9f, 0.3f);
				C.Thread(Shoulder, Neck + (Ring[(K + 1) % 4] - Base) * 0.72f, 1.1f, Ice, 0.6f);
			}
			// A smaller crystal leans out of the same root.
			if (I % 2) { C.Thread(Base, Base + (F * 0.7f + Side * 0.5f + Up) * High * 0.42f, Girth * 0.9f, Ice, 0.7f, 0.97f); }
			if (I % 3 == 0) { C.Glint(Tip, 22.f, Ice, 0.75f * (0.6f + 0.4f * FMath::Sin(T * 9.f + I))); }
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
			for (int32 I = 0; I < 18; ++I)
			{
				const float V = Clamp01(T / 1.9f);
				C.Fog(P + Circle(I * 2.4f) * (Reach * (0.25f + 0.75f * Rnd(I)) * Wave) + Up * (24.f + 52.f * V), 110.f + 90.f * V, FLinearColor(0.32f, 0.5f, 0.62f), 0.32f * (1.f - V), I, 0.5f);
			}
			for (int32 I = 0; I < 40; ++I)
			{
				const float V = FMath::Frac(T * (0.3f + 0.3f * Rnd(I)) + Rnd(I * 7));
				C.Glint(P + Circle(I * 2.4f + V) * (Reach * Rnd(I + 3) * Wave) + Up * (V * 230.f), 7.f, Silk, 0.75f * FMath::Sin(PI * V));
			}
			Glow(P + Up * 120.f, Ice, 4.f * Cold + 0.7f, 900.f);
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
