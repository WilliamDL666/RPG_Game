#include "CityClock.h"

#include "Algo/Find.h"
#include "Camera/PlayerCameraManager.h"
#include "CityBlocks.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Rendering/SkyAtmosphereCommonData.h"
#include "Components/SkyLightComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/VolumetricCloudComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/Texture.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialParameterCollection.h"
#include "UObject/ConstructorHelpers.h"
#include "UObject/UObjectIterator.h"

namespace
{
	constexpr int32 LampPool = 24;
	constexpr float LampLux = 8.f;          // on the pavement straight below any lamp, tall or short, against ten for the noon sun
	constexpr float LampNear = 3500.f, LampFar = 5000.f; // from here to there a real light hands over to its painted double (M_LampLight); path lights sooner, by their height
	float LampRange(float Height) { return FMath::Min(Height / 800.f, 1.f); }
	constexpr float LampReach = 2.6f;       // how far a lamp shines, in lamp heights
	constexpr float SunStep = 0.2f;         // degrees the sun may lag behind the clock
	constexpr float HourStep = 0.02f;
	constexpr float LowSun = 4.f;           // degrees: shadows never fall flatter than this, whatever the sky shows. At 1 degree every tower of the city is redrawn, 3.5 ms a frame
	constexpr float SkipSeconds = 3.f;
	const FLinearColor LampTone(1.f, 0.76f, 0.50f); // warm white LED
	constexpr float FogReach = 30000.f;     // the lit part of the haze covers three blocks, so shafts show between towers and not just at your feet
	const float DayParts[] = { 6.7f, 8.6f, 16.9f, 18.35f, 22.f };

