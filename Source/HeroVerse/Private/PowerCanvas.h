#pragma once

#include "PowerEffect.h"

// Points are specified in world space. Store vertices relative to the spawn
// position so small details stay stable far from world origin.
namespace PowerArt
{
	inline const FLinearColor Silk(.57f,.81f,1.f), Azure(.025f,.32f,1.f), Ice(.21f,.87f,1.f);
	inline const FLinearColor Amber(1.f,.34f,.025f), Sun(1.f,.73f,.26f), Gold(1.f,.55f,.09f);
	inline const FLinearColor Jade(.07f,1.f,.48f), Violet(.46f,.088f,1.f), Lilac(.85f,.49f,1.f);
	inline const FLinearColor Aqua(.012f,.99f,.68f), Dust(.16f,.145f,.117f), Rock(.026f,.021f,.02f);
	inline const FVector Up=FVector::UpVector;
	inline float Clamp01(float T) { return FMath::Clamp(T,0.f,1.f); }
	inline float Ease(float X)
	{
		const float U=Clamp01(X);
		return U*U*(3.f-2.f*U);
	}
	// Fixed low-discrepancy seeds. No frame-to-frame re-randomization.
	inline float Rnd(int32 I) { return FMath::Frac(315.17f+155.37f*FMath::Sin(I*65.17f+.17f)); }
	inline FVector Circle(float A) { return FVector(FMath::Cos(A),FMath::Sin(A),0.); }
	inline FVector Plane(float A,FVector X,FVector Y) {return X*FMath::Cos(A)+Y*FMath::Sin(A);}
}

struct FPowerCanvas
{
	FPowerGeometry& Lines;
	FPowerGeometry& Dust;
	FPowerGeometry& Gas;
	const FVector Origin;
	const FVector Eye;
	const FVector Right;
	const FVector Up;
	const float Fade;
	const float T;

	static FColor Color(FLinearColor C,float A)
	{
		C.A=PowerArt::Clamp01(A);
		return C.ToFColor(false);
	}

	void Quad(FPowerGeometry& B,FVector A,FVector E,FVector F,FVector D,FColor Start,FColor End) const
	{
		const int32 N=B.Vertices.Num();
		B.Vertices.Append({A-Origin,E-Origin,F-Origin,D-Origin});
		B.Indices.Append({N,N+1,N+2,N,N+2,N+3});
		B.Colors.Append({Start,End,End,Start});
		B.UV.Append({FVector2D(0,0),FVector2D(1,0),FVector2D(1,1),FVector2D(0,1)});
	}
	// Broad quads with a narrow luminous core in the shader. A continuous strip
	// shares edges to avoid seams and double brightness at the joins.
	template<class TCurve>
	void Curve(int32 Count,float Radius,FLinearColor Tint,float Strength,TCurve Point,float Taper=0.f) const
	{
		Strip(Lines,Count,Radius,Tint,Strength,Point,Taper);
	}
	template<class TCurve>
	void Strip(FPowerGeometry& Batch,int32 Count,float Radius,FLinearColor Tint,float Strength,TCurve Point,float Taper) const
	{
		if(Strength<.003f || Radius<.01f || Count<=0) { return; }
		const float D=1.f/Count;
		FVector A=Point(0.f), B=Point(D), Last=A, Side=Right;
		for(int32 I=0;I<=Count;++I)
		{
			const float U=I*D, K=1.f-Taper*U;
			FVector Cross=(B-Last)^(Eye-A);
			if(Cross.Normalize())
			{
				Side = (I && Side.Dot(Cross)<0) ? -Cross : Cross;
			}
			const FVector Span=Side*(Radius*K);
			const int32 N=Batch.Vertices.Num();
			Batch.Vertices.Add(A-Origin-Span);
			Batch.Vertices.Add(A-Origin+Span);
			Batch.UV.Add(FVector2D(U,0)); Batch.UV.Add(FVector2D(U,1));
			const FColor V=Color(Tint,Strength*Fade*K);
			Batch.Colors.Add(V); Batch.Colors.Add(V);
			if(I) { Batch.Indices.Append({N-2,N,N+1,N-2,N+1,N-1}); }
			Last=A; A=B;
			if(I+1<Count) { B=Point(FMath::Min(1.f,(I+2)*D)); }
		}
	}

