#include "Hero_Prime.h"

#include "Components/CapsuleComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "HeroCombat.h"
#include "HeroFX.h"
#include "PowerEffect.h"

void AHero_Prime::LaunchHeld(UPrimitiveComponent* Body,bool bSlam)
{
	if(!IsValid(Body)) {return;}
	AActor* Held=Body->GetOwner();
	if(!Held) {return;}
	const FVector Start=Body->Bounds.Origin;
	const FVector View=GetControlRotation().Vector();
	const FVector Eye=GetActorLocation()+FVector(0,0,42);
	FVector Direction=bSlam ? -FVector::UpVector : View;
	const float Speed=bSlam?3450.f:3140.f;
	if(!bSlam)
	{
		// Assist only beyond the lifted object, inside the reticle cone and
		// with a clear line from the object itself. Free throws still use pitch.
		float Best=.945f;
		FCollisionQueryParams AimQuery(SCENE_QUERY_STAT(KineticAim),false,this);
		AimQuery.AddIgnoredActor(Held);
		for(auto* Victim:HeroCombat::FindEnemies(this,Start,2650.f,View,.52f))
		{
			if(Victim==Held) {continue;}
			const FVector D=Victim->GetActorLocation()-Start;
			if(D.Dot(View)<85.f) {continue;}
			const float Score=View.Dot((Victim->GetActorLocation()-Eye).GetSafeNormal())-.000012f*D.Size();
			if(Score<=Best) {continue;}
			FHitResult Hit;
			if(GetWorld()->LineTraceSingleByChannel(Hit,Start,Start+D,ECC_Visibility,AimQuery) && Hit.GetActor()!=Victim) {continue;}
			Best=Score;
			const float Flight=D.Size()/Speed;
			const FVector Lead=(Victim->GetVelocity()*Flight).GetClampedToMaxSize(93.);
			Direction=(D+Lead+FVector::UpVector*(520.f*Flight*Flight)).GetSafeNormal();
		}
	}
	const FVector Toss=Direction*Speed;
	if(auto* Enemy=Cast<ACombatCharacter>(Held))
	{
		// LaunchCharacter with a negative Z normally *adds* to the vertical
		// speed on hit. Clear the suspension velocity before the downward move.
		Enemy->GetCharacterMovement()->StopMovementImmediately();
		FCombatHit Hit=MakeHit(bSlam?14.f:16.f,.85f);
		Hit.HitStop=0.f;
		Hit.Knockback=Toss;
		if(Enemy->ReceiveHit(Hit,this)<=0.f) {return;}
	}
	else {Body->SetPhysicsLinearVelocity(Toss);}
	FThrownObject& Shot=Thrown.AddDefaulted_GetRef();
	Shot.Body=Body;
	Shot.Previous=Start;
	Shot.Aim=Direction;
	Shot.bSlam=bSlam;
	const FVector Ext=Body->Bounds.BoxExtent;
	Shot.Radius=FMath::Clamp(float(FMath::Min(Ext.X,Ext.Y)),12.f,118.f);
	Shot.Height=FMath::Clamp(float(Ext.Z),12.f,176.f);
	Shot.Trail=APowerEffect::Play(EPowerEffect::KineticTrail,this,Start,0.f,Body,Direction,Shot.Radius);
	AHeroFX::Sound(GetWorld(),Start,EHeroCue::Fling,bSlam?.80f:1.12f);
	AddCameraShake(bSlam?3.5f:2.f);
	UE_LOG(LogTemp,Log,TEXT("HeroVerse: kinetic release %s held=%s velocity=%s"),bSlam?TEXT("slam"):TEXT("throw"),*Held->GetName(),*Toss.ToString());
}

void AHero_Prime::StopThrown()
{
	for(auto& Shot:Thrown)
	{
		if(Shot.Trail.IsValid()) {Shot.Trail->Finish(.1f);}
	}
	Thrown.Reset();
}