	/**
	 * The day. The sun keeps to the street grid, as it does in Manhattan on four evenings a year: it comes up at the east end of the
	 * cross streets, swings round to stand over the south end of the avenues at midday, and goes down at the west end of the main street.
	 * Anywhere in between the houses would keep it off every pavement, so the swings are quick and the city stands still in good light.
	 * What a key leaves out is the default in FSkyKey.
	 */
	const FSkyKey Day[] = {
		// Midnight.
		{ .Hour = 0.f, .Pace = 1.f, .Yaw = 60.f, .Pitch = -14.f, .Sun = 0.f, .Shaft = 1.f, .Glow = 1.f, .Sky = 5.f, .SkyTint = { 0.9f, 0.96f, 1.08f }, .Haze = 6.f, .Dust = 1.5f,
			.Fog = 0.009f, .Fall = 0.16f, .Air = { 0.013f, 0.014f, 0.019f }, .Veil = 1.f, .Phase = 0.45f, .Ev = -0.6f, .Range = 0.7f, .Bias = -0.2f, .Press = 0.6f, .Shoulder = 0.32f,
			.Low = { 0.97f, 1.01f, 1.08f }, .High = { 1.02f, 1.f, 0.97f }, .Bloom = 0.85f, .Windows = 0.8f, .Lamps = 1.f, .Moon = 0.25f },
		{ .Hour = 4.6f, .Pace = 1.6f, .Yaw = 150.f, .Pitch = -14.f, .Sun = 0.f, .Shaft = 1.f, .Glow = 1.f, .Sky = 5.f, .SkyTint = { 0.9f, 0.96f, 1.08f }, .Haze = 6.f, .Dust = 1.5f,
			.Fog = 0.010f, .Fall = 0.16f, .Air = { 0.013f, 0.014f, 0.019f }, .Veil = 1.f, .Phase = 0.45f, .Ev = -0.6f, .Range = 0.7f, .Bias = -0.2f, .Press = 0.6f, .Shoulder = 0.32f,
			.Low = { 0.97f, 1.01f, 1.08f }, .High = { 1.02f, 1.f, 0.97f }, .Bloom = 0.85f, .Windows = 0.7f, .Lamps = 1.f, .Moon = 0.2f },
		// First light, then the sun itself at the east end of the streets.
		{ .Hour = 5.4f, .Pace = 1.f, .Yaw = 172.f, .Pitch = -5.f, .Sun = 320.f, .SunTint = { 0.42f, 0.88f, 0.98f }, .Shaft = 1.f, .Sky = 9.f, .SkyTint = { 0.95f, 0.99f, 1.05f }, .Haze = 9.f, .Dust = 1.6f,
			.Fog = 0.010f, .Fall = 0.18f, .Phase = 0.6f, .Ev = -0.7f, .Range = 1.f, .Bias = -0.4f, .Press = 0.62f,
			.Low = { 0.98f, 1.f, 1.05f }, .High = { 1.03f, 1.f, 0.96f }, .Bloom = 0.8f, .Windows = 0.55f, .Lamps = 0.9f, .Moon = 0.08f },
		{ .Hour = 5.75f, .Pace = 0.7f, .Yaw = 174.f, .Pitch = -0.5f, .Sun = 80.f, .SunTint = { 0.62f, 0.9f, 1.f }, .Shaft = 1.5f, .Sky = 4.5f, .SkyTint = { 0.93f, 0.99f, 1.03f }, .Haze = 10.f, .Dust = 1.6f,
			.Fog = 0.0095f, .Fall = 0.19f, .Air = { 0.05f, 0.04f, 0.032f }, .Veil = 1.1f, .Phase = 0.67f, .Ev = -0.5f, .Range = 1.15f, .Bias = -0.45f, .Press = 0.67f, .Saturation = 0.95f,
			.Low = { 0.98f, 1.f, 1.055f }, .High = { 1.035f, 1.f, 0.955f }, .Bloom = 0.8f, .Windows = 0.42f, .Lamps = 0.7f },
		{ .Hour = 6.1f, .Pace = 0.6f, .Yaw = 176.f, .Pitch = 3.f, .Sun = 40.f, .SunTint = { 0.88f, 0.94f, 0.96f }, .Bounce = 4.f, .Shaft = 2.f, .Sky = 1.8f, .SkyTint = { 0.97f, 0.97f, 1.02f }, .Haze = 11.f, .Dust = 1.6f,
			.Fog = 0.009f, .Far = 0.008f, .Air = { 0.2f, 0.145f, 0.09f }, .Veil = 1.2f, .Bias = -0.5f, .High = { 1.04f, 1.f, 0.95f }, .Bloom = 0.8f, .Windows = 0.3f, .Lamps = 0.5f },
		{ .Hour = 6.7f, .Pace = 0.4f, .Yaw = 177.f, .Pitch = 9.f, .Sun = 28.f, .SunTint = { 1.f, 0.92f, 0.85f }, .Bounce = 5.f, .Shaft = 2.f, .Sky = 1.7f, .SkyTint = { 0.98f, 0.97f, 1.f }, .Haze = 10.f, .Dust = 1.5f,
			.Fog = 0.008f, .Far = 0.008f, .Air = { 0.22f, 0.16f, 0.1f }, .Veil = 1.2f, .Bias = -0.5f, .High = { 1.04f, 1.f, 0.95f }, .Bloom = 0.75f, .Windows = 0.12f },
		{ .Hour = 8.6f, .Pace = 0.8f, .Yaw = 176.5f, .Pitch = 22.f, .Sun = 25.f, .SunTint = { 1.f, 0.97f, 0.93f }, .Bounce = 3.5f, .Shaft = 2.f, .Sky = 2.1f, .SkyTint = { 0.93f, 0.98f, 1.06f }, .Haze = 7.f, .Dust = 1.1f, .Fog = 0.005f, .Far = 0.006f, .Air = { 0.06f, 0.052f, 0.042f }, .Bias = -0.4f, .Lift = 0.78f, .Press = 0.78f, .Windows = 0.05f },
		// Round to the south while nobody looks, and down the avenues over midday.
		{ .Hour = 11.2f, .Pace = 1.5f, .Yaw = 265.f, .Pitch = 40.f, .Sun = 24.f, .SunTint = { 1.f, 0.98f, 0.95f }, .Shaft = 1.6f, .Sky = 2.2f, .Haze = 4.f, .Dust = 0.8f, .Fog = 0.004f, .Far = 0.003f, .Bias = -0.4f, .Lift = 0.82f, .Press = 0.8f, .Windows = 0.04f },
		{ .Hour = 14.f, .Pace = 1.4f, .Yaw = 274.f, .Pitch = 37.f, .Sun = 24.f, .SunTint = { 1.f, 0.97f, 0.93f }, .Shaft = 1.6f, .Sky = 2.2f, .Haze = 4.f, .Dust = 0.8f, .Fog = 0.004f, .Far = 0.003f, .Bias = -0.4f, .Lift = 0.82f, .Press = 0.8f, .Windows = 0.04f },
		// Golden hour looks along the streets from the west. The game begins here and the clock is in no hurry to leave.
		{ .Hour = 16.2f, .Pace = 0.4f, .Yaw = 363.f, .Pitch = 22.f, .Sun = 26.f, .SunTint = { 1.f, 0.94f, 0.86f }, .Bounce = 3.5f, .Shaft = 2.f, .Sky = 1.9f, .SkyTint = { 0.95f, 0.98f, 1.03f }, .Haze = 7.f, .Dust = 1.1f, .Fog = 0.005f, .Air = { 0.15f, 0.113f, 0.07f }, .Bias = -0.4f, .Lift = 0.78f, .Press = 0.78f,
			.High = { 1.03f, 1.f, 0.96f }, .Windows = 0.06f },
		{ .Hour = 16.9f, .Pace = 0.25f, .Yaw = 362.5f, .Pitch = 15.f, .Sun = 29.f, .SunTint = { 1.f, 0.9f, 0.78f }, .Bounce = 5.f, .Shaft = 1.6f, .Sky = 1.6f, .SkyTint = { 0.95f, 0.97f, 1.02f }, .Haze = 9.f, .Dust = 1.3f,
			.Fog = 0.006f, .Far = 0.009f, .Air = { 0.3f, 0.215f, 0.12f }, .Veil = 1.2f, .Phase = 0.76f, .Bias = -0.45f, .Lift = 0.76f, .Press = 0.76f, .Mid = { 1.015f, 1.f, 0.975f }, .High = { 1.04f, 1.f, 0.95f }, .Bloom = 0.75f, .Windows = 0.1f },
		{ .Hour = 17.7f, .Pace = 0.25f, .Yaw = 362.f, .Pitch = 6.5f, .Sun = 34.f, .SunTint = { 0.98f, 0.96f, 0.92f }, .Bounce = 5.f, .Shaft = 2.f, .Sky = 1.7f, .SkyTint = { 0.98f, 0.97f, 1.f }, .Haze = 10.f, .Dust = 1.5f,
			.Fog = 0.007f, .Far = 0.009f, .Air = { 0.28f, 0.195f, 0.11f }, .Veil = 1.2f, .Phase = 0.76f, .Bias = -0.45f, .Low = { 0.98f, 1.f, 1.06f }, .High = { 1.05f, 1.f, 0.94f }, .Bloom = 0.8f, .Windows = 0.3f, .Lamps = 0.35f },
		// The disc touches the ground. Light through that much air is all red, so the sun itself has to be given blue.
		{ .Hour = 18.02f, .Pace = 0.3f, .Yaw = 362.f, .Pitch = 1.f, .Sun = 60.f, .SunTint = { 0.72f, 0.93f, 1.f }, .Bounce = 4.f, .Shaft = 1.5f, .Sky = 3.8f, .SkyTint = { 0.95f, 0.98f, 1.02f }, .Haze = 9.f, .Dust = 1.6f,
			.Fog = 0.0075f, .Fall = 0.19f, .Far = 0.008f, .Air = { 0.1f, 0.075f, 0.052f }, .Veil = 1.1f, .Phase = 0.68f, .Ev = -0.5f, .Range = 1.15f, .Bias = -0.4f, .Press = 0.68f, .Saturation = 0.96f,
			.Low = { 0.985f, 1.f, 1.045f }, .High = { 1.045f, 1.f, 0.945f }, .Bloom = 0.82f, .Windows = 0.5f, .Lamps = 0.6f },
		// Dusk: the sun is down but still paints the sky. Its red is held back, or the whole city turns violet.
		{ .Hour = 18.35f, .Pace = 0.35f, .Yaw = 362.f, .Pitch = -3.f, .Sun = 270.f, .SunTint = { 0.42f, 0.88f, 0.96f }, .Shaft = 1.f, .Sky = 9.f, .SkyTint = { 0.92f, 1.f, 0.98f }, .Haze = 8.f, .Dust = 1.6f,
			.Fog = 0.008f, .Fall = 0.18f, .Veil = 1.f, .Phase = 0.6f, .Ev = -0.7f, .Range = 1.f, .Bias = -0.35f, .Press = 0.62f, .Saturation = 0.92f,
			.Low = { 0.99f, 1.f, 1.03f }, .High = { 1.04f, 1.f, 0.95f }, .Bloom = 0.85f, .Windows = 0.75f, .Lamps = 0.9f },
		{ .Hour = 19.1f, .Pace = 0.6f, .Yaw = 368.f, .Pitch = -7.f, .Sun = 600.f, .SunTint = { 0.42f, 0.82f, 1.f }, .Shaft = 1.f, .Sky = 9.f, .SkyTint = { 0.95f, 0.98f, 1.04f }, .Haze = 7.f, .Dust = 1.5f,
			.Fog = 0.009f, .Fall = 0.17f, .Air = { 0.008f, 0.010f, 0.015f }, .Veil = 1.f, .Phase = 0.5f, .Ev = -0.7f, .Range = 0.8f, .Bias = -0.25f, .Press = 0.6f, .Shoulder = 0.32f,
			.Low = { 0.98f, 1.01f, 1.05f }, .High = { 1.03f, 1.f, 0.96f }, .Bloom = 0.85f, .Windows = 0.9f, .Lamps = 1.f, .Moon = 0.15f },
		{ .Hour = 19.9f, .Pace = 1.f, .Yaw = 372.f, .Pitch = -12.f, .Sun = 0.f, .Shaft = 1.f, .Glow = 1.f, .Sky = 5.f, .SkyTint = { 0.9f, 0.96f, 1.08f }, .Haze = 6.f, .Dust = 1.5f,
			.Fog = 0.009f, .Fall = 0.16f, .Air = { 0.013f, 0.014f, 0.019f }, .Veil = 1.f, .Phase = 0.45f, .Ev = -0.6f, .Range = 0.7f, .Bias = -0.2f, .Press = 0.6f, .Shoulder = 0.32f,
			.Low = { 0.97f, 1.01f, 1.08f }, .High = { 1.02f, 1.f, 0.97f }, .Bloom = 0.85f, .Windows = 0.95f, .Lamps = 1.f, .Moon = 0.25f },
	};

