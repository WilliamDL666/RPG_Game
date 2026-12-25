#include "ArcanaKit.h"
#include "PowerCanvas.h"
#include "HeroCinema.h"
#include "HeroCombat.h"

#include "Components/DecalComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "Materials/MaterialInstanceDynamic.h"

// Frost Nova: a wave of ice columns out of the street, and the block that closes over each robot.

namespace
{
	/** Shoots up, goes a little too far, settles. */
	float Sprout(float U)
	{
		if (U <= 0.f) { return 0.f; }
		U = FMath::Min(U, 1.f) - 1.f;
		return 1.f + 2.3f * U * U * U + 1.3f * U * U;
	}

	const TCHAR* ShardNames[] = { TEXT("SM_FxShardA"), TEXT("SM_FxShardB"), TEXT("SM_FxShardC"), TEXT("SM_FxShardD") };

	/** Broken ice in flight: thrown, one bounce, a short slide, then it melts away. */
	FTransform Fly(const FArcanaPiece& P, float S, float Melt)
	{
		constexpr float Pull = 980.f;
		const float Fall = FMath::Max(0.f, float(P.At.Z) - P.Floor);
		const float Land = (P.Speed.Z + FMath::Sqrt(FMath::Max(0., P.Speed.Z * P.Speed.Z + 2. * Pull * Fall))) / Pull;
		FVector At = P.At + P.Speed * FMath::Min(S, Land);
		float Turn = FMath::Min(S, Land);
		if (S < Land) { At.Z -= .5f * Pull * S * S; }
		else
		{
			const float Hop = P.Speed.Z * .22f + 60.f, Air = 2.f * Hop / Pull, Q = S - Land;
			At += FVector(P.Speed.X, P.Speed.Y, 0.) * (.28f * (1.f - FMath::Exp(-4.f * Q)));
			At.Z = P.Floor + (Q < Air ? Hop * Q - .5f * Pull * Q * Q : 0.f);
			Turn += .35f * FMath::Min(Q, Air);
		}
		return FTransform((P.Turn + P.Spin * Turn).Quaternion(), At, FVector(FMath::Max(.001f, P.Size * (1.f - Melt))));
	}
}

