#include "PowerCanvas.h"

// The heavy matter shared by the big powers: simulated fire and smoke, embers that fall and bounce, tumbling rock.

namespace
{
	const FLinearColor HueTint[] = { FLinearColor(1.f, .42f, .09f), FLinearColor(.1f, .5f, 1.f), FLinearColor(.56f, .16f, 1.f), FLinearColor(.12f, 1.f, .5f), FLinearColor(.2f, .85f, 1.f) };
}

void APowerEffect::Burst(FPowerCanvas& C, const FVector& At, float Size, float Q, EBlastHue Hue, bool bGround, int32 Seed)
{
	using namespace PowerArt;
	if (Q < 0.f) { return; }
	const int32 H = int32(Hue);
	const FLinearColor Tint = HueTint[H];
	const float Flash = 1.f - Ease(Q / .11f), Burning = 1.f - Ease((Q - .08f) / .5f);
	const FVector Centre = At + Up * (bGround ? Size * .34f : 0.f);

	// One white frame, and the horizontal streak an anamorphic lens throws off it.
	C.Flare(Centre, Size * 1.7f, Tint, Flash);
	C.Flare(Centre, Size * .8f, FLinearColor::White, Flash);
	C.Streak(Centre, Size * 4.2f, FMath::Lerp(Tint, FLinearColor(.4f, .7f, 1.f), .55f), 1.f - Ease(Q / .24f));

	// The fireball: a big one and three that roll out of it, each a different view of the same simulation.
	for (int32 I = 0; I < 4; ++I)
	{
		const float U = Clamp01((Q - .025f * I) / (1.25f + .22f * I));
		if (U <= 0.f || U >= 1.f) { continue; }
		const FVector Out = I ? (Circle(I * 2.1f + Seed) * .5f + Up * (.12f + .22f * I)) * Size * .62f : FVector::ZeroVector;
		const float R = Size * (I ? 1.02f + .2f * Rnd(I + Seed) : 1.65f) * (.92f + .3f * U);
		// Time runs fast through the fire and slows for the smoke.
		C.Blaze(Centre + Out * Ease(Q / .3f) + Up * (Size * .5f * U * U), R, FMath::Pow(U, 1.3f), 1.f, .96f * (1.f - Ease((U - .55f) / .45f)), .12f, (Rnd(I + Seed * 3) - .5f) * 1.7f, H, (I + Seed) & 1);
	}
	if (bGround)
	{
		// Dust driven along the street, low and fast, then hanging.
		const float Reach = 1.f - FMath::Square(1.f - Clamp01(Q / .55f));
		for (int32 I = 0; I < 11; ++I)
		{
			const float U = Clamp01(Q / (1.1f + .5f * Rnd(I + Seed)));
			if (U >= 1.f) { continue; }
			const FVector F = Circle(I * .5712f + Rnd(I + Seed) * .4f);
			C.Blaze(At + F * (Size * (.35f + 1.15f * Reach)) + Up * (Size * (.14f + .2f * U)), Size * (.34f + .42f * Reach) * (.8f + .4f * Rnd(I + 5)),
				.36f + .6f * U, 0.f, .62f * (1.f - Ease(U)), .85f, I + .3f * U, 0, I & 1);
		}
	}
	C.Embers(Centre, FMath::RoundToInt(FMath::Clamp(Size * .16f, 18.f, 56.f)), Size * 4.6f, Q, FMath::Lerp(Tint, FLinearColor(1.f, .8f, .5f), H ? .15f : .4f), bGround ? Up : FVector::ZeroVector, At.Z + 3.f, Seed, 1.3f);
	const int32 Rocks = bGround ? 18 : 9;
	for (int32 I = 0; I < Rocks; ++I)
	{
		const float Life = .8f + .7f * Rnd(I * 3 + Seed), U = Q / Life;
		if (U >= 1.f) { continue; }
		const FVector V = (Circle(I * 2.4f + Seed) * (.35f + .75f * Rnd(I + Seed)) + Up * (bGround ? .7f + 1.1f * Rnd(I * 5 + Seed) : Rnd(I * 5) * 1.6f - .6f)) * Size * 2.1f;
		auto Path = [&](float S) { FVector P = At + V * S - Up * (490.f * S * S); if (bGround) { P.Z = At.Z + FMath::Abs(P.Z - At.Z) * (P.Z < At.Z ? .28f : 1.f); } return P; };
		C.Rock(Path(Q), Size * (.022f + .05f * Rnd(I * 7 + Seed)) * (1.f - Ease((U - .75f) / .25f)), I + Seed, Q * (5.f + 9.f * Rnd(I)), .5f * (1.f - Ease(Q / .6f)));
		if (I % 3 == 0 && bGround)
		{
			// The larger pieces drag smoke.
			for (int32 J = 1; J < 5; ++J)
			{
				const float S = Q - J * .045f;
				if (S > 0.f) { C.Blaze(Path(S), Size * (.05f + .025f * J), .4f + .09f * J, .15f * Burning, .45f * (1.f - U) * (1.f - J * .18f), .2f, I + J, H, J & 1); }
			}
		}
	}
	Glow(Centre + Up * Size * .2f, Tint, 13.f * Burning + 16.f * Flash, Size * 4.2f);
}

