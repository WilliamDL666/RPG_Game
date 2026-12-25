#include "ArcanaKit.h"
#include "PowerCanvas.h"
#include "GroundScar.h"
#include "HeroCinema.h"

#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "GameFramework/Character.h"
#include "Materials/MaterialInstanceDynamic.h"

// The Aegis field, the orbiting blades and the chain of lightning.

UArcanaKit& APowerEffect::Tools()
{
	if (!Kit) { Kit = NewObject<UArcanaKit>(this); }
	return *Kit;
}

void APowerEffect::DrawAegis(FPowerCanvas& C)
{
	using namespace PowerArt;
	UArcanaKit& K = Tools();
	const float T = C.T;
	const FVector Body = Source.IsValid() ? Source->GetActorLocation() : C.Origin;
	const FVector Centre = Body + Up * 6.f;
	constexpr float R = 178.f;
	const float Floor = Body.Z - 90.f;
	// Drawn before any dust: it shows the street through itself, and the dust belongs on top of that.
	if (K.Parts.IsEmpty()) { K.AddPart(TEXT("SM_FxDome"), K.Dye(TEXT("M_ArAegis")))->SetTranslucentSortPriority(-5); }
	UMaterialInstanceDynamic* Look = K.Looks[0];

	// Raised from the street upwards in a third of a second; it comes down the same way.
	const float Close = Clamp01((Lifetime - Age) / FMath::Max(.05f, FadeTime));
	const float Rise = FMath::Min(1.f - FMath::Square(1.f - Clamp01(T / .32f)), Close);
	const float Tired = Lifetime - Age < 1.f ? .72f + .28f * FMath::Sin(Age * 24.f) : 1.f;
	const FLinearColor Hue = FMath::Lerp(AuraHue, FLinearColor::White, .35f);
	K.Parts[0]->SetWorldTransform(FTransform(FQuat::Identity, Centre, FVector(R / 50.f)));
	if (Look)
	{
		Look->SetScalarParameterValue(TEXT("Rise"), Rise);
		Look->SetVectorParameterValue(TEXT("Ball"), FLinearColor(Centre.X, Centre.Y, Centre.Z, R));
		Look->SetVectorParameterValue(TEXT("Hue"), FLinearColor(Hue.R, Hue.G, Hue.B, Tired));
		static const FName Names[] = { TEXT("Hit0"), TEXT("Hit1"), TEXT("Hit2") };
		for (int32 I = 0; I < 3; ++I)
		{
			const int32 J = K.Blows.Num() - 1 - I;
			Look->SetVectorParameterValue(Names[I], J >= 0 ? FLinearColor(K.Blows[J].Way.X, K.Blows[J].Way.Y, K.Blows[J].Way.Z, T - K.Blows[J].Start) : FLinearColor(0.f, 0.f, 1.f, 9.f));
		}
	}
	float Flash = 0.f;
	FVector Spot = Centre + Up * 40.f;
	const FLinearColor Steel(1.f, .80f, .52f);
	while (K.Blows.Num() > 3) { K.Blows.RemoveAt(0, 1, EAllowShrinking::No); }
	for (FArcanaBlow& B : K.Blows)
	{
		const float A = T - B.Start;
		if (A > 1.6f) { continue; }
		const FVector At = Centre + B.Way * R;
		if (!B.bDone) { B.bDone = true; AHeroCinema::Impact(this, At, .32f); }
		const float F = FMath::Exp(-A * 13.f);
		if (F > Flash) { Flash = F; Spot = At + B.Way * 24.f; }
		C.Flare(At, 54.f, Hue, .9f * F);
		C.Embers(At, 24, 760.f, A, Steel, B.Way * .9f, Floor, int32(B.Start * 40.f), .55f);
		// Hot grit runs down the curve of the field and drops off where it meets the street.
		const float Theta = FMath::Acos(FMath::Clamp(float(B.Way.Z), -1.f, 1.f)), Phi = FMath::Atan2(float(B.Way.Y), float(B.Way.X));
		const float Last = FMath::Acos(FMath::Clamp((Floor - float(Centre.Z)) / R, -1.f, 1.f));
		for (int32 I = 0; I < 30; ++I)
		{
			const float Q = A - .16f * Rnd(I + 5);
			if (Q <= 0.f || Q > .5f + .7f * Rnd(I + 11)) { continue; }
			const float Way = 6.28f * Rnd(I * 3), Out = (.05f + .22f * Rnd(I + 2)) * (1.f - FMath::Exp(-9.f * Q));
			auto Path = [&](float S)
			{
				S = FMath::Max(0.f, S);
				const float Down = FMath::Min(Last, Theta + Out * FMath::Cos(Way) + S * (.15f + .5f * Rnd(I + 7)) + 1.7f * S * S);
				const float Round = Phi + Out * FMath::Sin(Way) / FMath::Max(.35f, FMath::Sin(Theta)) + .05f * FMath::Sin(S * 17.f + I);
				return Centre + (Circle(Round) * FMath::Sin(Down) + Up * FMath::Cos(Down)) * (R + 1.5f);
			};
			C.Thread(Path(Q), Path(Q - .035f), .9f + .8f * Rnd(I), Steel, .95f * (1.f - Q / 1.2f), .9f);
		}
	}
	// Dust and grit leave when it slams down, and keep creeping outwards while it stands.
	const float Slam = Clamp01(T / 1.15f);
	if (Slam < 1.f)
	{
		for (int32 I = 0; I < 18; ++I)
		{
			const float Out = 1.f - FMath::Exp(-3.6f * T);
			K.Roll(C, FVector(Body.X, Body.Y, Floor) + Circle(I * .349f + .2f * Rnd(I)) * (R * .8f + (90.f + 170.f * Rnd(I)) * Out), 34.f + 66.f * Out, .12f + .62f * Slam, .72f * FMath::Square(1.f - Slam) * Ease(T / .07f), .85f, I);
		}
		for (int32 I = 0; I < 40; ++I)
		{
			const float U = Clamp01(T / (.45f + .6f * Rnd(I)));
			if (U >= 1.f) { continue; }
			const float Out = R * .84f + (110.f + 300.f * Rnd(I + 3)) * (1.f - FMath::Square(1.f - U));
			C.Rock(Body + Circle(I * 2.4f) * Out + Up * (-88.f + (30.f + 90.f * Rnd(I + 9)) * U * (1.f - U) * 2.f), (1.5f + 4.f * Rnd(I + 6)) * (1.f - Ease((U - .8f) / .2f)), I, T * 11.f);
		}
	}
	// As long as it stands the air under its rim is pressed outwards: low dust rolls away from the contact line, grit hops ahead of it.
	const float Hold = Ease(T / .5f) * Close;
	for (int32 I = 0; I < 22; ++I)
	{
		const float Run = T * (.50f + .22f * Rnd(I + 3)) + Rnd(I * 5), U = FMath::Frac(Run);
		const FVector Way = Circle(I * .2856f + 1.3f * FMath::FloorToInt(Run));
		K.Roll(C, FVector(Body.X, Body.Y, Floor) + Way * (R * .84f + 120.f * (1.f - FMath::Square(1.f - U))) - Up * (13.f + 17.f * U), 34.f + 46.f * U, .30f + .55f * U, .58f * FMath::Sin(PI * FMath::Sqrt(U)) * Hold, .85f, I);
	}
	// The pressed air itself: torn arcs of dust that peel off the contact line and run out over the street.
	for (int32 I = 0; I < 9; ++I)
	{
		const float Run = T * (.62f + .30f * Rnd(I + 21)) + Rnd(I * 17), U = FMath::Frac(Run);
		const float Way = I * .698f + 1.9f * FMath::FloorToInt(Run), Span = .55f + .5f * Rnd(I + 13);
		C.Strip(K.Cloth[UArcanaKit::Wisps], 14, 13.f + 30.f * U, FLinearColor(.62f, .57f, .49f), .62f * FMath::Sin(PI * FMath::Pow(U, .6f)) * Hold, [&](float V)
		{
			return FVector(Body.X, Body.Y, Floor) + Circle(Way + (V - .5f) * Span) * (R * .87f + 150.f * (1.f - FMath::Square(1.f - U)) + 9.f * FMath::Sin(V * 9.f + I)) + Up * (7.f + 15.f * U);
		}, 0.f);
	}
	for (int32 I = 0; I < 26; ++I)
	{
		const float Run = T * (.8f + .7f * Rnd(I + 2)) + Rnd(I * 11), U = FMath::Frac(Run);
		const FVector Way = Circle(I * 2.39996f + 2.1f * FMath::FloorToInt(Run));
		C.Rock(FVector(Body.X, Body.Y, Floor) + Way * (R * .85f + (60.f + 110.f * Rnd(I)) * U) + Up * (1.5f + 26.f * Rnd(I + 9) * FMath::Abs(FMath::Sin(U * 7.f)) * (1.f - U)), (1.2f + 1.8f * Rnd(I + 6)) * Hold * Ease(U / .08f) * (1.f - Ease((U - .8f) / .2f)), I, Run * 9.f);
	}
	if (!bMarked) { bMarked = true; AHeroCinema::Impact(this, Body - Up * 70.f, .34f); }
	Glow(FMath::Lerp(Centre + Up * 30.f, Spot, FMath::Min(1.f, Flash * 3.f)), Hue, .85f * Rise * Tired + 7.f * Flash + 2.6f * FMath::Exp(-T * 7.f), 500.f);
}

