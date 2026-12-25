#include "Hero_Swinger.h"

#include "Animation/AnimSequence.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/SpringArmComponent.h"
#include "EnemyCharacter.h"
#include "FiberLine.h"
#include "FluidMesh.h"
#include "HeroCombat.h"
#include "HeroFX.h"
#include "HeroSettings.h"
#include "UObject/ConstructorHelpers.h"

AHero_Swinger::AHero_Swinger()
{
	HeroName = NSLOCTEXT("Heroes", "Swinger", "Spider-Man");
	HeroColor = FLinearColor(0.95f, 0.15f, 0.15f);
	MaxHealth = 100.f;
	WalkSpeed = 650.f;
	SprintSpeed = 1300.f;

	// Cartoon model on the mannequin skeleton (Scripts/blender_build_toon_hero.py); tinted mannequin if missing.
	if (!UseSuit(TEXT("SpiderMan")))
	{
		SuitPrimary = FLinearColor(0.55f, 0.02f, 0.02f);
		SuitSecondary = FLinearColor(0.02f, 0.03f, 0.12f);
		SuitEmblem = FLinearColor(0.9f, 0.05f, 0.05f);
		SuitEmblemGlow = 1.f;
	}

	UCharacterMovementComponent* Move = GetCharacterMovement();
	Move->JumpZVelocity = 950.f;
	Move->AirControl = 0.6f;

	auto AddAbility = [this](const FText& Name, const TCHAR* Glyph, float Cooldown, float Cost)
	{
		FHeroAbility Ability;
		Ability.Name = Name;
		Ability.Glyph = Glyph;
		Ability.Cooldown = Cooldown;
		Ability.EnergyCost = Cost;
		Abilities.Add(Ability);
	};
	AddAbility(NSLOCTEXT("Heroes", "WebPull", "Web Pull"), TEXT("<o"), 3.f, 15.f);
	AddAbility(NSLOCTEXT("Heroes", "WebDash", "Web Dash"), TEXT(">>"), 4.f, 20.f);
	AddAbility(NSLOCTEXT("Heroes", "WebBind", "Web Bind"), TEXT("#"), 6.f, 25.f);
	AddAbility(NSLOCTEXT("Heroes", "WebBurst", "Web Burst"), TEXT("*#*"), 1.f, 0.f);
	// Acrobatic kicks; a spinning kick in the air.
	SetCombo({ TEXT("attacks_kick1"), TEXT("attacks_kick2"), TEXT("attacks_Jump_kick01") }, { 10.f, 12.f, 20.f });
	AirAttackAnim = HeroCombat::FindMartialAnim(TEXT("Volume1_MT_airspinkick"));
	AttackPlayRate = 1.9f;
	Stances = { HeroCombat::FindMartialAnim(TEXT("idle03")), HeroCombat::FindMartialAnim(TEXT("attacks_punch3")), HeroCombat::FindMartialAnim(TEXT("attacks_combo7")) };
	SetUIArt(TEXT("SpiderMan"), { TEXT("WebPull"), TEXT("WebDash"), TEXT("WebBind"), TEXT("WebBurst") });

	static ConstructorHelpers::FObjectFinder<UAnimSequence> IdleAnim(TEXT("/Game/Characters/Mannequins/Anims/Unarmed/MM_Idle"));
	static ConstructorHelpers::FObjectFinder<UAnimSequence> RunAnim(TEXT("/Game/Characters/Mannequins/Anims/Unarmed/Jog/MF_Unarmed_Jog_Fwd"));
	WallIdleAnim = IdleAnim.Object;
	WallMoveAnim = RunAnim.Object;
	// Proper traversal poses when they've been imported (Scripts/import_traversal_anims.py).
	static ConstructorHelpers::FObjectFinder<UAnimSequence> CrawlIdle(TEXT("/Game/Characters/Hero/Anims/Trav_WallIdle"));
	static ConstructorHelpers::FObjectFinder<UAnimSequence> Crawl(TEXT("/Game/Characters/Hero/Anims/Trav_WallCrawl"));
	static ConstructorHelpers::FObjectFinder<UAnimSequence> Swing(TEXT("/Game/Characters/Hero/Anims/Trav_Swing"));
	if (CrawlIdle.Succeeded()) { WallIdleAnim = CrawlIdle.Object; }
	if (Crawl.Succeeded()) { WallMoveAnim = Crawl.Object; }
	SwingAnim = Swing.Object;
}

