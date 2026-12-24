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
	TArray<FPowerSprite>& Sprites;
	FPowerGeometry& Solid;
	FPowerGeometry& Frozen;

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
			const FColor V=Color(Tint,Strength*Fade*K*PowerArt::Ease((float(FVector::Dist(A,Eye))-80.f)/300.f));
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
		// Whatever drifts up to the lens fades out instead of filling the picture.
		Strength*=PowerArt::Ease((float(FVector::Dist((A+B)*.5,Eye))-70.f)/260.f);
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
		const float Lens=PowerArt::Ease((float(FVector::Dist(At,Eye))-90.f)/320.f);
		if(Lens<.02f) {return;}
		Alpha*=Lens;
		Radius*=.4f+.6f*Lens;
		if(!bEdge && FMath::Max3(Tint.R,Tint.G,Tint.B)<.1f) { Rock(At,Radius*1.15f*FMath::Min(1.f,Alpha*1.6f)*Fade,int32(Radius*37.f),Angle); return; }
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
	// Simulated fire and smoke: Life runs the explosion from its first frame to the last wisp.
	// Heat scales the fire, Density the smoke, Dust turns soot into pale street dust.
	void Blaze(FVector At,float Radius,float Life,float Heat,float Density,float DustTone,float Angle,int32 Hue=0,bool bFlip=false) const
	{
		const float Lens=PowerArt::Ease((float(FVector::Dist(At,Eye))-Radius*.5f-60.f)/260.f);
		Heat*=Lens; Density*=.35f+.65f*Lens;
		if(Radius<1.f || (Heat<.01f && Density<.01f)) {return;}
		Sprites.Add({At,Radius,63.f*PowerArt::Clamp01(Life),PowerArt::Clamp01(Heat)*Fade,PowerArt::Clamp01(Density)*Fade,DustTone,Angle,float(FVector::DistSquared(At,Eye)),Hue,bFlip});
	}
	/** A billow of dirt or vapour with no fire in it. Tone 0 is soot, .85 street dust, 1 white vapour. */
	void Puff(FVector At,float Radius,float Life,float Density,float Tone,float Angle,bool bFlip=false) const
	{
		const int32 N=Sprites.Num();
		Blaze(At,Radius,Life,0.f,Density,Tone,Angle,0,bFlip);
		if(Sprites.Num()>N) {Sprites.Last().Book=EFireBook::Dust;}
	}
	/** Burning gas standing on Root and reaching along Way; loops for as long as Time runs. */
	void Flame(FVector Root,FVector Way,float Length,float Time,float Heat,float Smoke,int32 Seed,int32 Hue=0) const
	{
		using namespace PowerArt;
		const FVector View=(Root-Eye).GetSafeNormal();
		const FVector Flat=Way-View*Way.Dot(View);
		const float Seen=FMath::Max(.5f,float(Flat.Size()));
		const float Angle=FMath::Atan2(float(Flat.Dot(Up)),float(Flat.Dot(Right)))-HALF_PI;
		const float Radius=Length*.5f*Seen;
		const int32 N=Sprites.Num();
		Blaze(Root+Flat.GetSafeNormal(SMALL_NUMBER,Up)*(Radius*.92f),Radius,FMath::Frac(Time*.62f+Rnd(Seed)),Heat,Smoke,.05f,Angle,Hue,Seed&1);
		if(Sprites.Num()>N) {Sprites.Last().Book=EFireBook::Flame; Sprites.Last().Frame*=64.f/63.f;}
	}
	/** The thin horizontal streak of an anamorphic lens. */
	void Streak(FVector At,float Length,FLinearColor Tint,float Strength) const
	{
		Flare(At,Length,Tint,Strength,.022f);
		Flare(At,Length*.42f,FMath::Lerp(Tint,FLinearColor::White,.5f),Strength*.8f,.03f);
	}
	/** Sparks thrown from a point: drag, gravity, one bounce off Floor, drawn as long as they are fast. */
	void Embers(FVector At,int32 Count,float Speed,float Time,FLinearColor Tint,FVector Bias,float Floor,int32 Seed=0,float Life=1.f) const
	{
		using namespace PowerArt;
		for(int32 I=0;I<Count;++I)
		{
			const float Last=Life*(.35f+.65f*Rnd(I*3+Seed)), U=Time/Last;
			if(U>=1.f) {continue;}
			const float Z=1.f-2.f*(I+.5f)/Count;
			const FVector Way=(Circle(I*2.39996f+Seed)*FMath::Sqrt(1.f-Z*Z)+FVector::UpVector*Z+Bias*.85f).GetSafeNormal();
			const FVector V=Way*(Speed*(.25f+.9f*Rnd(I*7+Seed)));
			const float Drag=2.6f+2.f*Rnd(I+Seed);
			auto Path=[&](float S)
			{
				S=FMath::Max(0.f,S);
				FVector Q=At+V*((1.f-FMath::Exp(-Drag*S))/Drag)-FVector::UpVector*(330.f*S*S);
				Q+=Circle(S*9.f+I)*(9.f*S);
				if(Q.Z<Floor) {Q.Z=Floor+(Floor-Q.Z)*.22f;}
				return Q;
			};
			const float Flicker=.7f+.3f*FMath::Sin(Time*50.f+I*3.f);
			const FVector Head=Path(Time);
			const float Fine=FMath::Clamp(float(FVector::Dist(Head,Eye))/900.f,.16f,1.6f);
			Thread(Head,Path(Time-.02f-.014f*(1.f-U)),(1.3f+1.5f*Rnd(I+4))*Fine,Tint,(1.f-U*U)*Flicker,.92f);
		}
	}
	void Face(FVector A,FVector B,FVector D,FColor Tint,float V0,float V1,float V2,FVector Inside) const { Face(Solid,A,B,D,Tint,V0,V1,V2,Inside); }
	void Face(FPowerGeometry& To,FVector A,FVector B,FVector D,FColor Tint,float V0,float V1,float V2,FVector Inside) const
	{
		FVector N=((B-A)^(D-A)).GetSafeNormal();
		const bool bTurn=N.Dot((A+B+D)/3.-Inside)<0.;
		if(bTurn) {N=-N;}
		const int32 I=To.Vertices.Num();
		To.Vertices.Append({A-Origin,B-Origin,D-Origin});
		To.Normals.Append({N,N,N});
		To.UV.Append({FVector2D(0,V0),FVector2D(.5,V1),FVector2D(1,V2)});
		To.Colors.Append({Tint,Tint,Tint});
		if(bTurn) {To.Indices.Append({I,I+1,I+2});} else {To.Indices.Append({I,I+2,I+1});}
	}
	/** A tumbling lump of street. Heat 0..1 makes it molten. */
	void Rock(FVector At,float Radius,int32 Seed,float Turn,float Heat=0.f,FLinearColor Tone=FLinearColor(.105f,.098f,.09f)) const
	{
		using namespace PowerArt;
		// No black slab across the lens either.
		Radius*=Ease((float(FVector::Dist(Eye,At))-Radius-90.f)/210.f);
		if(Radius<.4f) {return;}
		const FQuat Spin(FVector(Rnd(Seed)-.5f,Rnd(Seed+1)-.5f,.4f).GetSafeNormal(),Turn+Seed);
		// A dented, squashed block: eight corners, none of them square.
		const FVector Squash(.75f+.5f*Rnd(Seed*3),.6f+.45f*Rnd(Seed*3+1),.45f+.4f*Rnd(Seed*3+2));
		FVector K[8];
		for(int32 I=0;I<8;++I)
		{
			const FVector Corner((I&1)?1.:-1.,(I&2)?1.:-1.,(I&4)?1.:-1.);
			K[I]=At+Spin.RotateVector(Corner*Squash*(.38f+.42f*Rnd(Seed*5+I*3)))*Radius;
		}
		const FColor Tint=Color(Tone,.49f*Clamp01(Heat));
		static const int32 Sides[6][4]={{0,1,3,2},{4,5,7,6},{0,1,5,4},{2,3,7,6},{0,2,6,4},{1,3,7,5}};
		for(const auto& Q:Sides)
		{
			Face(K[Q[0]],K[Q[1]],K[Q[2]],Tint,.2f,.5f,.8f,At);
			Face(K[Q[0]],K[Q[2]],K[Q[3]],Tint,.2f,.8f,.5f,At);
		}
	}
	/** An ice spike: uneven sides, a broken shoulder and an off-centre point. */
	void Crystal(FVector Base,FVector Tip,float Girth,int32 Seed) const
	{
		using namespace PowerArt;
		// Never a wall of ice against the lens.
		const float Lens=Ease((float(FMath::PointDistToSegment(Eye,Base,Tip))-Girth-110.f)/220.f);
		if(Lens<.05f) {return;}
		Tip=FMath::Lerp(Base,Tip,Lens);
		Girth*=.4f+.6f*Lens;
		const FVector Axis=(Tip-Base).GetSafeNormal(SMALL_NUMBER,FVector::UpVector);
		const FVector X=(Axis^FVector(.31,.95,.05)).GetSafeNormal(),Y=Axis^X;
		const FColor Tint=FColor::White;
		constexpr int32 N=7;
		FVector Low[N],Waist[N],High[N];
		for(int32 I=0;I<N;++I)
		{
			const FVector Way=Plane((I+.55f*Rnd(Seed*5+I))*2.f*PI/N+Seed,X,Y)*(Girth*(.6f+.65f*Rnd(Seed*7+I)));
			Low[I]=Base+Way*1.15;
			Waist[I]=FMath::Lerp(Base,Tip,.26+.16*Rnd(Seed+I*5))+Way*(.78+.24*Rnd(Seed*3+I));
			High[I]=FMath::Lerp(Base,Tip,.56+.3*Rnd(Seed+I*3))+Way*(.32+.28*Rnd(Seed*9+I));
		}
		const FVector Mid=(Base+Tip)*.5;
		for(int32 I=0;I<N;++I)
		{
			const int32 J=(I+1)%N;
			Face(Frozen,Low[I],Low[J],Waist[J],Tint,0.f,0.f,.35f,Mid);
			Face(Frozen,Low[I],Waist[J],Waist[I],Tint,0.f,.35f,.35f,Mid);
			Face(Frozen,Waist[I],Waist[J],High[J],Tint,.35f,.35f,.7f,Mid);
			Face(Frozen,Waist[I],High[J],High[I],Tint,.35f,.7f,.7f,Mid);
			Face(Frozen,High[I],High[J],Tip,Tint,.7f,.7f,1.f,Mid);
		}
	}
	/** Ice is drawn as glass, so the far faces have to go down first. */
	void SortIce(TArray<int32>& Last,FVector& LastEye) const
	{
		const int32 Num=Frozen.Indices.Num()/3;
		if(Num==0) {return;}
		// A new order rebuilds the whole mesh, so keep the old one until the camera has really moved.
		if(Last.Num()==Frozen.Indices.Num() && FVector::DistSquared(LastEye,Eye)<FMath::Square(60.)) {Frozen.Indices=Last; return;}
		TArray<TPair<float,int32>> Order;
		Order.Reserve(Num);
		const FVector From=Eye-Origin;
		for(int32 I=0;I<Num;++I)
		{
			const int32* K=&Frozen.Indices[I*3];
			Order.Emplace(float(FVector::DistSquared(From,(Frozen.Vertices[K[0]]+Frozen.Vertices[K[1]]+Frozen.Vertices[K[2]])/3.)),I);
		}
		Order.Sort([](const TPair<float,int32>& A,const TPair<float,int32>& B) {return A.Key>B.Key;});
		TArray<int32> Sorted;
		Sorted.Reserve(Frozen.Indices.Num());
		for(const TPair<float,int32>& F:Order) {Sorted.Append(&Frozen.Indices[F.Value*3],3);}
		Last=Sorted;
		LastEye=Eye;
		Frozen.Indices=MoveTemp(Sorted);
	}
	/** A lightning path from A to B: a random walk refined by halves, so it is jagged at every size. */
	static void Fork(TArray<FVector>& Path,FVector A,FVector B,float Rough,int32 Seed,int32 Levels,int32 Beat)
	{
		using namespace PowerArt;
		Path.Reset();
		Path.Add(A); Path.Add(B);
		float Reach=float(FVector::Dist(A,B))*Rough;
		for(int32 L=0;L<Levels;++L)
		{
			TArray<FVector> Next;
			Next.Reserve(Path.Num()*2);
			for(int32 I=0;I+1<Path.Num();++I)
			{
				const FVector D=(Path[I+1]-Path[I]).GetSafeNormal();
				const FVector X=(D^FVector(.3,.2,.93)).GetSafeNormal(SMALL_NUMBER,FVector::RightVector),Y=D^X;
				// The large bends stay between strokes; the small ones are new every time.
				const int32 K=Seed*131+L*37+I*7+(L>1?Beat*53:0);
				Next.Add(Path[I]);
				Next.Add(FMath::Lerp(Path[I],Path[I+1],.38+.24*Rnd(K+3))+Plane(2.f*PI*Rnd(K),X,Y)*(Reach*(.35f+.65f*Rnd(K+1))));
			}
			Next.Add(Path.Last());
			Path=MoveTemp(Next);
			Reach*=.52f;
		}
	}
	/** Draws a path as a thin white-hot channel in a coloured sheath. */
	void Arc(const TArray<FVector>& Path,float Width,FLinearColor Tint,float Strength,float Taper=0.f) const
	{
		if(Path.Num()<2 || Strength<.004f) {return;}
		const float Last=Path.Num()-1;
		auto At=[&](float U) {const float X=U*Last; const int32 I=FMath::Clamp(FMath::FloorToInt(X),0,Path.Num()-2); return FMath::Lerp(Path[I],Path[I+1],double(X-I));};
		Curve(Path.Num()-1,Width*4.5f,Tint,Strength*.30f,At,Taper);
		Curve(Path.Num()-1,Width,FMath::Lerp(Tint,FLinearColor::White,.35f),Strength,At,Taper);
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
