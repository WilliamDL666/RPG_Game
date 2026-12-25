#include "EnergyFx.h"

#include "Components/DecalComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "HeroCinema.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "ProceduralMeshComponent.h"

// The street answering a blow: the wave runs out under the asphalt, throws the plates up one after the other and drops them again, broken.

namespace
{
	constexpr float EnFall = 1500.f;
	const FLinearColor EnGrime(.215f, .197f, .175f);
	TArray<TWeakObjectPtr<AEnergyFx>> EnBroken; // quakes whose plates still lie about

	// Several waves started together are one wave.
	double EnWaveTime = -1.;
	FVector EnWaveAt = FVector::ZeroVector;
	float EnWaveSize = 0.f;
	bool EnFresh(const UWorld* World, const FVector& At, float Size)
	{
		const double Now = World->GetTimeSeconds();
		const bool bSame = Now >= EnWaveTime && Now - EnWaveTime < .25 && FVector::DistSquared(EnWaveAt, At) < FMath::Square(600.) && Size < EnWaveSize * 1.3f;
		if (!bSame) { EnWaveTime = Now; EnWaveAt = At; EnWaveSize = Size; }
		return !bSame;
	}

	/** Pushes shared corners about the same way for both neighbours, so cracks wander instead of running straight. */
	FVector2D EnWander(const FVector2D& P)
	{
		return P + FVector2D(FMath::PerlinNoise2D(P * .031), FMath::PerlinNoise2D(P * .031 + FVector2D(37.3, 11.9))) * 15.
			+ FVector2D(FMath::PerlinNoise2D(P * .11), FMath::PerlinNoise2D(P * .11 + FVector2D(7.7, 91.2))) * 5.;
	}
}

AEnergyFx* AEnergyFx::Quake(AActor* Causer, const FVector& Feet, float Scale)
{
	if (!IsValid(Causer)) { return nullptr; }
	AEnergyFx* Fx = Make(EKind::Quake, Causer->GetWorld(), Feet, Causer, Scale > .45f ? 11.f : 6.f);
	EnFresh(Causer->GetWorld(), Feet, 900.f);
	if (Fx) { Fx->Scale = Scale; Fx->StartQuake(); }
	return Fx;
}

void AEnergyFx::StartQuake()
{
	FVector Floor, Up;
	bGrounded = Ground(Start, 70.f, 160.f, Floor, Up);
	if (bGrounded) { Start = Floor; Facing = Up; }
	FloorZ = Start.Z;
	Range = 90.f + 430.f * Scale;
	AHeroCinema::Impact(this, Start, .95f * Scale);
	if (!bGrounded) { Life = .6f; return; }

	const AHeroCinema* Cam = AHeroCinema::Get(this);
	const float Far = Cam ? FVector::Dist(Cam->GetCameraLocation(), Start) : 0.f;
	if (Far < 4200.f) { Break(Range); }
	AddDust(Start, Facing, false, Range * 1.5f + 120.f, EnGrime);
	const int32 Stones = FMath::RoundToInt(FMath::Lerp(14.f, 58.f, FMath::Min(1.f, Scale)));
	for (int32 K = 0; K < Stones; ++K)
	{
		const float A = Rand(0.f, 2.f * PI), Q = FMath::Sqrt(Rand(.01f, 1.f)), R = Q * Range * .82f;
		const FVector Out(FMath::Cos(A), FMath::Sin(A), 0);
		const float Size = FMath::Pow(Rand(0.f, 1.f), 3.f) * 17.f + 2.6f;
		Rock(Start + Out * R + FVector(0, 0, 4), Out * Rand(70.f, 420.f) + FVector(0, 0, Rand(170.f, 560.f) * (1.15f - .5f * Q) * FMath::Sqrt(Scale)), Size, 0.f, Rand(.05f, .8f), R / 2100.f);
	}
	if (Scale > .6f) { FindWalls(1700.f, 420.f, 1050.f, 14); }
}

