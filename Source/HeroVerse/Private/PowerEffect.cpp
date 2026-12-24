#include "PowerEffect.h"

#include "PowerCanvas.h"
#include "TimeStop.h"
#include "ProceduralMeshComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "GameFramework/Character.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Animation/AnimSequence.h"
#include "HeroVisuals.h"
#include "CityClock.h"
#include "UObject/ConstructorHelpers.h"

void FPowerGeometry::Reset()
{
	Vertices.Reset(); Indices.Reset(); UV.Reset(); Turn.Reset(); Extra.Reset(); Colors.Reset(); Normals.Reset();
}

void FPowerGeometry::Flush(UProceduralMeshComponent* Mesh,int32 Section)
{
	const FProcMeshSection* Prev=Mesh->GetProcMeshSection(Section);
	if(Vertices.IsEmpty())
	{
		if(Prev && Prev->ProcVertexBuffer.Num()) { Mesh->ClearMeshSection(Section); }
		return;
	}
	// Skip proxy rebuilds when the topology is stable. Ribbons and shards can
	// share a vertex count without sharing triangle connectivity.
	if(Prev && Prev->ProcVertexBuffer.Num()==Vertices.Num() && Prev->ProcIndexBuffer.Num()==Indices.Num()
		&& !FMemory::Memcmp(Prev->ProcIndexBuffer.GetData(),Indices.GetData(),Indices.Num()*sizeof(int32)))
	{
		Mesh->UpdateMeshSection(Section,Vertices,Normals,UV,Turn,Extra,{},Colors,{});
		return;
	}
	Mesh->CreateMeshSection(Section,Vertices,Indices,Normals,UV,Turn,Extra,{},Colors,{},false);
}

APowerEffect::APowerEffect()
{
	PrimaryActorTick.bCanEverTick=true;
	PrimaryActorTick.TickGroup=TG_PostUpdateWork;
	Surface=CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("Strands"));
	SetRootComponent(Surface);
	Surface->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Surface->SetCanEverAffectNavigation(false);
	Surface->SetCastShadow(false);
	Surface->SetBoundsScale(1.7f);
}

TArray<UMaterialInterface*> APowerEffect::Materials()
{
	// In the order of the mesh sections: ice, lines, dust, streams, fire, rock; then the shells.
	TArray<UMaterialInterface*> All;
	for(const TCHAR* Path:{TEXT("/Game/HeroVerse/Cinema/M_Ice.M_Ice"),TEXT("/Game/HeroVerse/Cinema/M_Strand.M_Strand"),TEXT("/Game/Characters/Vanguard/Effects/M_Dust.M_Dust"),
		TEXT("/Game/HeroVerse/Cinema/M_Current.M_Current"),TEXT("/Game/HeroVerse/Cinema/M_Blaze.M_Blaze"),TEXT("/Game/HeroVerse/Cinema/M_Shard.M_Shard"),
		TEXT("/Game/HeroVerse/Cinema/M_Lava.M_Lava"),TEXT("/Game/HeroVerse/Cinema/M_Shield.M_Shield"),TEXT("/Game/HeroVerse/Cinema/M_Scorch.M_Scorch"),
		TEXT("/Game/HeroVerse/Cinema/M_Lens.M_Lens")})
	{
		All.Add(LoadObject<UMaterialInterface>(nullptr,Path));
	}
	return All;
}

void APowerEffect::Struck(const FVector& From)
{
	StruckAge=0.f;
	StruckDir=(From-(Source.IsValid()?Source->GetActorLocation():GetActorLocation())).GetSafeNormal(SMALL_NUMBER,FVector::UpVector);
}