void APowerEffect::DrawBlades(FPowerCanvas& C)
{
	using namespace PowerArt;
	UArcanaKit& K = Tools();
	constexpr int32 Count = 7;
	const float T = C.T;
	const FVector Body = Source.IsValid() ? Source->GetActorLocation() : C.Origin;
	if (K.Parts.IsEmpty())
	{
		for (int32 I = 0; I < Count; ++I) { K.AddPart(TEXT("SM_FxBlade"), K.Dye(TEXT("M_ArBlade")), true); }
	}
	TArray<FSample>& Trace = History[0];
	Trace.Add({ Body, T });
	while (Trace.Num() > 2 && T - Trace[0].Time > .4f) { Trace.RemoveAt(0, 1, EAllowShrinking::No); }
	auto BodyAt = [&](float S)
	{
		for (int32 I = Trace.Num() - 1; I > 0; --I)
		{
			if (Trace[I - 1].Time <= S) { return FMath::Lerp(Trace[I - 1].Position, Trace[I].Position, double(Clamp01((S - Trace[I - 1].Time) / FMath::Max(.001f, Trace[I].Time - Trace[I - 1].Time)))); }
		}
		return Trace[0].Position;
	};
	// Seven swords standing round the hero, points up and swept back, each at a height of its own. The ring leans towards the camera so that none
	// hides behind him, and no blade is ever shown edge-on. A blow sends the nearest free one out of the ring, through the target and back.
	constexpr float Dart = .34f;
	const float End = Lifetime - FadeTime;
	const FVector Watch = (C.Eye - Body).GetSafeNormal2D();
	// A blade is only a hand wide: the usual blur would leave nothing of it but a smear.
	if (AHeroCinema* Cam = AHeroCinema::Get(this)) { Cam->Still(.85f); }
	auto Pose = [&](int32 I, float S)
	{
		const float Birth = Ease((S - .055f * I) / .36f), Fling = bEnding ? FMath::Square(Clamp01((S - End) / FadeTime)) : 0.f;
		const float A = S * 2.3f + I * 2.f * PI / Count - 1.7f * (1.f - Birth);
		const FVector Out = Circle(A), Along = Circle(A + HALF_PI);
		const float Reach = 26.f + 122.f * Birth + 26.f * FMath::Sin(PI * Birth) + 5.f * FMath::Sin(S * 1.7f + I * 2.f) + 520.f * Fling;
		const float High = FMath::Lerp(-52.f, 8.f * ((I * 3) % Count - 3) + 6.f * FMath::Sin(S * 1.9f + I * 1.7f) - 24.f * float(Out.Dot(Watch)), Birth);
		FVector At = BodyAt(S) + Out * Reach + Up * (High + 10.f + 90.f * Fling);
		FVector Long = (Up * .84f + Out * (.30f + .06f * FMath::Sin(S * 1.4f + I)) - Along * (.44f + .9f * (1.f - Birth))).GetSafeNormal();
		for (const FArcanaBlow& B : K.Blows)
		{
			const float U = (S - B.Start) / Dart;
			if (B.Slot != I || U <= 0.f || U >= 1.f) { continue; }
			const float Go = FMath::Sin(PI * FMath::Pow(U, .8f));
			const FVector To = (B.At - At).GetSafeNormal();
			Long = FMath::Lerp(Long, (To + Along * .35f).GetSafeNormal(), double(Ease(Go * 1.5f))).GetSafeNormal();
			At = FMath::Lerp(At, B.At - To * 20.f, double(Go * Go));
		}
		const FVector View = (At - C.Eye).GetSafeNormal();
		FVector Flat = View + Out * .78f;
		Flat = (Flat - Long * Flat.Dot(Long)).GetSafeNormal(SMALL_NUMBER, Out);
		const float Clear = Ease((float(FVector::Dist(At, C.Eye)) - 90.f) / 90.f);
		return FTransform(FRotationMatrix::MakeFromXZ(Long, Flat).ToQuat(), At, FVector(1.02f, 1.42f, 1.5f) * FMath::Max(.01f, (.3f + .7f * Birth) * (S > .055f * I ? 1.f : 0.f) * (1.f - .8f * Fling) * Clear));
	};
	const float Alive = Ease((Lifetime - Age) / FadeTime);
	float Clash = 0.f;
	FVector Spot = Body + Up * 20.f;
	for (int32 I = 0; I < Count; ++I)
	{
		const FTransform Now = Pose(I, T);
		K.Parts[I]->SetWorldTransform(Now);
		float Heat = FMath::Max(FMath::Exp(-FMath::Max(0.f, T - .055f * I) * 5.5f), 1.f - Alive);
		for (const FArcanaBlow& B : K.Blows) { if (B.Slot == I && T > B.Start + Dart * .4f) { Heat = FMath::Max(Heat, .75f * FMath::Exp(-(T - B.Start - Dart * .4f) * 9.f)); } }
		if (K.Looks[I])
		{
			K.Looks[I]->SetScalarParameterValue(TEXT("Heat"), Heat);
			// The edge that cuts the air is the hot one.
			K.Looks[I]->SetScalarParameterValue(TEXT("Lead"), float(Now.GetUnitAxis(EAxis::Y).Dot((Now.GetLocation() - Pose(I, T - .02f).GetLocation()).GetSafeNormal())));
		}
		// A short arc behind the edge: where the blade was a moment ago. Hardly there while it circles, bright when it strikes.
		float Speed = 0.f;
		for (const FArcanaBlow& B : K.Blows) { if (B.Slot == I && T > B.Start && T < B.Start + Dart + .1f) { Speed = 1.f; } }
		FPowerGeometry& Batch = K.Cloth[UArcanaKit::Sweeps];
		constexpr int32 Steps = 10;
		const FColor Data = FPowerCanvas::Color(FLinearColor(1.f, .60f, .28f), Alive * Ease((T - .055f * I - .1f) / .2f) * (.12f + .6f * Speed));
		for (int32 J = 0; J <= Steps; ++J)
		{
			const float U = float(J) / Steps;
			const FTransform Then = Pose(I, FMath::Max(0.f, T - U * (.045f + .055f * Speed)));
			const int32 N = Batch.Vertices.Num();
			Batch.Vertices.Append({ Then.TransformPosition(FVector(6.f, 0.f, 0.f)) - C.Origin, Then.TransformPosition(FVector(71.f, 0.f, 0.f)) - C.Origin });
			Batch.UV.Append({ FVector2D(U, 0.), FVector2D(U, 1.) });
			Batch.Colors.Append({ Data, Data });
			if (J) { Batch.Indices.Append({ N - 2, N, N + 1, N - 2, N + 1, N - 1 }); }
		}
	}
	for (FArcanaBlow& B : K.Blows)
	{
		const float A = T - B.Start - Dart * .42f;
		if (A < 0.f || A > .5f) { continue; }
		if (!B.bDone)
		{
			B.bDone = true;
			Shower(GetWorld(), B.At, (B.Way + Up * .4f).GetSafeNormal(), .42f);
			AHeroCinema::Impact(this, B.At, .22f);
		}
		// The cut itself: one clean line that cools from white to orange.
		const FVector Across = (B.Way ^ Up).GetSafeNormal() * FMath::Cos(B.Slot * 1.3f) + Up * FMath::Sin(B.Slot * 1.3f);
		const float F = FMath::Exp(-A * 11.f);
		C.Curve(14, 2.6f, FMath::Lerp(FLinearColor(1.f, .42f, .10f), FLinearColor(1.f, .93f, .82f), F), 1.2f * F, [&](float U)
		{
			const float X = 2.f * U - 1.f;
			return B.At - B.Way * (26.f + 14.f * X * X) + Across * (X * (46.f + 60.f * Ease(A / .1f)));
		});
		if (F > Clash) { Clash = F; Spot = B.At - B.Way * 45.f; }
	}
	K.Blows.RemoveAll([T](const FArcanaBlow& B) { return T - B.Start > 1.f; });
	Glow(FMath::Lerp(Body + Up * 20.f, Spot, FMath::Min(1.f, Clash * 2.f)), FLinearColor(1.f, .72f, .44f), (.8f + 5.f * Clash + 2.2f * FMath::Exp(-T * 4.f)) * Alive, 430.f);
}

