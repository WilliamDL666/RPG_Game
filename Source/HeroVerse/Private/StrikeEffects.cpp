#include "PowerCanvas.h"
#include "GroundScar.h"
#include "HeroCinema.h"
#include "GameFramework/Character.h"

// The motion trail is anchored to the animated joint. The short impact
// graphic starts only after ReceiveHit has accepted a hit.
void APowerEffect::DrawStrike(FPowerCanvas& C)
{
	using namespace PowerArt;
	const FVector P=C.Origin;
	const float T=C.T;
	if(Mode==EPowerEffect::Implode) {DrawRupture(C); return;}
	if(Mode==EPowerEffect::Swipe)
	{
		if(!Source.IsValid() || ActiveJoint.IsNone()) {Finish(); return;}
		const FVector Joint=Socket(ActiveJoint);
		auto& Path=History[0];
		if(!bEnding && T<.259f) {Path.Add({Joint,T});}
		while(!Path.IsEmpty() && T-Path[0].Time>.137f) {Path.RemoveAt(0,1,EAllowShrinking::No);}
		if(Path.Num()>=2)
		{
			auto Bend=[&](float U)
			{
				const float V=Clamp01(1.f-U)*(Path.Num()-1);
				const int32 I=FMath::Min(Path.Num()-2,FMath::FloorToInt(V));
				const FVector A=Path[I].Position,B=Path[I+1].Position;
				const FVector In=(B-Path[FMath::Max(0,I-1)].Position)*.5;
				const FVector Out=(Path[FMath::Min(Path.Num()-1,I+2)].Position-A)*.5;
				return FMath::CubicInterp(A,In,B,Out,double(V-I));
			};
			C.Flow(Path.Num()*3,18.f*Scale,Azure,.69f,Bend,.82f);
			C.Curve(Path.Num()*3,3.9f*Scale,Ice,.74f,Bend,.87f);
		}
		if(T<.18f && !bEnding) {C.Flare(Joint,22.f*Scale,Ice,.55f);}
		return;
	}
	if(Mode==EPowerEffect::Strike)
	{
		const float U=Clamp01(T/.236f);
		const float Size=Scale*(.75f+.25f*Ease(T/.074f));
		const float Hot=1.f-Ease(T/.143f);
		const FVector Axis=(EndPoint-(C.Eye-P).GetSafeNormal()*EndPoint.Dot((C.Eye-P).GetSafeNormal())).GetSafeNormal(.05,C.Right);
		const FVector Cross=(Axis^(C.Eye-P)).GetSafeNormal(SMALL_NUMBER,C.Up);
		for(int32 I=0;I<15;I++)
		{
			const float A=I*2.4f;
			const FVector V=Plane(A,Axis,Cross);
			const float L=(I%4?33.f:87.f)*Size*(.53f+.78f*Rnd(I+2));
			const FVector Root=P+V*(L*U*.92f);
			const FVector Tip=P+V*L+Axis*(L*.32f);
			C.Thread(Root,Tip,Size*(I%3?3.7f:9.f),I%3?Amber:Sun,(1.f-U)*.94f,.98f);
			C.Thread(Root,Tip,Size*2.1f,Silk,Hot,.92f);
		}
		// A broken crescent blooms across the far side of the impact.
		for(int32 J=0;J<3;J++)
		{
			C.Curve(24,J?2.2f:6.4f,J?Amber:Sun,.8f*(1.f-U),[&](float W){
				const float Angle=(W-.5f)*(1.8f+J*.39f);
				return P+Plane(Angle,Axis,Cross)*(Size*(14.f+U*61.f+J*6.f))-Axis*(Size*11.f);
			},.65f);
		}
		C.Flare(P,Size*96,Amber,Hot*.79f);
		C.Flare(P,Size*141,Sun,Hot*.65f,.19f);
		C.Glint(P,Size*42,Sun,Hot);
		C.Embers(P,Scale>1.f?34:16,(Scale>1.f?1250.f:800.f),T,FLinearColor(1.f,.72f,.35f),EndPoint*.9f,P.Z-150.f,Scale>1.f?1:6,.42f);
		if(Scale>1.f)
		{
			C.Streak(P,420.f,Amber,Hot);
			if(!bMarked) { bMarked=true; AHeroCinema::Impact(this,P,.5f); }
			for(int32 I=0;I<3;I++) {C.Puff(P+EndPoint*(30.f*I+90.f*T),(42.f+90.f*T)*Size,.1f+T*2.f,.45f*(1.f-U),.35f,I*2.f,I&1);}
		}
		for(int32 I=0;I<10;I++)
		{
			const FVector V=Plane(I*2.4f,Axis,Cross);
			C.Chip(P+V*(U*Size*(54.f+91.f*Rnd(I)))+Axis*(Size*22.f*U)-Up*(43*U*U),Size*(4.f+5.f*Rnd(I)),I+U*9,Rock,.74f*(1-U));
		}
		Glow(P-Axis*26,Amber,Size*8.f*Hot,300.f*Size);
	}
}