void AHero_Swinger::BeginPlay()
{
	Super::BeginPlay();
	AFiberLoom::Get(this); // its buffers are made now, not at the first shot
	BoomHome = CameraBoom->SocketOffset;
}

// ---------------------------------------------------------------------------
// Input

void AHero_Swinger::HandleMove(const FVector2D& Input)
{
	if (bClimbing)
	{
		// On a wall, input is read in TickClimb relative to the wall.
		LastMoveInput = Input;
		return;
	}
	Super::HandleMove(Input);
}

void AHero_Swinger::HandleJumpPressed()
{
	if (bClimbing)
	{
		JumpOffWall();
		return;
	}
	// Jumping off a line is the classic way to gain height.
	if (bSwinging)
	{
		StopSwing(true);
		return;
	}
	Super::HandleJumpPressed();
}

void AHero_Swinger::HandleAbilityPressed()
{
	bWantsSwing = true;
	if (bClimbing)
	{
		JumpOffWall();
	}
	else if (GetCharacterMovement()->IsMovingOnGround())
	{
		LaunchCharacter(FVector(0.f, 0.f, 900.f), false, true);
	}
	TryAttach();
}

void AHero_Swinger::HandleAbilityReleased()
{
	bWantsSwing = false;
	StopSwing(true);
}

// ---------------------------------------------------------------------------
// Q / E

bool AHero_Swinger::PerformAbility(int32 Slot)
{
	UWorld* World = GetWorld();

	if (Slot == 0)
	{
		// Web Pull: yank the enemy under the crosshair to you (stunned), or failing that a loose prop.
		if (ACombatCharacter* Enemy = FindTargetInFront(2500.f, 0.75f); Enemy && !Enemy->IsMassive())
		{
			AFiberCast::Pull(this, Enemy, nullptr, MakeHit(8.f, 1.7f)); // the throw itself is worked out when the line pulls
			return true;
		}

		const FVector Origin = GetActorLocation();
		const FVector Aim = GetControlRotation().Vector();
		TArray<FOverlapResult> Overlaps;
		FCollisionObjectQueryParams Objects;
		Objects.AddObjectTypesToQuery(ECC_PhysicsBody);
		Objects.AddObjectTypesToQuery(ECC_WorldDynamic);
		FCollisionQueryParams Params(SCENE_QUERY_STAT(WebPull), false, this);
		World->OverlapMultiByObjectType(Overlaps, Origin, FQuat::Identity, Objects, FCollisionShape::MakeSphere(3500.f), Params);

		UPrimitiveComponent* Best = nullptr;
		float BestScore = 0.75f;
		for (const FOverlapResult& Overlap : Overlaps)
		{
			UPrimitiveComponent* Comp = Overlap.GetComponent();
			if (Comp && Comp->IsSimulatingPhysics())
			{
				const float Score = FVector::DotProduct(Aim, (Comp->GetComponentLocation() - Origin).GetSafeNormal());
				if (Score > BestScore)
				{
					BestScore = Score;
					Best = Comp;
				}
			}
		}
		if (!Best)
		{
			return false;
		}
		AFiberCast::Pull(this, nullptr, Best, FCombatHit());
		return true;
	}

	if (Slot == 1)
	{
		// Web Dash: zip to the nearest enemy in front and land a flying kick.
		ACombatCharacter* Enemy = FindTargetInFront(2000.f, 0.5f);
		if (!Enemy)
		{
			return false;
		}
		if (bClimbing)
		{
			StopClimb();
		}
		StopSwing(false);
		AFiberCast::Dash(this, Enemy, MakeHit(20.f, 0.8f));
		return true;
	}

	if (Slot == 2)
	{
		// Web Bind: glue the aimed enemy in place.
		ACombatCharacter* Enemy = FindTargetInFront(2500.f, 0.8f);
		AEnemyCharacter* Robot = Cast<AEnemyCharacter>(Enemy);
		if (!Robot)
		{
			return false;
		}
		AFiberCast::Bind(this, Robot, MakeHit(5.f, 0.f), 3.f);
		return true;
	}

	if (Slot == UltimateSlot)
	{
		// Web Burst: everything around you is caught, hauled in and held up; the blow lands when the lines break.
		TWeakObjectPtr<AHero_Swinger> Self(this);
		AFiberCast::Burst(this, 1100.f, [Self]()
		{
			if (Self.IsValid()) { Self->HitArea(Self->GetActorLocation(), 1100.f, 25.f, 750.f, 260.f, 2.2f); }
		});
		return true;
	}

	return false;
}

