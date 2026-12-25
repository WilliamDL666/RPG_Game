#include "PowerCanvas.h"
#include "HeroCinema.h"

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
	const float Flash = 1.f - Ease(Q / .09f), Burning = 1.f - Ease((Q - .12f) / .75f);
	const FVector Centre = At + Up * (bGround ? Size * .34f : 0.f);

	// Two frames of white, before there is any fire to see.
	C.Flare(Centre, Size * 1.5f, Tint, .8f * Flash);
	C.Flare(Centre, Size * .7f, FLinearColor::White, Flash);
	C.Streak(Centre, Size * 3.f, FMath::Lerp(Tint, FLinearColor(.5f, .7f, 1.f), .4f), .6f * (1.f - Ease(Q / .16f)));

	// The fireball, and three that roll out of it: each another moment of the same simulation, seen from another side.
	for (int32 I = 0; I < 4; ++I)
	{
		const float Lit = Q - .03f * I, U = Clamp01(Lit / (2.2f + .35f * I));
		if (U <= 0.f || U >= 1.f) { continue; }
		// The burning third of the simulation is given most of a second; the smoke has the rest.
		const float Burn = .85f + .12f * I, Life = Lit < Burn ? .03f + .28f * FMath::Pow(Lit / Burn, .8f) : .31f + .69f * (Lit - Burn) / (2.2f + .35f * I - Burn);
		const FVector Out = I ? (Circle(I * 2.1f + Seed) * .55f + Up * (.1f + .2f * I)) * Size * .7f : FVector::ZeroVector;
		const float R = Size * (I ? .95f + .25f * Rnd(I + Seed) : 1.7f) * (.86f + .16f * Ease(Q / .12f) + .3f * U);
		C.Blaze(Centre + Out * Ease(Q / .35f) + Up * (Size * .75f * U), R, Life, 1.f,
			1.f - Ease((U - .42f) / .58f), .06f, I ? (Rnd(I + Seed * 3) - .5f) * 1.9f : (Rnd(Seed) - .5f) * .5f, H, (I + Seed) & 1);
	}
	// What is left leans away with the wind.
	for (int32 I = 0; I < 5; ++I)
	{
		const float U = Clamp01((Q - .55f - .12f * I) / 2.7f);
		if (U <= 0.f || U >= 1.f) { continue; }
		C.Puff(Centre + (Circle(I * 2.4f + Seed) * .4f + Up * (.3f + .24f * I)) * Size + (Up * .9f + FVector(.55f, .3f, 0.f)) * (Size * 1.1f * U), Size * (.75f + .6f * U), .35f + .62f * U,
			.5f * Ease(U / .2f) * (1.f - Ease((U - .3f) / .7f)), .04f, I * 1.9f + .25f * U, I & 1);
	}
	if (bGround)
	{
		const float Reach = 1.f - FMath::Square(1.f - Clamp01(Q / .6f));
		for (int32 I = 0; I < 11; ++I)
		{
			const float U = Clamp01(Q / (2.0f + 1.1f * Rnd(I + Seed)));
			if (U >= 1.f) { continue; }
			const FVector F = Circle(I * .5712f + Rnd(I + Seed) * .4f);
			const float R = Size * (.36f + .5f * Reach) * (.8f + .4f * Rnd(I + 5));
			C.Puff(At + F * (Size * (.35f + 1.2f * Reach)) + Up * (R * .42f + Size * .16f * U), R, .05f + .9f * FMath::Pow(U, .7f), .8f * (1.f - Ease((U - .15f) / .85f)), .75f, (Rnd(I + 9) - .5f) * .5f, I & 1);
		}
		// Fuel that landed burning.
		if (H == 0)
		{
			for (int32 I = 0; I < 6; ++I)
			{
				const float Lit = Ease((Q - .15f) / .3f) * (1.f - Ease((Q - 1.5f - .9f * Rnd(I + Seed)) / .7f));
				if (Lit < .02f) { continue; }
				C.Flame(At + Circle(I * 2.4f + Seed) * (Size * (.12f + .6f * Rnd(I + 3))) + Up * 2.f, Up + FVector(.14f, .08f, 0.f), Size * (.42f + .4f * Rnd(I + Seed)) * (.45f + .55f * Lit), Q, .85f * Lit, .8f * Lit, I + Seed);
			}
		}
	}
	C.Embers(Centre, FMath::RoundToInt(FMath::Clamp(Size * .2f, 20.f, 64.f)), Size * 5.2f, Q, FMath::Lerp(Tint, FLinearColor(1.f, .62f, .26f), H ? .1f : .7f), bGround ? Up : FVector::ZeroVector, At.Z + 3.f, Seed, 1.7f);
	const int32 Rocks = bGround ? 26 : 10;
	for (int32 I = 0; I < Rocks; ++I)
	{
		const float Life = .9f + .9f * Rnd(I * 3 + Seed), U = Q / Life;
		if (U >= 1.f) { continue; }
		const FVector V = (Circle(I * 2.4f + Seed) * (.35f + .75f * Rnd(I + Seed)) + Up * (bGround ? .7f + 1.1f * Rnd(I * 5 + Seed) : Rnd(I * 5) * 1.6f - .6f)) * Size * 2.1f;
		auto Path = [&](float S) { FVector P = At + V * S - Up * (490.f * S * S); if (bGround) { P.Z = At.Z + FMath::Abs(P.Z - At.Z) * (P.Z < At.Z ? .28f : 1.f); } return P; };
		C.Rock(Path(Q), Size * (.014f + .045f * FMath::Square(Rnd(I * 7 + Seed))) * (1.f - Ease((U - .8f) / .2f)), I + Seed, Q * (5.f + 9.f * Rnd(I)), H ? 0.f : .45f * (1.f - Ease(Q / .7f)));
		if (I % 4 == 0 && bGround)
		{
			// The larger pieces drag fire that turns to smoke.
			for (int32 J = 1; J < 7; ++J)
			{
				const float S = Q - J * .05f;
				if (S > 0.f) { C.Blaze(Path(S), Size * (.05f + .028f * J), .12f + .075f * J + .2f * Q, .7f * Burning * (1.f - J / 7.f), .55f * (1.f - U) * (1.f - J * .12f), .08f, I + J, H, J & 1); }
			}
		}
	}
	if (H == 0 && Size > 120.f && Q > .1f)
	{
		if (AHeroCinema* Cam = AHeroCinema::Get(this)) { Cam->Heat(Centre + Up * Size * 1.2f, Size * 1.f, FMath::Max(Burning, .5f * (1.f - Ease((Q - 1.4f) / 1.2f)))); }
	}
	// Fire flickers; so does what it lights.
	const float Flicker = .82f + .18f * FMath::PerlinNoise1D(Q * 17.f + Seed);
	Glow(Centre + Up * Size * .2f, FMath::Lerp(FLinearColor(1.f, .27f, .05f), H ? Tint : FLinearColor(1.f, .46f, .16f), H ? 1.f : Burning), (6.f * Burning * Flicker + 10.f * Flash), Size * 4.2f);
}