void AEnergyFx::Break(float Reach)
{
	UWorld* World = GetWorld();
	EnBroken.RemoveAll([World](const TWeakObjectPtr<AEnergyFx>& Q) { return !Q.IsValid() || Q->GetWorld() != World; });
	for (int32 K = EnBroken.Num() - 1; K >= 0; --K)
	{
		// Street that is already broken here goes away under the new dust.
		if (FVector::Dist(EnBroken[K]->Start, Start) < Reach + EnBroken[K]->Range * .5f || EnBroken.Num() - K > 3) { EnBroken[K]->Life = FMath::Min(EnBroken[K]->Life, EnBroken[K]->Age + .3f); EnBroken.RemoveAt(K); }
	}
	EnBroken.Add(this);

	const int32 Count = FMath::RoundToInt(FMath::Lerp(34.f, 124.f, FMath::Clamp((Reach - 200.f) / 320.f, 0.f, 1.f)));
	TArray<FVector2D> Seeds;
	for (int32 K = 0; K < Count; ++K)
	{
		const float Q = FMath::Pow((K + .6f) / Count, .66f), A = K * 2.39996f + Rand(-.28f, .28f);
		Seeds.Add(FVector2D(FMath::Cos(A), FMath::Sin(A)) * (Q * Reach * Rand(.94f, 1.05f)));
	}
	for (int32 K = 0; K < Count; ++K)
	{
		const FVector2D S = Seeds[K];
		const float R = S.Size();
		if (R > Reach * .8f && Rand(0.f, 1.f) < (R / Reach - .8f) * 2.6f) { continue; } // a ragged edge
		FVector Floor, Up;
		if (!Ground(Start + FVector(S, 0), 60.f, 90.f, Floor, Up) || FMath::Abs(Floor.Z - Start.Z) > 42. || Up.Z < .93) { continue; }
		// Its cell of the crack pattern: everything nearer to this seed than to any other.
		const float Wide = 60.f + R * .11f;
		TArray<FVector2D, TInlineAllocator<24>> Cell, Cut;
		for (int32 J = 0; J < 9; ++J) { const float A = J * 2.f * PI / 9.f + K; Cell.Add(S + FVector2D(FMath::Cos(A), FMath::Sin(A)) * Wide); }
		for (int32 J = 0; J < Count && Cell.Num() > 2; ++J)
		{
			const FVector2D D = Seeds[J] - S;
			const double Gap = D.Size();
			if (J == K || Gap > Wide * 2.f || Gap < .01) { continue; }
			const FVector2D N = D / Gap;
			const double Limit = N.Dot(S) + Gap * .5;
			Cut.Reset();
			for (int32 E = 0; E < Cell.Num(); ++E)
			{
				const FVector2D& A = Cell[E];
				const FVector2D& B = Cell[(E + 1) % Cell.Num()];
				const double DA = N.Dot(A) - Limit, DB = N.Dot(B) - Limit;
				if (DA <= 0.) { Cut.Add(A); }
				if (DA * DB < 0.) { Cut.Add(A + (B - A) * (DA / (DA - DB))); }
			}
			Cell = Cut;
		}
		if (Cell.Num() < 3) { continue; }
		FEnPlate Plate;
		const FVector2D Home = EnWander(S);
		Plate.Home = FVector(Start.X + Home.X, Start.Y + Home.Y, Floor.Z);
		const float Seam = Rand(.9f, 2.1f);
		for (int32 E = 0; E < Cell.Num(); ++E)
		{
			const FVector2D A = Cell[E], B = Cell[(E + 1) % Cell.Num()];
			const int32 Parts = FMath::Clamp(int32((B - A).Size() / 15.), 1, 4);
			for (int32 J = 0; J < Parts; ++J)
			{
				FVector2D P = EnWander(A + (B - A) * (double(J) / Parts)) - Home;
				const double L = P.Size();
				Plate.Rim.Add(P * FMath::Max(.3, 1. - Seam / FMath::Max(L, 1.)));
			}
		}
		if (Plate.Rim.Num() & 1) { Plate.Rim.Add((Plate.Rim.Last() + Plate.Rim[0]) * .5); } // the top is made of pairs of triangles
		const FVector Out = R > 1.f ? FVector(S / R, 0) : FVector(1, 0, 0);
		const float Lip = 120.f * FMath::Max(.6f, Scale), Near = FMath::Exp(-FMath::Square((R - Lip) / 62.f));
		Plate.Hinge = ((Out ^ FVector::UpVector) + RandDir() * .22).GetSafeNormal();
		Plate.When = R / (1500.f + 700.f * Scale);
		Plate.Leap = FMath::Sqrt(2.f * EnFall * FMath::Lerp(34.f, 7.f, FMath::Min(1.f, R / Reach)) * Rand(.45f, 1.35f) * FMath::Max(.4f, Scale));
		Plate.Tilt = -Rand(5.f, 21.f) * (1.2f - .6f * R / Reach);
		Plate.Rest = 1.1f + Rand(0.f, 1.8f) + 12.f * Near * Rand(.65f, 1.2f) * FMath::Min(1.f, Scale + .2f);
		Plate.RestTilt = Rand(-2.4f, 2.4f) + 11.f * FMath::Clamp((Lip - R) / 55.f, -1.f, 1.f) * FMath::Exp(-FMath::Square((R - Lip) / 95.f)) * FMath::Min(1.f, Scale + .2f);
		Plate.Thick = Rand(6.5f, 11.f);
		Plate.Seed = Rand(.2f, 1.f);
		Plates.Add(MoveTemp(Plate));
	}
	if (Plates.IsEmpty()) { return; }

	// The plates wear a picture of this very spot, taken once from above before it breaks: lane paint, manholes and all.
	StreetMap = NewObject<UTextureRenderTarget2D>(this);
	StreetMap->RenderTargetFormat = RTF_RGBA16f;
	StreetMap->ClearColor = FLinearColor(.1f, .1f, .1f, 1.f);
	StreetMap->bAutoGenerateMips = false;
	StreetMap->InitAutoFormat(Reach > 330.f ? 1024 : 512, Reach > 330.f ? 1024 : 512);
	StreetMap->UpdateResourceImmediate(true);
	Street = NewObject<USceneCaptureComponent2D>(this);
	Street->SetupAttachment(Skin);
	Street->ProjectionType = ECameraProjectionMode::Orthographic;
	Street->OrthoWidth = Reach * 2.3f;
	Street->CaptureSource = SCS_BaseColor;
	Street->bCaptureEveryFrame = false;
	Street->bCaptureOnMovement = false;
	Street->bRenderInMainRenderer = true;
	Street->TextureTarget = StreetMap;
	for (TActorIterator<APawn> It(World); It; ++It) { Street->HiddenActors.Add(*It); }
	for (TActorIterator<AEnergyFx> It(World); It; ++It) { Street->HiddenActors.Add(*It); }
	Street->SetWorldLocationAndRotation(Start + FVector(0, 0, 230), FRotator(-90, 0, 0));
	Street->RegisterComponent();
	Street->CaptureSceneDeferred();
	PlateLook = UMaterialInstanceDynamic::Create(Slabs->GetMaterial(0), this);
	PlateLook->SetTextureParameterValue(TEXT("Street"), StreetMap);
	PlateLook->SetScalarParameterValue(TEXT("Has"), 1.f);
	Slabs->SetMaterial(0, PlateLook);
	Slabs->SetBoundsScale(1.5f);
	Stain = Mark(TEXT("M_EnBed"), Start, FVector::UpVector, Reach * 1.02f, 15.f, nullptr, MarkLook);
	if (MarkLook) { MarkLook->SetScalarParameterValue(TEXT("Front"), 0.f); }
}

