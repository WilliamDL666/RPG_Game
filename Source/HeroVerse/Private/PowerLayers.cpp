#include "PowerCanvas.h"
#include "GroundScar.h"
#include "HeroCinema.h"
#include "ProceduralMeshComponent.h"
#include "GameFramework/Character.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Animation/AnimSequence.h"


void APowerEffect::DrawEnergy(FPowerCanvas& C)
{
	using namespace PowerArt;
	const float T=C.T;
	const FVector P=C.Origin;
	if(Mode==EPowerEffect::Disc)
	{
		if(!Target.IsValid()) {Finish(); return;}
		if(!bEnding) {EndPoint=Source->GetActorLocation();}
		const FVector X=Target->GetRightVector(),Y=Target->GetUpVector();
		Trail(C,0,EndPoint,-Direction*105,19.f,.19f,Amber);
		if(!bEnding)
		{
			for(int32 I=0;I<4;I++)
			{
				const float Radius=I==0?38.f:I==1?30.f:45.f;
				C.Curve(48,I==0?5.8f:2.1f,I==0?Sun:Amber,.92f,[&](float U)
				{
					return EndPoint+Plane(2.f*PI*U*(I<2?1.f:.32f)+T*9.f+I*PI,X,Y)*Radius;
				},I<2?0.f:.83f);
			}
			for(int32 I=0;I<2;I++) {C.Glint(EndPoint+Plane(I*PI+T*6.f,X,Y)*38,22.f,Gold,.92f);}
			C.Flow(58,14.f,Amber,.87f,[&](float U){return EndPoint+Plane(U*PI*2.f,X,Y)*42;});
			C.Flare(EndPoint,92.f,Gold,.41f,.34f);
			Glow(EndPoint,Amber,2.6f,264.f);
		}
		for(int32 I=1;I<History[0].Num();I++)
		{
			const FSample& S=History[0][I];
			const float U=(T-S.Time)/.19f;
			const FVector E=S.Position+Plane(S.Time*95.f,X,Y)*(31.f+95.f*U)-Up*(65.f*U*U);
			C.Thread(E,E+(History[0][I-1].Position-S.Position)*.48,2.8f,Gold,.85f*(1.f-U),.91f);
		}
		return;
	}

	DrawWell(C);
}

void APowerEffect::DrawMotion(FPowerCanvas& C)
{
	using namespace PowerArt;
	const float T=C.T;
	const FVector Velocity=Source->GetVelocity();
	const FVector Back=(-Velocity-Up*372).GetSafeNormal(SMALL_NUMBER,-Up);
	const float Fast=Clamp01(Velocity.Size()/1750.f);
	const float Thrust=.81f+.61f*Fast+.055f*FMath::Sin(71*T);
	static const FName Joints[]={TEXT("hand_l"),TEXT("hand_r"),TEXT("foot_l"),TEXT("foot_r")};
	for(int32 I=0;I<4;I++)
	{
		const FVector A=Socket(Joints[I])+Back*(I<2?3.f:8.f);
		const float Width=(I<2 ? 6.4f:9.4f)*Thrust;
		const FVector Tip=A+Back*(Width*8.2f);
		Trail(C,I,A,Back*53,Width*1.15f,.23f+.085f*Fast,Azure);
		if(!bEnding)
		{
			C.Flare(A,Width*3.25f,Ice,.65f);
			C.Flow(10,Width*1.94f,Azure,.62f,[&](float U){return FMath::Lerp(A,Tip,U);},.84f);
			C.Thread(A,Tip,Width*1.34f,Azure,.66f,.99f);
			C.Thread(A,FMath::Lerp(A,Tip,.68f),Width*.84f,Ice,1.f,.97f);
			C.Glint(A,Width*1.51f,Ice,.84f);
		}
	}
	Glow(Source->GetActorLocation()+Back*93,Ice,1.24f+Fast,243.f);
}

