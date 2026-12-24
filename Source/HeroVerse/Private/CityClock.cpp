#include "CityClock.h"

#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "Materials/MaterialParameterCollection.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	constexpr int32 LampPool = 16;
	constexpr float LampIntensity = 17000.f;
	constexpr float SunStepHours = 0.012f; // about a sixth of a degree, every 1.4 s
	constexpr float SkipSeconds = 3.f;
	const float DayParts[] = { 8.f, 15.5f, 17.3f, 22.f };

	/** Degrees above the horizon: up at 6, 52 at noon, down at 18. */
	float SunHeight(float Hour)
	{
		return 52.f * FMath::Sin((Hour - 6.f) / 24.f * UE_TWO_PI);
	}
}

ACityClock::ACityClock()
{
	PrimaryActorTick.bCanEverTick = true;
	static ConstructorHelpers::FObjectFinder<UMaterialParameterCollection> Params(TEXT("/Game/City/MPC_City"));
	CityParams = Params.Object;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	for (int32 i = 0; i < LampPool; ++i)
	{
		UPointLightComponent* Lamp = CreateDefaultSubobject<UPointLightComponent>(*FString::Printf(TEXT("Lamp%d"), i));
		Lamp->SetupAttachment(RootComponent);
		Lamp->SetMobility(EComponentMobility::Movable);
		Lamp->SetCastShadows(false);
		Lamp->SetLightColor(FLinearColor(1.f, 0.72f, 0.42f));
		Lamp->SetAttenuationRadius(1500.f);
		Lamp->SetIntensity(0.f);
		Lamp->SetVisibility(false);
		Lamps.Add(Lamp);
	}
}

ACityClock* ACityClock::Get(const UWorld* World)
{
	TActorIterator<ACityClock> It(World);
	return It ? *It : nullptr;
}

void ACityClock::BeginPlay()
{
	Super::BeginPlay();
	UWorld* World = GetWorld();
	if (TActorIterator<ADirectionalLight> It(World); It)
	{
		Sun = *It;
		BaseSun = Sun->GetLightComponent()->Intensity;
		BaseYaw = Sun->GetActorRotation().Yaw;
		BaseColor = Sun->GetLightComponent()->GetLightColor();
	}
	if (TActorIterator<ASkyLight> It(World); It)
	{
		Sky = It->GetLightComponent();
		BaseSky = Sky->Intensity;
	}
	if (TActorIterator<AExponentialHeightFog> It(World); It)
	{
		Fog = It->GetComponent();
		BaseFog = Fog->FogInscatteringLuminance;
		BaseDensity = Fog->FogDensity;
	}
	for (TActorIterator<APostProcessVolume> It(World); It; ++It)
	{
		if (It->bUnbound)
		{
			Post = *It;
			BaseBias = Post->Settings.AutoExposureBias;
		}
	}
	if (!Sun || Sun->GetRootComponent()->Mobility != EComponentMobility::Movable)
	{
		// The old prototype map has fixed lighting: leave it alone.
		SetActorTickEnabled(false);
		return;
	}

	Moon = World->SpawnActor<ADirectionalLight>(FVector::ZeroVector, FRotator(-48.f, 65.f, 0.f));
	if (Moon)
	{
		Moon->SetMobility(EComponentMobility::Movable);
		UDirectionalLightComponent* Light = Cast<UDirectionalLightComponent>(Moon->GetLightComponent());
		Light->SetLightColor(FLinearColor(0.55f, 0.7f, 1.f));
		Light->SetAtmosphereSunLight(true);
		Light->SetAtmosphereSunLightIndex(1);
		Light->SetVisibility(false);
	}

	for (TActorIterator<AStaticMeshActor> It(World); It; ++It)
	{
		const UStaticMeshComponent* Comp = It->GetStaticMeshComponent();
		const FString Name = Comp && Comp->GetStaticMesh() ? Comp->GetStaticMesh()->GetName() : FString();
		if (Name.StartsWith(TEXT("SM_lamp_")) || Name.StartsWith(TEXT("SM_StreetLamp")))
		{
			const FBoxSphereBounds B = Comp->Bounds;
			LampSpots.Add(B.Origin + FVector(0.f, 0.f, B.BoxExtent.Z - 60.f));
		}
	}
	UE_LOG(LogTemp, Log, TEXT("HeroVerse: city clock at %.1f h, %d street lamps"), Hour, LampSpots.Num());
	Apply();
}

void ACityClock::SkipAhead()
{
	const float From = FMath::Fmod(Hour + SkipLeft, 24.f);
	float Best = 24.f;
	for (const float Part : DayParts)
	{
		const float Ahead = FMath::Fmod(Part - From + 24.f, 24.f);
		if (Ahead > 0.3f) { Best = FMath::Min(Best, Ahead); }
	}
	SkipLeft += Best;
}

void ACityClock::SetHour(float NewHour)
{
	Hour = FMath::Fmod(NewHour + 24.f, 24.f);
	SkipLeft = 0.f;
	NextLampCheck = 0.f;
	if (IsActorTickEnabled()) { Apply(); }
}

void ACityClock::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	float Step = DeltaSeconds * 24.f / (DayMinutes * 60.f);
	if (SkipLeft > 0.f)
	{
		// Ease out of the time-lapse so the new light settles instead of stopping dead.
		const float Skip = FMath::Min(SkipLeft, FMath::Max(SkipLeft * 2.f, 0.6f) * DeltaSeconds * 3.f / SkipSeconds);
		SkipLeft -= Skip;
		Step += Skip;
	}
	Hour = FMath::Fmod(Hour + Step, 24.f);
	if (SkipLeft > 0.f || FMath::Abs(Hour - LitHour) > SunStepHours)
	{
		Apply();
	}
	TickLamps();
}