void AHero_Swinger::HandleZip()
{
	// Web Zip (traversal, middle mouse): yank yourself toward whatever is under the crosshair.
	const float Now = GetWorld()->GetTimeSeconds();
	if (Now - LastZipTime < 1.2f || IsDead())
	{
		return;
	}
	FHitResult Hit;
	const FVector Target = GetAimPoint(6000.f, &Hit);
	if (!Hit.bBlockingHit)
	{
		return;
	}
	LastZipTime = Now;
	if (bClimbing)
	{
		StopClimb();
	}
	StopSwing(false);
	// Aim a little short of the surface so we arrive next to it, not inside it.
	const FVector Arrive = Target + Hit.ImpactNormal * 80.f;
	const FVector ToTarget = Arrive - GetActorLocation();
	const FVector Launch = ToTarget.GetSafeNormal() * FMath::Clamp(ToTarget.Size() * 1.2f, 1200.f, 3200.f) + FVector(0.f, 0.f, 350.f);
	LaunchCharacter(Launch, true, true);
	if (AFiberLoom* Loom = AFiberLoom::Get(this))
	{
		// One from each hand, to either side of the place he aims at.
		ZipPoint = Target;
		ZipSide = GetCameraRight() * FMath::Clamp(ToTarget.Size() * 0.06f, 60.f, 170.f);
		FCollisionQueryParams Params(SCENE_QUERY_STAT(ZipTrace), false, this);
		const FVector Eye = GetActorLocation();
		for (int32 I = 0; I < 2; ++I)
		{
			FHitResult Bite;
			const FVector Way = Target + ZipSide * (I ? -1.f : 1.f) - Eye;
			const bool bFound = GetWorld()->LineTraceSingleByChannel(Bite, Eye, Eye + Way * 1.25f, ECC_Visibility, Params) && Bite.Distance > 0.7f * Way.Size();
			(I ? ZipLine2 : ZipLine) = FireLine(bFound ? Bite : Hit, 0.f, I ? FName(TEXT("hand_l")) : WebHandBone);
			Loom->SetLoad(I ? ZipLine2 : ZipLine, 1.4f);
		}
		ZipLeft = 0.75f;
	}
}

void AHero_Swinger::HandleDive(bool bPressed)
{
	bDiving = bPressed && GetCharacterMovement()->IsFalling() && !bSwinging && !bClimbing;
}

FVector AHero_Swinger::GetSwitchSafetyOffset() const
{
	// Leaving a wall: spawn the next hero a step out from it.
	return bClimbing ? WallNormal * 70.f : FVector::ZeroVector;
}

void AHero_Swinger::CheckForSideWall()
{
	// Horizontal wall run: moving fast through the air past a wall that runs alongside us.
	const UCharacterMovementComponent* Move = GetCharacterMovement();
	const FVector Velocity = Move->Velocity;
	if (!Move->IsFalling() || Velocity.Size2D() < 1100.f || GetWorld()->GetTimeSeconds() < NoClimbUntil)
	{
		return;
	}
	const FVector Dir = Velocity.GetSafeNormal2D();
	const FVector Side = FVector::CrossProduct(FVector::UpVector, Dir);
	const float Radius = GetCapsuleComponent()->GetScaledCapsuleRadius();
	FCollisionQueryParams Params(SCENE_QUERY_STAT(SideWall), false, this);
	for (const float Sign : { 1.f, -1.f })
	{
		FHitResult Hit;
		const FVector Start = GetActorLocation();
		if (GetWorld()->LineTraceSingleByChannel(Hit, Start, Start + Side * Sign * (Radius + 70.f), ECC_Visibility, Params)
			&& FMath::Abs(Hit.ImpactNormal.Z) < 0.3f
			&& FMath::Abs(FVector::DotProduct(Dir, Hit.ImpactNormal)) < 0.45f
			&& Hit.GetComponent() && !Hit.GetComponent()->IsSimulatingPhysics())
		{
			StartWallRun(Hit, Dir, Velocity.Size2D());
			return;
		}
	}
}