void AEnergyFx::DrawPlates()
{
	if (Plates.IsEmpty() || !bPlatesMoved) { return; }
	const float Leave = 1.f - Ramp(0.f, 1.3f, Life - Age);
	bPlatesMoved = Leave > 0.f;
	Tops.Reset();
	const FVector O = GetActorLocation();
	const double Map = 1. / Street->OrthoWidth;
	for (const FEnPlate& P : Plates)
	{
		const float A = Age - P.When;
		if (A < 0.f) { bPlatesMoved = true; continue; }
		const float Up = 2.f * P.Leap / EnFall, Second = P.Leap * .27f, Up2 = 2.f * Second / EnFall, U = FMath::Min(1.f, A / Up), B = A - Up;
		float Z = A < Up ? P.Leap * A - .5f * EnFall * A * A : B < Up2 ? Second * B - .5f * EnFall * B * B : 0.f;
		float Lean = P.Tilt * FMath::Sin(PI * U) * (1.f - .25f * U) + P.RestTilt * U * U;
		if (B > 0.f && B < Up2) { Lean += P.Tilt * .16f * FMath::Sin(PI * B / Up2); }
		if (B < Up2) { bPlatesMoved = true; }
		Z += P.Rest * U * U - Leave * (P.Rest + 7.f);
		const FQuat Q(P.Hinge, FMath::DegreesToRadians(Lean * (1.f - Leave)));
		const FVector Mid = P.Home - O + FVector(0, 0, Z), N = Q.GetUpVector(), Under = N * P.Thick;
		const int32 Num = P.Rim.Num();
		TArray<FVector, TInlineAllocator<40>> Edge;
		TArray<FVector2D, TInlineAllocator<40>> Uv;
		auto Where = [&](const FVector2D& L) { return FVector2D(.5 + (P.Home.Y + L.Y - Start.Y) * Map, .5 - (P.Home.X + L.X - Start.X) * Map); };
		for (const FVector2D& L : P.Rim) { Edge.Add(Mid + Q.RotateVector(FVector(L, 0))); Uv.Add(Where(L)); }
		const FVector2D MidUv = Where(FVector2D::ZeroVector);
		const FColor Inner(0, 255, 0), Worn(0, 214, 0), Side(255, uint8(P.Seed * 235.f), 0), Deep(255, uint8(P.Seed * 90.f), 0);
		for (int32 K = 0; K < Num; K += 2)
		{
			const int32 K1 = (K + 1) % Num, K2 = (K + 2) % Num;
			Tops.V.Append({ Mid, Edge[K2], Edge[K1], Edge[K] });
			Tops.N.Append({ N, N, N, N });
			Tops.UV.Append({ MidUv, Uv[K2], Uv[K1], Uv[K] });
			Tops.C.Append({ Inner, Worn, Worn, Worn });
		}
		double Along = P.Seed * 7.;
		for (int32 K = 0; K < Num; ++K)
		{
			const int32 K1 = (K + 1) % Num;
			const FVector D = Edge[K1] - Edge[K], Out = (D ^ N).GetSafeNormal();
			const double Next = Along + D.Size() / 26.;
			const FVector Taper = Out * -2.6;
			Tops.V.Append({ Edge[K], Edge[K1], Edge[K1] - Under + Taper, Edge[K] - Under + Taper });
			Tops.N.Append({ Out, Out, Out, Out });
			Tops.UV.Append({ FVector2D(Along, 0), FVector2D(Next, 0), FVector2D(Next, P.Thick / 26.), FVector2D(Along, P.Thick / 26.) });
			Tops.C.Append({ Side, Side, Deep, Deep });
			Along = Next;
		}
	}
	Tops.Flush(Slabs, 0);
}