bool ACityClock::GetSun(FVector& Toward, FLinearColor& Light, FLinearColor& Air) const
{
	const ADirectionalLight* Lamp = Sun && Sun->GetLightComponent()->IsVisible() ? Sun : Moon;
	if (!Lamp) { return false; }
	Toward = -Lamp->GetActorForwardVector();
	Light = Lamp->GetLightComponent()->GetLightColor() * (Lamp->GetLightComponent()->Intensity / PI);
	const float Bright = Light.GetLuminance();
	Air = FLinearColor(0.72f, 0.94f, 1.25f) * (Bright * 0.2f);
	return true;
}

void ACityClock::Apply()
{
	LitHour = Hour;
	const float Height = SunHeight(Hour);
	const float Day = FMath::SmoothStep(-1.f, 5.f, Height);     // 0 once the sun is down
	const float Night = 1.f - FMath::SmoothStep(-9.f, 1.f, Height);

	Sun->SetActorRotation(FRotator(-Height, BaseYaw + (Hour - 15.5f) * 11.f, 0.f));
	Sun->GetLightComponent()->SetIntensity(BaseSun * Day * (1.f - 0.88f * FMath::Max(Overcast, Haze * 0.95f)));
	// Low sun turns gold, then orange.
	const float Low = 1.f - FMath::SmoothStep(3.f, 24.f, Height);
	Sun->GetLightComponent()->SetLightColor(FMath::Lerp(BaseColor, FLinearColor(1.f, 0.42f, 0.14f), Low));
	Sun->GetLightComponent()->SetVisibility(Day > 0.f);
	if (Moon)
	{
		Moon->GetLightComponent()->SetIntensity(0.75f * Night);
		Moon->GetLightComponent()->SetVisibility(Night > 0.f && Day <= 0.f);
	}
	if (CityParams)
	{
		// Offices light up while there is still some dusk left in the sky.
		UKismetMaterialLibrary::SetScalarParameterValue(this, CityParams, TEXT("Night"), 1.f - FMath::SmoothStep(-2.f, 13.f, Height));
	}
	if (Sky) { Sky->SetIntensity(FMath::Lerp(BaseSky, 3.4f, Night)); }
	if (Fog)
	{
		const float Murk = FMath::Max(Overcast * 0.6f, Haze);
		const FLinearColor Air = FMath::Lerp(FMath::Lerp(BaseFog, FLinearColor(0.22f, 0.25f, 0.29f), Murk), FMath::Lerp(FLinearColor(0.004f, 0.007f, 0.016f), FLinearColor(0.010f, 0.014f, 0.024f), Murk), Night);
		Fog->SetFogInscatteringColor(Air);
		Fog->SetFogDensity(BaseDensity + 0.022f * Overcast + 0.16f * Haze);
	}
	if (Post)
	{
		// Auto exposure would lift the night back to noon and blow out every sign: hold it down.
		Post->Settings.bOverride_AutoExposureBias = true;
		Post->Settings.AutoExposureBias = BaseBias - 0.9f * Night - 0.5f * Low * Day;
	}
}

void ACityClock::SetWeather(float Rain, float Mist)
{
	if (FMath::Abs(Rain - Overcast) < 0.004f && FMath::Abs(Mist - Haze) < 0.004f && (Rain > 0.f || Overcast == 0.f) && (Mist > 0.f || Haze == 0.f)) { return; }
	Overcast = Rain;
	Haze = Mist;
	if (IsActorTickEnabled()) { Apply(); }
}

void ACityClock::TickLamps()
{
	const float Glow = 1.f - FMath::SmoothStep(-1.f, 11.f, SunHeight(Hour));
	if (GetWorld()->GetTimeSeconds() >= NextLampCheck)
	{
		NextLampCheck = GetWorld()->GetTimeSeconds() + 0.5f;
		const APawn* Player = UGameplayStatics::GetPlayerPawn(this, 0);
		const FVector Center = Player ? Player->GetActorLocation() : FVector::ZeroVector;
		LampSpots.Sort([&Center](const FVector& A, const FVector& B)
		{
			return FVector::DistSquared2D(A, Center) < FVector::DistSquared2D(B, Center);
		});
		// A light already standing at a wanted lamp stays there, so lights only move at the far edge of the pool.
		const int32 Want = FMath::Min(LampPool, LampSpots.Num());
		TArray<UPointLightComponent*> Free;
		TArray<FVector> Open(LampSpots.GetData(), Want);
		for (UPointLightComponent* Lamp : Lamps)
		{
			if (Open.RemoveAll([Lamp](const FVector& P) { return P.Equals(Lamp->GetComponentLocation(), 1.f); }) == 0) { Free.Add(Lamp); }
		}
		for (const FVector& Spot : Open)
		{
			if (Free.Num() > 0) { Free.Pop()->SetWorldLocation(Spot); }
		}
	}
	for (UPointLightComponent* Lamp : Lamps)
	{
		Lamp->SetVisibility(Glow > 0.01f && LampSpots.Num() > 0);
		Lamp->SetIntensity(LampIntensity * Glow);
	}
}