	/** Weather is laid over the hour. Here Sun is a share of the hour's own; the sun's place, the moon and the clock's pace stay. */
	const FSkyKey RainDay = { .Sun = 0.07f, .SunTint = { 0.95f, 0.98f, 1.f }, .Shaft = 1.f, .Sky = 6.f, .SkyTint = { 0.94f, 0.99f, 1.05f }, .Haze = 10.f, .Dust = 1.6f,
		.Fog = 0.022f, .Fall = 0.12f, .Air = { 0.035f, 0.040f, 0.046f }, .AirSky = 1.6f, .Veil = 1.2f, .Phase = 0.5f, .Cloud = 0.35f, .CloudThick = 1.6f,
		.Ev = -0.2f, .Range = 0.8f, .Bias = -0.3f, .Press = 0.65f, .Slope = 0.88f, .Contrast = 1.04f, .Saturation = 0.92f,
		.Low = { 0.93f, 1.f, 1.09f }, .Mid = { 0.98f, 1.f, 1.02f }, .High = { 1.01f, 1.f, 0.98f }, .Bloom = 0.9f, .Windows = 0.6f, .Lamps = 0.7f };
	const FSkyKey RainNight = { .Sun = 0.4f, .Shaft = 1.f, .Glow = 1.f, .Sky = 4.f, .SkyTint = { 0.82f, 0.95f, 1.1f }, .Haze = 8.f, .Dust = 2.f,
		.Fog = 0.020f, .Fall = 0.12f, .Air = { 0.014f, 0.017f, 0.023f }, .Veil = 1.2f, .Phase = 0.45f, .Cloud = 0.35f, .CloudThick = 1.6f,
		.Ev = 0.f, .Range = 0.6f, .Bias = 0.f, .Press = 0.6f, .Slope = 0.88f, .Shoulder = 0.32f, .Contrast = 1.04f, .Saturation = 0.98f,
		.Low = { 0.92f, 1.01f, 1.12f }, .High = { 1.02f, 1.f, 0.97f }, .Bloom = 1.f, .Windows = 0.95f, .Lamps = 1.f };
	const FSkyKey MistDay = { .Sun = 0.35f, .SunTint = { 1.f, 0.97f, 0.93f }, .Shaft = 3.f, .Sky = 4.4f, .SkyTint = { 0.98f, 1.f, 1.03f }, .Haze = 22.f, .Dust = 4.f,
		.Fog = 0.085f, .Fall = 0.10f, .Air = { 0.02f, 0.022f, 0.025f }, .AirSky = 1.5f, .Veil = 1.1f, .Phase = 0.6f, .Cloud = 0.1f, .CloudThick = 1.2f,
		.Ev = 0.4f, .Range = 1.4f, .Bias = -0.3f, .Lift = 0.8f, .Slope = 0.9f, .Contrast = 1.06f, .Saturation = 0.94f,
		.Low = { 0.95f, 1.f, 1.07f }, .High = { 1.02f, 1.f, 0.97f }, .Bloom = 0.95f, .Windows = 0.55f, .Lamps = 0.6f };
	const FSkyKey MistNight = { .Sun = 0.5f, .Shaft = 1.f, .Glow = 1.f, .Sky = 4.f, .SkyTint = { 0.85f, 0.95f, 1.08f }, .Haze = 10.f, .Dust = 2.5f,
		.Fog = 0.060f, .Fall = 0.10f, .Air = { 0.016f, 0.018f, 0.023f }, .Veil = 1.1f, .Phase = 0.45f, .Cloud = 0.1f, .CloudThick = 1.2f,
		.Ev = 0.f, .Range = 0.6f, .Bias = 0.f, .Lift = 0.78f, .Press = 0.6f, .Slope = 0.9f, .Shoulder = 0.32f, .Contrast = 1.05f, .Saturation = 0.98f,
		.Low = { 0.93f, 1.01f, 1.1f }, .High = { 1.02f, 1.f, 0.97f }, .Bloom = 1.05f, .Windows = 0.95f, .Lamps = 1.f };