	template<class TCurve>
	void Flow(int32 Count,float Radius,FLinearColor Tint,float Strength,TCurve Point,float Taper=.38f) const
	{
		Strip(Gas,Count,Radius,Tint,Strength,Point,Taper);
	}
	void Flare(FVector At,float Radius,FLinearColor Tint,float Strength,float Aspect=1.f) const
	{
		if(Strength<.004f || Radius<.1f) {return;}
		const FVector X=Right*Radius, Y=Up*(Radius*Aspect);
		const FColor V=Color(Tint,Strength*Fade);
		Quad(Gas,At-X-Y,At+X-Y,At+X+Y,At-X+Y,V,V);
		for(int32 I=Gas.UV.Num()-4;I<Gas.UV.Num();I++) {Gas.UV[I].X+=2.;}
	}

	void Thread(FVector A,FVector B,float W,FLinearColor Tint,float Strength,float Taper=0.f) const
	{
		if(Strength<.002f) { return; }
		const FVector Side=((B-A)^(Eye-A)).GetSafeNormal()*W;
		Quad(Lines,A-Side,B-Side*(1.f-Taper),B+Side*(1.f-Taper),A+Side,Color(Tint,Strength*Fade),Color(Tint,Strength*Fade*(1.f-Taper)));
	}
	void Glint(FVector At,float Size,FLinearColor Tint,float Strength) const
	{
		if(Strength<.001f) {return;}
		for(int32 S : {-1,1})
		{
			Thread(At,At+Right*(S*Size),Size*.225f,Tint,Strength*.78f,.98f);
			Thread(At,At+Up*(S*Size*.58f),Size*.29f,Tint,Strength*.82f,.98f);
		}
	}
	void Fog(FVector At,float Radius,FLinearColor Tint,float Alpha,float Angle=0.f,float Aspect=1.f) const
	{
		if(Alpha<.004f || Radius<1.f) {return;}
		const FVector X=PowerArt::Plane(Angle,Right,Up)*Radius;
		const FVector Y=PowerArt::Plane(Angle+HALF_PI,Right,Up)*(Radius*Aspect);
		const FColor C=Color(Tint,Alpha*Fade);
		Quad(Dust,At-X-Y,At+X-Y,At+X+Y,At-X+Y,C,C);
	}
	void Chip(FVector At,float Radius,float Angle,FLinearColor Tint,float Alpha,bool bEdge=false) const
	{
		const FVector X=PowerArt::Plane(Angle,Right,Up)*Radius;
		const FVector Y=PowerArt::Plane(Angle+HALF_PI,Right,Up)*Radius;
		const FVector A=At-X*.76, B=At+X+Y*.42, D=At+Y*.14-X*.25+Y*.55;
		const int32 N=Dust.Vertices.Num();
		Dust.Vertices.Append({A-Origin,B-Origin,D-Origin});
		Dust.Indices.Append({N,N+1,N+2});
		for(int32 I=0;I<3;I++)
		{
			Dust.UV.Add(FVector2D(.5,.5));
			Dust.Colors.Add(Color(Tint,Alpha*Fade));
		}
		if(bEdge) { Thread(A,B,1.6f,Tint,Alpha*.78f); Thread(B,D,1.f,Tint,Alpha*.44f); }
	}
	void Scatter(FVector At,float U,float Radius,int32 Count,FLinearColor Tint) const
	{
		using namespace PowerArt;
		for(int32 I=1;I<=Count;I++)
		{
			const float Q=Clamp01(U*(1.02f+.76f*Rnd(I*7)));
			if(Q>=1.f) {continue;}
			const FVector Travel=(Circle(2.39996f*I)*(.24f+.74f*Rnd(I+19))+FVector::UpVector*(Rnd(I+2)-.18f))*Radius;
			const FVector P=At+Travel*Q-FVector::UpVector*(Radius*Q*Q*.51f);
			const FVector Tail=P-(Travel-FVector::UpVector*(Q*Radius))*(.036f+.11f*Rnd(I));
			Thread(P,Tail,1.8f+1.9f*Rnd(I),I%5?Tint:FLinearColor::White,.91f*(1.f-Q),.89f);
		}
	}
};
