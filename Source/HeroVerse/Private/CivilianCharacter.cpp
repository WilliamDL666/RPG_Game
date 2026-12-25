#include "CivilianCharacter.h"

#include "Animation/AnimSingleNodeInstance.h"
#include "Animation/BlendSpace.h"
#include "Camera/PlayerCameraManager.h"
#include "CityInfo.h"
#include "Components/CapsuleComponent.h"
#include "EnemyCharacter.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "HeroCombat.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "StreetTraffic.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	FVector2D RightSide(const FVector2D& Way) { return FVector2D(-Way.Y, Way.X); }
}

// ---------------------------------------------------------------------------
// What the crowd knows

void UCrowdField::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	const float Now = GetWorld()->GetTimeSeconds();
	if (const ACharacter* Player = Cast<ACharacter>(UGameplayStatics::GetPlayerPawn(this, 0)))
	{
		Hero = Player->GetActorLocation();
		HeroWide = Player->GetCapsuleComponent()->GetScaledCapsuleRadius();
	}
	if (Now < NextLook) { return; }
	NextLook = Now + 0.25f;
	Threats.RemoveAll([Now](const FThreat& One) { return Now > One.Until; });
	for (TActorIterator<AEnemyCharacter> It(GetWorld()); It; ++It)
	{
		if (!It->IsDead() && It->IsAggro()) { Threats.Add({ It->GetActorLocation(), 1600.f, Now + 0.3f }); }
	}
	if (const UCombatFeed* Feed = GetWorld()->GetSubsystem<UCombatFeed>())
	{
		for (const FDamagePopup& Popup : Feed->Popups)
		{
			if (Now - Popup.Time < 0.6f) { Threats.Add({ Popup.Location, 1400.f, Now + 0.3f }); }
		}
	}
}

void UCrowdField::Fright(const FVector& At, float Range)
{
	Threats.Add({ At, Range, float(GetWorld()->GetTimeSeconds()) + 1.2f });
}

bool UCrowdField::FindThreat(const FVector& From, FVector& Out) const
{
	float Best = BIG_NUMBER;
	for (const FThreat& One : Threats)
	{
		const float Away = FVector::DistSquared(One.At, From);
		if (Away < FMath::Square(One.Range) && Away < Best) { Best = Away; Out = One.At; }
	}
	return Best < BIG_NUMBER;
}

// ---------------------------------------------------------------------------

ACivilianCharacter::ACivilianCharacter()
{
	PrimaryActorTick.bCanEverTick = true;
	Tags.Add(TEXT("Civilian"));
	// No controller and no movement component at work: sixty of them must cost less than one hero.
	AutoPossessAI = EAutoPossessAI::Disabled;
	GetCharacterMovement()->PrimaryComponentTick.bStartWithTickEnabled = false;
	GetCharacterMovement()->SetAutoActivate(false);

	UCapsuleComponent* Capsule = GetCapsuleComponent();
	Capsule->InitCapsuleSize(38.f, 92.f);
	// Web lines and aim traces pass through pedestrians, and bystanders never push the camera into the hero.
	Capsule->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
	Capsule->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	Capsule->SetGenerateOverlapEvents(false);
	bUseControllerRotationYaw = false;

	static ConstructorHelpers::FObjectFinder<USkeletalMesh> Manny(TEXT("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple"));
	static ConstructorHelpers::FObjectFinder<UBlendSpace> Walks(TEXT("/Game/Characters/Mannequins/Anims/Unarmed/BS_Idle_Walk_Run"));
	if (Manny.Succeeded())
	{
		GetMesh()->SetSkeletalMeshAsset(Manny.Object);
	}
	Strides = Walks.Object;
	GetMesh()->SetRelativeLocationAndRotation(FVector(0.f, 0.f, -92.f), FRotator(0.f, -90.f, 0.f));
	// Pedestrians are background dressing: no physics bodies to keep up with the bones, no pose while off screen, fewer poses far away.
	GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	GetMesh()->SetGenerateOverlapEvents(false);
	GetMesh()->KinematicBonesUpdateType = EKinematicBonesUpdateToPhysics::SkipAllBones;
	GetMesh()->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
	GetMesh()->bEnableUpdateRateOptimizations = true;
	GetMesh()->bCastDynamicShadow = false; // the shell around it does

	static ConstructorHelpers::FObjectFinder<USkeletalMesh> ShellMesh(TEXT("/Game/Characters/Apex/SKM_ApexArmor"));
	if (ShellMesh.Succeeded())
	{
		Shell = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Shell"));
		Shell->SetupAttachment(GetMesh());
		Shell->SetSkeletalMeshAsset(ShellMesh.Object);
		Shell->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Shell->SetCollisionResponseToAllChannels(ECR_Ignore);
		Shell->KinematicBonesUpdateType = EKinematicBonesUpdateToPhysics::SkipAllBones;
		Shell->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
	}
}

