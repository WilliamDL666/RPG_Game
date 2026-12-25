#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "CityClock.generated.h"

class ADirectionalLight;
class UExponentialHeightFogComponent;
class UPointLightComponent;
class USkyLightComponent;

/** The light, the air and the lens at one hour. All plain floats: two keys are blended number by number. */
struct FSkyKey
{
	float Hour = 0.f;
	float Pace = 1.f;                                  // how fast the clock runs here: slow through golden hour, quick past noon
	float Yaw = 0.f, Pitch = 30.f;                     // which way the light travels (0 is along the main street, from the west end), and how high the sun stands
	float Sun = 10.f; FVector3f SunTint{ 1.f, 1.f, 1.f }; // lux on the city's scale, before the atmosphere takes its share
	float Bounce = 2.f;                                // how much of the sun the walls hand on into the shade
	float Shaft = 3.f;                                 // how much the haze between the towers catches the sun
	float Glow = 2.f;                                  // brightness of the sky dome itself, and of the light it sheds
	float Sky = 2.4f; FVector3f SkyTint{ 1.f, 1.f, 1.f };
	float Haze = 10.f, Dust = 2.f;                     // aerial perspective: how many times too much air stands between the buildings, and how dusty it is
	float Fog = 0.006f, Fall = 0.2f, Far = 0.007f; FVector3f Air{ 0.f, 0.f, 0.f }; float AirSky = 1.f; // height fog: density, falloff, density of the thin layer over the roofs, own glow, share of the sky's colour
	float Veil = 1.f, Phase = 0.74f;                   // volumetric part: thickness, and how hard it scatters forward
	float Cloud = 0.f, CloudThick = 1.f;
	float Ev = -0.3f, Range = 1.3f, Bias = -0.6f;      // the exposure the eye may settle at (EV100 either side), and compensation
	float Lift = 0.72f, Press = 0.73f;                 // local exposure: contrast kept in the shadows and in the highlights
	float Toe = 0.5f, Slope = 0.86f, Shoulder = 0.3f;
	float Contrast = 1.f, Saturation = 1.f;
	FVector3f Low{ 0.97f, 1.f, 1.06f }, Mid{ 1.f, 1.f, 1.f }, High{ 1.03f, 1.f, 0.97f };
	float Bloom = 0.7f;
	float Print = 0.8f;                                // strength of the film print table
	float Leak = 0.1f, Boost = 2.f;                    // sky light that reaches enclosed corners, and how pale the walls are to bounced light
	float Windows = 0.f, Lamps = 0.f, Moon = 0.f;
};

/**
 * Time of day over the city. Drives the level's own sun, sky light, fog, atmosphere, clouds and post volume from a table of
 * tuned hours, adds a moon, and lights every street lamp after dark: the nearest from a small pool of lights, the rest in one draw call.
 * N skips ahead to the next part of the day.
 */
UCLASS(NotPlaceable)
class HEROVERSE_API ACityClock : public AActor
{
	GENERATED_BODY()

public:
	ACityClock();

	static ACityClock* Get(const UWorld* World);

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	/** Runs the clock forward quickly to the next of sunrise, morning, golden hour, dusk and night. */
	void SkipAhead();
	void SetHour(float NewHour);

	/** Where the sun (or moon) is, what it sheds on a white wall facing it, and the same for the open sky. False if there is none. */
	bool GetSun(FVector& Toward, FLinearColor& Light, FLinearColor& Air) const;

	float GetHour() const { return Hour; }
	/** 0..1 each: clouds dim the sun, fog thickens the air. */
	void SetWeather(float Rain, float Mist);

#if !UE_BUILD_SHIPPING
	/** HvKey: holds single numbers of the current key, for tuning. */
	void Tune(const TArray<FString>& Args);
#endif

private:
	void Apply();
	void ApplyLens();
	void TickLamps();
	void FindLamps();

	/** Real minutes for a whole day at pace 1. */
	static constexpr float DayMinutes = 48.f;

	/** The film starts in golden hour. */
	float Hour = 16.9f;
	FSkyKey Look;
	float SkipLeft = 0.f;
	/** The hour the sky was last lit for, and where the sun stood. Moving the sun throws away every cached shadow, so it moves in small steps. */
	float LitHour = -1.f;
	FVector2f LitAt = FVector2f::ZeroVector;
	float NextLampCheck = 0.f;
	float Overcast = 0.f, Haze = 0.f;
	bool bLampsFound = false;
	TMap<int32, float> Held;

	UPROPERTY() TObjectPtr<ADirectionalLight> Sun;
	UPROPERTY() TObjectPtr<ADirectionalLight> Moon;
	UPROPERTY() TObjectPtr<USkyLightComponent> Sky;
	UPROPERTY() TObjectPtr<UExponentialHeightFogComponent> Fog;
	UPROPERTY() TObjectPtr<class APostProcessVolume> Post;
	UPROPERTY() TObjectPtr<class USkyAtmosphereComponent> Atmosphere;
	UPROPERTY() TObjectPtr<class UVolumetricCloudComponent> Clouds;
	UPROPERTY() TObjectPtr<class UMaterialInstanceDynamic> CloudLook;
	/** Film print colour table (Scripts/build_look.py). */
	UPROPERTY() TObjectPtr<class UTexture> Print;
	/** "Night" here lights the windows (Scripts/add_city_windows.py). */
	UPROPERTY() TObjectPtr<class UMaterialParameterCollection> CityParams;
	/** Real lights for the lamps around the eye, and one painted double for every lamp in the city (Scripts/build_look.py). */
	UPROPERTY() TArray<TObjectPtr<UPointLightComponent>> Lamps;
	UPROPERTY() TObjectPtr<class UInstancedStaticMeshComponent> Pools;
	UPROPERTY() TObjectPtr<class UMaterialInstanceDynamic> PoolLook;
	float PoolGlow = -1.f;
	struct FLampSpot { FVector At; float Height; };
	TArray<FLampSpot> LampSpots;
	TArray<float> LampHeights;
};
