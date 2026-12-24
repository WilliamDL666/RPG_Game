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
	if(Mode==EPowerEffect::Charge)
	{
		const FVector Palm=Socket(TEXT("hand_r"));
		const FLinearColor Hue=Scale>0.f ? Ice:Gold;
		const float K=Ease(T/.18f);
		for(int32 I=0;I<11;I++)
		{
			const FVector V=(Circle(2.4f*I)+Up*(Rnd(I)*2.f-1.f)).GetSafeNormal();
			auto Inward=[&](float U)
			{
				const float X=FMath::Max(0.f,1.f-K+.41f*U);
				return Palm+V.RotateAngleAxis(X*120.,Direction)*(X*(42.f+72.f*Rnd(I)));
			};
			C.Curve(10,2.8f,Hue,.93f,Inward,.87f);
		}
		C.Flare(Palm,34.f+K*52.f,Hue,.95f);
		Glow(Palm,Hue,2.6f*K,205.f);
		return;
	}
	if(Mode==EPowerEffect::Implode)
	{
		const float U=Clamp01(T/.43f);
		const float Pulse=1.f-Ease(T/.27f);
		const FVector X=C.Right,Y=(C.Up*.26+Direction).GetSafeNormal();
		C.Flare(P,301.f,Lilac,Pulse,.24f);
		C.Flare(P,153.f,Violet,Pulse);
		for(int32 I=0;I<14;I++)
		{
			C.Flow(20,23.f,Violet,.74f*(1-U),[&](float V){
				const float D=U+(1.f-U)*V*.76f;
				return P+Plane(I*2.4f+D*2.4f,X,Y)*(D*471.f)+Up*(D*(Rnd(I)-.52f)*221.f);
			},.93f);
		}
		if(!bMarked) { bMarked=true; Blast(GetWorld(),P,210.f,EBlastHue::Violet,false); AHeroCinema::Impact(this,P,1.3f); }
		C.Embers(P,50,1500.f,T,Lilac,FVector::ZeroVector,P.Z-170.f,2,.6f);
		Glow(P,Violet,9.f*Pulse,800.f);
		return;
	}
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
	if(Mode==EPowerEffect::KineticTrail)
	{
		if(!Target.IsValid() || !Source.IsValid()) {Finish(); return;}
		const FVector A=Target->Bounds.Origin;
		Trail(C,0,A,-EndPoint*88,Scale*.41f,.224f,Jade);
		if(bEnding) {return;}
		const FVector Axis=(EndPoint^Up).GetSafeNormal(SMALL_NUMBER,C.Right);
		const FVector Other=Axis^EndPoint;
		for(int32 I=0;I<9;I++)
		{
			C.Curve(16,2.4f+3.1f*Rnd(I),I%3?Jade:Ice,.85f,[&](float U){
				const FVector V=Plane(I*2.4f+U*1.4f+T*8.f,Axis,Other);
				return A+V*(Scale*(1.12f+.44f*U))-EndPoint*(U*(110.f+Rnd(I)*195.f));
			},.91f);
		}
		C.Flare(A,Scale*1.74f,Jade,.49f);
		Glow(A,Jade,2.4f,240.f);
		return;
	}
	if(Mode==EPowerEffect::KineticImpact)
	{
		const FVector N=EndPoint.GetSafeNormal(SMALL_NUMBER,Up);
		const FVector X=(N^Up).GetSafeNormal(SMALL_NUMBER,FVector::ForwardVector),Y=N^X;
		const float Burst=1.f-FMath::Pow(1.f-Clamp01(T/.46f),3.f);
		const float Heat=1.f-Ease(T/.32f);
		const float Surge=1.f-Ease((T-.18f)/.42f);
		C.Flare(P,161.f,Jade,Heat*.78f);
		C.Flare(P,259.f,Ice,Heat*.81f,.18f);
		C.Glint(P,67.f,Silk,Heat);
		if(!bMarked)
		{
			bMarked=true;
			AGroundScar::Leave(GetWorld(),P,Scale*.75f,11.f,FLinearColor(.1f,1.f,.5f),false,N);
			AHeroCinema::Impact(this,P,1.1f);
		}
		C.Streak(P,900.f,Jade,Heat);
		C.Embers(P,52,1500.f,T,FLinearColor(.5f,1.f,.7f),N*.7f,P.Z-15.f,4,.75f);
		for(int32 I=0;I<12;I++)
		{
			const float V=Clamp01(T/.77f);
			C.Blaze(P+Plane(I*.5236f,X,Y)*(Scale*Burst*(.55f+.4f*Rnd(I)))+N*(30.f+80.f*V),(80.f+130.f*V),.34f+.6f*V,0.f,.7f*(1.f-Ease(V)),.75f,I*1.9f,0,I&1);
		}
		for(int32 I=0;I<15;I++)
		{
			const float Angle=2.f*PI*I/15.f;
			const FVector V=Plane(Angle,X,Y);
			const float Speed=.67f+.32f*Rnd(3*I);
			const FVector Base=P+V*(Scale*Burst*Speed);
			C.Curve(13,I%2?9.f:5.6f,Jade,Surge*.84f,[&](float U){
				const float A=Angle+.36f*U;
				const FVector L=Plane(A,X,Y);
				return P+L*(Scale*Burst*(1.f-.115f*FMath::Sin(U*3.14f+I)) )+N*(19.f+13.f*FMath::Sin(I+U*7.f));
			},.8f);
			const FVector Top=P+V*(Burst*Speed*181.f)+N*(Burst*(70.f+167.f*Rnd(I)));
			C.Curve(8,I%3?6.f:13.f,I%4?Jade:Silk,Heat,[&](float U){
				return FMath::Lerp(P,Top,U)+V*(38.f*U*(1.f-U));
			},.98f);
			C.Flow(15,24.f,Jade,.55f*Surge,[&](float U){
				return P+Plane(Angle+U*.54f,X,Y)*(Scale*Burst*(.88f+.08f*U))+N*(6.f+16.f*U);
			});
			for(int32 J=0;J<4;J++)
			{
				const float F=Clamp01(T/(.42f+.39f*Rnd(4*I+J)));
				const FVector Pos=P+V*(Scale*F*(.41f+.53f*Rnd(I*5+J)))+N*(F*(1.f-F)*(233.f+Rnd(I+J)*531.f));
				C.Chip(Pos,5.4f+16.f*Rnd(3*I+J),F*9+J+I,J?Rock:Jade,(1.f-F)*.95f,!J);
			}
		}
		Glow(P+N*63,Jade,9.f*Surge,Scale*2.f);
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
			for(int32 I=0;I<3;I++) {C.Blaze(P+EndPoint*(30.f*I+90.f*T),(58.f+80.f*T)*Size,.2f+T*1.3f,.3f*Hot,.4f*(1.f-U),.4f,I*2.f,0,I&1);}
		}
		for(int32 I=0;I<10;I++)
		{
			const FVector V=Plane(I*2.4f,Axis,Cross);
			C.Chip(P+V*(U*Size*(54.f+91.f*Rnd(I)))+Axis*(Size*22.f*U)-Up*(43*U*U),Size*(4.f+5.f*Rnd(I)),I+U*9,Rock,.74f*(1-U));
		}
		Glow(P-Axis*26,Amber,Size*8.f*Hot,300.f*Size);
	}
}