void ACivilianCharacter::BeginPlay()
{
	Super::BeginPlay();
	Rng.Initialize(GetUniqueID());

	const float Scale = Rng.FRandRange(0.92f, 1.06f);
	SetActorScale3D(FVector(Scale));

	// City service robots: muted enamel, as subdued as coats in a crowd, warm amber eyes. Clearly not APEX (black, red eyes), and nothing that
	// reads as somebody's hero suit: no red, no gold. No lighter than this: in the midday sun anything paler is a white blob.
	static const FLinearColor Bodies[] = {
		FLinearColor(0.055f, 0.060f, 0.066f), FLinearColor(0.055f, 0.060f, 0.066f), FLinearColor(0.075f, 0.120f, 0.180f), FLinearColor(0.110f, 0.150f, 0.190f), FLinearColor(0.270f, 0.225f, 0.160f),
		FLinearColor(0.200f, 0.165f, 0.120f), FLinearColor(0.060f, 0.095f, 0.070f), FLinearColor(0.115f, 0.140f, 0.105f), FLinearColor(0.170f, 0.180f, 0.195f), FLinearColor(0.380f, 0.390f, 0.400f) };
	const FLinearColor Livery = Bodies[Rng.RandRange(0, UE_ARRAY_COUNT(Bodies) - 1)];
	const float Trim = Rng.FRandRange(0.35f, 0.9f);
	if (Shell)
	{
		Shell->SetLeaderPoseComponent(GetMesh());
		const TArray<FName> Slots = Shell->GetMaterialSlotNames();
		for (int32 i = 0; i < Slots.Num(); ++i)
		{
			UMaterialInstanceDynamic* MID = Shell->CreateDynamicMaterialInstance(i);
			if (!MID)
			{
				continue;
			}
			const FString Slot = Slots[i].ToString();
			if (Slot.StartsWith(TEXT("Glow")))
			{
				MID->SetVectorParameterValue(TEXT("Color"), FLinearColor(1.f, 0.62f, 0.2f));
				MID->SetScalarParameterValue(TEXT("Intensity"), 2.5f);
			}
			else
			{
				const FLinearColor Paint = Slot.Contains(TEXT("Hazard")) ? FMath::Lerp(Livery, FLinearColor(0.34f, 0.35f, 0.36f), Trim)
					: Slot.Contains(TEXT("Dark")) ? Livery * 0.3f + FLinearColor(0.02f, 0.02f, 0.02f) : Livery;
				MID->SetVectorParameterValue(TEXT("Color"), Paint);
				MID->SetScalarParameterValue(TEXT("Metallic"), 0.25f);
				MID->SetScalarParameterValue(TEXT("Roughness"), 0.35f);
			}
		}
	}
	for (int32 Slot = 0; Slot < GetMesh()->GetNumMaterials(); ++Slot)
	{
		if (UMaterialInstanceDynamic* MID = GetMesh()->CreateDynamicMaterialInstance(Slot))
		{
			MID->SetVectorParameterValue(TEXT("Paint Tint"), Livery * 0.3f);
			MID->SetScalarParameterValue(TEXT("MetalPaintMetallic"), 0.f);
			MID->SetScalarParameterValue(TEXT("EmissivePower"), 0.f);
		}
	}

	Tall = 92.f * Scale;
	if (Strides)
	{
		GetMesh()->PlayAnimation(Strides, true);
		GetMesh()->SetPosition(Rng.FRandRange(0.f, 1.f), false);
		SpeedAxis = Strides->GetBlendParameter(0).Max > 100.f ? 0 : 1;
	}

	WalkSpeed = Rng.FRandRange(125.f, 185.f);
	RunSpeed = Rng.FRandRange(480.f, 600.f);
	NextThreatCheck = Rng.FRand();
	Beat = Rng.RandRange(0, 7);
	File = Rng.RandRange(0, FSidewalk::Files - 1);
	Facing = GetActorRotation().Yaw;
	Floor = FloorNow = GetActorLocation().Z - Tall;
	NextFloor = 0.f;
	if (UCrowdField* Field = GetWorld()->GetSubsystem<UCrowdField>())
	{
		Seat = Field->Members.AddDefaulted();
		Field->Members[Seat].Who = this;
		Field->Members[Seat].At = FVector2D(GetActorLocation());
	}
	if (const AStreetTraffic* City = AStreetTraffic::Get(GetWorld())) { Walk = City->FindSidewalk(GetActorLocation(), 40.f); }
	PickNewTarget();
}

