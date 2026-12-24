#include "HeroFX.h"

#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "ProceduralMeshComponent.h"
#include "HeroSettings.h"
#include "PowerEffect.h"
#include "Sound/SoundWave.h"

namespace
{
	template<typename T> T* VanguardAsset(const TCHAR* Key)
	{
		return LoadObject<T>(nullptr,*FString::Printf(TEXT("/Game/Characters/Vanguard/%s.%s"),Key,Key));
	}
}

AHeroFX::AHeroFX()
{
	PrimaryActorTick.bCanEverTick = true;
	Ribbon = CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("Ribbon"));
	Ribbon->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Ribbon->SetGenerateOverlapEvents(false);
	Ribbon->SetCastShadow(false);
	Ribbon->SetCanEverAffectNavigation(false);
	RootComponent = Ribbon;
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Mat(TEXT("/Game/Characters/Vanguard/M_PowerRibbon"));
	if (Mat.Succeeded()) { Ribbon->SetMaterial(0, Mat.Object); }
}

void AHeroFX::Sparks(UWorld* World, FVector At, ESpark Type, float Scale, FVector Dir)
{
	if (!World) { return; }
	if (Type == ESpark::Explosion) { APowerEffect::Blast(World, At, FMath::Clamp(130.f * Scale, 60.f, 420.f), EBlastHue::Fire, false); }
	else { APowerEffect::Shower(World, At, Dir, Type == ESpark::Vent ? Scale * .6f : Scale); }
}

TArray<UObject*> AHeroFX::Warm(UWorld* World, const FVector& Hidden)
{
	TArray<UObject*> Kept;
	for (const TCHAR* Name : { TEXT("S_Hatch"), TEXT("S_Fold"), TEXT("S_Drop"), TEXT("S_Cast"), TEXT("S_Well"),
		TEXT("S_Swipe"), TEXT("S_Strike"), TEXT("S_Break"), TEXT("S_Fling"), TEXT("S_Rupture") })
	{
		Kept.Add(VanguardAsset<USoundWave>(Name));
	}
	for (const TCHAR* Path : { TEXT("/Game/Characters/Vanguard/Effects/M_Singularity.M_Singularity"),
		TEXT("/Game/Characters/Vanguard/Effects/M_PhaseEcho.M_PhaseEcho") })
	{
		Kept.Add(LoadObject<UObject>(nullptr, Path));
	}
	for (UMaterialInterface* Look : APowerEffect::Materials()) { Kept.Add(Look); }
	Kept.Remove(nullptr);
	APowerEffect::Blast(World, Hidden, 100.f);
	return Kept;
}

void AHeroFX::Sound(UWorld* World, FVector At, EHeroCue Cue, float Pitch)
{
	static const TCHAR* Names[] = {TEXT("S_Hatch"),TEXT("S_Fold"),TEXT("S_Drop"),TEXT("S_Cast"),TEXT("S_Well"),
		TEXT("S_Swipe"),TEXT("S_Strike"),TEXT("S_Break"),TEXT("S_Fling"),TEXT("S_Rupture")};
	static const bool bCapture=FParse::Param(FCommandLine::Get(),TEXT("HvTestClock"));
	if(bCapture && World)
	{
		UE_LOG(LogTemp,Log,TEXT("HeroVerse: cue %s pitch=%.3f"),Names[int32(Cue)],Pitch);
	}
	if (World && World->AllowAudioPlayback())
	{
		if (auto* Clip = VanguardAsset<USoundWave>(Names[int32(Cue)]))
		{
			UGameplayStatics::PlaySoundAtLocation(World, Clip, At, .7f * FHeroSettings::Get().EffectsVolume(), Pitch);
		}
	}
}