void AHero_Swinger::StartWallRun(const FHitResult& WallHit, const FVector& Direction, float Speed)
{
	StartClimb(WallHit);
	bWallRunH = true;
	WallRunDir = Direction;
	SideRunSpeed = FMath::Max(Speed, 1300.f);
	WallRunTime = 0.f;
}

// ---------------------------------------------------------------------------
// Swinging

bool AHero_Swinger::TryAttach()
{
	UWorld* World = GetWorld();
	const FVector Start = GetActorLocation();
	const FVector Fwd = GetCameraForward();
	const FVector Right = GetCameraRight();
	const FVector Up = FVector::UpVector;

	// Prefer ahead-and-up, then fan out to the sides, like picking a building corner.
	const FVector Candidates[] = {
		Fwd * 0.7f + Up * 0.75f,
		Fwd * 0.7f + Up * 0.75f + Right * 0.55f,
		Fwd * 0.7f + Up * 0.75f - Right * 0.55f,
		Fwd * 0.3f + Up + Right * 0.8f,
		Fwd * 0.3f + Up - Right * 0.8f,
		Fwd * 0.2f + Up,
	};

	FCollisionQueryParams Params(SCENE_QUERY_STAT(SwingTrace), false, this);
	for (const FVector& Candidate : Candidates)
	{
		const FVector End = Start + Candidate.GetSafeNormal() * MaxRopeLength;
		FHitResult Hit;
		if (World->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params)
			&& Hit.ImpactPoint.Z > Start.Z + MinAnchorHeight)
		{
			Anchor = Hit.ImpactPoint;
			DropLines();
			SwingLine = FireLine(Hit, 0.f, WebHandBone);
			RopeLength = FMath::Max(FVector::Dist(Start, Anchor) * 0.9f, 300.f);
			bSwinging = true;
			GetCharacterMovement()->bOrientRotationToMovement = false;
			if (bDiving)
			{
				// Turn the dive's fall speed into forward swing speed.
				UCharacterMovementComponent* Move = GetCharacterMovement();
				Move->Velocity += GetCameraForward() * FMath::Abs(FMath::Min(0.f, Move->Velocity.Z)) * 0.6f;
				bDiving = false;
			}
			return true;
		}
	}
	return false;
}

void AHero_Swinger::StopSwing(bool bBoost)
{
	if (!bSwinging)
	{
		return;
	}
	bSwinging = false;
	DropLines();
	if (SwingAnim && !bClimbing)
	{
		ClearOverrideAnim();
		ResetMeshTransform();
	}

	UCharacterMovementComponent* Move = GetCharacterMovement();
	Move->bOrientRotationToMovement = true;
	if (bBoost && Move->IsFalling())
	{
		const FVector Boost = Move->Velocity.GetSafeNormal2D() * ReleaseForwardBoost + FVector(0.f, 0.f, ReleaseUpBoost);
		LaunchCharacter(Boost, false, false);
		if (Move->Velocity.Z > 150.f) { AirFlip(false); }
	}
}