void ACivilianCharacter::EndPlay(const EEndPlayReason::Type Reason)
{
	if (UCrowdField* Field = GetWorld()->GetSubsystem<UCrowdField>(); Field && Field->Members.IsValidIndex(Seat) && Field->Members[Seat].Who == this)
	{
		Field->Members.RemoveAtSwap(Seat);
		if (Field->Members.IsValidIndex(Seat) && Field->Members[Seat].Who.IsValid()) { Field->Members[Seat].Who->Seat = Seat; }
	}
	Super::EndPlay(Reason);
}

void ACivilianCharacter::PlaceOn(int32 InWalk, const FVector& Ground)
{
	Walk = InWalk;
	bAlong = Rng.FRand() < 0.5f;
	File = bAlong ? Rng.RandRange(2, 4) : Rng.RandRange(0, 2);
	Floor = FloorNow = Ground.Z;
	NextFloor = 0.f;
	PanicUntil = PauseUntil = 0.f;
	Swerve = FVector2D::ZeroVector;
	SetActorLocation(Ground + FVector(0.f, 0.f, Tall), false, nullptr, ETeleportType::TeleportPhysics);
	if (const AStreetTraffic* City = AStreetTraffic::Get(GetWorld()); City && City->GetSidewalks().IsValidIndex(Walk))
	{
		const FVector2D Way = City->GetSidewalks()[Walk].Way() * (bAlong ? 1. : -1.);
		Facing = FMath::RadiansToDegrees(FMath::Atan2(Way.Y, Way.X));
		Speed = Way * WalkSpeed;
	}
	else { PickNewTarget(); }
}

void ACivilianCharacter::SetCaptive(bool bHeld)
{
	bCaptive = bHeld;
	Speed = FVector2D::ZeroVector;
	if (!bHeld)
	{
		const AStreetTraffic* City = AStreetTraffic::Get(GetWorld());
		Walk = City ? City->FindSidewalk(GetActorLocation(), 60.f) : INDEX_NONE;
		PickNewTarget();
	}
}

bool ACivilianCharacter::IsPanicking() const
{
	return GetWorld()->GetTimeSeconds() < PanicUntil;
}

void ACivilianCharacter::PickNewTarget()
{
	const AStreetTraffic* City = AStreetTraffic::Get(GetWorld());
	const FVector Feet = GetActorLocation();
	if (City)
	{
		// Off the pavements: make for the nearest one rather than about the road.
		const int32 Close = City->FindSidewalk(Feet, 1500.f);
		if (Close != INDEX_NONE)
		{
			const FSidewalk& Path = City->GetSidewalks()[Close];
			const float Along = FMath::Clamp(float((FVector2D(Feet) - Path.A) | Path.Way()), 0.f, Path.Length());
			Target = FVector(Path.A + Path.Way() * Along, Feet.Z);
			return;
		}
	}
	if (UCityInfo* Info = GetWorld()->GetSubsystem<UCityInfo>())
	{
		for (int32 Try = 0; Try < 3; ++Try)
		{
			Target = Info->PickGroundPoint(Feet, 400.f, 1600.f, Rng);
			if (!City || !City->OnRoad(Target, 60.f)) { break; }
		}
	}
}