AHeroFX* AHeroFX::Pattern(UWorld* World, const FVector& Point, float Size, FLinearColor Color, float Seconds, EPowerShape Style, FVector Normal)
{
	if (!World || Seconds<=0.f || Size<.01f) { return nullptr; }
	AHeroFX* Effect = World->SpawnActor<AHeroFX>(Point,FRotationMatrix::MakeFromZ(Normal).Rotator());
	if (Effect)
	{
		Effect->Hue=Color;
		Effect->Duration=Seconds;
		Effect->Radius=Size;
		Effect->Shape=Style;
		Effect->Rebuild();
	}
	return Effect;
}

void AHeroFX::SpawnBeam(UWorld* World, const FVector& Start, const FVector& End, const FLinearColor& Color, float Width, float Seconds)
{
	const FVector Dir=End-Start;
	if (Dir.Size()<1.) { return; }
	if (auto* Beam=Pattern(World,Start,Width,Color,Seconds,EPowerShape::Beam,Dir))
	{
		Beam->SetActorScale3D(FVector(1.,1.,Dir.Size()));
	}
}

void AHeroFX::SpawnShockwave(UWorld* World, const FVector& Center, float Size, const FLinearColor& Color, float Seconds)
{
	Pattern(World,Center+FVector(0,0,14),Size,Color,Seconds,EPowerShape::Wave);
	if(Size<300.f || !World) {return;}
	// Most of what a shock wave shows is the dirt it lifts. One cloud is enough when several waves start together.
	static double LastTime=-1.;
	static FVector LastAt=FVector::ZeroVector;
	const double Now=World->GetTimeSeconds();
	if(Now>=LastTime && Now-LastTime<.25 && FVector::DistSquared(LastAt,Center)<FMath::Square(600.)) {return;}
	FHitResult Floor;
	if(!World->LineTraceSingleByChannel(Floor,Center+FVector(0,0,40),Center-FVector(0,0,190),ECC_WorldStatic)) {return;}
	LastTime=Now;
	LastAt=Center;
	APowerEffect::Billow(World,Floor.ImpactPoint,FMath::Min(Size*.8f,700.f),Floor.ImpactNormal);
}

void AHeroFX::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	Age+=DeltaSeconds;
	if (Age>=Duration) { Destroy(); return; }
	Rebuild();
}