	static_assert(sizeof(FSkyKey) % sizeof(float) == 0 && std::is_trivially_copyable_v<FSkyKey>);
	constexpr int32 KeyNumbers = sizeof(FSkyKey) / sizeof(float);

	FSkyKey Mix(const FSkyKey& A, const FSkyKey& B, float T)
	{
		FSkyKey Out;
		const float* From = &A.Hour;
		const float* To = &B.Hour;
		float* Into = &Out.Hour;
		for (int32 i = 0; i < KeyNumbers; ++i) { Into[i] = FMath::Lerp(From[i], To[i], T); }
		return Out;
	}

	FSkyKey KeyAt(float Hour)
	{
		constexpr int32 Count = UE_ARRAY_COUNT(Day);
		int32 i = Count - 1;
		while (i > 0 && Day[i].Hour > Hour) { --i; }
		if (i < Count - 1) { return Mix(Day[i], Day[i + 1], (Hour - Day[i].Hour) / (Day[i + 1].Hour - Day[i].Hour)); }
		// Past the last key the evening runs into tomorrow's midnight, one turn of the compass on.
		FSkyKey Midnight = Day[0];
		Midnight.Hour = 24.f;
		Midnight.Yaw += 360.f;
		return Mix(Day[i], Midnight, (Hour - Day[i].Hour) / (24.f - Day[i].Hour));
	}

	void Cover(FSkyKey& Look, const FSkyKey& Light, const FSkyKey& Dark, float Amount)
	{
		if (Amount <= 0.f) { return; }
		FSkyKey Over = Mix(Dark, Light, FMath::SmoothStep(-6.f, 5.f, Look.Pitch));
		Over.Hour = Look.Hour; Over.Pace = Look.Pace; Over.Yaw = Look.Yaw; Over.Pitch = Look.Pitch; Over.Moon = Look.Moon;
		Over.Sun *= Look.Sun;
		Over.Windows = FMath::Max(Over.Windows, Look.Windows);
		Over.Lamps = FMath::Max(Over.Lamps, Look.Lamps);
		Look = Mix(Look, Over, Amount);
	}

	FLinearColor Tint(const FVector3f& C) { return FLinearColor(C.X, C.Y, C.Z); }
	FVector4 Wheel(const FVector3f& C) { return FVector4(C.X, C.Y, C.Z, 1.); }
}