void APowerEffect::DrawFrost(FPowerCanvas& C)
{
	using namespace PowerArt;
	UArcanaKit& K = Tools();
	const float T = C.T;
	const FVector P = C.Origin;
	const bool bCage = Scale < 200.f;
	const float Reach = Scale;
	constexpr float Speed = 1750.f, Break = 3.2f; // the wave in cm per second; when the ice gives way
	static const TCHAR* IceNames[] = { TEXT("SM_FxIceA"), TEXT("SM_FxIceB"), TEXT("SM_FxIceC"), TEXT("SM_FxIceD"), TEXT("SM_FxIceE") };

	if (!bMarked)
	{
		bMarked = true;
		UMaterialInstanceDynamic* Ice1 = K.Dye(TEXT("M_ArIce"));
		K.Sunlit(Ice1);
		TArray<TPair<FVector, float>> Roots; // where shards come from, and how tall the ice there is
		if (bCage)
		{
			K.AddPart(TEXT("SM_FxIceCase"), Ice1, true);
			for (int32 I = 0; I < 22; ++I) { Roots.Add({ P + Circle(I * 2.4f) * (18.f + 42.f * Rnd(I)), 200.f }); }
		}
		else
		{
			for (const TCHAR* Name : IceNames) { K.AddHerd(Name, Ice1, true); }
			const UWorld* World = GetWorld();
			const FCollisionQueryParams Query(SCENE_QUERY_STAT(FrostWall), false, Source.Get());
			TArray<FVector> Taken;
			if (const ACombatCharacter* Caster = Cast<ACombatCharacter>(Source.Get()))
			{
				for (const ACombatCharacter* Robot : HeroCombat::FindEnemies(Caster, P, Reach + 100.f)) { Taken.Add(Robot->GetActorLocation()); }
			}
			const FVector Watch(C.Eye.X, C.Eye.Y, P.Z);
			for (int32 I = 0; I < 58; ++I)
			{
				// Three uneven crests, each taller than the last, with small stuff between them.
				const bool bCrest = I < 34;
				const int32 Row = I < 7 ? 0 : I < 19 ? 1 : 2;
				static constexpr int32 First[] = { 0, 7, 19 }, Many[] = { 7, 12, 15 };
				static constexpr float Out[] = { .33f, .60f, .90f }, Tall[] = { .62f, .86f, 1.f };
				const float Way = bCrest ? (I - First[Row] + .7f * (Rnd(I * 3) - .5f)) * 2.f * PI / Many[Row] + Row * .4f : I * 2.39996f;
				const float D = bCrest ? Reach * (Out[Row] + .13f * (Rnd(I * 7) - .5f)) : Reach * FMath::Sqrt(.07f + .95f * Rnd(I * 5));
				FVector At = P + Circle(Way) * D, Floor;
				FHitResult Wall;
				if (!K.Ground(At, 70.f, 130.f, Floor) || World->LineTraceSingleByChannel(Wall, P + Up * 70.f, At + Up * 70.f, ECC_WorldStatic, Query)) { continue; }
				// Nothing tall between the camera and the hero, nothing on top of a robot that gets its own block.
				const float Seen = FMath::PointDistToSegment(At, Watch, P), Near = FVector::Dist(At, Watch);
				if (Near < 240.f || Taken.ContainsByPredicate([&](const FVector& Q) { return FVector::Dist2D(Q, At) < 105.f; })) { continue; }
				FArcanaPiece Piece;
				const bool bLow = !bCrest || Seen < 210.f;
				Piece.Kind = bLow ? 3 + (I & 1) : Row == 0 ? 2 : Row == 1 ? 1 + (I & 1) : I % 3 == 1 ? 1 : 0;
				Piece.Size = (bLow ? .55f + .75f * Rnd(I + 2) : (.72f + .5f * Rnd(I + 2)) * Tall[Row]);
				Piece.At = Floor - Up * 4.f;
				Piece.Start = D / Speed + .03f * Rnd(I);
				// The wave pushes them over: they lean away from the blow.
				const FQuat Lean(Up ^ Circle(Way), FMath::DegreesToRadians(8.f + 16.f * Rnd(I + 4)));
				Piece.Turn = (Lean * FQuat(Up, 6.28f * Rnd(I + 9))).Rotator();
				K.Pieces.Add(Piece);
				static constexpr float Highs[] = { 223.f, 163.f, 112.f, 69.f, 36.f };
				const int32 Bits = Piece.Kind < 3 ? 4 : 1;
				for (int32 J = 0; J < Bits; ++J) { Roots.Add({ Piece.At + Circle(J * 2.f + I) * (22.f * Piece.Size), Highs[Piece.Kind] * Piece.Size }); }
			}
			UMaterialInstanceDynamic* Rime = K.Dye(TEXT("M_ArFrost"));
			K.AddMark(Rime, P, Reach * 1.25f, 24.f, 360.f * Rnd(int32(P.X)));
			AHeroCinema::Impact(this, P + Up * 60.f, .8f);
		}
		for (const TCHAR* Name : ShardNames) { K.AddHerd(Name, Ice1); }
		for (int32 I = 0; I < Roots.Num(); ++I)
		{
			FArcanaPiece Bit;
			const FVector Out = bCage ? Circle(I * 2.4f) : (Roots[I].Key - P).GetSafeNormal2D();
			Bit.Kind = I & 3;
			Bit.At = Roots[I].Key + Up * (Roots[I].Value * (.12f + .8f * Rnd(I * 3)));
			Bit.Speed = (Out + Circle(I * 1.7f) * .7f) * (90.f + 260.f * Rnd(I + 5)) + Up * (40.f + 300.f * Rnd(I + 7));
			Bit.Size = (.55f + 1.7f * FMath::Square(Rnd(I + 11))) * (bCage ? .95f : 1.15f);
			Bit.Floor = P.Z + 4.f * Bit.Size;
			Bit.Start = Break + (bCage ? 0.f : FVector::Dist2D(Roots[I].Key, P) / 3200.f);
			Bit.Turn = FRotator(360.f * Rnd(I), 360.f * Rnd(I + 1), 360.f * Rnd(I + 2));
			Bit.Spin = FRotator(700.f * (Rnd(I + 3) - .5f), 900.f * (Rnd(I + 4) - .5f), 700.f * (Rnd(I + 6) - .5f));
			K.Bits.Add(Bit);
		}
	}

	// Columns. Once they have all grown nothing has to be sent again until they break.
	const bool bBroken = T > Break;
	if (bCage)
	{
		const float Grow = Sprout((T - .10f) / .26f);
		K.Parts[0]->SetWorldTransform(FTransform(FRotator(0.f, 360.f * Rnd(int32(P.Y)), 0.f), P - Up * 6.f, bBroken ? FVector(.001f) : FVector(.50f + .44f * Grow, .50f + .44f * Grow, FMath::Max(.001f, .96f * Grow))));
		if (T < .6f)
		{
			for (int32 I = 0; I < 5; ++I) { K.Cloud(C, P + Circle(I * 1.26f) * 62.f + Up * (24.f + 30.f * I * Ease(T / .3f)), 44.f + 50.f * T, .2f + T, .34f * (1.f - Ease(T / .6f)), 1.f, I * 1.3f, I & 1); }
		}
	}
	else if (T < 1.2f || (bBroken && T < Break + .6f))
	{
		for (TArray<FTransform>& List : K.Scratch) { List.Reset(); }
		for (const FArcanaPiece& Q : K.Pieces)
		{
			const float Grow = Sprout((T - Q.Start) / .19f) * (1.f + .06f * Ease((T - Q.Start - .2f) / .7f));
			const bool bGone = T > Break + float(FVector::Dist2D(Q.At, P)) / 3200.f;
			const float Wide = Q.Size * FMath::Min(1.05f, .45f + .6f * Grow);
			K.Scratch[Q.Kind].Add(FTransform(Q.Turn, Q.At, Grow <= 0.f || bGone ? FVector(.001f) : FVector(Wide, Wide, FMath::Max(.01f, Q.Size * Grow))));
		}
		for (int32 I = 0; I < 5; ++I) { K.Place(K.Herds[I], K.Scratch[I]); }
	}
	// Shards.
	if (bBroken)
	{
		const int32 First = bCage ? 0 : 5;
		const float Melt = Ease((T - Break - 1.3f) / 1.f);
		if (Melt < 1.f || K.Settled < 0.f)
		{
			for (TArray<FTransform>& List : K.Scratch) { List.Reset(); }
			for (const FArcanaPiece& Q : K.Bits) { K.Scratch[Q.Kind].Add(T < Q.Start ? FTransform(FQuat::Identity, Q.At, FVector(.001f)) : Fly(Q, T - Q.Start, Melt)); }
			for (int32 I = 0; I < 4; ++I) { K.Place(K.Herds[First + I], K.Scratch[I]); }
			if (Melt >= 1.f) { K.Settled = T; }
		}
		// Powder where every column stood, and splinters that catch the light.
		int32 Shown = 0;
		if (bCage)
		{
			const float V = Clamp01((T - Break) / .9f);
			for (int32 I = 0; I < 5; ++I) { K.Roll(C, P + Circle(I * 1.26f) * (24.f + 60.f * V) + Up * (26.f * I - 40.f * V), 56.f + 84.f * V, .16f + .7f * V, .38f * (1.f - Ease(V)), 1.f, I); }
			C.Embers(P + Up * 100.f, 26, 700.f, T - Break, FLinearColor(.85f, .94f, 1.f), Up * .2f, P.Z + 2.f, 5, .9f);
			if (K.Blows.IsEmpty()) { K.Blows.Add({ P, Up, T, 0, true }); AHeroCinema::Impact(this, P + Up * 90.f, .3f); }
		}
		else
		{
			for (const FArcanaPiece& Q : K.Pieces)
			{
				if (Q.Kind > 2 || ++Shown > 22) { continue; }
				const float V = Clamp01((T - Break - float(FVector::Dist2D(Q.At, P)) / 3200.f) / 1.1f);
				if (V > 0.f && V < 1.f) { K.Roll(C, Q.At + Up * (16.f * Q.Size - 60.f * V), 96.f + 130.f * V, .24f + .7f * V, .20f * (1.f - Ease(V)), 1.f, Shown); }
			}
			C.Embers(P + Up * 90.f, 50, 1700.f, T - Break, FLinearColor(.85f, .94f, 1.f), Up * .1f, P.Z + 2.f, 9, 1.f);
		}
	}
	if (bCage) { return; }

	const float Wave = 1.f - FMath::Square(1.f - Clamp01(T * Speed / (Reach * 1.55f)));
	if (UMaterialInstanceDynamic* Rime = K.Looks.Num() > 1 ? K.Looks[1] : nullptr)
	{
		Rime->SetScalarParameterValue(TEXT("Reach"), 1.f - FMath::Square(1.f - Clamp01(T / .85f)));
		Rime->SetScalarParameterValue(TEXT("Melt"), Ease((T - Break - .5f) / 2.6f));
	}
	// The front itself: torn white air right above the ground, gone in a moment.
	const float Front = 1.f - Ease((T - .16f) / .4f);
	for (int32 J = 0; J < 9 && Front > .01f; ++J)
	{
		C.Strip(K.Cloth[UArcanaKit::Wisps], 16, 5.f + 105.f * Wave, FLinearColor(.92f, .96f, 1.f), .44f * Front * Ease((Wave - .10f) / .35f), [&](float U)
		{
			return P + Circle(J * .698f + (U - .5f) * .95f) * (Reach * 1.12f * Wave + 26.f * FMath::Sin(U * 11.f + J * 2.f)) + Up * (24.f + 26.f * Wave * (1.f + FMath::Sin(U * 7.f + J)));
		}, 0.f);
	}
	// Freezing air is heavy: it pours outwards and lies there, rolling.
	for (int32 I = 0; I < 30; ++I)
	{
		const float Last = 2.2f + 1.5f * Rnd(I), V = Clamp01(T / Last);
		if (V >= 1.f) { continue; }
		const float R = 62.f + 120.f * FMath::Sqrt(V), D = Reach * (I < 20 ? .30f + .92f * Wave + .16f * V : .55f * Wave + .12f * V) * (.78f + .32f * Rnd(I + 3));
		const FVector At = P + Circle(I * 2.39996f + .22f * V) * D;
		const float Clear = Ease((float(FVector::Dist(At, C.Eye)) - 180.f) / 260.f);
		// Set into the ground a little: only its back shows, low and wide.
		K.Roll(C, At - Up * (R * .30f), R, .28f + .62f * V, .36f * Clear * Ease(V / .05f) * (1.f - Ease((V - .2f) / .8f)), 1.f, I);
	}
	C.Flare(P + Up * 40.f, 220.f, FLinearColor(.6f, .82f, 1.f), .5f * (1.f - Ease(T / .16f)));
	C.Embers(P + Up * 30.f, 60, 1650.f, T, FLinearColor(.80f, .92f, 1.f), Up * .25f, P.Z + 3.f, 7, 1.f);
	for (int32 I = 0; I < 40 && T < 4.f; ++I)
	{
		const float V = FMath::Frac(T * (.22f + .25f * Rnd(I)) + Rnd(I * 7));
		C.Glint(P + Circle(I * 2.4f + V) * (Reach * Rnd(I + 3) * Wave) + Up * (20.f + V * 190.f), 3.6f, Silk, .8f * FMath::Sin(PI * V) * Rnd(I + FMath::FloorToInt(T * 9.f)));
	}
	Glow(P + Up * 170.f, FLinearColor(.66f, .84f, 1.f), 4.2f * FMath::Exp(-T * 5.f) + .7f * (1.f - Ease((T - Break) / .6f)), 1000.f);
}