void AHeroFX::Rebuild()
{
	TArray<FVector> P;
	TArray<int32> Id;
	TArray<FColor> Tint;
	const float T=Age/Duration, R=Radius;
	const float Fade=FMath::Min(1.f, (1.f-T)*2.6f);
	const FVector Up=FVector::UpVector;
	auto Unit=[](float A) {return FVector(FMath::Cos(A),FMath::Sin(A),0);};
	auto Strip=[&](FVector A,FVector B,FVector C,FVector D,float Inner,float Outer,FLinearColor Color)
	{
		const int32 V=P.Num();
		P.Append({A,B,C,D});
		Id.Append({V,V+1,V+2,V,V+2,V+3});
		const float Brightness=(Shape==EPowerShape::Web || Shape==EPowerShape::Chrono || Shape==EPowerShape::Wave) ? .2f : .81f;
		Color.A=Inner*Fade*Brightness;
		const FColor I=Color.ToFColor(false);
		Color.A=Outer*Fade*Brightness;
		const FColor O=Color.ToFColor(false);
		Tint.Append({I,I,O,O});
	};
	auto Arc=[&](float Size,float Z,float From,float Angle,float Width,float Light, FLinearColor Color)
	{
		const int32 Count=FMath::Clamp(FMath::CeilToInt(Angle*9),2,64);
		FVector D=Unit(From);
		for(int32 I=1;I<=Count;++I)
		{
			const FVector E=Unit(From+Angle*I/Count);
			Strip(D*Size+Up*Z,E*Size+Up*Z,E*(Size-Width)+Up*Z,D*(Size-Width)+Up*Z,Light,.01f,Color);
			D=E;
		}
	};
	if (Shape==EPowerShape::Barrier)
	{
		// Thin hexagonal cells projected onto a shell, with no opaque interior.
		const float Size=R*(.78f+.22f*FMath::Min(Age*5.f,1.f));
		for(int32 Row=-4;Row<=4;++Row)
		{
			const float Phi=Row*.29f;
			const int32 Count=FMath::Max(5,FMath::RoundToInt(19.f*FMath::Cos(Phi)));
			for(int32 Col=0;Col<Count;++Col)
			{
				const float Lon=(Col+(Row%2)*.5f)*2.f*PI/Count+Age*.27f;
				const float Light=.07f+.17f*FMath::Pow(.5f+.5f*FMath::Cos(Lon*3.f+Age*5.f+Row),4);
				auto Vertex=[&](int32 Corner)
				{
					const float A=Corner*PI/3.f+PI/6;
					const float Yaw=Lon+FMath::Cos(A)*3.5f/Count;
					const float B=Phi+.183f*FMath::Sin(A);
					return (Unit(Yaw)*FMath::Cos(B)+Up*FMath::Sin(B))*Size;
				};
				const FVector Center=(Unit(Lon)*FMath::Cos(Phi)+Up*FMath::Sin(Phi))*Size;
				for(int32 J=0;J<6;++J)
				{
					const FVector A=Vertex(J),B=Vertex(J+1);
					Strip(A,B,FMath::Lerp(B,Center,.052f),FMath::Lerp(A,Center,.052f),Light,0.f,Hue);
				}
			}
		}
	}
	else if (Shape==EPowerShape::Exhaust)
	{
		for(int32 I=0;I<6;++I)
		{
			const FVector N=Unit(I*PI/3.f);
			const float W=R*(1.f-T*.8f);
			const FVector Root=N*W*.44f;
			const FVector Tip=Up*(R*(8.f+I%2)*(1.f-T*.45f));
			Strip(Root,-Root,Tip-Root*.025f,Tip+Root*.025f,.45f,0.f,Hue);
			Strip(Root*1.9f,-Root*1.9f,Tip*.36f-Root*.38f,Tip*.36f+Root*.38f,.22f,0.f,Hue);
		}
	}
	else if (Shape==EPowerShape::Snare)
	{
		for(int32 J=0;J<5;++J)
		{
			auto Strand=[&](float V)
			{
				const float Angle=J*1.25664f+V*(J%2 ? -7.f : 10.f);
				return Unit(Angle)*R*(.65f+.38f*FMath::Sin(PI*V))+Up*R*(V-.5f)*2.8f;
			};
			for(int32 I=0;I<36;++I)
			{
				const FVector A=Strand(I/36.f), B=Strand((I+1)/36.f);
				Strip(A,B,B+Up*2.8f,A+Up*2.8f,.48f,.025f,Hue);
			}
		}
	}
	else if (Shape==EPowerShape::Beam)
	{
		for(int32 I=0;I<8;++I)
		{
			const FVector Side=Unit(PI*I/4)*R;
			const float Width=(I%2 ? .46f : 1.6f)*(1.f-T*.7f);
			Strip(FVector::ZeroVector,Up,Up+Side*Width,Side*Width,I%2 ? .95f : .18f,0.f,Hue);
		}
	}
	else if (Shape==EPowerShape::Spiral)
	{
		for(int32 J=0;J<9;++J)
		{
			const float Offset=J*2.39996f+T*11.f;
			for(int32 I=0;I<40;++I)
			{
				auto Path=[&](float U)
				{
					const float Dist=(.09f+.89f*U*U)*(1.f-.8f*FMath::Pow(T,9));
					return R*(Unit(Offset-U*5.f)*Dist + Up*(.19f*FMath::Sin(Offset+U*3.8f)*U-.21f*U));
				};
				const float Q=I*.025f;
				const FVector A=Path(Q), B=Path(Q+.025f);
				const FVector W=Up*R*(J%2 ? .012f : .053f)*(1.08f-Q);
				Strip(A,B,B+W,A+W,(1.f-Q)*(J%2 ? .9f : .43f),0.f,J%3 ? Hue : FLinearColor(.11f,.61f,1.f));
			}
		}
		Arc(.12f*R,0,0,2*PI,.06f*R,1.f,Hue);
	}
	else if (Shape==EPowerShape::Wave || Shape==EPowerShape::Web)
	{
		const float Size=R*FMath::Sqrt(T+.002f);
		Arc(Size,0,0,2*PI,.015f*R,.67f,Hue);
		Arc(Size*.98f,1,0,2*PI,.15f*R,.1f,Hue);
		for(int32 I=0;I<10;++I)
		{
			const float A=I*.6283f+T*.5f;
			Arc(Size*(.68f+.16f*(I%2)),4,A,.43f,.009f*R,.8f,Hue);
			if(Shape==EPowerShape::Web)
			{
				const FVector Axis=Unit(A)*Size, Edge=Unit(A+1.57f)*R*.007f;
				Strip(Up*50,Axis,Axis+Edge,Up*50+Edge,.87f,0,Hue);
				for(int32 J=1;J<=3;++J)
				{
					Arc(Size*J*.24f,50.f-12.f*J,A,.63f,.009f*R,.62f,Hue);
				}
			}
		}
	}
	else
	{
		const float Size=R*(Shape==EPowerShape::Wake ? .4f+.6f*T : .72f+.25f*FMath::Sin(PI*T));
		if(Shape!=EPowerShape::Flare)
		{
			Arc(Size,0,0,2*PI,.035f*R,.78f,Hue);
			Arc(.78f*Size,2,0,2*PI,.13f*R,.32f,Hue);
			for(int32 I=0;I<4;++I)
			{
				Arc(Size*1.09f,0,T*3.5f+I*1.5708f,1.07f,R*.063f,.79f,Hue);
				Arc(Size*.63f,-2,-T*5.f+I*1.5708f,.92f,R*.024f,.94f,Hue);
			}
			if(Shape==EPowerShape::Chrono)
			{
				for(int32 I=0;I<60;++I)
				{
					const FVector A=Unit(I*PI/30)*Size;
					const FVector B=Unit(I*PI/30+(.009f+(I%5==0?.025f:0.f)))*Size;
					const float K=I%5==0?.69f:.85f;
					Strip(A*.95f,B*.95f,B*K,A*K,.98f,.54f,Hue);
				}
				for(float V : {T*2.8f,T*8.1f})
				{
					Strip(Unit(V)*Size*.77f,Unit(V+0.024f)*Size*.77f,Unit(V+1.57f)*R*.023f,-Unit(V+1.57f)*R*.023f,.65f,1,Hue);
				}
			}
		}
	}
	if (Shape!=EPowerShape::Beam && Shape!=EPowerShape::Exhaust && Shape!=EPowerShape::Snare && Shape!=EPowerShape::Barrier)
	{
		for(int32 I=0;I<43;++I)
		{
			const bool bIn=Shape==EPowerShape::Spiral;
			const float U=FMath::Frac(I*.618034f+T*(bIn ? 3.f : 1.f));
			const float A=I*2.39996f+(bIn ? Age*4.f : .2f*U);
			const float Height=(I%7-2)*.105f;
			const FVector Aim=Unit(A)+Up*Height;
			const FVector End=Aim*(R*(bIn ? 1.f-U : U));
			const FVector Tail=End-Aim*(R*.13f)*(bIn ? -1.f : 1.f);
			const FVector Edge=(Up+Unit(A+1.57f))*(FMath::Clamp(R*.009f,.8f,6.f));
			Strip(End-Edge,End+Edge,Tail,Tail-Edge*.16f,FMath::Sin(U*PI)*.9f,0.f,I%3 ? Hue : FLinearColor::White);
		}
	}
	Ribbon->CreateMeshSection(0,P,Id,{},{},Tint,{},false);
}