void APowerEffect::LightSmoke()
{
	if(!FireLook) {return;}
	FVector Toward;
	FLinearColor Shine,Air;
	const ACityClock* Clock=ACityClock::Get(GetWorld());
	if(Clock && Clock->GetSun(Toward,Shine,Air))
	{
		if(!bLit)
		{
			// In the shade of a tower the smoke only sees the sky.
			bLit=true;
			FHitResult Wall;
			const FVector From=GetActorLocation()+FVector(0,0,180);
			const bool bShade=GetWorld()->LineTraceSingleByChannel(Wall,From,From+Toward*60000.,ECC_Visibility,FCollisionQueryParams(SCENE_QUERY_STAT(SmokeSun),false,Source.Get()));
			FireLook->SetVectorParameterValue(TEXT("SunDir"),FLinearColor(Toward));
			FireLook->SetVectorParameterValue(TEXT("SunCol"),bShade?Shine*.06f:Shine);
			FireLook->SetVectorParameterValue(TEXT("SkyCol"),Air);
		}
	}
	if(Light)
	{
		const FVector At=Light->GetComponentLocation();
		FireLook->SetVectorParameterValue(TEXT("LampAt"),FLinearColor(At.X,At.Y,At.Z,Light->AttenuationRadius));
		FireLook->SetVectorParameterValue(TEXT("LampCol"),Light->GetLightColor()*(LampPower*1.1f));
	}
}

void APowerEffect::BuildFire(const FPowerCanvas& C)
{
	if(Sprites.IsEmpty()) {return;}
	LightSmoke();
	Sprites.Sort([](const FPowerSprite& A,const FPowerSprite& B) {return A.Depth>B.Depth;});
	for(const FPowerSprite& S:Sprites)
	{
		const FVector X=PowerArt::Plane(S.Angle,C.Right,C.Up)*S.Radius,Y=PowerArt::Plane(S.Angle+HALF_PI,C.Right,C.Up)*S.Radius;
		const FColor Data=FPowerCanvas::Color(FLinearColor(S.Heat,S.Density,S.Dust),1.f);
		C.Quad(Fire,S.At-X-Y,S.At+X-Y,S.At+X+Y,S.At-X+Y,Data,Data);
		for(int32 I=0;I<4;++I)
		{
			FVector2D& At=Fire.UV[Fire.UV.Num()-4+I];
			At.X=10*int32(S.Book)+S.Hue+(S.bFlip?1.-At.X:At.X)*.996+.002;
			Fire.Turn.Add(FVector2D(FMath::Cos(S.Angle),FMath::Sin(S.Angle)));
			Fire.Extra.Add(FVector2D(S.bFlip?-1.:1.,S.Frame));
		}
	}
}

APowerEffect* APowerEffect::Play(EPowerEffect Kind,AActor* Caster,FVector Center,float Seconds,
	USceneComponent* Endpoint,FVector End,float Size,UAnimSequence* ResidualPose)
{
	if(!IsValid(Caster) || Caster->GetNetMode()==NM_DedicatedServer) {return nullptr;}
	auto* Fx=Caster->GetWorld()->SpawnActor<APowerEffect>(Center,FRotator::ZeroRotator);
	if(!Fx) {return nullptr;}
	Fx->Source=Caster;
	Fx->Target=Endpoint;
	Fx->Mode=Kind;
	Fx->EndPoint=End;
	Fx->Lifetime=Seconds>0.f ? Seconds : BIG_NUMBER;
	Fx->Scale=Size;
	const APawn* Pawn=Cast<APawn>(Caster);
	Fx->Direction=Pawn ? Pawn->GetControlRotation().Vector() : Caster->GetActorForwardVector();
	Fx->Setup(ResidualPose);
	return Fx;
}