void APowerEffect::DrawBlast(FPowerCanvas& C)
{
	Burst(C, C.Origin, Scale, C.T, BlastHue, bGrounded, Variant);
}

APowerEffect* APowerEffect::Blast(UWorld* World, const FVector& At, float Size, EBlastHue Hue, bool bGround)
{
	if (!World || World->GetNetMode() == NM_DedicatedServer) { return nullptr; }
	APowerEffect* Fx = World->SpawnActor<APowerEffect>(At, FRotator::ZeroRotator);
	if (!Fx) { return nullptr; }
	static int32 Count = 0;
	Fx->Mode = EPowerEffect::Blast;
	Fx->Lifetime = 1.75f;
	Fx->Scale = Size;
	Fx->BlastHue = Hue;
	Fx->bGrounded = bGround;
	Fx->Variant = (Count++ * 7) % 23;
	Fx->Setup(nullptr);
	return Fx;
}

void APowerEffect::DrawSparks(FPowerCanvas& C)
{
	using namespace PowerArt;
	const FVector P = C.Origin;
	const float T = C.T, Hot = 1.f - Ease(T / .13f);
	const float Floor = P.Z - 130.f;
	C.Embers(P, FMath::RoundToInt(FMath::Clamp(30.f * Scale, 9.f, 46.f)), 1150.f * FMath::Sqrt(Scale), T, FLinearColor(1.f, .66f, .28f), Direction * 1.5f, Floor, Variant, .62f);
	C.Flare(P, 70.f * Scale, FLinearColor(1.f, .6f, .22f), Hot);
	for (int32 I = 0; I < 3; ++I)
	{
		const float U = Clamp01(T / (.5f + .1f * I));
		C.Blaze(P + Direction * ((30.f + 90.f * U) * Scale * (I + 1) * .4f) + Up * (30.f * U), (34.f + 60.f * U) * Scale, .22f + .7f * U, .35f * Hot, .42f * (1.f - Ease(U)), .25f, I * 2.f + Variant, 0, I & 1);
	}
	Glow(P, FLinearColor(1.f, .55f, .2f), 6.f * Hot * Scale, 260.f * Scale);
}

APowerEffect* APowerEffect::Shower(UWorld* World, const FVector& At, const FVector& Dir, float Size)
{
	if (!World || World->GetNetMode() == NM_DedicatedServer) { return nullptr; }
	APowerEffect* Fx = World->SpawnActor<APowerEffect>(At, FRotator::ZeroRotator);
	if (!Fx) { return nullptr; }
	static int32 Count = 0;
	Fx->Mode = EPowerEffect::Sparks;
	Fx->Lifetime = .75f;
	Fx->Scale = FMath::Clamp(Size, .25f, 2.5f);
	Fx->Direction = Dir.GetSafeNormal(SMALL_NUMBER, FVector::UpVector);
	Fx->Variant = (Count++ * 5) % 19;
	Fx->Setup(nullptr);
	return Fx;
}
