#include "Hero_Prime.h"
#include "HeroCinema.h"

#include "Animation/AnimSequence.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "HeroCombat.h"
#include "HeroFX.h"
#include "PowerEffect.h"

namespace PrimeMelee
{
	enum EMove : int32 { Jab, Cross, Body, Round, Spin, Wheel, Finish, Rising, Aerial, Stomp, Count };
	struct FMove
	{
		const TCHAR* Clip;
		const TCHAR* Bone;
		// Measured on the retargeted skeleton at 60 samples/sec. Trim long
		// neutral heads and tails without changing the shared animation assets.
		float Start, Contact, End, Rate;
		float Damage, Lunge, Reach, Push, Lift, Freeze;
	};
	const FMove Moves[]={
		{TEXT("Volume1_jab_L"),TEXT("hand_l"),  8,20,32,1.51f,  9,330,163,  82,  0,.043f},
		{TEXT("Volume1_jab_cross"),TEXT("hand_r"),17,29,42,1.42f,11,345,191, 125,  0,.051f},
		{TEXT("attacks_punch3"),TEXT("hand_l"), 1,14,27,1.47f, 12,345,184, 140,  0,.057f},
		{TEXT("attacks_kick5"),TEXT("foot_r"),  3,17,29,1.34f, 14,401,211, 150, 60,.063f},   // high roundhouse
		{TEXT("attacks_kick4"),TEXT("foot_l"),  9,27,42,1.55f, 15,420,205, 170, 90,.060f},   // leaping spin kick
		{TEXT("attacks_kick2"),TEXT("foot_l"), 15,44,58,1.95f, 17,420,205, 190,120,.068f},   // over the hands
		{TEXT("attacks_Jump_kick02"),TEXT("foot_l"), 5,27,45,1.38f,30,480,205,1300,480,.110f}, // flying double kick
		{TEXT("attacks_Jump_UpperCut01"),TEXT("hand_r"), 0,10,38,1.14f,21,502,176,214,705,.084f},
		{TEXT("Volume1_MT_airspinkick"),TEXT("foot_r"),36,57,82,1.69f,27,405,198,1190,365,.095f},
		{TEXT("Inplace_Jump_atk1"),TEXT("foot_l"),20,34,46,1.30f,30,420,205,420,-1300,.100f}   // axe kick straight down
	};
	static_assert(UE_ARRAY_COUNT(Moves)==Count);
}

void AHero_Prime::LoadStrikes()
{
	for(const auto& Move : PrimeMelee::Moves) { Strikes.Add(HeroCombat::FindMartialAnim(Move.Clip)); }
}

void AHero_Prime::HandleAttack()
{
	using namespace PrimeMelee;
	if(IsDead() || IsStunned() || !IsPlayerControlled()) {return;}
	if(HoldTime>0.f)
	{
		if(HoldTime>5.34f) {return;}
		DropLift(true,true);
		PlayOneShot(Casts[Shockwave],1.3f);
		return;
	}
	if(IsBusyMoving()) {return;}
	const float Now=GetWorld()->GetTimeSeconds();
	if(ActiveStrike!=INDEX_NONE)
	{
		// Buffer only one follow-up. Hits during recovery do not reset the pose.
		if(StrikeFrame>Moves[ActiveStrike].Start+3.f) {QueuedUntil=Now+.41f;}
		return;
	}
	const bool bAir=GetCharacterMovement()->IsFalling();
	if(bAir && bAirStrikeUsed) {return;}
	const int32 Next=(Now-LastAttackTime<.91f && ComboIndex<Finish) ? ComboIndex+1 : Jab;
	StartStrike(bAir ? Aerial : (bSprinting && Next==Jab ? Rising : Next));
}

void AHero_Prime::StartStrike(int32 Move)
{
	using namespace PrimeMelee;
	if(!Strikes.IsValidIndex(Move) || !Strikes[Move])
	{
		Super::HandleAttack();
		return;
	}
	const auto& M=Moves[Move];
	ActiveStrike=Move;
	ComboIndex=Move;
	LastAttackTime=GetWorld()->GetTimeSeconds();
	QueuedUntil=-1.f;
	bConnected=false;
	bLaunchConnected=false;
	bSwung=false;
	StrikeFrame=M.Start;
	if(Move>=Aerial) { bAirStrikeUsed=true; }
	// The leap in the clip is only a pose: hang in the air for the kick, then drop with the axe kick.
	if(Move==Stomp) { LaunchCharacter(FVector(0,0,-260),false,true); }
	StrikeDir=GetCameraForward(true);
	StrikeFocus.Reset();
	for(auto* Enemy:HeroCombat::FindEnemies(this,GetActorLocation(),M.Lunge,StrikeDir,.28f))
	{
		const FVector Delta=Enemy->GetActorLocation()-GetActorLocation();
		if(FMath::Abs(Delta.Z)>(Move>=Aerial?265:158)) {continue;}
		FCollisionQueryParams Q(SCENE_QUERY_STAT(StrikeApproach),false,this);
		Q.AddIgnoredActor(Enemy);
		if(GetWorld()->LineTraceTestByChannel(GetActorLocation(),Enemy->GetActorLocation(),ECC_Visibility,Q)) {continue;}
		StrikeFocus=Enemy;
		StrikeDir=Delta.GetSafeNormal2D(SMALL_NUMBER,StrikeDir);
		break;
	}
	SetActorRotation(StrikeDir.Rotation());
	ResumeLocomotion();
	GetMesh()->PlayAnimation(Strikes[Move],false);
	GetMesh()->SetPlayRate(0.f);
	GetMesh()->SetPosition(StrikeFrame/60.f,false);
	UE_LOG(LogTemp,Verbose,TEXT("HeroVerse: strike start %d %s"),Move,M.Clip);
}