void ACivilianCharacter::TurnCorner(const AStreetTraffic& City)
{
	const TArray<FSidewalk>& Walks = City.GetSidewalks();
	const int32 Corner = bAlong ? Walks[Walk].CornerB : Walks[Walk].CornerA;
	int32 Next = City.NextSidewalk(Walk, Corner, Rng);
	if (IsPanicking())
	{
		// Away from the trouble, whatever the lights say.
		float Best = -BIG_NUMBER;
		for (int32 Try = 0; Try < 5; ++Try)
		{
			const int32 Other = Try ? City.NextSidewalk(Walk, Corner, Rng) : Next;
			if (Other == INDEX_NONE) { continue; }
			const FVector2D End = Walks[Other].CornerA == Corner ? Walks[Other].B : Walks[Other].A;
			const float Away = FVector2D::Distance(End, FVector2D(FleeFrom)) - 0.4f * Walks[Other].Length();
			if (Away > Best) { Best = Away; Next = Other; }
		}
		if (Next == INDEX_NONE) { Next = Walk; }
	}
	if (Next == INDEX_NONE)
	{
		PauseUntil = GetWorld()->GetTimeSeconds() + Rng.FRandRange(0.4f, 1.1f); // red: wait and look again
		return;
	}
	if (Next == Walk) { bAlong = !bAlong; }
	else { bAlong = Walks[Next].CornerA == Corner; Walk = Next; }
	Slack = Rng.FRandRange(0.f, 230.f);
	// Keep to the right, with some who do not.
	const bool bStray = Rng.FRand() < 0.15f;
	File = bAlong != bStray ? Rng.RandRange(2, 4) : Rng.RandRange(0, 2);
}

FVector2D ACivilianCharacter::Stroll(const AStreetTraffic& City, float Dt, float& Pace)
{
	const float Now = GetWorld()->GetTimeSeconds();
	const TArray<FSidewalk>& Walks = City.GetSidewalks();
	const FVector2D Here(GetActorLocation());
	if (IsPanicking())
	{
		const FVector2D Way = Walks[Walk].Way();
		const FVector2D From = Here - FVector2D(FleeFrom);
		if (FMath::Abs(From | Way) > 120. && Walks[Walk].Across < 0 && From.SizeSquared() < FMath::Square(1500.)) { bAlong = (From | Way) > 0.; }
		Pace = RunSpeed;
	}
	const FSidewalk* Path = &Walks[Walk];
	float Along = (Here - Path->A) | Path->Way();
	const float Length = Path->Length();
	const float Short = Path->Across < 0 ? 70.f + Slack : 70.f; // not everybody stops at the very edge to wait
	if (bAlong ? Along > Length - Short : Along < Short)
	{
		if (Now < PauseUntil) { Pace = 0.f; return FVector2D::ZeroVector; }
		TurnCorner(City);
		if (Now < PauseUntil) { Pace = 0.f; return FVector2D::ZeroVector; }
		Path = &Walks[Walk];
		Along = (Here - Path->A) | Path->Way();
	}
	if (Path->Across >= 0)
	{
		// Briskly over the road, and at a trot if the light is about to change.
		if (Path->Node != INDEX_NONE)
		{
			const float Left = bAlong ? Path->Length() - Along : Along, Time = FMath::Max(0.6f, City.TimeToCross(*Path) - 0.8f);
			Pace = FMath::Max3(Pace, WalkSpeed * 1.18f, FMath::Min(Left / Time, 330.f));
		}
	}
	else if (!IsPanicking() && Now < PauseUntil) { Pace = 0.f; return FVector2D::ZeroVector; }
	else if (!IsPanicking() && Rng.FRand() < 0.012f * Dt)
	{
		PauseUntil = Now + Rng.FRandRange(1.5f, 7.f); // something in a window
	}
	const FVector2D Way = Path->Way(), Side = RightSide(Way);
	const float Sign = bAlong ? 1.f : -1.f, Look = FMath::Clamp(Pace * 1.1f, 160.f, 420.f);
	const float Ahead = FMath::Clamp(Along + Sign * Look, 0.f, Path->Length());
	int32 Free = Path->ClearFile(FMath::Clamp(Along, 0.f, Path->Length()), File, Ahead);
	if (Free == INDEX_NONE) { Free = Path->ClearFile(Ahead, File); }
	const float Lane = Free == INDEX_NONE ? 0.f : Path->FileAt(Free);
	Floor = Path->HeightAt(Along);
	return (Path->A + Way * Ahead + Side * Lane - Here).GetSafeNormal();
}