void AHero_Prime::TickThrown(float Dt)
{
	FCollisionObjectQueryParams Types;
	Types.AddObjectTypesToQuery(ECC_Pawn);
	Types.AddObjectTypesToQuery(ECC_WorldStatic);
	Types.AddObjectTypesToQuery(ECC_WorldDynamic);
	Types.AddObjectTypesToQuery(ECC_PhysicsBody);
	for(int32 I=Thrown.Num()-1;I>=0;--I)
	{
		auto& Shot=Thrown[I];
		Shot.Time+=Dt;
		auto* Body=Shot.Body.Get();
		bool bDone=!Body || Shot.Time>2.35f || IsDead();
		if(!bDone)
		{
			const FVector Now=Body->Bounds.Origin;
			const FVector Step=Now-Shot.Previous;
			const FVector Axis=Step.GetSafeNormal(.01,Shot.Aim);
			FCollisionQueryParams Q(SCENE_QUERY_STAT(KineticSweep),false,this);
			Q.AddIgnoredActor(Body->GetOwner());
			TArray<FHitResult> Hits;
			// Follow the swept volume, not just the position observed after
			// simulation. The small bias accounts for capsule contact offsets.
			const float R=Shot.Radius*.92f;
			const auto Shape=FCollisionShape::MakeCapsule(R,FMath::Max(R,Shot.Height-3.f));
			GetWorld()->SweepMultiByObjectType(Hits,Shot.Previous,Now+Axis*11.f,FQuat::Identity,Types,Shape,Q);
			const FHitResult* First=nullptr;
			for(const auto& H:Hits)
			{
				if(!H.GetComponent() || H.GetComponent()->GetCollisionEnabled()==ECollisionEnabled::NoCollision) {continue;}
				if(const auto* Target=Cast<ACombatCharacter>(H.GetActor()))
				{
					if(Target->IsDead() || Target->Team==Team) {continue;}
				}
				else if(Cast<APawn>(H.GetActor()) || H.GetComponent()->GetCollisionResponseToChannel(ECC_Pawn)!=ECR_Block) {continue;}
				if(H.bStartPenetrating && H.Normal.Dot(Axis)>.01) {continue;}
				if(!First || First->Time>H.Time) {First=&H;}
			}
			if(First)
			{
				const FVector Normal=First->ImpactNormal.GetSafeNormal(SMALL_NUMBER,-Axis);
				const FVector Point=First->bStartPenetrating ? Now-Normal*R : FVector(First->ImpactPoint);
				KineticHit(Shot,Point,Normal,Cast<ACombatCharacter>(First->GetActor()));
				bDone=true;
			}
			// Physics may resolve a bounce between two ticks. A short probe
			// under the last position catches a genuine floor contact.
			else if(Shot.Time>.035f && (Shot.bSlam || Step.Z<0))
			{
				FHitResult Floor;
				if(GetWorld()->LineTraceSingleByObjectType(Floor,Now,Now-FVector::UpVector*(Shot.Height+13.f),
					FCollisionObjectQueryParams(ECC_WorldStatic),Q))
				{
					KineticHit(Shot,Floor.ImpactPoint,Floor.ImpactNormal,nullptr);
					bDone=true;
				}
			}
			Shot.Previous=Now;
		}
		if(bDone)
		{
			if(Shot.Trail.IsValid()) {Shot.Trail->Finish(.155f);}
			Thrown.RemoveAtSwap(I,1,EAllowShrinking::No);
		}
	}
}

void AHero_Prime::KineticHit(FThrownObject& Shot,FVector Point,FVector Normal,ACombatCharacter* Direct)
{
	UPrimitiveComponent* Body=Shot.Body.Get();
	if(!Body) {return;}
	auto* Victim=Cast<ACombatCharacter>(Body->GetOwner());
	const float Range=Shot.bSlam?440.f:360.f;
	const FVector Center=Point+Normal*19.f;
	const FVector From=Center+FVector::UpVector*26.f;
	auto Nearby=HeroCombat::FindEnemies(this,Center,Range);
	if(Direct) {Nearby.AddUnique(Direct);}
	if(Victim) {Nearby.AddUnique(Victim);}
	float Total=0.f;
	int32 Count=0;
	for(ACombatCharacter* Other:Nearby)
	{
		if(Other->IsDead() || Other->Team==Team) {continue;}
		const bool bPrimary=Other==Direct || Other==Victim;
		const FVector To=Other->GetActorLocation()-Center;
		if(!bPrimary)
		{
			FCollisionQueryParams Q(SCENE_QUERY_STAT(KineticSight),false,this);
			Q.AddIgnoredActor(Body->GetOwner());
			Q.AddIgnoredActor(Other);
			if(Direct) { Q.AddIgnoredActor(Direct); }
			if(To.Size()>Range || GetWorld()->LineTraceTestByChannel(From,Other->GetActorLocation(),ECC_Visibility,Q)) {continue;}
		}
		const float Power=bPrimary?1.f:FMath::Lerp(.89f,.32f,FMath::Clamp(float(To.Size())/Range,0.f,1.f));
		const float Damage=Other==Victim ? (Shot.bSlam?48.f:34.f) : (Shot.bSlam?45.f:50.f)*Power;
		FCombatHit Hit=MakeHit(Damage,.65f+.35f*Power);
		Hit.HitStop=bPrimary?.072f:0.f;
		const FVector Away=Other==Direct ? Shot.Aim.GetSafeNormal2D() : To.GetSafeNormal2D();
		Hit.Knockback=Away*(1020.f*Power)+FVector::UpVector*((Other==Victim?390.f:655.f)*Power);
		const float Dealt=Other->ReceiveHit(Hit,this);
		if(Dealt>0.f) {++Count; Total+=Dealt;}
	}
	ApplyRadialPush(Center,Range,880.f,.52f);
	APowerEffect::Play(EPowerEffect::KineticImpact,this,Center,.77f,nullptr,Normal,Range);
	AHeroFX::Sound(GetWorld(),Center,EHeroCue::Rupture,Shot.bSlam?.91f:1.09f);
	const float Distance=FVector::Dist(GetActorLocation(),Center);
	AddCameraShake(7.f*FMath::Clamp(1.f-Distance/2400.f,.12f,1.f));
	UE_LOG(LogTemp,Log,TEXT("HeroVerse: kinetic impact %s hit=%s contacts=%d total=%.1f at=%s t=%.3f"),
		Shot.bSlam?TEXT("slam"):TEXT("throw"),*GetNameSafe(Direct),Count,Total,*Point.ToString(),Shot.Time);
}