void AEnergyFx::FindWalls(float Reach, float Lowest, float Highest, int32 Count)
{
	const FCollisionQueryParams Query(SCENE_QUERY_STAT(EnergyWalls), false, Source.Get());
	for (int32 K = 0; K < Count; ++K)
	{
		const float A = (K + Rand(-.3f, .3f)) * 2.f * PI / Count;
		const FVector From = Start + FVector(0, 0, Rand(Lowest, Highest)), Way(FMath::Cos(A), FMath::Sin(A), 0);
		FHitResult Wall;
		if (!GetWorld()->LineTraceSingleByChannel(Wall, From, From + Way * Reach, ECC_Visibility, Query) || Wall.bStartPenetrating || FMath::Abs(Wall.ImpactNormal.Z) > .35) { continue; }
		const FVector N = Wall.ImpactNormal.GetSafeNormal2D();
		Falls.Add({ Wall.ImpactPoint + N * 16. + FVector(0, 0, 60), N ^ FVector::UpVector, Rand(130.f, 330.f), Rand(380.f, 760.f), Wall.Distance / 2400.f + Rand(0.f, .16f), Rand(0.f, 1.f) });
	}
}

void AEnergyFx::DrawVeils()
{
	const FVector O = GetActorLocation(), Down(0, 0, -1);
	const FColor Dust = FLinearColor(.40f, .35f, .29f, 1.f).ToFColor(false);
	auto Card = [&](const FVector& Top, const FVector& Side, const FVector& Fallen, const FVector2D& Look, float Alpha)
	{
		VeilQuads.V.Append({ Top - Side - O, Top + Side - O, Top + Side + Fallen - O, Top - Side + Fallen - O });
		VeilQuads.UV.Append({ FVector2D(0, 0), FVector2D(1, 0), FVector2D(1, 1), FVector2D(0, 1) });
		VeilQuads.Kind.Append({ Look, Look, Look, Look });
		FColor C = Dust;
		C.A = uint8(FMath::Clamp(Alpha, 0.f, 1.f) * 255.f);
		VeilQuads.C.Append({ C, C, C, C });
	};
	for (const FEnVeil& F : Falls)
	{
		const float A = Age - F.When;
		if (A <= 0.f || A > 3.2f) { continue; }
		Card(F.Top + Down * (30.f * A), F.Side * F.Width * (.5f + .08f * A), Down * (F.Drop * FMath::Min(1.f, .15f + A * 1.1f)), FVector2D(0, F.Seed), .62f * Ramp(0.f, .18f, A) * (1.f - Ramp(.9f, 3.f, A)));
		// Grit runs ahead of it.
		FRandomStream Same(int32(F.Seed * 1e6f));
		for (int32 K = 0; K < 12; ++K)
		{
			const float B = A - Same.FRandRange(0.f, .5f), X = Same.FRandRange(-.46f, .46f), W = Same.FRandRange(.5f, 1.5f), Jump = Same.FRandRange(20.f, 90.f);
			const float Dropped = 480.f * B * B;
			if (B <= 0.f || F.Top.Z - Dropped < FloorZ) { continue; }
			const FVector P = F.Top + F.Side * (X * F.Width) + (FVector::UpVector ^ F.Side) * (Jump * B) + Down * Dropped;
			Card(P, ViewRight * W, Down * (4.f + 960.f * B * .02f), FVector2D(1, 0), .85f);
		}
	}
}

