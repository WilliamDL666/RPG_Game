#include "PowerEffect.h"

#include "ArcanaKit.h"
#include "PowerCanvas.h"
#include "EnergyFx.h"
#include "TimeStop.h"
#include "FiberLine.h"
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
		TEXT("/Game/HeroVerse/Cinema/M_Lens.M_Lens"),
		TEXT("/Game/HeroVerse/Cinema/M_ArAegis.M_ArAegis"),TEXT("/Game/HeroVerse/Cinema/M_ArBlade.M_ArBlade"),TEXT("/Game/HeroVerse/Cinema/M_ArSweep.M_ArSweep"),
		TEXT("/Game/HeroVerse/Cinema/M_ArBolt.M_ArBolt"),TEXT("/Game/HeroVerse/Cinema/M_ArWell.M_ArWell"),TEXT("/Game/HeroVerse/Cinema/M_ArWisp.M_ArWisp"),
		TEXT("/Game/HeroVerse/Cinema/M_ArIce.M_ArIce"),TEXT("/Game/HeroVerse/Cinema/M_ArSlab.M_ArSlab")})
	{
		All.Add(LoadObject<UMaterialInterface>(nullptr,Path));
	}
	AFiberLoom::Materials(All);
	All.Append(AEnergyFx::Materials());
	return All;
}

void APowerEffect::Struck(const FVector& From)
{
	StruckAge=0.f;
	StruckDir=(From-(Source.IsValid()?Source->GetActorLocation():GetActorLocation())).GetSafeNormal(SMALL_NUMBER,FVector::UpVector);
	if(Mode!=EPowerEffect::Aegis && Mode!=EPowerEffect::Blades) {return;}
	UArcanaKit& K=Tools();
	int32 Slot=0;
	if(Mode==EPowerEffect::Blades)
	{
		// The nearest blade that is not already on its way.
		double Best=BIG_NUMBER;
		Slot=INDEX_NONE;
		for(int32 I=0;I<K.Parts.Num();++I)
		{
			const double D=FVector::DistSquared(K.Parts[I]->GetComponentLocation(),From);
			if(D<Best && !K.Blows.ContainsByPredicate([&](const FArcanaBlow& B) {return B.Slot==I && Age-B.Start<.4f;})) {Best=D; Slot=I;}
		}
		if(Slot==INDEX_NONE) {return;}
	}
	K.Blows.Add({From,StruckDir,Age,Slot,false});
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
			FireLook->SetVectorParameterValue(TEXT("SunCol"),Shine*(bShade ? .06f : Kit ? UArcanaKit::LowSun(Toward) : 1.f));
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
	// Broken ground is a matter for stone and dust now, not for lines.
	if(Kind==EPowerEffect::Quake) {AEnergyFx::Quake(Caster,Center,Size); return nullptr;}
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
	if(Mode==EPowerEffect::Meteor)
	{
		Core=NewObject<UStaticMeshComponent>(this);
		Core->SetupAttachment(Surface);
		Core->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Core->SetCanEverAffectNavigation(false);
		Core->SetCastShadow(false);
		Core->SetStaticMesh(HeroVisuals::Sphere());
		Core->SetMaterial(0,Mats[6]);
		Core->SetRelativeScale3D(FVector(.001));
		Core->RegisterComponent();
	}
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
	static float Dim=1.f,Low=1.f;
	if(Checked!=GFrameCounter)
	{
		Checked=GFrameCounter;
		FVector Toward;
		FLinearColor Shine,Air;
		const ACityClock* Clock=ACityClock::Get(GetWorld());
		const bool bSun=Clock && Clock->GetSun(Toward,Shine,Air);
		Dim=bSun ? FMath::Clamp(.28f+.4f*Shine.GetLuminance(),.28f,1.f) : 1.f;
		Low=bSun ? UArcanaKit::LowSun(Toward) : 1.f;
	}
	Light->SetIntensity(Power*(Kit ? FMath::Min(Dim,Low) : Dim)*PowerArt::Ease((Lifetime-Age)/FadeTime));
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
	if(Kit) {Kit->Begin();}
	FPowerCanvas C{Lines,Particles,Gas,GetActorLocation(),Cam->GetCameraLocation(),Basis.GetUnitAxis(EAxis::Y),
		Basis.GetUnitAxis(EAxis::Z),PowerArt::Ease((Lifetime-Age)/FadeTime),Age,Sprites,Solid,Frozen};
	if(Mode<=EPowerEffect::Contact) {DrawWeb(C);}
	else if(Mode<=EPowerEffect::Gravity) {DrawEnergy(C);}
	else if(Mode<=EPowerEffect::Landing) {DrawForms(C);}
	else if(Mode<=EPowerEffect::Flight) {DrawMotion(C);}
	else if(Mode<=EPowerEffect::Implode) {DrawStrike(C);}
	else if(Mode==EPowerEffect::Blast) {DrawBlast(C);}
	else if(Mode==EPowerEffect::Sparks) {DrawSparks(C);}
	else if(Mode==EPowerEffect::Burn) {DrawBurn(C);}
	else {DrawArcana(C);}
	BuildFire(C);
	C.SortIce(IceOrder,IceEye);
	Frozen.Flush(Surface,0);
	Lines.Flush(Surface,1);
	Particles.Flush(Surface,2);
	Gas.Flush(Surface,3);
	Fire.Flush(Surface,4);
	Solid.Flush(Surface,5);
	if(Kit) {Kit->Flush();}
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
	DrawFiber(C);
}
