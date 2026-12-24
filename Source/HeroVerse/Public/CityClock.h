#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "CityClock.generated.h"

class ADirectionalLight;
class UExponentialHeightFogComponent;
class UPointLightComponent;
class USkyLightComponent;

/**
 * Time of day over NYC_Modern. Drives the level's own sun, sky light, fog and exposure, adds a moon, and lights the
 * street lamps nearest the player after dark from a small pool of lights. N skips ahead to the next part of the day.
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

	/** Runs the clock forward quickly to the next of morning, afternoon, dusk and night. */
	void SkipAhead();
	void SetHour(float NewHour);

	/** Where the sun (or moon) is, what it sheds on a white wall facing it, and the same for the open sky. False if there is none. */
	bool GetSun(FVector& Toward, FLinearColor& Light, FLinearColor& Air) const;

	float GetHour() const { return Hour; }
	/** 0..1 each: clouds dim the sun, fog thickens the air. */
	void SetWeather(float Rain, float Mist);

private:
	void Apply();
	void TickLamps();

	/** Real minutes for a whole day. */
	static constexpr float DayMinutes = 48.f;

	float Hour = 15.5f;
	float SkipLeft = 0.f;
	/** The hour the sky was last lit for. Moving the sun throws away every cached shadow, so it moves in small steps. */
	float LitHour = -1.f;
	float NextLampCheck = 0.f;
	float BaseSun = 10.f;
	float BaseSky = 1.6f;
	float BaseBias = 0.f;
	float BaseDensity = 0.02f, Overcast = 0.f, Haze = 0.f;
	float BaseYaw = -40.f;
	FLinearColor BaseColor = FLinearColor::White;
	FLinearColor BaseFog = FLinearColor::Black;

	UPROPERTY() TObjectPtr<ADirectionalLight> Sun;
	UPROPERTY() TObjectPtr<ADirectionalLight> Moon;
	UPROPERTY() TObjectPtr<USkyLightComponent> Sky;
	UPROPERTY() TObjectPtr<UExponentialHeightFogComponent> Fog;
	UPROPERTY() TObjectPtr<class APostProcessVolume> Post;
	/** "Night" here lights the windows (Scripts/add_city_windows.py). */
	UPROPERTY() TObjectPtr<class UMaterialParameterCollection> CityParams;
	UPROPERTY() TArray<TObjectPtr<UPointLightComponent>> Lamps;
	TArray<FVector> LampSpots;
};
