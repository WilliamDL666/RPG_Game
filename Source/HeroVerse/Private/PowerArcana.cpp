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

	if (Mode == EPowerEffect::Bolt) { DrawBolt(C); return; }
	if (Mode == EPowerEffect::Blades) { DrawBlades(C); return; }
	if (Mode == EPowerEffect::Aegis) { DrawAegis(C); return; }
	if (Mode == EPowerEffect::Frost) { DrawFrost(C); return; }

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