void AHero_Prime::CancelStrike(bool bBreakChain)
{
	if(ActiveStrike!=INDEX_NONE)
	{
		auto* Anim=GetMesh()->GetSingleNodeInstance();
		if(Anim && Anim->GetCurrentAsset()==Strikes[ActiveStrike]) {ResumeLocomotion();}
	}
	if(Swipe.IsValid()) { Swipe->Finish(.09f); Swipe.Reset(); }
	StrikeFocus.Reset();
	ActiveStrike=INDEX_NONE;
	QueuedUntil=-1.f;
	if(bBreakChain) {LastAttackTime=-100.f;}
}

void AHero_Prime::AdvanceStrike(float DeltaSeconds)
{
	using namespace PrimeMelee;
	if(ActiveStrike<Aerial && GetCharacterMovement()->IsMovingOnGround()) {bAirStrikeUsed=false;}
	if(ZoomPulse>0.f)
	{
		ZoomPulse=FMath::Max(0.f,ZoomPulse-DeltaSeconds*5.6f);
		if(!bInFlight) { FollowCamera->SetFieldOfView(BaseFieldOfView-ZoomPeak*ZoomPulse*ZoomPulse); }
	}
	if(ActiveStrike==INDEX_NONE) {return;}
	auto* Anim=GetMesh()->GetSingleNodeInstance();
	if(IsStunned() || IsDead() || !IsPlayerControlled() || IsBusyMoving() ||
		!Anim || Anim->GetCurrentAsset()!=Strikes[ActiveStrike])
	{
		CancelStrike();
		return;
	}
	const auto& M=Moves[ActiveStrike];
	StrikeFrame+=DeltaSeconds*60.f*M.Rate;
	if(!bConnected)
	{
		if(StrikeFocus.IsValid() && !StrikeFocus->IsDead())
		{
			const FVector To=StrikeFocus->GetActorLocation()-GetActorLocation();
			if(To.Size2D()>20 && To.Size2D()<M.Lunge+50 && To.Dot(StrikeDir)>0)
			{
				StrikeDir=To.GetSafeNormal2D();
				const float Gap=FMath::Max(0.f,float(To.Size2D())-(M.Reach-56.f));
				const float Steps=1.f+FMath::Max(0.f,M.Contact-StrikeFrame)/FMath::Max(.01f,60.f*M.Rate*DeltaSeconds);
				const float Step=FMath::Min(Gap/Steps,DeltaSeconds*(ActiveStrike==Rising?2500.f:1650.f));
				if(Step>0.f) {SetActorLocation(GetActorLocation()+StrikeDir*Step,true);}
			}
		}
		// The phase of the spinning kick used here sweeps from the right.
		// Aim its foot, independently of the direction used for hit tests.
		const FRotator Offset=ActiveStrike==Aerial ? FRotator(0,-30,0) : FRotator::ZeroRotator;
		SetActorRotation(StrikeDir.Rotation()+Offset);
	}
	GetMesh()->SetPosition(FMath::Min(StrikeFrame,M.End)/60.f,false);
	if(!bSwung && StrikeFrame>=M.Contact-10.f)
	{
		bSwung=true;
		AHeroFX::Sound(GetWorld(),GetActorLocation(),EHeroCue::Swipe,ActiveStrike>=Round?.87f:1.12f);
		Swipe=APowerEffect::Play(EPowerEffect::Swipe,this,GetActorLocation(),.38f,nullptr,StrikeDir,ActiveStrike>=Round?1.35f:.86f);
		if(Swipe.IsValid()) { Swipe->TrackJoint(FName(M.Bone)); }
	}
	if(!bConnected && StrikeFrame>=M.Contact)
	{
		bConnected=true;
		ConnectStrike();
		// Keep the contact pose for a frame even at a very low frame rate.
		GetMesh()->SetPosition(M.Contact/60.f,false);
		return;
	}
	// The link is conditional on a confirmed launcher, never on a whiff.
	if(ActiveStrike==Rising && StrikeFrame>=22.f && bLaunchConnected && QueuedUntil>=GetWorld()->GetTimeSeconds())
	{
		CancelStrike(false);
		LaunchCharacter(StrikeDir*147.f+FVector::UpVector*756.f,true,true);
		StartStrike(Aerial);
		return;
	}
	if(StrikeFrame<M.End) {return;}
	const int32 Completed=ActiveStrike;
	if(Completed==Aerial && QueuedUntil>=GetWorld()->GetTimeSeconds() && GetCharacterMovement()->IsFalling())
	{
		CancelStrike(false);
		StartStrike(Stomp);
		return;
	}
	const bool bFollow=QueuedUntil>=GetWorld()->GetTimeSeconds() && Completed<Finish;
	CancelStrike(false);
	if(bFollow) { StartStrike(Completed+1); }
}