void APowerEffect::DrawForms(FPowerCanvas& C)
{
	using namespace PowerArt;
	const FVector P=C.Origin;
	const float T=C.T;
	if(Mode==EPowerEffect::Clock)
	{
		if(!bMarked) { bMarked=true; AHeroCinema::Impact(this,P+Up*30,1.6f); }
		const FVector X=(Up^Direction).GetSafeNormal(SMALL_NUMBER,C.Right);
		const FVector Y=Direction^X;
		const FVector At=P+Direction*482+Y*98;
		const float R=218.f*(.75f+.25f*Ease(T/.31f));
		auto Dial=[&](float A,float D){return At+Plane(A,Y,X)*(R*D);};
		for(int32 I=0;I<60;I++)
		{
			const bool Major=I%5==0;
			const float A=2*PI*I/60.f;
			const float Enter=Ease((T-I*.0036f)/.15f);
			C.Thread(Dial(A,Major?.844f:.938f),Dial(A,1.f),Major?3.7f:1.64f,Major?Gold:Ice,.8f*Enter);
			if(!Major) {continue;}
			C.Curve(14,2.1f,Ice,.52f*Enter,[&](float U){return Dial(A+.025f+U*.47f,1.046f);});
			C.Curve(15,1.32f,Ice,.35f*Enter,[&](float U){return Dial(A+.162f+U*.334f,.807f);});
			C.Glint(Dial(A,1.04f),10.f,Sun,.67f*Enter);
		}
		// Hand-cut hour glyphs remain upright on the four cardinal points.
		const TCHAR* Marks[]={TEXT("XII"),TEXT("III"),TEXT("VI"),TEXT("IX")};
		for(int32 I=0;I<4;I++)
		{
			const int32 N=FCString::Strlen(Marks[I]);
			const FVector Base=Dial(HALF_PI*I,.701f);
			C.Flow(26,14.f,Ice,.27f,[&](float U){return Dial(HALF_PI*(I+U*1.28f),1.012f);});
			for(int32 J=0;J<N;J++)
			{
				const FVector Mid=Base+X*((J-.5f*(N-1))*13.f);
				auto Stroke=[&](float Top,float Bottom)
				{
					C.Thread(Mid+Y*11+X*Top,Mid-Y*11+X*Bottom,2.45f,Sun,.9f);
				};
				if(Marks[I][J]=='I') {Stroke(0,0);}
				else
				{
					Stroke(-4.f,Marks[I][J]=='X'?4.f:0.f);
					Stroke(4.f,Marks[I][J]=='X'?-4.f:0.f);
				}
			}
		}
		const float Angle=1.f-Ease(T/.42f);
		C.Thread(At,Dial(-1.07f-Angle*2,.58f),5.8f,Gold,.91f,.55f);
		C.Thread(At,Dial(.91f-Angle*4,.84f),4.85f,Sun,.89f,.59f);
		C.Flare(At,32.f,Gold,.66f);
		C.Glint(At,18.f,Sun,.86f);
		for(int32 I=0;I<42;I++)
		{
			const float A=I*2.4f+Angle*.52f;
			const FVector Q=Dial(A,.72f+.99f*Rnd(I)*Ease(T/.38f))+Direction*(Rnd(I+5)*336.f-244.f);
			C.Chip(Q,6.f+18.f*Rnd(I+3),I+Angle*PI,Silk,.28f+.42f*Rnd(I),true);
		}
		Glow(At,Ice,1.2f,480.f);
		return;
	}
	if(Mode==EPowerEffect::Growth)
	{
		const float Lift=Scale<0.f ? 1.f-Ease(T/.51f) : Ease(T/.78f);
		const float Height=188.f+570.f*Lift;
		for(int32 I=0;I<13;++I)
		{
			C.Curve(38,3.9f+5.6f*Rnd(I),I%4?Amber:Sun,.68f,[&](float U)
			{
				const float V=1.f-U;
				const float Angle=I*2.4f+V*4.1f-T*4.25f;
				const float Radius=(76.f+106.f*Lift+56.f*Rnd(I))*(1.f-.37f*V);
				return P+Circle(Angle)*Radius+Up*(Height*(.51f+Rnd(9*I)*.57f)*V+T*32.f);
			},.94f);
		}
		for(int32 I=0;I<85;I++)
		{
			const float U=FMath::Frac(T*1.28f+Rnd(I));
			const FVector M=P+Circle(I*2.4f)*(68.f+Rnd(3*I)*169.f)+Up*(U*Height);
			C.Thread(M,M-Up*(12.f+55.f*Rnd(I+8)),3.7f,Gold,.93f*(1.f-U*U),.96f);
			if(I%4==0) {C.Chip(M-Up*(Height*U*.72f),6.f+10.f*Rnd(I),I+T*4,Rock,.91f);}
		}
		for(int32 I=0;I<5;I++)
		{
			C.Flow(43,21.f,Amber,Scale<0.f?.17f:.32f,[&](float U){
				const float A=I*2.4f-U*5.f-T*4.25f;
				return P+Circle(A)*((74.f+Lift*112.f)*(.65f+.38f*U))+Up*((1.f-U)*Height);
			});
		}
		for(int32 I=0;I<9;I++)
		{
			// Low fire round the feet: it must not hide the body that is growing.
			const FVector Spot=Circle(I*2.4f+T*1.5f);
			const float Clear=1.f-.85f*Ease(float(Spot.Dot((C.Eye-P).GetSafeNormal2D()))/.6f);
			C.Flame(P+Spot*((80.f+150.f*Lift)*(.7f+.4f*Rnd(I+5))),Up+Circle(I*2.4f+1.4f)*.25f,Height*(.24f+.3f*Rnd(I+2)),T*1.3f,.3f*Clear*(1.f-Ease((T-.8f)/.35f)),.7f*Clear,I);
		}
		C.Embers(P+Up*60,50,1100.f,FMath::Fmod(T,.6f),Gold,Up*1.1f,P.Z+3.f,FMath::FloorToInt(T/.6f),.75f);
		C.Streak(P+Up*(.5f*Height),900.f,Gold,.7f*(1.f-Ease(T/.5f)));
		if(!bMarked)
		{
			bMarked=true;
			AGroundScar::Leave(GetWorld(),P+Up*20,Scale<0.f?210.f:380.f,12.f,FLinearColor(1.f,.36f,.05f));
			AHeroCinema::Impact(this,P+Up*90,Scale<0.f?.6f:1.2f);
		}
		Glow(P+Up*(.55f*Height),FLinearColor(1.f,.5f,.18f),4.5f,900.f);
		return;
	}
	DrawArrival(C);
}