FVector2D ACivilianCharacter::Wander(float Dt, float& Pace)
{
	const float Now = GetWorld()->GetTimeSeconds();
	const FVector Here = GetActorLocation();
	FCollisionQueryParams Query(SCENE_QUERY_STAT(CivilianFeel), false, this);
	if (Now >= NextFloor)
	{
		NextFloor = Now + 0.4f;
		FHitResult Hit;
		if (GetWorld()->LineTraceSingleByChannel(Hit, Here + FVector(0., 0., 30.), Here - FVector(0., 0., Tall + 260.), ECC_WorldStatic, Query)) { Floor = Hit.ImpactPoint.Z; }
	}
	FVector2D Way;
	if (IsPanicking())
	{
		Way = (FVector2D(Here) - FVector2D(FleeFrom)).GetSafeNormal();
		Pace = RunSpeed;
	}
	else
	{
		if (Now < PauseUntil) { Pace = 0.f; return FVector2D::ZeroVector; }
		const FVector2D To(Target - Here);
		if (To.SizeSquared() < FMath::Square(80.f))
		{
			// Arrived: on a pavement, or stand around for a moment and wander on.
			if (const AStreetTraffic* City = AStreetTraffic::Get(GetWorld()))
			{
				Walk = City->FindSidewalk(Here, 100.f);
				if (Walk != INDEX_NONE) { bAlong = Rng.FRand() < 0.5f; Pace = 0.f; return FVector2D::ZeroVector; }
			}
			PauseUntil = Now + Rng.FRandRange(0.5f, 4.f);
			PickNewTarget();
			Pace = 0.f;
			return FVector2D::ZeroVector;
		}
		Way = To.GetSafeNormal();
	}
	if (Now >= NextProbe)
	{
		// Veer off walls instead of walking into them.
		NextProbe = Now + (IsPanicking() ? 0.12f : 0.3f);
		Swerve = FVector2D::ZeroVector;
		FHitResult Hit;
		const float Reach = 90.f + Pace * 0.35f;
		if (GetWorld()->SweepSingleByChannel(Hit, Here, Here + FVector(Way, 0.) * Reach, FQuat::Identity, ECC_WorldStatic, FCollisionShape::MakeSphere(30.f), Query))
		{
			const FVector2D Off(Hit.ImpactNormal);
			const FVector2D Slide = RightSide(Off.GetSafeNormal()) * ((RightSide(Off) | Way) > 0. ? 1. : -1.);
			Swerve = (Slide + Off.GetSafeNormal() * 0.35).GetSafeNormal();
			if (!IsPanicking() && Rng.FRand() < 0.3f) { PickNewTarget(); }
		}
	}
	return Swerve.IsZero() ? Way : Swerve;
}

FVector2D ACivilianCharacter::GiveWay(const FVector2D& Way, float& Pace)
{
	const UCrowdField* Field = GetWorld()->GetSubsystem<UCrowdField>();
	if (!Field) { return Way; }
	const FVector2D Here(GetActorLocation()), Side = RightSide(Way);
	FVector2D Push = FVector2D::ZeroVector;
	const float Wish = Pace;
	double Leader = 0.;
	const auto Meet = [&](const FVector2D& At, const FVector2D& Theirs, float Room)
	{
		const FVector2D To = At - Here;
		const double Far = To.SizeSquared();
		if (Far > FMath::Square(Room + 170.) || Far < 1.) { return; }
		const double Dist = FMath::Sqrt(Far), Fore = To | Way;
		if (Dist < Room) { Push -= To / Dist * (1.6 * (1. - Dist / Room) + 0.2); }
		if (Fore < 0. || FMath::Abs(To | Side) > Room) { return; }
		if ((Theirs | Way) > Pace * 0.35)
		{
			// Behind somebody slower.
			if ((Theirs | Way) < Wish * 0.95) { Leader = (To | Side) > 0. ? 1. : -1.; }
			Pace = FMath::Min(Pace, FMath::Max(float(Theirs | Way), 60.f) + float(Dist - Room) * 0.9f);
			return;
		}
		// Coming the other way, or standing: pass on the right, unless it is easier on the left.
		const double Off = To | Side;
		Push += Side * ((Off > 12. ? -1. : 1.) * 0.85 * (1. - (Dist - Room) / 170.));
	};
	for (const FCrowdMember& One : Field->Members)
	{
		if (One.Who != this) { Meet(One.At, One.Speed, 74.f); }
	}
	if (FMath::Abs(Field->Hero.Z - GetActorLocation().Z) < 220.f) { Meet(FVector2D(Field->Hero), FVector2D::ZeroVector, Field->HeroWide + 62.f); }
	if (Leader != 0. && GetWorld()->GetTimeSeconds() >= NextPass)
	{
		// Over to the next file and past, or the quick ones pile up behind the slow ones in ever longer bunches.
		NextPass = GetWorld()->GetTimeSeconds() + 1.6f;
		const int32 Over = (Leader > 0.) == bAlong ? -1 : 1;
		File = File + Over >= 0 && File + Over < FSidewalk::Files ? File + Over : File - Over;
	}
	return (Way + Push).GetClampedToMaxSize(1.);
}