void AHero_Prime::ConnectStrike()
{
	using namespace PrimeMelee;
	const auto& M=Moves[ActiveStrike];
	const FVector From=GetActorLocation();
	const bool bHeavy=ActiveStrike>=Finish;
	const float Height=ActiveStrike>=Aerial ? 157.f:148.f;
	const FVector Pivot=From+StrikeDir*M.Reach*.72;
	int32 Contacts=0;
	for(auto* Enemy:HeroCombat::FindEnemies(this,From,M.Reach+Height,StrikeDir,ActiveStrike>=Round?.41f:.71f))
	{
		const FVector Center=Enemy->GetActorLocation();
		const FVector V=Center-From;
		if(V.Size2D()>M.Reach || FMath::Abs(V.Z)>Height || (Center-Pivot).Size2D()>M.Reach*.82f) { continue; }
		FCollisionQueryParams Q(SCENE_QUERY_STAT(StrikeContact),false,this);
		Q.AddIgnoredActor(Enemy);
		if(GetWorld()->LineTraceTestByChannel(From,Center,ECC_Visibility,Q)) { continue; }
		const FVector D=V.GetSafeNormal2D(SMALL_NUMBER,StrikeDir);
		FCombatHit Hit=MakeHit(M.Damage,bHeavy?.94f:.39f);
		Hit.HitStop=M.Freeze;
		Hit.Reaction=ActiveStrike==Body ? EStrikeReaction::Body : (ActiveStrike==Jab ? EStrikeReaction::Light : EStrikeReaction::Head);
		Hit.Knockback=D*M.Push+FVector::UpVector*M.Lift;
		const float Applied=Enemy->ReceiveHit(Hit,this);
		if(Applied<=0) { continue; }
		if(Enemy->IsDead())
		{
			// The blow that ends the fight gets its close-up.
			bool bLast=true;
			for(const auto* Other:HeroCombat::FindEnemies(this,From,2600.f)) { bLast&=Other==Enemy || Other->IsDead(); }
			if(AHeroCinema* Cam=AHeroCinema::Get(this); Cam && bLast) { Cam->Shoot(EHeroShot::Strike,this,1.3f,.22f,Enemy); }
		}
		const float Z=ActiveStrike>=Aerial ? FMath::Clamp(float(From.Z+46.f-Center.Z),-67.f,46.f) : (ActiveStrike==Body?4.f:39.f);
		const FVector At=Center-D*Enemy->GetCapsuleComponent()->GetScaledCapsuleRadius()+FVector(0,0,Z);
		const FVector Line=(D+FVector::UpVector*(ActiveStrike==Rising?1.75:.18)).GetSafeNormal();
		APowerEffect::Play(EPowerEffect::Strike,this,At,bHeavy?.45f:.29f,nullptr,Line,bHeavy?1.46f:.83f);
		// Contact: sparks thrown off along the blow, a tight flash ring, and a kick of the camera. Heavies blow up.
		AHeroFX::Sparks(GetWorld(),At,ESpark::Burst,bHeavy?.95f:.42f,D+FVector::UpVector*.35f);
		AHeroFX::SpawnShockwave(GetWorld(),At,bHeavy?170.f:95.f,FLinearColor(.35f,.85f,1.f),bHeavy?.22f:.14f);
		if(bHeavy) { AHeroFX::Pattern(GetWorld(),At,105.f,FLinearColor(.45f,.85f,1.f),.24f,EPowerShape::Flare,D); }
		AddCameraShake(bHeavy?9.f:3.5f);
		if(ActiveStrike==Rising) {bLaunchConnected=true;}
		if(!Contacts++)
		{
			if(ActiveStrike==Stomp) { APowerEffect::Play(EPowerEffect::Quake,this,Center-FVector(0,0,85),.8f,nullptr,FVector::ZeroVector,.5f); }
			AHeroFX::Sound(GetWorld(),At,bHeavy?EHeroCue::Breaker:EHeroCue::Strike,1.04f-ActiveStrike*.033f);
			ZoomPulse=1.f;
			ZoomPeak=bHeavy?4.f:1.45f;
		}
		if(ActiveStrike<Round || Contacts>=3) {break;}
	}
	ApplyRadialPush(Pivot,bHeavy?126.f:84.f,bHeavy?1440.f:630.f,.3f);
	UE_LOG(LogTemp,Log,TEXT("HeroVerse: strike %d clip=%s contacts=%d base=%.0f hold=%.3f"),
		ActiveStrike,M.Clip,Contacts,M.Damage,Contacts?M.Freeze:0.f);
}
