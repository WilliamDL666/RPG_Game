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
	if(Mode==EPowerEffect::Beam)
	{
		const FVector Hand=Socket(TEXT("hand_r"));
		const FVector Tip=FMath::Lerp(Hand,EndPoint,Ease(T/.054f));
		const FVector Fwd=(Tip-Hand).GetSafeNormal(),Y=(Up^Fwd).GetSafeNormal(SMALL_NUMBER,C.Right),Z=Fwd^Y;
		const float Amp=.88f+.11f*FMath::Sin(T*111);
		C.Flow(30,58.f,Azure,.8f*Amp,[&](float U){return FMath::Lerp(Hand,Tip,U);},.02f);
		C.Flare(Hand,72.f,Ice,.91f);
		C.Thread(Hand,Tip,34.f,Azure,.5f*Amp);
		C.Thread(Hand,Tip,15.f,Ice,Amp);
		C.Thread(Hand,Tip,6.f,FLinearColor::White,.95f);
		for(int32 I=0;I<3;I++)
		{
			C.Curve(90,2.8f,I?Azure:Ice,.84f,[&](float U)
			{
				return FMath::Lerp(Hand,Tip,U)+Plane(U*27.f+I*2.0944f-T*46.f,Y,Z)*(14.f*FMath::Sin(PI*U)+4.f);
			});
		}
		C.Glint(Hand,38.f,Ice,Amp);
		C.Streak(Hand,300.f,Azure,.8f*Amp);
		if(Scale>0.f)
		{
			C.Flare(Tip-Fwd*18,113.f,Azure,.84f);
			C.Flare(Tip-Fwd*23,158.f,Ice,.94f,.25f);
			C.Glint(Tip,48.f,Ice,Amp);
			C.Embers(EndPoint,44,1250.f,T,Sun,-Fwd*1.1f,EndPoint.Z-400.f,5,.7f);
			C.Streak(Tip-Fwd*20,560.f,Azure,Amp);
			if(!bMarked)
			{
				bMarked=true;
				Blast(GetWorld(),EndPoint-Fwd*24,120.f,EBlastHue::Blue,false);
				AGroundScar::Leave(GetWorld(),EndPoint,120.f,9.f,FLinearColor(.15f,.55f,1.f),false,-Fwd);
				AHeroCinema::Impact(this,EndPoint,.6f);
			}
			Glow(Tip-Fwd*46,Azure,12.f,560.f);
		}
		else {Glow(Hand,Azure,3.6f,240.f);}
		return;
	}
	if(Mode==EPowerEffect::Quake)
	{
		const float Wave=1.f-FMath::Square(1.f-Clamp01(T/.52f));
		const float Force=1.f-Ease((T-.26f)/.39f);
		const float D=Wave*650.f*Scale;
		const FVector At=P+Up*6;
		if(!bMarked)
		{
			bMarked=true;
			AGroundScar::Leave(GetWorld(),P+Up*20,430.f*Scale,10.f,FLinearColor(.05f,1.f,.7f));
			AHeroCinema::Impact(this,P+Up*50,1.15f*Scale);
		}
		C.Flare(P+Up*70,360.f*Scale,Aqua,.7f*(1.f-Ease(T/.16f)));
		C.Streak(P+Up*70,1300.f*Scale,Aqua,1.f-Ease(T/.3f));
		C.Embers(At+Up*30,48,1500.f*Scale,T,FLinearColor(.45f,1.f,.85f),Up*.5f,P.Z+3.f,3,.95f);
		for(int32 I=0;I<20;I++)
		{
			// A wall of street dust rides just behind the wave.
			const float V=Clamp01(T/(.85f+.2f*Rnd(I)));
			C.Blaze(At+Circle(I*.31416f+.12f*Rnd(I))*(D*(.86f+.2f*Rnd(I+3)))+Up*((36.f+110.f*V)*Scale),(75.f+165.f*V)*Scale,.36f+.6f*V,0.f,.72f*(1.f-Ease(V)),.8f,I*1.7f,0,I&1);
		}
		for(int32 I=0;I<21;I++)
		{
			const float A=2.f*PI*I/21.f;
			const FVector F=Circle(A),Side=Up^F;
			auto Crack=[&](float U)
			{
				const float Depth=U*(.27f+Rnd(I)*.67f);
				return At+F*(D*Depth)+Side*((8.f+Depth*28.f)*FMath::Sin(23.f*U+I)*U);
			};
			C.Curve(10,2.5f+3.45f*Rnd(I),Aqua,.95f,Crack,.85f);
			const FVector Split=Crack(.52f);
			C.Thread(Split,Split+(F+Side*.7f)*(.19f*D),2.5f,Aqua,.67f,.9f);
			for(int32 J=0;J<3;J++)
			{
				C.Curve(14,J==0?18.f:5.5f,J==2?Ice:Aqua,Force*(J==0?.42f:.98f),[&](float U)
				{
					const float Q=A+U*.313f;
					const float R=D*(1.f+.023f*FMath::Sin(Q*28.f+J+T*28.f))-(J*21.f+Rnd(I)*11.f);
					return At+Circle(Q)*R+Up*(11.f+9.f*J+(9.f+6.f*J)*FMath::Sin(U*6.f+I+T*19.f));
				},.65f);
			}
			C.Flow(16,23.f,Aqua,Force*.46f,[&](float U){
				return At+Circle(A+U*.475f)*(D*(.99f+.026f*FMath::Sin(7*U+I)))+Up*(15.f+20.f*U);
			});
		}
		for(int32 I=1;I<=92;++I)
		{
			const float U=Clamp01((T-Rnd(I)*.13f)/(.57f+.41f*Rnd(3*I)));
			if(U<=0.f || U>=1.f) {continue;}
			const FVector Q=At+Circle(2.4f*I)*(((150.f+370.f*Rnd(I))*Wave+149.f*U)*Scale)+Up*(U*(1.f-U)*(120.f+630.f*Rnd(I+32))*Scale);
			if(I%3) {C.Chip(Q,(4.f+12.f*Rnd(I+6))*(.4f+.6f*Scale),I+U*8,Rock,.94f);}
			else {C.Thread(Q,Q-Up*(9.f+29.f*Rnd(I)),3.1f,Ice,.74f*(1.f-U),.84f);}
		}
		Glow(At+Up*128,Aqua,3.4f*Force,1000.f*Scale);
		return;
	}

	const float Birth=Ease(T/.32f);
	const float S=Birth*C.Fade;
	// Cap the projected size when a close-range well sits between
	// the spring-arm camera and the hero. Combat uses the real world radius.
	const float Distance=FVector::Dist(C.Eye,P);
	const float Lens=FMath::Min(1.f,Distance/600.f)*Ease((Distance-40.f)/90.f);
	const float R=93.f*S*Lens;
	Core->SetVisibility(Lens>.02f);
	if(Lens<=.02f) {return;}
	Core->SetWorldScale3D(FVector(FMath::Max(.001f,R/50.f)));
	const FVector View=(C.Eye-P).GetSafeNormal();
	const FVector X=(Up^View).GetSafeNormal(SMALL_NUMBER,C.Right);
	const FVector Y=(View^X).GetSafeNormal();
	const FVector A=X.RotateAngleAxis(-12.f,View);
	const FVector B=(View+.27*Y-A*(A.Dot(View+.27*Y))).GetSafeNormal();
	for(int32 I=0;I<8;++I)
	{
		const float Theta=T*(2.6f+Rnd(I))+I*2.4f;
		C.Flow(54,21.f*Birth*Lens,I%3?Violet:Lilac,.355f,[&](float U){
			return P+Plane(Theta-U*3.8f,A,B)*R*(1.04f+I*.146f+.28f*U)+Up*(5.f*Lens*FMath::Sin(U*19.f+I));
		},.91f);
	}
	C.Curve(80,12.f*Lens,Violet,.52f,[&](float U){return P+Plane(U*2*PI,X,Y)*R*1.04;});
	C.Curve(80,3.8f*Lens,Lilac,.91f,[&](float U){return P+Plane(U*2*PI,X,Y)*R*1.03;});
	for(int32 I=0;I<27;I++)
	{
		const float Q=Rnd(I)*6.28f+T*(1.f+Rnd(I+9)*3.1f);
		C.Curve(41,Lens*(2.f+6.f*Rnd(I)),I%6?Violet:Lilac,.26f+.31f*Rnd(I+4),[&](float U)
		{
			const float D=R*(1.08f+Rnd(7*I)*1.33f+.28f*U);
			return P+Plane(Q-U*(1.7f+Rnd(I)*2.45f),A,B)*D+Up*((Rnd(6*I)-.5f)*16.f*Lens);
		},.94f);
	}
	for(int32 I=0;I<9;I++)
	{
		auto Stream=[&](float U)
		{
			const float Angle=I*2.4f-U*3.87f+T*2.1f;
			return P+Plane(Angle,A,B)*(R*(1.16f+U*U*6.24f))+Up*((Rnd(I+1)-.34f)*U*275.f*Lens);
		};
		C.Flow(47,19.5f*Lens,Violet,.39f,Stream,.88f);
		C.Curve(47,4.1f*Lens,Violet,.66f,Stream,.97f);
		for(int32 J=0;J<10;J++)
		{
			const float Q=1.f-FMath::Frac(Rnd(11*I+J)+T*(.5f+Rnd(J)*.54f));
			const FVector M=Stream(Q)+Y*((Rnd(I*12+J)-.5f)*89.f*Lens);
			if(J%3==1) {C.Chip(M,(7.f*Rnd(J)+4.f)*Lens,T*5.f+I,Rock,.9f);}
			else {C.Thread(M,M+(Stream(Q+.023f)-Stream(Q)),2.6f*Lens,Lilac,.83f,.88f);}
		}
	}
	// Light itself is dragged round it.
	if(AHeroCinema* Lens2=AHeroCinema::Get(this)) {Lens2->Warp(P,R*1.9f,-.03f*S*Lens);}
	for(int32 I=0;I<9;++I)
	{
		const float V=1.f-FMath::Frac(T*.55f+Rnd(I));
		C.Blaze(P+Plane(I*.698f+T*2.4f-V*2.6f,A,B)*(R*(1.2f+3.4f*V))+Up*(40.f*Lens*(Rnd(I)-.5f)),(45.f+80.f*V)*Lens,.2f+.35f*V,.55f*(1.f-V),.42f*FMath::Sin(PI*V)*Birth,.05f,I+T*2.f,2,I&1);
	}
	C.Streak(P,R*7.f,Violet,.5f*Birth*Lens);
	Glow(P,Violet,12.f*Birth,900.f);
}