void AEnergyFx::TickQuake()
{
	const float T = Age, S = Scale;
	const float Run = 1.f - FMath::Exp(-T / .24f), Front = 40.f + (Range * 1.42f) * Run;
	DrawPlates();
	DrawVeils();
	if (MarkLook)
	{
		// Plates start as the wave reaches them, so the torn bed must not show ahead of it.
		MarkLook->SetScalarParameterValue(TEXT("Front"), T * (1500.f + 700.f * S) / (Range * 1.02f));
		MarkLook->SetScalarParameterValue(TEXT("Heat"), T < .26f ? .95f * (1.f - Ramp(.05f, .25f, T)) : 0.f);
		MarkLook->SetScalarParameterValue(TEXT("Fade"), Ramp(0.f, 1.2f, Life - Age - .15f));
	}
	if (T < .42f)
	{
		const float Press = (1.f - Ramp(.06f, .4f, T)) * Ramp(0.f, .03f, T);
		AirRing(Start + Facing * 4., Facing, Front, 26.f + 62.f * Run * FMath::Max(.5f, S), .05f * Press * FMath::Min(1.f, S + .3f));
	}
	if (T < .3f) { Lamp(0, Start + Facing * 26., FLinearColor(1.f, .80f, .56f), 1.5f * S * (1.f - Ramp(.04f, .24f, T)), Range * 1.25f); }
	const float D = FMath::Sqrt(FMath::Clamp(S, .2f, 1.3f)), Slow = 1.f - FMath::Exp(-T / .34f);
	if (T < 2.6f)
	{
		SetDust(0, 50.f + (Range * 1.38f) * Slow, (130.f + 210.f * Ramp(0.f, .5f, T)) * D, (40.f + 34.f * Ramp(0.f, .5f, T)) * D, T,
			.038f * (1.f - Ramp(.30f, 2.5f, T)), .40f + .58f * Ramp(.15f, 2.1f, T));
	}
	else if (Stage == 0) { Stage = 1; SetDust(0, 1.f, 1.f, 1.f, 0.f, 0.f, 1.f); }
}