void APowerEffect::DrawBlast(FPowerCanvas& C)
{
	Burst(C, C.Origin, Scale, C.T, BlastHue, bGrounded, Variant);
}

APowerEffect* APowerEffect::Loose(UWorld* World, const FVector& At, EPowerEffect Kind, float Seconds, float Size)
{
	if (!World || World->GetNetMode() == NM_DedicatedServer) { return nullptr; }
	APowerEffect* Fx = World->SpawnActor<APowerEffect>(At, FRotator::ZeroRotator);
	if (!Fx) { return nullptr; }
	static int32 Count = 0;
	Fx->Mode = Kind;
	Fx->Lifetime = Seconds;
	Fx->Scale = Size;
	Fx->Variant = (Count++ * 7) % 23;
	return Fx;
}

APowerEffect* APowerEffect::Blast(UWorld* World, const FVector& At, float Size, EBlastHue Hue, bool bGround)
{
	APowerEffect* Fx = Loose(World, At, EPowerEffect::Blast, Size > 150.f ? 3.6f : 2.4f, Size);
	if (!Fx) { return nullptr; }
	Fx->BlastHue = Hue;
	Fx->bGrounded = bGround;
	// One shadow-casting light at a time: several meteors land together.
	static TWeakObjectPtr<APowerEffect> Caster;
	Fx->bShadows = Size > 150.f && (!Caster.IsValid() || Caster->Age > 1.2f);
	if (Fx->bShadows) { Caster = Fx; }
	Fx->Setup(nullptr);
	return Fx;
}

APowerEffect* APowerEffect::Billow(UWorld* World, const FVector& At, float Size, const FVector& Normal)
{
	APowerEffect* Fx = Loose(World, At, EPowerEffect::Billow, 3.f, Size);
	if (!Fx) { return nullptr; }
	Fx->Direction = Normal;
	Fx->Setup(nullptr);
	return Fx;
}