void AHero_Swinger::TickSwing(float DeltaSeconds)
{
	UCharacterMovementComponent* Move = GetCharacterMovement();
	if (Move->IsMovingOnGround())
	{
		StopSwing(false);
		return;
	}

	RopeLength = FMath::Max(RopeLength - ReelInSpeed * DeltaSeconds, 300.f);

	// Hang along the line: the body's up axis points at the anchor and it faces the way it is swinging.
	if (SwingAnim)
	{
		PlayOverrideAnim(SwingAnim);
		const FVector Up = (Anchor - GetActorLocation()).GetSafeNormal();
		FVector Forward = FVector::VectorPlaneProject(Move->Velocity, Up).GetSafeNormal();
		if (Forward.IsNearlyZero())
		{
			Forward = FVector::VectorPlaneProject(GetActorForwardVector(), Up).GetSafeNormal();
		}
		const FQuat Hang = FRotationMatrix::MakeFromZX(Up, Forward).ToQuat();
		const FQuat Want = Hang * FRotator(0.f, -90.f, 0.f).Quaternion();
		const FQuat Now = FQuat::Slerp(GetMesh()->GetComponentQuat(), Want, FMath::Clamp(DeltaSeconds * 8.f, 0.f, 1.f));
		GetMesh()->SetWorldLocationAndRotation(GetActorLocation() + Now.RotateVector(FVector(0.f, 0.f, -96.f)), Now);
		if (UFluidMesh* Body = Cast<UFluidMesh>(GetMesh())) { Body->Reach(0, Anchor); } // the hand is where the line is
	}

	const FVector Location = GetActorLocation();
	const FVector ToAnchor = Anchor - Location;
	const float Dist = ToAnchor.Size();
	const FVector RopeDir = ToAnchor / FMath::Max(Dist, 1.f);

	FVector Velocity = Move->Velocity;

	// Taut line: cancel outward velocity and pull back toward rope length. Gravity does the rest.
	if (Dist > RopeLength)
	{
		const float Outward = FVector::DotProduct(Velocity, RopeDir);
		if (Outward < 0.f)
		{
			Velocity -= RopeDir * Outward;
		}
		Velocity += RopeDir * (Dist - RopeLength) * RopeStiffness * DeltaSeconds;
	}

	// Steer with input, or keep pushing where the camera looks.
	FVector Steer = GetMoveDirection();
	if (Steer.IsNearlyZero())
	{
		Steer = GetCameraForward();
	}
	Velocity += Steer * SwingAcceleration * DeltaSeconds;
	Move->Velocity = Velocity.GetClampedToMaxSize(MaxSwingSpeed);

	if (!Velocity.IsNearlyZero(10.f))
	{
		const FRotator Target(0.f, Velocity.Rotation().Yaw, 0.f);
		SetActorRotation(FMath::RInterpTo(GetActorRotation(), Target, DeltaSeconds, 8.f));
	}

	if (AFiberLoom* Loom = AFiberLoom::Get(this))
	{
		// Heavier at the bottom of the swing, where it glows; slack at the top, where it sags.
		const float Weight = Dist > RopeLength ? FMath::Clamp(float(Velocity.SizeSquared()) / FMath::Max(Dist, 300.f) / 2600.f, 0.15f, 1.1f) : 0.f;
		Loom->SetLoad(SwingLine, 0.25f + Weight);
		Loom->SetSlack(SwingLine, FMath::Clamp(RopeLength - Dist, 0.f, 260.f));
	}
}

int32 AHero_Swinger::FireLine(const FHitResult& At, float Hold, FName Hand)
{
	AFiberLoom* Loom = AFiberLoom::Get(this);
	if (!Loom)
	{
		return 0;
	}
	FFiberShot Shot;
	Shot.From = FFiberEnd::On(GetMesh(), Hand, GetMesh()->GetSocketLocation(Hand));
	const UPrimitiveComponent* Part = At.GetComponent();
	Shot.To = Part && Part->Mobility == EComponentMobility::Movable ? FFiberEnd::On(Part, NAME_None, At.ImpactPoint) : FFiberEnd::World(At.ImpactPoint);
	Shot.Normal = At.ImpactNormal;
	Shot.Roots = 60.f;
	Shot.Hold = Hold;
	return Loom->Shoot(Shot);
}

void AHero_Swinger::DropLines()
{
	if (AFiberLoom* Loom = SwingLine || ZipLine || ZipLine2 ? AFiberLoom::Get(this) : nullptr)
	{
		Loom->Release(SwingLine, 0.8f);
		Loom->Release(ZipLine, 0.6f);
		Loom->Release(ZipLine2, 0.6f);
	}
}

// ---------------------------------------------------------------------------
// Wall climbing