ACityClock::ACityClock()
{
	PrimaryActorTick.bCanEverTick = true;
	static ConstructorHelpers::FObjectFinder<UMaterialParameterCollection> Params(TEXT("/Game/City/MPC_City"));
	CityParams = Params.Object;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	for (int32 i = 0; i < LampPool; ++i)
	{
		// Street lamps are hooded: a cone on the pavement, not a ball that lights the walls behind them.
		USpotLightComponent* Lamp = CreateDefaultSubobject<USpotLightComponent>(*FString::Printf(TEXT("Lamp%d"), i));
		Lamp->SetupAttachment(RootComponent);
		Lamp->SetMobility(EComponentMobility::Movable);
		Lamp->SetRelativeRotation(FRotator(-90.f, 0.f, 0.f));
		Lamp->SetCastShadows(false);
		Lamp->IntensityUnits = ELightUnits::Candelas;
		Lamp->SetInnerConeAngle(28.f);
		Lamp->SetOuterConeAngle(68.f);
		Lamp->SetLightColor(LampTone);
		Lamp->SetAttenuationRadius(2000.f);
		Lamp->SetSourceRadius(18.f);
		Lamp->SetVolumetricScatteringIntensity(1.5f);
		Lamp->SetIntensity(0.f);
		Lamp->SetVisibility(false);
		Lamps.Add(Lamp);
	}
	// Every lamp in the city shines all night, but only the nearest are lights: the others are worked out in one draw call from the picture itself.
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Drum(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	Pools = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Pools"));
	Pools->SetupAttachment(RootComponent);
	Pools->SetMobility(EComponentMobility::Movable);
	Pools->SetStaticMesh(Drum.Object);
	Pools->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Pools->SetCastShadow(false);
	Pools->bAffectDynamicIndirectLighting = false;
	Pools->bAffectDistanceFieldLighting = false;
	Pools->SetReceivesDecals(false);
	Pools->SetNumCustomDataFloats(4);
	Pools->SetVisibility(false);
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
	if (TActorIterator<ADirectionalLight> It(World); It) { Sun = *It; }
	if (TActorIterator<ASkyLight> It(World); It) { Sky = It->GetLightComponent(); }
	if (TActorIterator<AExponentialHeightFog> It(World); It) { Fog = It->GetComponent(); }
	if (TActorIterator<ASkyAtmosphere> It(World); It) { Atmosphere = It->GetComponent(); }
	if (TActorIterator<AVolumetricCloud> It(World); It) { Clouds = It->FindComponentByClass<UVolumetricCloudComponent>(); }
	for (TActorIterator<APostProcessVolume> It(World); It; ++It)
	{
		if (It->bUnbound) { Post = *It; }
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
		Light->SetCastShadows(false); // it only lifts the roofs out of the black: nobody misses its shadows, and they cost 3 ms a frame
		Light->SetVisibility(false);
	}

	// A wider sun than the real one: on film, long shadows soften as they run away from what casts them.
	if (UDirectionalLightComponent* Light = Cast<UDirectionalLightComponent>(Sun->GetLightComponent())) { Light->SetLightSourceAngle(0.9f); }
	if (Fog) { Fog->SetVolumetricFogDistance(FogReach); }
	if (Clouds && Clouds->GetMaterial())
	{
		CloudLook = UMaterialInstanceDynamic::Create(Clouds->GetMaterial(), this);
		Clouds->SetMaterial(CloudLook);
	}
	Print = LoadObject<UTexture>(nullptr, TEXT("/Game/City/Look/T_FilmPrint.T_FilmPrint"));
	if (Post) { ApplyLens(); }
	UE_LOG(LogTemp, Log, TEXT("HeroVerse: city clock at %.1f h, print %s"), Hour, *GetNameSafe(Print));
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
	float Step = DeltaSeconds * 24.f / (DayMinutes * 60.f) * Look.Pace;
	if (SkipLeft > 0.f)
	{
		// Ease out of the time-lapse so the new light settles instead of stopping dead.
		const float Skip = FMath::Min(SkipLeft, FMath::Max(SkipLeft * 2.f, 0.6f) * DeltaSeconds * 3.f / SkipSeconds);
		SkipLeft -= Skip;
		Step += Skip;
	}
	Hour = FMath::Fmod(Hour + Step, 24.f);
	// Moving the sun redraws every shadow, so it goes in steps too small to see; while it holds still along a street the hour alone counts.
	const FSkyKey Next = KeyAt(Hour);
	if (SkipLeft > 0.f || FMath::Abs(Hour - LitHour) > HourStep || FMath::Abs(Next.Yaw - LitAt.X) + FMath::Abs(Next.Pitch - LitAt.Y) > SunStep)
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
	// Low sun loses most of its blue on the way down, and all of it once it has set.
	if (Lamp == Sun && Atmosphere) { Light *= FAtmosphereSetup(*Atmosphere).GetTransmittanceAtGroundLevel(-FRotator(-Look.Pitch, Look.Yaw, 0.f).Vector()); }
	Air = FLinearColor(0.72f, 0.94f, 1.25f) * FMath::Max(Light.GetLuminance() * 0.2f, 0.035f);
	return true;
}

void ACityClock::Apply()
{
	LitHour = Hour;
	Look = KeyAt(Hour);
	LitAt = FVector2f(Look.Yaw, Look.Pitch);
	Cover(Look, RainDay, RainNight, Overcast);
	Cover(Look, MistDay, MistNight, Haze);
	for (const TPair<int32, float>& Hold : Held) { (&Look.Hour)[Hold.Key] = Hold.Value; }

	// Below the horizon the sun only paints the sky. The atmosphere shades it, so it stays on until the last glow is gone.
	const bool bSun = Look.Sun > 0.01f && Look.Pitch > -11.5f;
	ULightComponent* SunLight = Sun->GetLightComponent();
	Sun->SetActorRotation(FRotator(-FMath::Max(Look.Pitch, LowSun), Look.Yaw, 0.f));
	if (Atmosphere) { Atmosphere->OverrideAtmosphereLightDirection(0, -FRotator(-Look.Pitch, Look.Yaw, 0.f).Vector()); }
	SunLight->SetIntensity(Look.Sun);
	SunLight->SetLightColor(Tint(Look.SunTint));
	SunLight->SetIndirectLightingIntensity(Look.Bounce);
	SunLight->SetVolumetricScatteringIntensity(Look.Shaft);
	SunLight->SetCastShadows(Look.Pitch > -1.5f);
	SunLight->SetVisibility(bSun);
	if (Moon)
	{
		Moon->GetLightComponent()->SetIntensity(Look.Moon);
		Moon->GetLightComponent()->SetVisibility(Look.Moon > 0.01f);
	}
	if (CityParams)
	{
		// Offices light up while there is still some dusk left in the sky, and a few never switch off.
		UKismetMaterialLibrary::SetScalarParameterValue(this, CityParams, TEXT("Night"), Look.Windows);
	}
	if (Sky)
	{
		Sky->SetIntensity(Look.Sky);
		Sky->SetLightColor(Tint(Look.SkyTint));
	}
	if (Atmosphere)
	{
		Atmosphere->SetSkyAndAerialPerspectiveLuminanceFactor(FLinearColor(Look.Glow, Look.Glow, Look.Glow));
		Atmosphere->SetAerialPespectiveViewDistanceScale(Look.Haze);
		Atmosphere->SetMieScatteringScale(0.003996f * Look.Dust);
	}
	if (Fog)
	{
		Fog->SetFogDensity(Look.Fog);
		Fog->SetFogHeightFalloff(Look.Fall);
		// A thin second layer reaches over the roofs: it holds the towers apart and closes the horizon where the ground ends.
		Fog->SetSecondFogDensity(Look.Far);
		Fog->SetSecondFogHeightFalloff(0.02f);
		Fog->SetFogInscatteringColor(Tint(Look.Air));
		Fog->SetSkyAtmosphereAmbientContributionColorScale(FLinearColor(Look.AirSky, Look.AirSky, Look.AirSky));
		Fog->SetVolumetricFogExtinctionScale(Look.Veil);
		Fog->SetVolumetricFogScatteringDistribution(Look.Phase);
	}
	if (CloudLook)
	{
		CloudLook->SetScalarParameterValue(TEXT("Cloud_GlobalCoverage"), Look.Cloud);
		CloudLook->SetScalarParameterValue(TEXT("Cloud_GlobalDensity"), Look.CloudThick);
	}
	if (Post) { ApplyLens(); }
}

void ACityClock::ApplyLens()
{
	FPostProcessSettings& S = Post->Settings;
	// The eye settles in a narrow band chosen for the hour. Left alone it would lift the night back to noon and burn out every sign.
	S.bOverride_AutoExposureMinBrightness = S.bOverride_AutoExposureMaxBrightness = S.bOverride_AutoExposureBias = true;
	S.AutoExposureMinBrightness = Look.Ev - Look.Range;
	S.AutoExposureMaxBrightness = Look.Ev + Look.Range;
	S.AutoExposureBias = Look.Bias;
	S.bOverride_AutoExposureSpeedUp = S.bOverride_AutoExposureSpeedDown = true;
	S.AutoExposureSpeedUp = 2.2f;
	S.AutoExposureSpeedDown = 1.3f;
	// Shadows keep their detail and signs keep their colour without flattening the picture.
	S.bOverride_LocalExposureHighlightContrastScale = S.bOverride_LocalExposureShadowContrastScale = S.bOverride_LocalExposureDetailStrength = true;
	S.LocalExposureHighlightContrastScale = Look.Press;
	S.LocalExposureShadowContrastScale = Look.Lift;
	S.LocalExposureDetailStrength = 1.06f;
	S.bOverride_FilmSlope = S.bOverride_FilmToe = S.bOverride_FilmShoulder = S.bOverride_FilmWhiteClip = true;
	S.FilmSlope = Look.Slope;
	S.FilmToe = Look.Toe;
	S.FilmShoulder = Look.Shoulder;
	S.FilmWhiteClip = 0.04f;
	S.bOverride_ColorContrast = S.bOverride_ColorSaturation = true;
	S.ColorContrast = FVector4(Look.Contrast, Look.Contrast, Look.Contrast, 1.);
	S.ColorSaturation = FVector4(Look.Saturation, Look.Saturation, Look.Saturation, 1.);
	S.bOverride_ColorGainShadows = S.bOverride_ColorGainMidtones = S.bOverride_ColorGainHighlights = true;
	S.ColorGainShadows = Wheel(Look.Low);
	S.ColorGainMidtones = Wheel(Look.Mid);
	S.ColorGainHighlights = Wheel(Look.High);
	// Light spreads in the film base: a tight clean core, then wide rings that lose their blue first.
	S.bOverride_BloomIntensity = S.bOverride_BloomThreshold = S.bOverride_Bloom4Tint = S.bOverride_Bloom5Tint = S.bOverride_Bloom6Tint = true;
	S.BloomIntensity = Look.Bloom;
	S.BloomThreshold = -1.f;
	S.Bloom4Tint = FLinearColor(0.088f, 0.060f, 0.044f);
	S.Bloom5Tint = FLinearColor(0.088f, 0.056f, 0.040f);
	S.Bloom6Tint = FLinearColor(0.080f, 0.054f, 0.042f);
	S.bOverride_LumenSkylightLeaking = S.bOverride_LumenDiffuseColorBoost = true;
	S.LumenDiffuseColorBoost = Look.Boost;
	S.LumenSkylightLeaking = Look.Leak;
	if (Print)
	{
		S.bOverride_ColorGradingLUT = S.bOverride_ColorGradingIntensity = true;
		S.ColorGradingLUT = Print;
		S.ColorGradingIntensity = Look.Print;
	}
}

#if !UE_BUILD_SHIPPING
void ACityClock::Tune(const TArray<FString>& Args)
{
#define HV_NUMBER(Name) { TEXT(#Name), int32(STRUCT_OFFSET(FSkyKey, Name) / sizeof(float)) }
	static const TPair<const TCHAR*, int32> Names[] = { HV_NUMBER(Pace), HV_NUMBER(Yaw), HV_NUMBER(Pitch), HV_NUMBER(Sun), HV_NUMBER(SunTint), HV_NUMBER(Bounce), HV_NUMBER(Shaft), HV_NUMBER(Glow), HV_NUMBER(Boost), HV_NUMBER(Sky), HV_NUMBER(SkyTint),
		HV_NUMBER(Haze), HV_NUMBER(Dust), HV_NUMBER(Fog), HV_NUMBER(Fall), HV_NUMBER(Far), HV_NUMBER(Air), HV_NUMBER(AirSky), HV_NUMBER(Veil), HV_NUMBER(Phase), HV_NUMBER(Cloud), HV_NUMBER(CloudThick),
		HV_NUMBER(Ev), HV_NUMBER(Range), HV_NUMBER(Bias), HV_NUMBER(Lift), HV_NUMBER(Press), HV_NUMBER(Toe), HV_NUMBER(Slope), HV_NUMBER(Shoulder), HV_NUMBER(Contrast), HV_NUMBER(Saturation),
		HV_NUMBER(Low), HV_NUMBER(Mid), HV_NUMBER(High), HV_NUMBER(Bloom), HV_NUMBER(Print), HV_NUMBER(Leak), HV_NUMBER(Windows), HV_NUMBER(Lamps), HV_NUMBER(Moon) };
#undef HV_NUMBER
	if (Args.IsEmpty()) { Held.Empty(); }
	for (const FString& Arg : Args)
	{
		FString Name, Values;
		if (!Arg.Split(TEXT("="), &Name, &Values)) { continue; }
		TArray<FString> Numbers;
		Values.ParseIntoArray(Numbers, TEXT(","));
		bool bKnown = false;
		for (const TPair<const TCHAR*, int32>& Entry : Names)
		{
			if (!Name.Equals(Entry.Key, ESearchCase::IgnoreCase)) { continue; }
			bKnown = true;
			for (int32 i = 0; i < FMath::Min(Numbers.Num(), 3); ++i) { Held.Add(Entry.Value + i, FCString::Atof(*Numbers[i])); }
		}
		if (!bKnown) { UE_LOG(LogTemp, Warning, TEXT("HeroVerse: HvKey does not know %s"), *Name); }
	}
	if (IsActorTickEnabled()) { Apply(); }
}

/** HvKey Sun=12 Pitch=14 Low=0.9,1,1.1 holds those numbers until HvKey alone lets them go. */
static FAutoConsoleCommandWithWorldAndArgs GTuneKey(TEXT("HvKey"), TEXT("Holds numbers of the current time-of-day key; no arguments lets go."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		if (ACityClock* Clock = World ? ACityClock::Get(World) : nullptr) { Clock->Tune(Args); }
	}));