void APowerEffect::DrawBolt(FPowerCanvas& C)
{
	using namespace PowerArt;
	UArcanaKit& K = Tools();
	FPowerGeometry& Batch = K.Cloth[UArcanaKit::Bolts];
	const float T = C.T;
	const bool bFirst = Scale < 0.f;
	const USkeletalMeshComponent* Skin = nullptr;
	if (Target.IsValid())
	{
		EndPoint = Target->GetComponentLocation() + Up * 25.f;
		if (const ACharacter* Hurt = Cast<ACharacter>(Target->GetOwner())) { Skin = Hurt->GetMesh(); }
	}
	const FVector A = bFirst ? Socket(TEXT("hand_r")) : C.Origin, B = EndPoint;
	const float Long = FVector::Dist(A, B);
	if (!bMarked)
	{
		bMarked = true;
		bShadows = bFirst;
		// Where the current will run along the street and over the kerb, looked up once.
		FVector Foot = B - Up * 100.f;
		K.Ground(B, 40.f, 400.f, Foot);
		for (int32 I = 0; I < 5; ++I)
		{
			FVector At = Foot;
			float Way = I * 1.2566f + Rnd(I + int32(B.X)) * .8f;
			K.Spots.Add(Foot + Up * 3.f);
			for (int32 J = 1; J < 5; ++J)
			{
				Way += .9f * (Rnd(I * 7 + J) - .5f);
				const FVector Next = At + Circle(Way) * (58.f + 46.f * Rnd(I + J * 3));
				if (K.Ground(Next, 60.f, 90.f, At)) { K.Spots.Add(At + Up * 3.f); } else { At = Next; const FVector Same = K.Spots.Last(); K.Spots.Add(Same); }
			}
		}
		AGroundScar::Leave(GetWorld(), Foot + Up * 20.f, 135.f, 8.f, FLinearColor(1.f, .42f, .12f));
		AHeroCinema::Impact(this, B, bFirst ? .55f : .4f);
	}
	// Several strokes down one channel. Between them the air still glows; at the end only that glow is left.
	static constexpr float Strokes[] = { 0.f, .075f, .155f, .25f, .37f }, Force[] = { 1.f, .62f, .95f, .6f, .75f };
	float Power = 0.f;
	int32 Beat = 0;
	for (int32 I = 0; I < 5; ++I)
	{
		if (T < Strokes[I]) { continue; }
		Power = FMath::Max(Power, Force[I] * FMath::Exp(-(T - Strokes[I]) / .055f));
		Beat = I;
		// Two frames with the lens stopped down, so that the stroke is the brightest thing in the picture even at noon.
		if ((I == 0 || I == 2) && T - Strokes[I] < .036f) { K.Mood(bFirst ? .56f : .72f); }
	}
	const float Hold = .50f * (1.f - Ease((T - .36f) / .10f)), After = .30f * (1.f - Ease((T - .40f) / .45f));
	const float Main = FMath::Max3(Power, Hold, After);
	const FLinearColor Sheath(.30f, .48f, 1.f);
	const int32 Shape = FMath::Abs(int32(C.Origin.X * .13f + C.Origin.Y * .07f)) % 97;
	auto Draw = [&](const TArray<FVector>& Path, float Radius, float Strength, float Taper)
	{
		if (Path.Num() < 2 || Strength < .01f) { return; }
		const float Far = FVector::Dist((Path[0] + Path.Last()) * .5, C.Eye);
		const float Last = Path.Num() - 1;
		C.Strip(Batch, Path.Num() - 1, FMath::Max(Radius, Far * .0065f), Sheath, Strength, [&](float U)
		{
			const float X = U * Last;
			const int32 I = FMath::Clamp(FMath::FloorToInt(X), 0, Path.Num() - 2);
			return FMath::Lerp(Path[I], Path[I + 1], double(X - I));
		}, Taper);
	};
	TArray<FVector> Channel, Limb, Twig;
	FPowerCanvas::Fork(Channel, A, B, .095f, Shape, 6, Beat);
	Draw(Channel, 36.f, Main, 0.f);
	// A second, thinner strand that leaves the channel and finds it again.
	FPowerCanvas::Fork(Limb, FMath::Lerp(A, B, .06), FMath::Lerp(A, B, .97), .13f, Shape + 31, 5, Beat);
	Draw(Limb, 15.f, .62f * Main, 0.f);
	const float Leader = Beat % 2 ? .6f : 1.f;
	for (int32 I = 0; I < 10; ++I)
	{
		const int32 Knot = 3 + FMath::FloorToInt(Rnd(Shape + I * 5 + Beat) * (Channel.Num() - 10));
		const FVector Root = Channel[Knot], Along = (Channel[Knot + 4] - Root).GetSafeNormal();
		const FVector X = (Along ^ FVector(.3, .2, .93)).GetSafeNormal(SMALL_NUMBER, C.Right), Y = Along ^ X;
		const float Reach = FMath::Clamp(Long * (.15f + .30f * Rnd(I * 3 + Shape)), 90.f, 420.f);
		const FVector Tip = Root + (Along * .75f + Plane(2.f * PI * Rnd(I * 11 + Shape), X, Y) * (.5f + .6f * Rnd(I + Shape))).GetSafeNormal() * Reach;
		FPowerCanvas::Fork(Limb, Root, Tip, .12f, Shape + I * 3 + 7, 4, Beat);
		Draw(Limb, 13.f, FMath::Max(.72f * Power * Leader, .7f * After), .85f);
		for (int32 J = 0; J < 2; ++J)
		{
			const int32 At = 4 + J * 5;
			FPowerCanvas::Fork(Twig, Limb[At], Limb[At] + (Limb[At + 2] - Limb[At]).GetSafeNormal() * (Reach * .26f) + Plane(6.f * Rnd(I + J * 7 + Beat), X, Y) * (Reach * .24f), .14f, Shape + I * 7 + J, 3, Beat);
			Draw(Twig, 7.f, .5f * Power * Leader, .9f);
		}
	}
	// It crawls over the machine it hit, joint to joint, and along the street and the kerb.
	const int32 Crawl = FMath::FloorToInt(T / .05f);
	const float Alive = Ease(T / .03f) * (1.f - Ease((T - .55f) / .75f));
	if (Alive > .02f)
	{
		static const FName Bones[][2] = { { TEXT("head"), TEXT("spine_04") }, { TEXT("spine_04"), TEXT("upperarm_l") }, { TEXT("upperarm_l"), TEXT("hand_l") }, { TEXT("spine_04"), TEXT("upperarm_r") }, { TEXT("lowerarm_r"), TEXT("hand_r") },
			{ TEXT("spine_02"), TEXT("thigh_l") }, { TEXT("thigh_l"), TEXT("foot_l") }, { TEXT("thigh_r"), TEXT("calf_r") }, { TEXT("calf_r"), TEXT("foot_r") }, { TEXT("pelvis"), TEXT("spine_04") } };
		for (int32 I = 0; I < 9; ++I)
		{
			if (Rnd(I * 5 + Crawl) < .35f) { continue; }
			FVector From = B + Circle(6.28f * Rnd(I + Crawl * 3)) * 30.f + Up * (150.f * Rnd(I * 3 + Crawl) - 90.f), To = B + Circle(6.28f * Rnd(I + Crawl * 3) + 1.5f) * 32.f + Up * (150.f * Rnd(I * 7 + Crawl) - 90.f);
			if (Skin)
			{
				const auto& Pair = Bones[FMath::FloorToInt(Rnd(I * 11 + Crawl * 5) * 9.99f)];
				From = Skin->GetSocketLocation(Pair[0]) + (C.Eye - B).GetSafeNormal() * 13.f + Circle(I + Crawl) * 11.f;
				To = Skin->GetSocketLocation(Pair[1]) + (C.Eye - B).GetSafeNormal() * 13.f + Circle(I * 3 + Crawl) * 9.f;
			}
			FPowerCanvas::Fork(Twig, From, To, .24f, I * 9 + 3, 3, Crawl);
			Draw(Twig, 6.5f, (.45f + .4f * Rnd(I + Crawl * 7)) * Alive, .3f);
		}
		for (int32 I = 0; I < 5 && K.Spots.Num() >= 25; ++I)
		{
			if (Rnd(I * 13 + Crawl) < .3f) { continue; }
			for (int32 J = 0; J < 4; ++J)
			{
				const float Dim = Alive * (1.f - .2f * J) * (.45f + .35f * Rnd(I + J + Crawl));
				if (J > 4.f * (1.3f - T)) { break; }
				FPowerCanvas::Fork(Twig, K.Spots[I * 5 + J], K.Spots[I * 5 + J + 1], .13f, I * 9 + J + 50, 3, Crawl);
				for (FVector& Q : Twig) { Q.Z = FMath::Max(Q.Z, FMath::Min(K.Spots[I * 5 + J].Z, K.Spots[I * 5 + J + 1].Z)); }
				Draw(Twig, 6.f, Dim, .15f);
			}
		}
	}
	C.Flare(A, bFirst ? 58.f : 34.f, Sheath, .8f * Power);
	C.Flare(B, 120.f, Sheath, .7f * Power);
	C.Flare(B, 40.f, FLinearColor::White, Power);
	C.Streak(B, 380.f, Sheath, .32f * Power);
	C.Embers(B, 60, 1250.f, T, FLinearColor(1.f, .80f, .52f), Up * .45f + (B - A).GetSafeNormal() * .4f, B.Z - 112.f, 3, 1.1f);
	for (int32 I = 0; I < 6; ++I)
	{
		const float V = Clamp01((T - .05f - .05f * I) / 1.25f);
		if (V <= 0.f) { continue; }
		K.Cloud(C, B + Circle(I * 1.6f) * (16.f + 34.f * V) + Up * (130.f * V + 22.f * I - 60.f), 26.f + 74.f * V, .10f + .75f * V, .62f * (1.f - Ease(V)) * Ease(V / .06f), I % 2 ? .10f : .35f, I * 2.f, I & 1);
	}
	const float Flicker = .55f + .45f * Rnd(Crawl * 3 + 1);
	Glow(FMath::Lerp(B + Up * 40.f, C.Eye, .07), FLinearColor(.66f, .78f, 1.f), 8.5f * Power + 1.8f * Alive * Flicker, 1300.f);
}