void AHero_Swinger::CheckForWall(float DeltaSeconds)
{
	const UWorld* World = GetWorld();
	if (World->GetTimeSeconds() < NoClimbUntil)
	{
		return;
	}

	// Push direction: input, or while swinging, the direction of travel.
	FVector Push = GetMoveDirection();
	if (Push.IsNearlyZero() && bSwinging)
	{
		Push = GetVelocity().GetSafeNormal2D();
	}
	if (Push.IsNearlyZero())
	{
		WallPushTime = 0.f;
		return;
	}

	const float Radius = GetCapsuleComponent()->GetScaledCapsuleRadius();
	const FVector Start = GetActorLocation();
	FHitResult Hit;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(WallCheck), false, this);
	const bool bWall = World->LineTraceSingleByChannel(Hit, Start, Start + Push * (Radius + 60.f), ECC_Visibility, Params)
		&& FMath::Abs(Hit.ImpactNormal.Z) < 0.35f
		&& FVector::DotProduct(Push, -Hit.ImpactNormal) > 0.6f
		&& Hit.GetComponent() && !Hit.GetComponent()->IsSimulatingPhysics();
	if (!bWall)
	{
		WallPushTime = 0.f;
		return;
	}

	// In the air (or sprinting) grab instantly; walking into a wall needs a short push.
	const UCharacterMovementComponent* Move = GetCharacterMovement();
	WallPushTime += DeltaSeconds;
	if (Move->IsFalling() || bSprinting || WallPushTime > 0.15f)
	{
		StartClimb(Hit);
	}
}

void AHero_Swinger::StartClimb(const FHitResult& WallHit)
{
	StopSwing(false);
	bClimbing = true;
	WallPushTime = 0.f;
	WallNormal = WallHit.ImpactNormal.GetSafeNormal2D();
	ClimbFacing = FVector::UpVector;

	UCharacterMovementComponent* Move = GetCharacterMovement();
	Move->SetMovementMode(MOVE_Flying);
	Move->bOrientRotationToMovement = false;
	Move->Velocity = FVector::ZeroVector;
	SetActorRotation(FRotator(0.f, (-WallNormal).Rotation().Yaw, 0.f));
}

bool AHero_Swinger::DebugClimbAhead()
{
	// Nearest upright wall in any direction, 6 m above where the hero stands.
	const FVector From = GetActorLocation() + FVector(0.f, 0.f, 600.f);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(DebugClimb), false, this);
	FHitResult Best;
	Best.Distance = BIG_NUMBER;
	for (int32 i = 0; i < 24; ++i)
	{
		FHitResult Hit;
		const FVector Dir = FRotator(0.f, i * 15.f, 0.f).Vector();
		if (GetWorld()->LineTraceSingleByChannel(Hit, From, From + Dir * 8000.f, ECC_Visibility, Params)
			&& FMath::Abs(Hit.ImpactNormal.Z) < 0.2f && Hit.Distance < Best.Distance)
		{
			// Lamp posts and signs don't count: the surface has to carry on to both sides and above.
			const FVector Side = FVector::CrossProduct(FVector::UpVector, Hit.ImpactNormal).GetSafeNormal();
			bool bBroad = true;
			for (const FVector& Offset : { Side * 250.f, Side * -250.f, FVector(0.f, 0.f, 400.f) })
			{
				FHitResult Probe;
				const FVector Start = Hit.ImpactPoint + Hit.ImpactNormal * 60.f + Offset;
				bBroad &= GetWorld()->LineTraceSingleByChannel(Probe, Start, Start - Hit.ImpactNormal * 120.f, ECC_Visibility, Params);
			}
			if (bBroad) { Best = Hit; }
		}
	}
	if (!Best.bBlockingHit)
	{
		UE_LOG(LogTemp, Warning, TEXT("HeroVerse: no wall near %s"), *From.ToString());
		return false;
	}
	SetActorLocation(Best.ImpactPoint + Best.ImpactNormal.GetSafeNormal2D() * (GetCapsuleComponent()->GetScaledCapsuleRadius() + 5.f));
	StartClimb(Best);
	if (Controller)
	{
		Controller->SetControlRotation(FRotator(-12.f, (-WallNormal).Rotation().Yaw + 48.f, 0.f));
	}
	UE_LOG(LogTemp, Log, TEXT("HeroVerse: climbing %s at %s"), *GetNameSafe(Best.GetActor()), *Best.ImpactPoint.ToString());
	return true;
}

void AHero_Swinger::StopClimb()
{
	if (!bClimbing)
	{
		return;
	}
	bClimbing = false;
	bWallRunH = false;

	UCharacterMovementComponent* Move = GetCharacterMovement();
	Move->SetMovementMode(MOVE_Falling);
	Move->bOrientRotationToMovement = true;
	ClearOverrideAnim();
	ResetMeshTransform();
}