void APowerEffect::Trail(FPowerCanvas& C,int32 Index,FVector At,FVector Back,float Width,float Life,FLinearColor Tint)
{
	using namespace PowerArt;
	auto& H=History[Index];
	if(!bEnding)
	{
		if(H.Num() && FVector::DistSquared(H.Last().Position,At)>FMath::Square(710.f)) {H.Reset();}
		if(!H.Num()) { H.Add({At+Back,Age-.036f}); }
		if(Age-H.Last().Time>=.012f) {H.Add({At,Age});}
		else { H.Last().Position=At; }
	}
	while(H.Num() && Age-H[0].Time>Life) {H.RemoveAt(0,1,EAllowShrinking::No);}
	if(H.Num()<2) {return;}
	auto Path=[&](float U)
	{
		const float X=Clamp01(U)*(H.Num()-1);
		const int32 I=FMath::Min(H.Num()-2,FMath::FloorToInt(X));
		const FVector A=H[I].Position,B=H[I+1].Position;
		const FVector D1=(B-H[FMath::Max(I-1,0)].Position)*.5;
		const FVector D2=(H[FMath::Min(I+2,H.Num()-1)].Position-A)*.5;
		return FMath::CubicInterp(A,D1,B,D2,double(X-I));
	};
	C.Flow(3*H.Num(),Width*1.58f,Tint,.42f,[&](float U){return Path(1.f-U);},.83f);
	for(int32 I=-1;I<=1;I++)
	{
		C.Curve(3*H.Num(),I==0 ? Width : Width*.32f,Tint,I==0?.58f:.36f,[&](float U)
		{
			const FVector Shift=C.Up*(Width*I*(.65f+U))+C.Right*(Width*I*.75f*FMath::Sin(8.f*U+Index));
			return Path(1.f-U)+Shift;
		},.964f);
	}
}