void ACivilianCharacter::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	UCrowdField* Field = GetWorld()->GetSubsystem<UCrowdField>();
	if (bCaptive || !Field) { return; }
	// Close by every frame, further off every second, third or sixth.
	const FVector Here = GetActorLocation();
	Skipped += DeltaSeconds;
	const APlayerCameraManager* Camera = UGameplayStatics::GetPlayerCameraManager(this, 0);
	const float Away = Camera ? FVector::Dist(Camera->GetCameraLocation(), Here) : 0.f;
	const bool bSeen = GetMesh()->WasRecentlyRendered(0.3f);
	if (Shell && Shell->CastShadow != (Away < (Shell->CastShadow ? 4200.f : 3800.f))) { Shell->SetCastShadow(!Shell->CastShadow); }
	const int32 Every = Away < 2200.f ? (bSeen ? 1 : 2) : bSeen ? (Away < 4500.f ? 2 : 3) : 6;
	if (++Beat % Every) { return; }
	const float Dt = FMath::Min(Skipped, 0.25f);
	Skipped = 0.f;

	const float Now = GetWorld()->GetTimeSeconds();
	if (Now >= NextThreatCheck)
	{
		NextThreatCheck = Now + 0.4f;
		FVector Threat;
		if (Field->FindThreat(Here, Threat))
		{
			FleeFrom = Threat;
			PanicUntil = Now + 5.f;
			PauseUntil = 0.f;
		}
	}

	const AStreetTraffic* City = AStreetTraffic::Get(GetWorld());
	if (!City || !City->GetSidewalks().IsValidIndex(Walk)) { Walk = INDEX_NONE; }
	float Pace = WalkSpeed;
	FVector2D Way = Walk != INDEX_NONE ? Stroll(*City, Dt, Pace) : Wander(Dt, Pace);
	const float Wanted = Pace;
	if (Away < 6000.f && (Pace > 0.f || Away < 2500.f))
	{
		if (Pace <= 0.f) { Way = FVector2D(GetActorForwardVector()); }
		Way = GiveWay(Way, Pace);
		if (Wanted <= 0.f) { Way -= FVector2D(GetActorForwardVector()); Pace = Way.SizeSquared() > 0.01 ? 70.f : 0.f; } // standing, but steps aside
	}
	const FVector2D Before = Speed;
	Speed = FMath::Vector2DInterpTo(Speed, Way * Pace, Dt, IsPanicking() ? 6.f : 4.f);
	if (Pace <= 0.f && Speed.SizeSquared() < 64.) { Speed = FVector2D::ZeroVector; }

	const float Quick = Speed.Size();
	if (Quick > 12.f)
	{
		const float Turn = FMath::FindDeltaAngleDegrees(Facing, FMath::RadiansToDegrees(FMath::Atan2(Speed.Y, Speed.X)));
		Facing += FMath::Clamp(Turn, -420.f * Dt, 420.f * Dt) * FMath::Min(1.f, Quick / 60.f);
	}
	FloorNow = FMath::FInterpTo(FloorNow, Floor, Dt, 9.f);
	const FVector2D Next = FVector2D(Here) + (Before + Speed) * (0.5 * Dt);
	if (Quick > 1.f || FMath::Abs(FloorNow + Tall - Here.Z) > 0.5f)
	{
		SetActorLocationAndRotation(FVector(Next, FloorNow + Tall), FRotator(0.f, Facing, 0.f), false, nullptr, ETeleportType::TeleportPhysics);
	}
	GetCharacterMovement()->Velocity = FVector(Speed, 0.);
	if (Field->Members.IsValidIndex(Seat)) { Field->Members[Seat].At = Next; Field->Members[Seat].Speed = Speed; }

	if (UAnimSingleNodeInstance* Legs = bSeen ? GetMesh()->GetSingleNodeInstance() : nullptr)
	{
		const float Shown = Quick / (Tall / 92.f);
		Legs->SetBlendSpacePosition(SpeedAxis ? FVector(0., Shown, 0.) : FVector(Shown, 0., 0.));
	}
}