void APowerEffect::DrawMotion(FPowerCanvas& C)
{
	using namespace PowerArt;
	const float T=C.T;
	if(Mode==EPowerEffect::Lift)
	{
		if(Target.IsValid() && !bEnding) { EndPoint=Target->Bounds.Origin; }
		else {Finish();}
		const FVector At=EndPoint;
		const FVector Hand=Socket(TEXT("hand_r"));
		const FVector Fwd=(At-Hand).GetSafeNormal();
		const FVector Y=(Up^Fwd).GetSafeNormal(SMALL_NUMBER,C.Right);
		const float Radius=FMath::Clamp(Scale,52.f,156.f)*(.86f+.14f*Ease(T/.41f));
		const FVector Axis=Fwd.RotateAngleAxis(37,Y);
		const float Pulse=.73f+.21f*FMath::Sin(T*6.5f);
		for(int32 I=-1;I<=1;I++)
		{
			const FVector Tip=At+Y*Radius*.71*I-Fwd*Radius*.56;
			C.Curve(29,I?2.3f:3.9f,Jade,.57f+Pulse*.34f,[&](float U)
			{
				const float Sweep=4.f*U*(1.f-U);
				return FMath::Lerp(Hand,Tip,U)+Sweep*(Y*(I*36.f+7.f*FMath::Sin(6.f*U+T*4.1f))+Up*(I*16.f-24.f));
			});
			C.Curve(44,4.1f,I?Jade:Ice,.86f,[&](float U)
			{
				const FVector Radial=Plane(T*3.3f+I*2.094f-3.86f*U,Y,Axis);
				return At+Radial*(Radius*(1.18f+.095f*I))+Up*(Radius*(.22f*I+.19f*U));
			},.91f);
		}
		for(int32 I=1;I<=36;I++)
		{
			const float U=FMath::Frac(Rnd(I)+T*(.62f+.73f*Rnd(I*3)));
			const FVector Q=At+Circle(I*2.4f+T)*((1.64f-.55f*U)*Radius)+Up*((U*2.4f-1.55f)*Radius);
			if(I%4==0){C.Chip(Q,5.f+4.f*Rnd(I),I+4.f*T,Rock,.87f);}
			else {C.Thread(Q,Q-Up*(11.f+18.f*Rnd(I)),2.7f,Jade,(1.f-U)*.92f,.88f);}
		}
		C.Flare(Hand,48.f,Jade,.77f);
		C.Flow(54,17.f,Jade,.71f,[&](float U){
			return At+Plane(3.3f*T-5.7f*U,Y,Axis)*(Radius*1.26f)+Up*(Radius*(U-.5f)*.74f);
		});
		C.Glint(Hand,22.f,Jade,.93f);
		C.Glint(At-Fwd*Radius,32.f,Jade,Pulse);
		Glow(At-Fwd*Radius,Jade,2.4f+Pulse,298.f);
		return;
	}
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
	if(Mode==EPowerEffect::Blink)
	{
		if(!bMarked) { bMarked=true; AHeroCinema::Impact(this,P,.4f); AHeroCinema::Impact(this,EndPoint,.4f); }
		for(int32 I=0;I<9;I++)
		{
			// The body left behind comes apart as violet smoke; more gathers where it arrives.
			const bool bNew=I>4;
			C.Blaze((bNew?EndPoint:P)+Circle(I*2.4f)*(26.f+(bNew?50.f*(1.f-Ease(T/.3f)):90.f*T))+Up*((I%5)*38.f-76.f+60.f*T),(62.f+90.f*T)*(bNew?.8f:1.f),.2f+T*.75f,.3f*(1.f-Ease(T/.3f)),.55f*(1.f-Ease(T/.6f)),.05f,I*1.9f,2,I&1);
		}
		C.Embers(EndPoint,30,620.f,T,Lilac,FVector::ZeroVector,EndPoint.Z-92.f,9,.6f);
		for(int32 I=0;I<EchoMats.Num();I++)
		{
			const float Opacity=(.59f+.193f*I)*(1.f-Ease((T-.05f-I*.086f)/.37f));
			EchoMats[I]->SetScalarParameterValue(TEXT("Opacity"),Opacity);
		}
		const FVector Flight=(EndPoint-P).GetSafeNormal(), Y=(Up^Flight).GetSafeNormal();
		for(int32 I=0;I<10;I++)
		{
			const FVector Shift=Y*(Rnd(I)*78.f-39.f)+Up*(Rnd(I+10)*144.f-71.f);
			C.Curve(18,1.4f+Rnd(I)*1.88f,I%4?Violet:Lilac,.38f,[&](float U)
			{
				return FMath::Lerp(EndPoint,P,(.27f*Rnd(I)+.69f*U)*(.93f-.56f*Ease(T/.62f)))+Shift+Y*(U*31.f*FMath::Sin(9.f*U+I));
			},.98f);
		}
		for(int32 I=0;I<64;I++)
		{
			const FVector Q=FMath::Lerp(P,EndPoint,Rnd(I))+Up*(167.f*Rnd(I+40)-89.f+76.f*T)+Y*((Rnd(9*I)-.5f)*(94.f+178.f*T));
			C.Chip(Q,2.f+6.f*Rnd(7*I),I+T*4,Lilac,.62f,true);
		}
		for(int32 I=0;I<4;I++)
		{
			C.Flow(37,13.f,Violet,.165f,[&](float U){
				return FMath::Lerp(EndPoint,P,.72f*U)+Plane(I*HALF_PI+U*5.f-T*8.f,Y,Up)*(34.f+29.f*U);
			},.85f);
		}
		C.Flare(EndPoint,91.f,Violet,.28f,1.61f);
		Glow(EndPoint,Violet,2.4f,286.f);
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
		for(int32 I=0;I<14;I++)
		{
			const float V=FMath::Frac(T*1.5f+Rnd(I));
			C.Blaze(P+Circle(I*2.4f+T*3.f)*((60.f+120.f*Lift)*(.6f+.5f*V))+Up*(V*Height*.9f),(70.f+90.f*V)*(.7f+Lift),.06f+.42f*V,.9f*(1.f-V),.5f*FMath::Sin(PI*V),.15f,I*1.7f+T,0,I&1);
		}
		C.Embers(P+Up*60,50,1100.f,FMath::Fmod(T,.6f),Gold,Up*1.1f,P.Z+3.f,FMath::FloorToInt(T/.6f),.75f);
		C.Streak(P+Up*(.5f*Height),900.f,Gold,.7f*(1.f-Ease(T/.5f)));
		if(!bMarked)
		{
			bMarked=true;
			AGroundScar::Leave(GetWorld(),P+Up*20,Scale<0.f?210.f:380.f,12.f,FLinearColor(1.f,.36f,.05f));
			AHeroCinema::Impact(this,P+Up*90,Scale<0.f?.6f:1.2f);
		}
		Glow(P+Up*(.55f*Height),Gold,12.f,900.f);
		return;
	}
	// The same landing transform drives the controller's descent and the marks.
	const float Remaining=1.65f-T;
	const float Mark=Ease(T/.24f)*Ease((Remaining+.21f)/.31f);
	const float D=308.f+85.f*(1.f-Ease(T/.47f));
	for(int32 I=0;I<4;I++)
	{
		const FVector X=Circle(I*HALF_PI),Y=Up^X;
		const FVector Corner=P+(X+Y)*D;
		for(int32 J=0;J<2;J++)
		{
			const FVector A=Corner-(X+Y)*(J*21.f);
			C.Thread(A,A-X*(146.f-J*62.f),J?4.f:10.f,Amber,Mark);
			C.Thread(A,A-Y*(146.f-J*62.f),J?4.f:10.f,Amber,Mark);
		}
		for(int32 J=0;J<3;J++)
		{
			const FVector Tip=P+X*(D+J*41.f+FMath::Fmod(T*98.f,41.f));
			for(int32 H : {-1,1}) { C.Thread(Tip,Tip+X*28+Y*(36*H),6.f,Gold,(1.f-J*.31f)*Mark); }
		}
	}
	if(Remaining>-.08f && Source.IsValid())
	{
		for(int32 I=0;I<2;I++)
		{
			const FVector Nozzle=Socket(I?TEXT("foot_l"):TEXT("foot_r"))-Up*18;
			const float Len=FMath::Clamp(float(Nozzle.Z-P.Z),0.f,369.f+32.f*FMath::Sin(T*71));
			for(int32 J=0;J<6;J++)
			{
				const FVector Offset=Circle(J*2.0944f+T*4.f)*(J?25.f:0.f);
				C.Thread(Nozzle+Offset,Nozzle-Up*(Len*(1.f-.068f*J))+Offset*1.6,J?19.f:45.f,J?Azure:Ice,.92f,.97f);
			}
			C.Flare(Nozzle,123.f,Ice,.76f*Mark);
			C.Flow(18,62.f,Azure,.89f*Mark,[&](float U){return Nozzle-Up*U*Len;},.8f);
			C.Glint(Nozzle,72.f,Ice,.87f*Mark);
		}
		Glow(P+Up*138,Ice,4.7f*Ease((T-.92f)/.5f),730.f);
	}
	if(Remaining<.33f)
	{
		const float U=Clamp01((.33f-Remaining)/1.27f);
		for(int32 I=1;I<=51;I++)
		{
			const FVector Dir=Circle(2.4f*I);
			const FVector At=P+Dir*(100.f+U*(322.f+462.f*Rnd(I)))+Up*(35.f+79.f*U*Rnd(I+8));
			C.Fog(At,(56.f+U*154.f)*(.67f+.37f*Rnd(I)),Dust*1.34f,.48f*(1.f-U),.26f*FMath::Sin(float(I)),.66f);
			const float V=Clamp01(-Remaining/(.53f+.37f*Rnd(I)));
			if(V>0.f && V<1.f) {C.Chip(At+Up*(V*(1-V)*487.f),7.f+12.f*Rnd(6*I),T*6.f+I,Rock,.86f*(1-V));}
		}
		if(!bMarked && Remaining<=.02f)
		{
			bMarked=true;
			AGroundScar::Leave(GetWorld(),P+Up*20,460.f,14.f,FLinearColor(1.f,.4f,.08f));
			AHeroCinema::Impact(this,P+Up*50,1.4f);
		}
		for(int32 I=0;I<16;I++)
		{
			const float V=Clamp01(U*(.9f+.4f*Rnd(I)));
			C.Blaze(P+Circle(I*.3927f)*(130.f+620.f*FMath::Sqrt(V))+Up*(50.f+90.f*V),130.f+230.f*V,.36f+.6f*V,0.f,.75f*(1.f-Ease(V)),.85f,I*1.7f,0,I&1);
		}
		if(Remaining<=-.08f) {Glow(P+Up*151,Gold,6.f*(1-U),900.f);}
	}
}
void APowerEffect::Echoes(UAnimSequence* Pose)
{
	const ACharacter* Hero=Cast<ACharacter>(Source.Get());
	if(!Hero || !Hero->GetMesh()) {return;}
	auto* Mat=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Characters/Vanguard/Effects/M_PhaseEcho.M_PhaseEcho"));
	if(!Mat) {return;}
	const USkeletalMeshComponent* Suit=Hero->GetMesh();
	for(int32 I=0; I<3; I++)
	{
		auto* Echo=NewObject<USkeletalMeshComponent>(this);
		Echo->SetupAttachment(Surface);
		Echo->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Echo->SetCanEverAffectNavigation(false);
		Echo->SetCastShadow(false);
		Echo->SetSkeletalMeshAsset(Suit->GetSkeletalMeshAsset());
		auto* Material=UMaterialInstanceDynamic::Create(Mat,this);
		EchoMats.Add(Material);
		for(int32 J=0;J<Echo->GetNumMaterials();J++) {Echo->SetMaterial(J,Material);}
		const FVector Walk=EndPoint-GetActorLocation();
		const FVector Shift=Walk.GetSafeNormal()*FMath::Min(float(Walk.Size())*(.85f-.292f*I),440.f-I*156.f);
		Echo->SetWorldTransform(FTransform(Suit->GetComponentQuat(),Suit->GetComponentLocation()-Shift,Suit->GetComponentScale()));
		Echo->RegisterComponent();
		if(Pose)
		{
			Echo->PlayAnimation(Pose,false);
			Echo->SetPosition(FMath::Min(Pose->GetPlayLength(),.11f+.092f*I),false);
			Echo->SetPlayRate(0);
		}
	}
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