void AHero_Swinger::JumpOffWall()
{
	const FVector Out = WallNormal;
	StopClimb();
	NoClimbUntil = GetWorld()->GetTimeSeconds() + 0.4f;
	LaunchCharacter(Out * WallJumpOutSpeed + FVector(0.f, 0.f, WallJumpUpSpeed), true, true);
}

void AHero_Swinger::TickClimb(float DeltaSeconds)
{
	UWorld* World = GetWorld();
	UCharacterMovementComponent* Move = GetCharacterMovement();
	const float Radius = GetCapsuleComponent()->GetScaledCapsuleRadius();
	const float HalfHeight = GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	const FVector Location = GetActorLocation();
	FCollisionQueryParams Params(SCENE_QUERY_STAT(Climb), false, this);

	// Still on a wall?
	FHitResult Hit;
	if (!World->LineTraceSingleByChannel(Hit, Location, Location - WallNormal * (Radius + 90.f), ECC_Visibility, Params)
		|| FMath::Abs(Hit.ImpactNormal.Z) > 0.5f)
	{
		StopClimb();
		return;
	}
	WallNormal = FMath::VInterpNormalRotationTo(WallNormal, Hit.ImpactNormal.GetSafeNormal2D(), DeltaSeconds, 360.f);

	if (bWallRunH)
	{
		// Run along the wall; it ends when the wall does, the run times out, or speed dies.
		WallRunTime += DeltaSeconds;
		SideRunSpeed = FMath::Max(0.f, SideRunSpeed - 350.f * DeltaSeconds);
		const FVector Along = FVector::VectorPlaneProject(WallRunDir, WallNormal).GetSafeNormal2D();
		Move->Velocity = Along * SideRunSpeed - WallNormal * (Hit.Distance - (Radius + 2.f)) * 10.f + FVector(0.f, 0.f, -120.f * WallRunTime);
		SetActorRotation(FRotator(0.f, (-WallNormal).Rotation().Yaw, 0.f));
		ClimbFacing = Along;
		const FQuat RunFrame = FRotationMatrix::MakeFromZX(WallNormal, ClimbFacing).ToQuat();
		GetMesh()->SetWorldLocationAndRotation(Location - WallNormal * (Radius + 2.f), RunFrame * FRotator(0.f, -90.f, 0.f).Quaternion());
		PlayOverrideAnim(WallMoveAnim);
		if (WallRunTime > 1.6f || SideRunSpeed < 700.f)
		{
			JumpOffWall();
		}
		return;
	}

	// Head clears the top while climbing up: vault onto the roof.
	const FVector Head = Location + FVector(0.f, 0.f, HalfHeight + 30.f);
	FHitResult HeadHit;
	if (LastMoveInput.Y > 0.1f && !World->LineTraceSingleByChannel(HeadHit, Head, Head - WallNormal * (Radius + 90.f), ECC_Visibility, Params))
	{
		const FVector In = -WallNormal;
		StopClimb();
		NoClimbUntil = World->GetTimeSeconds() + 0.5f;
		LaunchCharacter(FVector(0.f, 0.f, 800.f) + In * 450.f, true, true);
		return;
	}

	// Climbing down onto the street: let go.
	if (LastMoveInput.Y < -0.1f)
	{
		FHitResult FloorHit;
		if (World->LineTraceSingleByChannel(FloorHit, Location, Location - FVector(0.f, 0.f, HalfHeight + 25.f), ECC_Visibility, Params))
		{
			StopClimb();
			NoClimbUntil = World->GetTimeSeconds() + 0.5f;
			return;
		}
	}

	// Move along the wall plane, and hold a fixed gap to it.
	const FVector WallUp = FVector::VectorPlaneProject(FVector::UpVector, WallNormal).GetSafeNormal();
	const FVector WallRight = FVector::CrossProduct(WallNormal, WallUp);
	const float Speed = bSprinting ? WallRunSpeed : ClimbSpeed;
	FVector Velocity = (WallUp * LastMoveInput.Y + WallRight * LastMoveInput.X) * Speed;
	Velocity += -WallNormal * (Hit.Distance - (Radius + 2.f)) * 10.f;
	Move->Velocity = Velocity;

	SetActorRotation(FRotator(0.f, (-WallNormal).Rotation().Yaw, 0.f));

	// Pose: feet on the wall, head pointing in the climb direction (the classic wall run).
	const FVector Along = Velocity - WallNormal * FVector::DotProduct(Velocity, WallNormal);
	const bool bMoving = Along.SizeSquared() > FMath::Square(50.f);
	if (bMoving)
	{
		ClimbFacing = FMath::VInterpNormalRotationTo(ClimbFacing, Along.GetSafeNormal(), DeltaSeconds, 540.f);
	}
	const FQuat BodyFrame = FRotationMatrix::MakeFromZX(WallNormal, ClimbFacing).ToQuat();
	const FQuat MeshOffset = FRotator(0.f, -90.f, 0.f).Quaternion();
	const FVector Feet = Location - WallNormal * (Radius + 2.f);
	GetMesh()->SetWorldLocationAndRotation(Feet, BodyFrame * MeshOffset);
	PlayOverrideAnim(bMoving ? WallMoveAnim : WallIdleAnim);
}