void APowerEffect::DrawBillow(FPowerCanvas& C)
{
	using namespace PowerArt;
	const FVector P = C.Origin, N = Direction;
	const FVector X = (N ^ FVector(.12, .99, .05)).GetSafeNormal(), Y = N ^ X;
	const float Wave = 1.f - FMath::Pow(1.f - Clamp01(C.T / .75f), 2.6f);
	// A wall of dirt driven outwards, a lower skirt behind it, and a column where the blow landed.
	for (int32 I = 0; I < 30; ++I)
	{
		const int32 Ring = I < 16 ? 0 : I < 25 ? 1 : 2;
		const float U = Clamp01(C.T / (1.3f + 1.1f * Rnd(I + Variant)));
		if (U >= 1.f) { continue; }
		const float D = Scale * (Ring == 0 ? .16f + .84f * Wave * (.86f + .2f * Rnd(I + 3)) : Ring == 1 ? .1f + .5f * Wave : .14f * Wave);
		const float R = Scale * (Ring == 2 ? .24f + .16f * U : .13f + .2f * Wave + .07f * U) * (.8f + .45f * Rnd(I * 3 + Variant));
		const FVector Way = Plane(I * (Ring ? 2.4f : .3927f) + .3f * Rnd(I + Variant), X, Y);
		C.Puff(P + Way * D + N * (R * .5f + Scale * (Ring == 2 ? .3f : .1f) * U * (.5f + Rnd(I + 11))) + FVector(.3f, .16f, 0.f) * (Scale * .22f * U), R, .03f + .92f * FMath::Pow(U, .62f),
			(Ring == 0 ? .8f : .42f) * (1.f - Ease((U - .1f) / .9f)), .5f + .34f * Rnd(I + 7), (Rnd(I + 9) - .5f) * .7f, I & 1);
	}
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
		const float U = Clamp01(T / (.8f + .15f * I));
		C.Puff(P + Direction * ((30.f + 90.f * U) * Scale * (I + 1) * .4f) + Up * (45.f * U), (30.f + 62.f * U) * Scale, .1f + .85f * U, .5f * (1.f - Ease(U)), .2f, I * 2.f + Variant, I & 1);
	}
	Glow(P, FLinearColor(1.f, .55f, .2f), 6.f * Hot * Scale, 260.f * Scale);
}

APowerEffect* APowerEffect::Shower(UWorld* World, const FVector& At, const FVector& Dir, float Size)
{
	APowerEffect* Fx = Loose(World, At, EPowerEffect::Sparks, 1.1f, FMath::Clamp(Size, .25f, 2.5f));
	if (!Fx) { return nullptr; }
	Fx->Direction = Dir.GetSafeNormal(SMALL_NUMBER, FVector::UpVector);
	Fx->Setup(nullptr);
	return Fx;
}

APowerEffect* APowerEffect::Ablaze(AActor* What, USceneComponent* Body, const FVector& Spot, float Size, float Seconds)
{
	APowerEffect* Fx = What && Body ? Loose(What->GetWorld(), Body->GetComponentTransform().TransformPositionNoScale(Spot), EPowerEffect::Burn, Seconds, Size) : nullptr;
	if (!Fx) { return nullptr; }
	Fx->Source = What;
	Fx->Target = Body;
	Fx->EndPoint = Spot;
	Fx->Setup(nullptr);
	Fx->FadeTime = 3.f;
	return Fx;
}

void APowerEffect::DrawBurn(FPowerCanvas& C)
{
	using namespace PowerArt;
	const FVector Root = Target.IsValid() ? Target->GetComponentTransform().TransformPositionNoScale(EndPoint) : C.Origin;
	const float T = C.T, Lit = Ease(T / .5f), Dying = Ease((Lifetime - T) / FMath::Min(6.f, Lifetime * .6f));
	TArray<FSample>& Path = History[0];
	if (Path.IsEmpty() || T - Path.Last().Time > .085f) { Path.Add({ Root, T }); }
	while (Path.Num() > 40) { Path.RemoveAt(0, 1, EAllowShrinking::No); }
	const FVector Drift = Path.Num() > 3 ? (Root - Path[Path.Num() - 4].Position) / FMath::Max(.05f, T - Path[Path.Num() - 4].Time) : FVector::ZeroVector;
	// Flames lean back from the way the thing is moving.
	const FVector Way = (Up + FVector(.16f, .09f, 0.f) - Drift * .0011f).GetSafeNormal();
	for (int32 I = 0; I < 5; ++I)
	{
		const FVector Off = Circle(I * 2.4f + Variant) * (Scale * (I ? .34f : 0.f));
		C.Flame(Root + Off - Up * (Scale * .12f), Way, Scale * (I ? .7f + .5f * Rnd(I + Variant) : 1.25f) * (.4f + .6f * Lit) * (.35f + .65f * Dying), T + I * .37f, .95f * Lit * Dying, .7f * Lit, I + Variant);
	}
	// Black smoke stays where it was made and climbs from there.
	for (int32 I = Path.Num() - 1; I >= 0; --I)
	{
		const float Old = T - Path[I].Time, U = Old / 3.1f;
		if (U <= .02f || U >= 1.f) { continue; }
		const int32 K = FMath::RoundToInt(Path[I].Time * 11.8f) + Variant;
		if (K & 1) { continue; }
		const FVector At = Path[I].Position + Up * (Scale * (.75f + 3.1f * U)) + FVector(.95f, .5f, 0.f) * (Scale * 1.25f * U * U) + Circle(K * 2.4f) * (Scale * (.1f + .3f * U));
		C.Puff(At, Scale * (.42f + 1.15f * U), .08f + .86f * U, .62f * Ease(U / .12f) * (1.f - Ease((U - .3f) / .7f)) * Lit * (.4f + .6f * Dying), .03f, K * 1.7f + .3f * U, K & 2);
	}
	const float Flicker = .75f + .25f * FMath::PerlinNoise1D(T * 11.f + Variant);
	Glow(Root + Up * Scale * .7f, FLinearColor(1.f, .42f, .13f), 2.6f * Lit * Dying * Flicker, Scale * 6.f);
}