#endif

void ACityClock::SetWeather(float Rain, float Mist)
{
	if (FMath::Abs(Rain - Overcast) < 0.004f && FMath::Abs(Mist - Haze) < 0.004f && (Rain > 0.f || Overcast == 0.f) && (Mist > 0.f || Haze == 0.f)) { return; }
	Overcast = Rain;
	Haze = Mist;
	if (IsActorTickEnabled()) { Apply(); }
}

void ACityClock::FindLamps()
{
	bLampsFound = true;
	// The street grid knows its own lamps, down to the height of the LED head; the pavement lies 15 above the road.
	if (const ACityBlocks* Blocks = ACityBlocks::Get(GetWorld()))
	{
		for (const FVector& Head : Blocks->Lamps) { LampSpots.Add({ Head, float(Head.Z) - 15.f }); }
	}
	// The film-set blocks bring three kinds of their own: where the light sits in each mesh.
	static const TPair<FName, FVector> Heads[] = { { TEXT("SM_Pillar01"), FVector(0.f, 320.f, 815.f) }, { TEXT("SM_StreetLamp_05"), FVector(120.f, 10.f, -8.f) }, { TEXT("SM_lamp_06"), FVector(0.f, 0.f, 133.f) } };
	for (TObjectIterator<UStaticMeshComponent> It; It; ++It)
	{
		const UStaticMesh* Mesh = It->GetWorld() == GetWorld() && It->IsRegistered() ? It->GetStaticMesh() : nullptr;
		const TPair<FName, FVector>* Kind = Mesh ? Algo::FindBy(Heads, Mesh->GetFName(), &TPair<FName, FVector>::Key) : nullptr;
		if (!Kind) { continue; }
		const auto Add = [this, Kind](const FTransform& At)
		{
			const FVector Head = At.TransformPosition(Kind->Value);
			LampSpots.Add({ Head, FMath::Max(float(Head.Z) - 10.f, 100.f) });
		};
		if (const UInstancedStaticMeshComponent* Many = Cast<UInstancedStaticMeshComponent>(*It))
		{
			for (int32 i = 0; i < Many->GetInstanceCount(); ++i)
			{
				FTransform At;
				if (Many->GetInstanceTransform(i, At, true)) { Add(At); }
			}
		}
		else { Add(It->GetComponentTransform()); }
	}
	int32 Tall = 0;
	for (const FLampSpot& L : LampSpots) { Tall += L.Height > 300.f; }
	if (UMaterialInterface* Paint = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/City/Look/M_LampLight.M_LampLight")))
	{
		PoolLook = UMaterialInstanceDynamic::Create(Paint, this);
		PoolLook->SetVectorParameterValue(TEXT("Near"), FLinearColor(LampNear, LampFar, 0.f, 0.f));
		Pools->SetMaterial(0, PoolLook);
		for (const FLampSpot& L : LampSpots)
		{
			// The drum holds all the pavement that gets more than a hundredth of the light.
			const float Wide = L.Height * 1.75f, Deep = L.Height * 1.15f;
			const int32 i = Pools->AddInstance(FTransform(FRotator::ZeroRotator, L.At - FVector(0.f, 0.f, Deep * 0.5f), FVector(Wide / 50.f, Wide / 50.f, Deep / 100.f)), true);
			Pools->SetCustomData(i, { float(L.At.X), float(L.At.Y), float(L.At.Z), L.Height });
		}
	}
	UE_LOG(LogTemp, Log, TEXT("HeroVerse: %d street lamps, %d tall"), LampSpots.Num(), Tall);
}

void ACityClock::TickLamps()
{
	const float Glow = Look.Lamps;
	if (!bLampsFound) { FindLamps(); } // on the first tick, once everything that builds the streets has begun play
	const APlayerCameraManager* Camera = UGameplayStatics::GetPlayerCameraManager(this, 0);
	const FVector Eye = Camera ? Camera->GetCameraLocation() : FVector::ZeroVector;
	if (GetWorld()->GetTimeSeconds() >= NextLampCheck)
	{
		NextLampCheck = GetWorld()->GetTimeSeconds() + 0.25f;
		const auto Rank = [&Eye](const FLampSpot& L) { return FVector::Dist(L.At, Eye) / LampRange(L.Height); };
		LampSpots.Sort([&Rank](const FLampSpot& A, const FLampSpot& B) { return Rank(A) < Rank(B); });
		// A light already standing at a wanted lamp stays there, so lights only move where they are dark.
		const int32 Want = FMath::Min(LampPool, LampSpots.Num());
		TArray<int32> Free;
		TArray<FLampSpot> Open(LampSpots.GetData(), Want);
		LampHeights.SetNumZeroed(Lamps.Num());
		for (int32 i = 0; i < Lamps.Num(); ++i)
		{
			if (Open.RemoveAll([At = Lamps[i]->GetComponentLocation()](const FLampSpot& L) { return L.At.Equals(At, 1.f); }) == 0) { Free.Add(i); }
		}
		for (const FLampSpot& Spot : Open)
		{
			if (Free.IsEmpty()) { break; }
			const int32 i = Free.Pop();
			LampHeights[i] = Spot.Height;
			Lamps[i]->SetWorldLocation(Spot.At);
			Lamps[i]->SetAttenuationRadius(Spot.Height * LampReach);
		}
	}
	for (int32 i = 0; i < Lamps.Num(); ++i)
	{
		const float Here = LampHeights[i] > 0.f ? Glow * (1.f - FMath::SmoothStep(LampNear, LampFar, float(FVector::Dist(Lamps[i]->GetComponentLocation(), Eye)) / LampRange(LampHeights[i]))) : 0.f;
		Lamps[i]->SetVisibility(Here > 0.01f);
		Lamps[i]->SetIntensity(LampLux * FMath::Square(LampHeights[i] / 100.f) * Here);
	}
	if (PoolLook)
	{
		Pools->SetVisibility(Glow > 0.01f);
		if (Glow != PoolGlow) { PoolGlow = Glow; PoolLook->SetVectorParameterValue(TEXT("Tone"), LampTone * (LampLux * Glow)); }
	}
}