// ---------------------------------------------------------------------------

void AHero_Swinger::ReleaseTraversal()
{
	bWantsSwing = bDiving = false;
	if (bClimbing) { StopClimb(); }
	StopSwing(false);
	DropLines();
}

void AHero_Swinger::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	// The camera slides over while a filament power is played, so that its lines are seen from the side.
	const float Aside = FHeroSettings::Get().bCinematic ? Sidestep : 0.f;
	if (Aside > 0.f || Slid > 0.f)
	{
		Slid = FMath::FInterpTo(Slid, Aside, DeltaSeconds, Aside > Slid ? 9.f : 4.f);
		if (Aside <= 0.f && Slid < 0.5f) { Slid = 0.f; }
		CameraBoom->SocketOffset = BoomHome + FVector(0.f, Slid, Slid * 0.12f);
		Sidestep = 0.f; // whoever wants it asks again every frame
	}

	const UWorld* World = GetWorld();

	if (bClimbing)
	{
		TickClimb(DeltaSeconds);
	}
	else
	{
		CheckForWall(DeltaSeconds);
		if (!bClimbing)
		{
			CheckForSideWall();
		}
	}

	UCharacterMovementComponent* Move = GetCharacterMovement();
	if (bDiving)
	{
		if (!Move->IsFalling() || bSwinging || bClimbing)
		{
			bDiving = false;
		}
		else
		{
			// Dive: pull hard toward the ground, keep the forward speed.
			Move->Velocity.Z = FMath::Max(Move->Velocity.Z - 3200.f * DeltaSeconds, -6500.f);
		}
	}
	const float WantFov = BaseFieldOfView + (bDiving ? 18.f : 0.f) + (bSwinging ? 8.f : 0.f);
	FollowCamera->SetFieldOfView(FMath::FInterpTo(FollowCamera->FieldOfView, WantFov, DeltaSeconds, 4.f));

	if (!bClimbing && bWantsSwing && !bSwinging && GetCharacterMovement()->IsFalling() && World->GetTimeSeconds() >= NextAttachAttemptTime)
	{
		NextAttachAttemptTime = World->GetTimeSeconds() + 0.1f;
		TryAttach();
	}

	if (bSwinging)
	{
		TickSwing(DeltaSeconds);
	}
	else if (UFluidMesh* Body = ZipLine ? Cast<UFluidMesh>(GetMesh()) : nullptr; Body && ZipLeft > 0.2f && FVector::DistSquared(GetActorLocation(), ZipPoint) > FMath::Square(500.f))
	{
		ZipLeft -= DeltaSeconds;
		Sidestep = 60.f;
		for (int32 I = 0; I < 2; ++I) { Body->Reach(I, ZipPoint + ZipSide * (I ? -1.f : 1.f) + FVector(0.f, 0.f, 60.f)); }
	}
	else if (ZipLine && ((ZipLeft -= DeltaSeconds) <= 0.f || FVector::DistSquared(GetActorLocation(), ZipPoint) < FMath::Square(330.f)))
	{
		DropLines();
	}
}

FString AHero_Swinger::GetStatusText() const
{
	if (bClimbing)
	{
		return bWallRunH || bSprinting ? TEXT("Wall Running") : TEXT("Wall Crawling");
	}
	if (bDiving)
	{
		return TEXT("Diving");
	}
	return bSwinging ? TEXT("Swinging") : Super::GetStatusText();
}