void APowerEffect::Setup(UAnimSequence* Pose)
{
	FadeTime=FMath::Min(.24f,Lifetime*.36f);
	const TArray<UMaterialInterface*> Mats=Materials();
	for(int32 I=0;I<6;++I) {Surface->SetMaterial(I,Mats[I]);}
	if(Mats[4]) {FireLook=UMaterialInstanceDynamic::Create(Mats[4],this); Surface->SetMaterial(4,FireLook);}
	if(Mode==EPowerEffect::Gravity || Mode==EPowerEffect::Meteor || Mode==EPowerEffect::Aegis)
	{
		Core=NewObject<UStaticMeshComponent>(this);
		Core->SetupAttachment(Surface);
		Core->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Core->SetCanEverAffectNavigation(false);
		Core->SetCastShadow(false);
		Core->SetStaticMesh(HeroVisuals::Sphere());
		if(Mode==EPowerEffect::Aegis) {CoreLook=UMaterialInstanceDynamic::Create(Mats[7],this);}
		Core->SetMaterial(0,CoreLook ? CoreLook.Get() : Mode==EPowerEffect::Meteor ? Mats[6]
			: LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Characters/Vanguard/Effects/M_Singularity.M_Singularity")));
		Core->SetRelativeScale3D(FVector(.001));
		Core->RegisterComponent();
	}
	if(Mode==EPowerEffect::Blink) {Echoes(Pose);}
}

FVector APowerEffect::Socket(FName Joint) const
{
	const ACharacter* Hero=Cast<ACharacter>(Source.Get());
	if(Hero && Hero->GetMesh() && Hero->GetMesh()->DoesSocketExist(Joint)) {return Hero->GetMesh()->GetSocketLocation(Joint);}
	return Source.IsValid()? Source->GetActorLocation() : GetActorLocation();
}

void APowerEffect::Finish(float Seconds)
{
	if(bEnding) {return;}
	bEnding=true;
	FadeTime=FMath::Max(.01f,Seconds);
	Lifetime=FMath::Min(Lifetime,Age+FadeTime);
}

void APowerEffect::Glow(const FVector& At,FLinearColor Color,float Power,float Radius)
{
	if(!Light)
	{
		Light=NewObject<UPointLightComponent>(this);
		Light->SetupAttachment(Surface);
		Light->SetCastShadows(bShadows);
		Light->bUseInverseSquaredFalloff=false;
		Light->LightFalloffExponent=2.f;
		Light->RegisterComponent();
	}
	Light->SetWorldLocation(At);
	Light->SetLightColor(Color);
	Light->SetAttenuationRadius(Radius);
	LampPower=Power*PowerArt::Ease((Lifetime-Age)/FadeTime);
	// The eye opens up as the sun goes down; the same lamp would flood a street at night.
	static uint64 Checked=0;
	static float Dim=1.f;
	if(Checked!=GFrameCounter)
	{
		Checked=GFrameCounter;
		FVector Toward;
		FLinearColor Shine,Air;
		const ACityClock* Clock=ACityClock::Get(GetWorld());
		Dim=Clock && Clock->GetSun(Toward,Shine,Air) ? FMath::Clamp(.28f+.4f*Shine.GetLuminance(),.28f,1.f) : 1.f;
	}
	Light->SetIntensity(Power*Dim*PowerArt::Ease((Lifetime-Age)/FadeTime));
}

void APowerEffect::Tick(float Dt)
{
	Super::Tick(Dt);
	if(Mode==EPowerEffect::Gravity || (Mode==EPowerEffect::KineticTrail && !bEnding))
	{
		if(!Source.IsValid()) {Destroy(); return;}
		if(GetWorld()->GetSubsystem<UTimeStop>()->IsActive()) {return;}
	}
	Age+=Dt;
	StruckAge+=Dt;
	if(Age>=Lifetime || (!Source.IsValid() && (Mode==EPowerEffect::Lift || Mode==EPowerEffect::Flight || Mode==EPowerEffect::Disc))) {Destroy(); return;}
	const APlayerCameraManager* Cam=UGameplayStatics::GetPlayerCameraManager(this,0);
	if(!Cam) {return;}
	const FRotationMatrix Basis(Cam->GetCameraRotation());
	Lines.Reset(); Particles.Reset(); Gas.Reset(); Fire.Reset(); Solid.Reset(); Frozen.Reset(); Sprites.Reset();
	FPowerCanvas C{Lines,Particles,Gas,GetActorLocation(),Cam->GetCameraLocation(),Basis.GetUnitAxis(EAxis::Y),
		Basis.GetUnitAxis(EAxis::Z),PowerArt::Ease((Lifetime-Age)/FadeTime),Age,Sprites,Solid,Frozen};
	if(Mode<=EPowerEffect::Contact) {DrawWeb(C);}
	else if(Mode<=EPowerEffect::Gravity) {DrawEnergy(C);}
	else if(Mode<=EPowerEffect::Landing) {DrawForms(C);}
	else if(Mode<=EPowerEffect::Flight) {DrawMotion(C);}
	else if(Mode<=EPowerEffect::Implode) {DrawStrike(C);}
	else if(Mode==EPowerEffect::Blast) {DrawBlast(C);}
	else if(Mode==EPowerEffect::Sparks) {DrawSparks(C);}
	else if(Mode==EPowerEffect::Billow) {DrawBillow(C);}
	else {DrawArcana(C);}
	BuildFire(C);
	C.SortIce(IceOrder,IceEye);
	Frozen.Flush(Surface,0);
	Lines.Flush(Surface,1);
	Particles.Flush(Surface,2);
	Gas.Flush(Surface,3);
	Fire.Flush(Surface,4);
	Solid.Flush(Surface,5);
}

void APowerEffect::DrawWeb(FPowerCanvas& C)
{
	using namespace PowerArt;
	const FVector P=C.Origin;
	const float T=C.T;
	if(Mode==EPowerEffect::Contact)
	{
		C.Scatter(P,T/.37f,278.f,46,Gold);
		C.Flare(P,103.f,Amber,1.f-Ease(T/.21f));
		C.Glint(P,53.f,Sun,1.f-Ease(T/.16f));
		Glow(P,Amber,3.f*(1.f-Ease(T/.24f)),340.f);
		return;
	}
	if(Mode==EPowerEffect::WebField)
	{
		const int32 Spokes=18;
		const float Wave=Ease(T/.38f);
		auto Node=[&](int32 I,float U)
		{
			I=I%Spokes;
			const float A=I*(2.f*PI/Spokes)+.027f*FMath::Sin(I*2.53f);
			const float D=(.94f+.06f*Rnd(I))*U;
			return P+Circle(A)*(D*900.f)+Up*(5.f+D*(14.f+20.f*Rnd(2*I))+42.f*FMath::Exp(-FMath::Square((Wave-U)*6.f))*(1.f-Ease(T/.56f)));
		};
		for(int32 I=0;I<Spokes;++I)
		{
			const FVector Tip=Node(I,Wave);
			C.Thread(P,Tip,2.8f,Silk,.64f,.18f);
			const float Pulse=Clamp01(T*2.1f-.08f*Rnd(I));
			C.Flare(Node(I,Pulse),26.f,Ice,.84f*(1.f-Ease((T-.38f)/.36f)));
			C.Glint(Tip,20.f,Ice,.44f*(1.f-Ease(T/.68f)));
			for(int32 J=1;J<=6;++J)
			{
				const float D=.12f*J+.007f*J*J;
				if(D>Wave+.012f) {break;}
				const FVector A=Node(I,D),B=Node(I+1,D);
				const FVector Dip=((A+B)*.5-P).GetSafeNormal()*(-D*(24.f+19.f*Rnd(I+J)));
				C.Curve(6,1.91f+.77f*Rnd(J),Silk,.55f,[&](float U){return FMath::Lerp(A,B,U)+Dip*(4.f*U*(1.f-U));});
				if((I+J)%4==1) {C.Glint(A,9.f,Silk,.52f);}
			}
		}
		Glow(P+Up*50,Ice,2.7f*(1.f-Ease(T/.54f)),650.f);
		return;
	}
	if(Target.IsValid()) {EndPoint=Target->GetComponentLocation();}
	else {Finish();}
	const FVector B=EndPoint+Up*15;
	const bool Dash=Mode==EPowerEffect::Dash;
	if(Mode==EPowerEffect::Pull || Dash || Mode==EPowerEffect::Bind)
	{
		const float Hold=(Mode==EPowerEffect::Bind)?1.f-Ease((T-.23f)/.19f):1.f;
		for(int32 Hand=0;Hand<(Dash?2:1) && Hold>0;Hand++)
		{
			const FVector A=Socket(Hand?TEXT("hand_l"):TEXT("hand_r"));
			const FVector L=FMath::Lerp(A,B,Ease(T/.074f));
			const FVector Fwd=(L-A).GetSafeNormal();
			const FVector Y=(Up^Fwd).GetSafeNormal(),Z=Fwd^Y;
			C.Thread(A,L,2.3f,Silk,.72f*Hold);
			for(int32 I=0;I<3;I++)
			{
				C.Curve(40,1.24f,Silk,.54f*Hold,[&](float U)
				{
					const float Angle=U*18.f+I*2.094f+T*11.f;
					const float Arc=FMath::Sin(PI*U);
					return FMath::Lerp(A,L,U)+Arc*(Plane(Angle,Y,Z)*(3.7f+7.f*(1.f-Ease(T/.24f)))-Up*(Dash?2.f:8.f));
				});
			}
			C.Glint(A,15.f,Ice,Hold*.65f);
			C.Flare(A,21.f,Ice,.63f*Hold);
			C.Flare(L-Fwd*23,33.f,Silk,.7f*Hold);
			C.Glint(L,22.f,Silk,Hold*.71f);
			for(int32 I=0;I<9;I++)
			{
				const FVector Petal=Plane(.69813f*I,Y,Z)*(28.f+23.f*Rnd(I));
				C.Thread(L-Fwd*40,L+Petal-Fwd*22,2.f,Silk,.65f*Hold,.6f);
				const FVector Next=Plane(.69813f*(I+1),Y,Z)*(28.f+23.f*Rnd((I+1)%9));
				C.Curve(5,1.47f,Silk,.56f*Hold,[&](float U){
					return L+FMath::Lerp(Petal,Next,U)*(.76f-.17f*FMath::Sin(PI*U))-Fwd*30;
				});
			}
		}
		if(Dash && Source.IsValid())
		{
			const FVector At=Source->GetActorLocation();
			const FVector Fwd=(B-P).GetSafeNormal(),Y=(Up^Fwd).GetSafeNormal();
			for(int32 I=0;I<15;I++)
			{
				const FVector Offset=Plane(I*2.4f,Y,Up)*(44.f+39.f*Rnd(I));
				C.Curve(12,2.2f+2.f*Rnd(I),Silk,.45f,[&](float U)
				{
					return FMath::Lerp(At,P,U*(.38f+.6f*Rnd(I)))+Offset*(1.f+.25f*FMath::Sin(7.f*U+I))+Up*(73.f*U);
				},.96f);
			}
		}
		if(Mode!=EPowerEffect::Bind) {return;}
	}
	const float Tight=Ease((T-.1f)/.44f);
	const float Weave=Ease(T/.42f);
	auto Knot=[&](int32 I,int32 J)
	{
		const float A=(I+.48f*(J&1))*(2.f*PI/9.f)+Tight*.61f;
		const float Z=J*32.f-78.f;
		const float Radius=(52.f+12.f*FMath::Sin(J*.65f)-.18f*FMath::Abs(Z)+Rnd(J+I%9)*7.f)*(1.62f-.62f*Tight);
		return EndPoint+Circle(A)*Radius+Up*(Z+6.f*FMath::Sin(2.f*A+J));
	};
	for(int32 I=0;I<9;I++)
	{
		const FVector Anchor=EndPoint+Circle(I*.69813f+.6f)*(124.f+52.f*Rnd(I))-Up*87;
		C.Thread(Knot(I,I%3),Anchor,1.9f,Silk,.57f*Weave,.51f);
		const FVector Line=Knot(I,I%3)-Anchor;
		C.Thread(Anchor,Anchor+Line*.26+Circle(I*.69813f+HALF_PI)*13,1.43f,Silk,.5f*Weave,.79f);
		C.Flare(Knot(I,4),11.f,Silk,(1.f-Tight)*Weave);
		for(int32 J=0;J<=5;J++)
		{
			if(J>Weave*5.1f) {break;}
			const FVector A=Knot(I,J);
			C.Thread(A,Knot(I+1,J),1.43f,Silk,.29f);
			if(J>0)
			{
				C.Thread(A,Knot(I,J-1),1.72f,Silk,.39f);
				C.Thread(A,Knot(I+(J%2?1:-1),J-1),1.4f,Silk,.33f);
			}
			if((I+J)%4==0) {C.Glint(A,5.f,Silk,.45f);}
		}
	}
}