AEnergyFx* AEnergyFx::Crash(AActor* Causer, const FVector& At, const FVector& Normal, float Range)
{
	if (!IsValid(Causer)) { return nullptr; }
	if (Normal.Z > .72) { return Quake(Causer, At, FMath::Clamp(Range / 640.f, .4f, .8f)); }
	AEnergyFx* Fx = Make(EKind::Crash, Causer->GetWorld(), At, Causer, 5.f);
	if (!Fx) { return nullptr; }
	Fx->Facing = Normal.GetSafeNormal(SMALL_NUMBER, FVector::UpVector);
	Fx->Range = Range;
	FVector Floor, Up;
	Fx->FloorZ = Fx->Ground(At + Fx->Facing * 40., 30.f, 900.f, Floor, Up) ? Floor.Z : At.Z - 900.;
	// A ragged puff, not a sheet: it may as well be a lamp post that was hit.
	Fx->AddDust(At + Fx->Facing * 26. - FVector(0, 0, 70), FVector::UpVector, true, 200.f, FLinearColor(.22f, .20f, .178f));
	for (int32 K = 0; K < 30; ++K)
	{
		const FVector Dir = (Fx->Facing * Fx->Rand(.4f, 1.6f) + Fx->RandDir()).GetSafeNormal();
		Fx->Rock(At + Fx->Facing * 8. + Fx->RandDir() * 26., Dir * Fx->Rand(140.f, 620.f) + FVector(0, 0, Fx->Rand(0.f, 260.f)), 2.4f + 12.f * FMath::Pow(Fx->Rand(0.f, 1.f), 2.6f), 0.f, Fx->Rand(.3f, .9f));
	}
	AHeroCinema::Impact(Causer, At, .6f);
	return Fx;
}

void AEnergyFx::TickCrash()
{
	const float T = Age, Run = 1.f - FMath::Exp(-T / .16f);
	if (T < .3f) { AirRing(Start + Facing * 6., Facing, 20.f + 260.f * Run, 20.f + 34.f * Run, .034f * (1.f - Ramp(.05f, .28f, T))); }
	if (T < 2.f) { SetDust(0, 26.f + 70.f * Run + 22.f * T, 10.f, 110.f + 90.f * Run + 24.f * T, T, .019f * Ramp(0.f, .05f, T) * (1.f - Ramp(.15f, 1.9f, T)), .56f + .42f * Ramp(.1f, 1.7f, T)); }
	else if (Stage == 0) { Stage = 1; SetDust(0, 1.f, 1.f, 1.f, 0.f, 0.f, 1.f); }
}

AEnergyFx* AEnergyFx::Front(UWorld* World, const FVector& At, float Size)
{
	if (!World || !EnFresh(World, At, Size)) { return nullptr; }
	AEnergyFx* Fx = Make(EKind::Front, World, At, nullptr, 2.2f);
	if (!Fx) { return nullptr; }
	Fx->Range = Size;
	FVector Floor, Up;
	Fx->bGrounded = Fx->Ground(At, 40.f, 190.f, Floor, Up);
	if (Fx->bGrounded) { Fx->Start = Floor; Fx->Facing = Up; }
	else { Fx->Life = .5f; }
	Fx->FloorZ = Fx->Start.Z;
	if (Fx->bGrounded && Size > 150.f) { Fx->AddDust(Fx->Start, Up, false, FMath::Min(Size, 900.f) * 1.1f, EnGrime); }
	return Fx;
}

void AEnergyFx::TickFront()
{
	const float T = Age, Run = 1.f - FMath::Exp(-T / .2f), Big = FMath::Clamp(Range / 700.f, .2f, 1.3f);
	if (T < .4f) { AirRing(Start + Facing * 3., Facing, 20.f + Range * 1.05f * Run, (14.f + 50.f * Run) * FMath::Sqrt(Big), .036f * FMath::Min(1.f, .5f + Big) * (1.f - Ramp(.06f, .38f, T)), bGrounded ? 0.f : -PI * .5f); }
	if (bGrounded)
	{
		SetDust(0, 20.f + FMath::Min(Range, 900.f) * .86f * (1.f - FMath::Exp(-T / .3f)), 60.f + 230.f * Big, 20.f + 62.f * Big, T, (.013f + .012f * FMath::Min(1.f, Big)) * (1.f - Ramp(.25f, 1.9f, T)), .42f + .55f * Ramp(.15f, 1.7f, T));
	}
}
