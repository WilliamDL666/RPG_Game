#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "HeroSettings.h"
#include "CityAtmosphere.generated.h"

class UAudioComponent;
class USoundWave;

/** The city's mood: music that rises when a fight starts, street noise, wind, and the weather (rain with wet streets, fog). */
UCLASS(NotPlaceable)
class HEROVERSE_API ACityAtmosphere : public AActor
{
	GENERATED_BODY()

public:
	ACityAtmosphere();
	static ACityAtmosphere* Get(const UWorld* World);
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	/** Debug: change now, without the slow drift. */
	void Force(EWeather Sky);
	EWeather GetSky() const { return Now; }

	/** Kind: "Step", "Land", "UI_Move", "UI_Pick". */
	static void Play(const UObject* Context, const TCHAR* Kind, const FVector& At, float Volume = 1.f, float Pitch = 1.f);

private:
	void TickSound(float DeltaSeconds);
	void TickWeather(float DeltaSeconds);
	void BuildRain();

	UPROPERTY() TArray<TObjectPtr<USoundWave>> Clips;
	UPROPERTY() TArray<TObjectPtr<UAudioComponent>> Loops; // calm, fight, city, rain, wind
	UPROPERTY() TObjectPtr<class UProceduralMeshComponent> Streaks;
	UPROPERTY() TObjectPtr<class UDecalComponent> Wet;
	UPROPERTY() TObjectPtr<class UMaterialInterface> RainMaterial;
	UPROPERTY() TObjectPtr<class UMaterialInterface> WetMaterial;
	UPROPERTY() TObjectPtr<class UMaterialInstanceDynamic> RainLook;
	UPROPERTY() TObjectPtr<class UMaterialInstanceDynamic> WetLook;
	UPROPERTY() TObjectPtr<class UMaterialParameterCollection> GroundParams;

	EWeather Now = EWeather::Clear;
	float NextChange = 240.f, NextLookout = 0.f, FightUntil = -1.f;
	float Fight = 0.f, Rain = 0.f, Fog = 0.f, Damp = 0.f;
	bool bForced = false;
};
