#include "HeroCinema.h"

#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/DecalComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/WorldSettings.h"
#include "HeroPlayerController.h"
#include "HeroSettings.h"
#include "HeroVisuals.h"
#include "ArcanaKit.h"
#include "PowerEffect.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"

AHeroCinema* AHeroCinema::Get(const UObject* World)
{
	return Cast<AHeroCinema>(UGameplayStatics::GetPlayerCameraManager(World, 0));
}

void AHeroCinema::BeginPlay()
{
	Super::BeginPlay();
	if (UMaterialInterface* Glass = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/HeroVerse/Cinema/M_Lens.M_Lens")))
	{
		LensGlass = UMaterialInstanceDynamic::Create(Glass, this);
	}
}

namespace
{
	/** The hips, so a leaping hero stays in frame. */
	FVector Middle(const AActor* Subject)
	{
		const ACharacter* Body = Cast<ACharacter>(Subject);
		return Body && Body->GetMesh() && Body->GetMesh()->DoesSocketExist(TEXT("pelvis")) ? Body->GetMesh()->GetSocketLocation(TEXT("pelvis")) : Subject->GetActorLocation();
	}

	float Height(const AActor* Subject)
	{
		const ACharacter* Body = Cast<ACharacter>(Subject);
		return Body ? FMath::Clamp(Body->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() / 90.f, 0.8f, 8.f) : 1.f;
	}
}

void AHeroCinema::Light(const FVector& Subject, const FVector& Eye, float Size, float Amount)
{
	if (Lamps.IsEmpty())
	{
		if (Amount <= 0.f) { return; }
		for (int32 i = 0; i < 2; ++i)
		{
			UPointLightComponent* Lamp = NewObject<UPointLightComponent>(this);
			Lamp->SetCastShadows(false);
			Lamp->bUseInverseSquaredFalloff = false;
			Lamp->LightFalloffExponent = 2.f;
			Lamp->SetUsingAbsoluteLocation(true);
			Lamp->SetSourceRadius(40.f);
			Lamp->RegisterComponent();
			Lamps.Add(Lamp);
		}
		Lamps[0]->SetLightColor(FLinearColor(1.f, 0.80f, 0.62f));
		Lamps[1]->SetLightColor(FLinearColor(0.35f, 0.66f, 1.f));
	}
	const FVector To = (Eye - Subject).GetSafeNormal(), Side = FVector::CrossProduct(FVector::UpVector, To);
	Lamps[0]->SetWorldLocation(Subject + (To * 190.f + Side * 170.f + FVector::UpVector * 120.f) * Size);
	Lamps[1]->SetWorldLocation(Subject + (-To * 150.f - Side * 120.f + FVector::UpVector * 130.f) * Size);
	Lamps[0]->SetIntensity(4.5f * Amount);
	Lamps[1]->SetIntensity(16.f * Amount);
	for (UPointLightComponent* Lamp : Lamps)
	{
		Lamp->SetAttenuationRadius(420.f * Size);
		Lamp->SetVisibility(Amount > 0.01f);
	}
}

void AHeroCinema::Impact(const UObject* World, const FVector& At, float Power)
{
	AHeroCinema* Cam = Get(World);
	if (!Cam) { return; }
	const float Distance = FVector::Dist(Cam->GetCameraLocation(), At);
	const float Near = FMath::Clamp(1.f - Distance / 6000.f, 0.f, 1.f);
	Cam->AddTrauma(0.62f * Power * Near * Near);
	if (Power < 0.3f || Near <= 0.f) { return; }
	if (Cam->Shocks.Num() >= 4) { Cam->Shocks.RemoveAt(0); }
	Cam->Shocks.Add({ At, 0.f, 0.34f + 0.2f * FMath::Min(Power, 2.f), Power });
	const float Pull = 0.028f * Power * Near * Near;
	if (Pull > Cam->Smear) { Cam->Smear = FMath::Min(Pull, 0.045f); Cam->SmearAt = At; }
}

void AHeroCinema::Heat(const FVector& At, float Radius, float Strength)
{
	if (HeatFrame == GFrameCounter && HeatSize.Y >= Strength) { return; }
	HeatAt = At;
	HeatSize = FVector2D(Radius, Strength);
	HeatFrame = GFrameCounter;
	HeatSeen = FPlatformTime::Seconds();
}

void AHeroCinema::Slow(float Speed, float Seconds, bool bReward)
{
	const AHeroPlayerController* PC = Cast<AHeroPlayerController>(GetOwningPlayerController());
	if ((!bReward && !FHeroSettings::Get().bCinematic) || !PC || PC->IsPowerMenuOpen() || PC->IsPauseOpen()) { return; }
	SlowTo = bSlowing ? FMath::Min(SlowTo, Speed) : Speed;
	SlowLeft = FMath::Max(SlowLeft, Seconds);
	bSlowing = true;
}

void AHeroCinema::RunClock(float Real)
{
	if (!bSlowing) { return; }
	const AHeroPlayerController* PC = Cast<AHeroPlayerController>(GetOwningPlayerController());
	if (!PC || PC->IsPowerMenuOpen())
	{
		bSlowing = false; // the menu sets its own pace, and restores normal speed when it closes
		SlowLeft = 0.f;
		return;
	}
	SlowLeft -= Real;
	constexpr float Ramp = 0.22f;
	const float Pace = SlowLeft <= 0.f ? 1.f : FMath::Lerp(1.f, SlowTo, FMath::SmoothStep(0.f, Ramp, SlowLeft));
	UGameplayStatics::SetGlobalTimeDilation(this, Pace);
	if (SlowLeft <= 0.f) { bSlowing = false; }
}

void AHeroCinema::Rehearse(const FMinimalViewInfo& View)
{
	const double Now = FPlatformTime::Seconds();
	if (Opened == 0.)
	{
		Opened = Now;
		for (UObject* Asset : UArcanaKit::Stock()) { Kept.Add(Asset); }
		for (UMaterialInterface* Look : APowerEffect::Materials())
		{
			Kept.Add(Look);
			if (!Look || Look->GetMaterial()->MaterialDomain != MD_Surface) { continue; }
			UStaticMeshComponent* Speck = NewObject<UStaticMeshComponent>(this);
			Speck->SetStaticMesh(HeroVisuals::Sphere());
			Speck->SetMaterial(0, Look);
			Speck->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Speck->SetCastShadow(false);
			Speck->SetUsingAbsoluteLocation(true);
			Speck->SetWorldScale3D(FVector(0.004f));
			Speck->RegisterComponent();
			Specks.Add(Speck);
		}
	}
	if (!Stain && PCOwner && PCOwner->GetPawn() && Now - Opened < 2.0)
	{
		// The ground marks are decals: they only compile once they touch a floor.
		if (UMaterialInterface* Mark = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/HeroVerse/Cinema/M_Scorch.M_Scorch")))
		{
			Stain = UGameplayStatics::SpawnDecalAtLocation(this, Mark, FVector(160.f, 12.f, 12.f), PCOwner->GetPawn()->GetActorLocation(), FRotator(-90.f, 0.f, 0.f), 2.2f);
			if (Stain) { Stain->SetFadeScreenSize(0.f); }
		}
		for (const TCHAR* Name : { TEXT("M_ArFrost"), TEXT("M_ArCrater"), TEXT("M_ArShade") })
		{
			UMaterialInterface* Mark = LoadObject<UMaterialInterface>(nullptr, *FString::Printf(TEXT("/Game/HeroVerse/Cinema/%s.%s"), Name, Name));
			UDecalComponent* Spot = Mark ? UGameplayStatics::SpawnDecalAtLocation(this, Mark, FVector(160.f, 12.f, 12.f), PCOwner->GetPawn()->GetActorLocation(), FRotator(-90.f, 0.f, 0.f), 2.2f) : nullptr;
			if (Spot) { Spot->SetFadeScreenSize(0.f); }
		}
	}
	bRehearsing = Now - Opened < 2.4; // the curtain stays down for at least 2.5 s
	for (int32 i = 0; i < Specks.Num(); ++i)
	{
		if (bRehearsing) { Specks[i]->SetWorldLocation(View.Location + View.Rotation.RotateVector(FVector(300.f, i * 4.f - 12.f, 0.f))); }
		else { Specks[i]->DestroyComponent(); }
	}
	if (!bRehearsing) { Specks.Empty(); }
}

bool AHeroCinema::Frame(EHeroShot Kind, const AActor* Subject, const AActor* Other, float Side, float T, FVector& Eye, FRotator& Look, float& Fov) const
{
	const float High = Height(Subject); // in hero heights: a titan is framed from further away
	const FVector Ahead = Subject->GetActorForwardVector().GetSafeNormal2D(), Right = FVector::CrossProduct(FVector::UpVector, Ahead);
	const FVector Centre = Middle(Subject);
	FVector Aim = Centre;
	const float Push = FMath::InterpEaseOut(0.f, 1.f, T, 2.f);
	switch (Kind)
	{
	case EHeroShot::Rise:
		Eye = Centre + Ahead * (300.f - 60.f * Push) * High + Right * Side * (150.f - 60.f * Push) * High - FVector::UpVector * 40.f * High;
		Aim = Centre + FVector::UpVector * 34.f * High;
		Fov = 58.f;
		break;
	case EHeroShot::Sky:
		Eye = Centre - Ahead * (250.f - 50.f * Push) * High + Right * Side * 120.f * High - FVector::UpVector * 62.f * High;
		Aim = Centre + Ahead * 400.f * High + Right * Side * -40.f + FVector::UpVector * 190.f * High;
		Fov = 74.f;
		break;
	case EHeroShot::Side:
		Eye = Centre + Ahead * (150.f + 90.f * Push) * High + Right * Side * 290.f * High + FVector::UpVector * 6.f * High;
		Aim = Centre + Ahead * 60.f * High + FVector::UpVector * 26.f * High;
		Fov = 52.f;
		break;
	case EHeroShot::Strike:
	{
		const FVector Mark = Other ? Other->GetActorLocation() : Centre + Ahead * 150.f;
		const FVector Mid = (Centre + Mark) * 0.5f;
		Eye = Mid + Right * Side * (300.f - 40.f * Push) - Ahead * (90.f - 60.f * Push) - FVector::UpVector * 26.f;
		Aim = Mid + FVector::UpVector * 26.f;
		Fov = 55.f;
		break;
	}
	case EHeroShot::Arrival:
	{
		// Knee high, the hero dark in the foreground. The lens follows the machine down out of the sky and settles on it.
		const FVector Machine = Other ? Other->GetActorLocation() : Centre + Ahead * 1000.f + FVector::UpVector * 300.f;
		const FVector To = (Machine - Centre).GetSafeNormal2D(), Beside = FVector::CrossProduct(FVector::UpVector, To);
		const float Feet = Centre.Z - 95.f, Above = FMath::Max(0.f, float(Machine.Z) - Feet - 360.f);
		Eye = FVector(Centre.X, Centre.Y, Feet + 46.f + 14.f * Push) - To * (225.f - 70.f * Push) + Beside * Side * (185.f - 20.f * Push);
		// It gets up a little after the middle of the shot: the look goes up with it, so its head stays in the picture.
		Aim = FVector(Machine.X, Machine.Y, Feet + 285.f + 200.f * FMath::SmoothStep(0.63f, 0.80f, T) + FMath::Min(3800.f, 0.84f * Above)) + Beside * Side * -20.f;
		Fov = 72.f;
		break;
	}
	}
	FHitResult Wall;
	FCollisionQueryParams Query(SCENE_QUERY_STAT(HeroShot), false, Subject);
	if (Other) { Query.AddIgnoredActor(Other); }
	const FVector From = Kind == EHeroShot::Strike ? Aim : Centre + FVector::UpVector * 30.f;
	if (GetWorld()->SweepSingleByChannel(Wall, From, Eye, FQuat::Identity, ECC_Camera, FCollisionShape::MakeSphere(14.f), Query))
	{
		if (Wall.Time < 0.62f) { return false; }
		Eye = Wall.Location;
	}
	// Never under the pavement.
	if (GetWorld()->LineTraceSingleByChannel(Wall, Eye + FVector::UpVector * 90.f, Eye - FVector::UpVector * 40.f, ECC_Camera, Query)) { Eye.Z = FMath::Max(Eye.Z, Wall.ImpactPoint.Z + 24.f); }
	Look = (Aim - Eye).Rotation();
	return true;
}

bool AHeroCinema::Shoot(EHeroShot Kind, AActor* Subject, float Seconds, float Speed, AActor* Other)
{
	const AHeroPlayerController* PC = Cast<AHeroPlayerController>(GetOwningPlayerController());
	const double Now = GetWorld()->GetRealTimeSeconds();
	if (!FHeroSettings::Get().bCinematic || !Subject || !PC || PC->IsPowerMenuOpen() || PC->InTransfer()
		|| GetViewTarget() != PC->GetPawn() || ShotLength > 0.f || (Now < NextShot && Kind != EHeroShot::Arrival))
	{
		return false;
	}
	// Whichever side has room; the side the camera is already on first, so the cut never jumps across the hero.
	FVector Eye; FRotator Look; float Fov;
	const float Mine = FVector::DotProduct(GetCameraLocation() - Subject->GetActorLocation(), Subject->GetActorRightVector()) >= 0.f ? 1.f : -1.f;
	TArray<float, TInlineAllocator<8>> Sides = { Mine, -Mine };
	if (Kind == EHeroShot::Arrival && Other)
	{
		// The place where it lands must not be behind a lamp post or a kiosk: a few more places to stand, the clearest one first.
		Sides.Append({ 1.6f * Mine, -1.6f * Mine, 0.5f * Mine, -0.5f * Mine, 2.1f * Mine, -2.1f * Mine });
		FCollisionQueryParams Query(SCENE_QUERY_STAT(HeroShotSight), true, Subject);
		Query.AddIgnoredActor(Other);
		const FVector Site(Other->GetActorLocation().X, Other->GetActorLocation().Y, Subject->GetActorLocation().Z);
		TArray<int32, TInlineAllocator<8>> Hidden;
		for (const float Side : Sides)
		{
			int32 Count = 100;
			if (Frame(Kind, Subject, Other, Side, 0.6f, Eye, Look, Fov))
			{
				Count = 0;
				const FVector Across = FVector::CrossProduct(FVector::UpVector, (Site - Eye).GetSafeNormal2D());
				FHitResult Wall;
				for (const float X : { -200.f, -160.f, -120.f, -80.f, -40.f, 0.f, 40.f, 80.f, 120.f, 160.f, 200.f })
				{
					for (const float Z : { 60.f, 300.f }) { Count += GetWorld()->LineTraceSingleByChannel(Wall, Eye, Site + Across * X + FVector::UpVector * Z, ECC_Visibility, Query) ? 1 : 0; }
				}
			}
			Hidden.Add(Count);
		}
		int32 Best = 0;
		for (int32 I = 1; I < Sides.Num(); ++I) { if (Hidden[I] < Hidden[Best]) { Best = I; } }
		Sides.Swap(0, Best);
	}
	for (const float Side : Sides)
	{
		if (!Frame(Kind, Subject, Other, Side, 0.f, Eye, Look, Fov) || !Frame(Kind, Subject, Other, Side, 1.f, Eye, Look, Fov)) { continue; }
		Shot = Kind;
		Star = Subject;
		Foe = Other;
		ShotSide = Side;
		ShotTime = 0.f;
		ShotLength = Seconds;
		NextShot = Now + Seconds + 5.; // a treat, not a habit
		if (Speed < 1.f) { Slow(Speed, Seconds); }
		UE_LOG(LogTemp, Log, TEXT("HeroVerse: shot %d for %.1f s"), int32(Kind), Seconds);
		return true;
	}
	return false;
}

void AHeroCinema::EndShot()
{
	if (ShotLength > 0.f) { ShotTime = FMath::Max(ShotTime, ShotLength - 0.12f); }
	SlowLeft = FMath::Min(SlowLeft, 0.12f);
}

void AHeroCinema::ApplyCameraModifiers(float DeltaTime, FMinimalViewInfo& View)
{
	Super::ApplyCameraModifiers(DeltaTime, View);
	const float Real = FMath::Min(0.1f, DeltaTime / FMath::Max(0.01f, GetWorldSettings()->GetEffectiveTimeDilation()));
	RunClock(Real);
	if (bRehearsing) { Rehearse(View); }
	Glide = 0.f;
	if (ShotLength > 0.f && Shot == EHeroShot::Arrival) { Still(.8f); }

	const FVector HomeAt = View.Location;
	float Focus = 0.f;
	if (ShotLength > 0.f)
	{
		ShotTime += Real;
		FVector Eye; FRotator Look; float Fov;
		if (ShotTime >= ShotLength || !Star.IsValid() || GetViewTarget() != PCOwner->GetPawn()
			|| !Frame(Shot, Star.Get(), Foe.Get(), ShotSide, ShotTime / ShotLength, Eye, Look, Fov))
		{
			ShotLength = 0.f;
			SlowLeft = FMath::Min(SlowLeft, 0.15f);
		}
		else
		{
			// Cut in like an edit, glide back so the player never loses their bearings.
			const float Mix = FMath::SmoothStep(0.f, 0.10f, ShotTime) * (1.f - FMath::SmoothStep(ShotLength - 0.34f, ShotLength, ShotTime));
			const FVector Pivot = Middle(Star.Get());
			const FVector A = HomeAt - Pivot, B = Eye - Pivot;
			// Swing round the hero rather than through them.
			View.Location = Pivot + FMath::Lerp(A.Size(), B.Size(), Mix) * FQuat::Slerp(FQuat::Identity, FQuat::FindBetweenVectors(A, B), Mix).RotateVector(A.GetSafeNormal());
			const FRotator Track = ((Pivot + FVector::UpVector * 30.f) - View.Location).Rotation();
			const FQuat Aimed = Mix < 0.5f ? FQuat::Slerp(View.Rotation.Quaternion(), Track.Quaternion(), Mix * 2.f) : FQuat::Slerp(Track.Quaternion(), Look.Quaternion(), Mix * 2.f - 1.f);
			View.Rotation = Aimed.Rotator();
			View.Rotation.Roll = 0.f;
			View.FOV = FMath::Lerp(View.FOV, Fov, Mix);
			Focus = Mix;
			Glide = FMath::Clamp(4.f * Mix * (1.f - Mix) * 3.f, 0.f, 1.f);
		}
	}
	Bars = FMath::FInterpTo(Bars, ShotLength > 0.f && ShotTime < ShotLength - 0.2f ? 1.f : 0.f, Real, 11.f);

	// Shake: smooth noise on the angles, squared so it bites and dies away. Slow motion slows it too.
	if (Trauma > 0.f)
	{
		ShakeTime += DeltaTime;
		const float K = Trauma * Trauma;
		const auto Noise = [this](float Seed) { return FMath::PerlinNoise1D(ShakeTime * 13.f + Seed) + 0.45f * FMath::PerlinNoise1D(ShakeTime * 31.f + Seed * 3.f); };
		View.Rotation.Pitch += 2.3f * K * Noise(11.f);
		View.Rotation.Yaw += 2.1f * K * Noise(47.f);
		View.Rotation.Roll += 3.f * K * Noise(83.f);
		View.Location += View.Rotation.RotateVector(FVector(0.f, Noise(131.f), Noise(177.f))) * 13.f * K;
		Trauma = FMath::Max(0.f, Trauma - DeltaTime * 1.35f);
	}
	Grade(View);
	Light(Star.IsValid() ? Middle(Star.Get()) : FVector::ZeroVector, View.Location, Star.IsValid() ? Height(Star.Get()) : 1.f, Focus);
	if (Focus > 0.02f && Star.IsValid())
	{
		FPostProcessSettings Post;
		Post.bOverride_DepthOfFieldFocalDistance = Post.bOverride_DepthOfFieldFstop = Post.bOverride_DepthOfFieldSensorWidth = true;
		Post.DepthOfFieldFocalDistance = FVector::Dist(View.Location, Middle(Star.Get()));
		Post.DepthOfFieldFstop = FMath::Lerp(16.f, 1.1f, Focus);
		if (Shot == EHeroShot::Arrival && Foe.IsValid())
		{
			Post.DepthOfFieldFocalDistance = FVector::Dist2D(View.Location, Foe->GetActorLocation());
			Post.DepthOfFieldFstop = 5.6f;
		}
		Post.DepthOfFieldSensorWidth = 36.f;
		AddCachedPPBlend(Post, 1.f);
	}
	Lens(Real, View);
}

void AHeroCinema::Grade(const FMinimalViewInfo& View)
{
	// Cool shadows against warm highlights, a firm curve, grain and a soft vignette: a modern film print.
	FPostProcessSettings Post;
	Post.bOverride_ColorContrast = Post.bOverride_ColorSaturation = true;
	Post.ColorContrast = FVector4(1.03f, 1.03f, 1.03f, 1.f);
	Post.ColorSaturation = FVector4(0.97f, 0.97f, 0.97f, 1.f);
	Post.bOverride_ColorGainShadows = Post.bOverride_ColorGainMidtones = Post.bOverride_ColorGainHighlights = true;
	Post.ColorGainShadows = FVector4(1.02f, 1.12f, 1.26f, 1.f);
	Post.ColorGainMidtones = FVector4(1.02f, 1.f, 0.975f, 1.f);
	Post.ColorGainHighlights = FVector4(1.05f, 1.f, 0.93f, 1.f);
	Post.bOverride_VignetteIntensity = true;
	Post.VignetteIntensity = 0.46f + 0.25f * Bars;
	Post.bOverride_FilmGrainIntensity = Post.bOverride_FilmGrainTexelSize = true;
	Post.FilmGrainIntensity = 0.16f;
	Post.FilmGrainTexelSize = 1.1f;
	Post.bOverride_SceneFringeIntensity = true;
	Post.SceneFringeIntensity = 0.18f;
	Post.bOverride_MotionBlurAmount = Post.bOverride_MotionBlurMax = true;
	// A camera swinging in or out of a shot would smear the whole street.
	Post.MotionBlurAmount = 0.42f * (1.f - 0.85f * Glide) * (1.f - Calm);
	Calm = 0.f;
	Post.MotionBlurMax = 3.5f;
	Post.bOverride_LensFlareIntensity = Post.bOverride_LensFlareThreshold = true;
	Post.LensFlareIntensity = 0.32f;
	Post.LensFlareThreshold = 9.f;
	// The iris closes slowly on a fireball, which would otherwise leave the street dark behind it. Daylight still gets the usual speed.
	Post.bOverride_AutoExposureSpeedUp = Bars > 0.01f || FPlatformTime::Seconds() - HeatSeen < 1.0;
	Post.AutoExposureSpeedUp = 0.8f;
	// Under the follow camera's own settings (time stop drains the colour there), so it goes in first.
	AddCachedPPBlend(Post, 1.f - View.PostProcessBlendWeight);
}

void AHeroCinema::Lens(float Real, const FMinimalViewInfo& View)
{
	Smear = FMath::Max(0.f, Smear - Real * 0.2f - Smear * Real * 5.f);
	for (int32 i = Shocks.Num() - 1; i >= 0; --i)
	{
		Shocks[i].Age += Real;
		if (Shocks[i].Age >= Shocks[i].Life) { Shocks.RemoveAt(i); }
	}
	const bool bWarp = WarpFrame + 1 >= GFrameCounter && WarpFrame > 0;
	const bool bHeat = HeatFrame + 1 >= GFrameCounter && HeatFrame > 0;
	if (!LensGlass || (Shocks.IsEmpty() && Smear < 0.002f && !bWarp && !bHeat && !bRehearsing)) { return; }
	const FRotationMatrix Axes(View.Rotation);
	const float Tan = FMath::Tan(FMath::DegreesToRadians(View.FOV * 0.5f));
	int32 W = 16, H = 9;
	PCOwner->GetViewportSize(W, H);
	const float Aspect = H > 0 ? float(W) / H : 1.778f;
	const auto Project = [&](const FVector& At, FVector2D& Out, float& Depth)
	{
		const FVector To = At - View.Location;
		Depth = To.Dot(Axes.GetUnitAxis(EAxis::X));
		if (Depth < 30.f) { return false; }
		Out.X = 0.5 + 0.5 * To.Dot(Axes.GetUnitAxis(EAxis::Y)) / (Depth * Tan);
		Out.Y = 0.5 - 0.5 * Aspect * To.Dot(Axes.GetUnitAxis(EAxis::Z)) / (Depth * Tan);
		return true;
	};
	static const FName Names[] = { TEXT("Shock0"), TEXT("Shock1"), TEXT("Shock2"), TEXT("Shock3") };
	for (int32 i = 0; i < 4; ++i)
	{
		FLinearColor Value(0.5f, 0.5f, 0.f, 0.f);
		FVector2D At;
		float Depth;
		if (i == 3 && bWarp)
		{
			if (Project(WarpAt, At, Depth))
			{
				Value = FLinearColor(At.X, At.Y, FMath::Min(1.f, WarpSize.X * 0.5f * Aspect / (Depth * Tan)), WarpSize.Y);
			}
		}
		else if (Shocks.IsValidIndex(i) && Project(Shocks[i].At, At, Depth))
		{
			const FShock& S = Shocks[i];
			const float U = S.Age / S.Life;
			const float Reach = 950.f * S.Power * (1.f - FMath::Square(1.f - U));
			Value = FLinearColor(At.X, At.Y, FMath::Min(1.6f, Reach * 0.5f * Aspect / (Depth * Tan)),
				FMath::Min(0.03f, 0.02f * S.Power) * FMath::Square(1.f - U) * FMath::Clamp(2200.f / Depth, 0.15f, 1.f));
		}
		LensGlass->SetVectorParameterValue(Names[i], Value);
	}
	FVector2D Centre(0.5f, 0.5f);
	float Depth;
	FLinearColor Haze(0.5f, 0.5f, 0.1f, 0.f);
	if (bHeat && Project(HeatAt, Centre, Depth))
	{
		Haze = FLinearColor(Centre.X, Centre.Y, FMath::Min(0.7f, HeatSize.X * 0.5f * Aspect / (Depth * Tan)), 0.0009f * HeatSize.Y * FMath::Clamp(1500.f / Depth, 0.2f, 1.f));
	}
	LensGlass->SetVectorParameterValue(TEXT("Haze"), Haze);
	Centre = FVector2D(0.5f, 0.5f);
	if (!Project(SmearAt, Centre, Depth)) { Centre = FVector2D(0.5f, 0.5f); }
	LensGlass->SetVectorParameterValue(TEXT("Blur"), FLinearColor(FMath::Clamp(Centre.X, -0.2, 1.2), FMath::Clamp(Centre.Y, -0.2, 1.2), Smear, Smear * 0.12f));
	FPostProcessSettings Post;
	Post.AddBlendable(LensGlass, 1.f);
	AddCachedPPBlend(Post, 1.f);
}
