#include "CityAtmosphere.h"

#include "Camera/PlayerCameraManager.h"
#include "CityClock.h"
#include "Components/AudioComponent.h"
#include "Components/DecalComponent.h"
#include "EnemyCharacter.h"
#include "EngineUtils.h"
#include "HeroCharacter.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetMaterialLibrary.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "ProceduralMeshComponent.h"
#include "Sound/SoundWave.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	enum ELoop { Calm, FightLoop, City, RainLoop, Wind, LoopCount };
	const TCHAR* const LoopNames[] = { TEXT("Music_Calm"), TEXT("Music_Fight"), TEXT("Amb_City"), TEXT("Amb_Rain"), TEXT("Amb_Wind") };
	const TCHAR* const ShotNames[] = { TEXT("Step_1"), TEXT("Step_2"), TEXT("Step_3"), TEXT("Step_4"), TEXT("Land"), TEXT("UI_Move"), TEXT("UI_Pick") };
	const FVector RainBox(1800., 1800., 1100.); // the same box as in M_Rain
}

ACityAtmosphere::ACityAtmosphere()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bTickEvenWhenPaused = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	const auto Load = [this](const TCHAR* Name)
	{
		ConstructorHelpers::FObjectFinder<USoundWave> Wave(*FString::Printf(TEXT("/Game/Audio/%s"), Name));
		Clips.Add(Wave.Object);
	};
	for (const TCHAR* Name : LoopNames) { Load(Name); }
	for (const TCHAR* Name : ShotNames) { Load(Name); }
	for (int32 i = 0; i < LoopCount; ++i)
	{
		UAudioComponent* Loop = CreateDefaultSubobject<UAudioComponent>(LoopNames[i]);
		Loop->SetupAttachment(RootComponent);
		Loop->bAutoActivate = false;
		Loop->bAllowSpatialization = false;
		Loop->bIsUISound = true; // carries on through the pause menu
		Loop->SetSound(Clips[i]);
		Loops.Add(Loop);
	}
	Streaks = CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("Streaks"));
	Streaks->SetupAttachment(RootComponent);
	Streaks->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Streaks->SetCastShadow(false);
	Streaks->SetVisibility(false);
	Wet = CreateDefaultSubobject<UDecalComponent>(TEXT("Wet"));
	Wet->SetupAttachment(RootComponent);
	Wet->SetRelativeRotation(FRotator(-90.f, 0.f, 0.f));
	Wet->DecalSize = FVector(9000., 14000., 14000.);
	Wet->SetVisibility(false);
}

ACityAtmosphere* ACityAtmosphere::Get(const UWorld* World)
{
	TActorIterator<ACityAtmosphere> It(World);
	return It ? *It : nullptr;
}

void ACityAtmosphere::BeginPlay()
{
	Super::BeginPlay();
	// Loaded here, not in the constructor: Scripts/build_weather.py cannot rebuild a material a class default holds on to.
	RainMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/HeroVerse/Materials/M_Rain.M_Rain"));
	WetMaterial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/HeroVerse/Materials/M_Wet.M_Wet"));
	GroundParams = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/City/Ground/MPC_Ground.MPC_Ground"));
	if (RainMaterial)
	{
		BuildRain();
		RainLook = UMaterialInstanceDynamic::Create(RainMaterial, this);
		Streaks->SetMaterial(0, RainLook);
	}
	if (WetMaterial)
	{
		WetLook = UMaterialInstanceDynamic::Create(WetMaterial, this);
		Wet->SetDecalMaterial(WetLook);
	}
	// The two pieces of music are the same length and start together, so fading between them stays in time.
	for (UAudioComponent* Loop : Loops)
	{
		if (Loop->Sound) { Loop->SetVolumeMultiplier(0.001f); Loop->Play(); }
	}
}

void ACityAtmosphere::BuildRain()
{
	FRandomStream Rng(5);
	TArray<FVector> Verts;
	TArray<int32> Tris;
	TArray<FVector2D> Uv, Place, Rank;
	for (int32 i = 0; i < 2600; ++i)
	{
		const FVector H(Rng.FRand(), Rng.FRand(), Rng.FRand());
		const FVector At = (H - FVector(0.5)) * RainBox;
		const float Half = Rng.FRandRange(26.f, 48.f), Width = 0.85f, Turn = Rng.FRandRange(0.f, UE_PI);
		const FVector Side(FMath::Cos(Turn) * Width, FMath::Sin(Turn) * Width, 0.f), Up(-4.f, 0.f, Half);
		const int32 First = Verts.Num();
		Verts.Append({ At - Side - Up, At + Side - Up, At + Side + Up, At - Side + Up });
		Uv.Append({ FVector2D(0, 0), FVector2D(1, 0), FVector2D(1, 1), FVector2D(0, 1) });
		const FVector2D Rest(H.Z, i / 2600.f);
		for (int32 k = 0; k < 4; ++k) { Place.Add(FVector2D(H.X, H.Y)); Rank.Add(Rest); }
		Tris.Append({ First, First + 1, First + 2, First, First + 2, First + 3 });
	}
	Streaks->CreateMeshSection(0, Verts, Tris, {}, Uv, Place, Rank, {}, {}, {}, false);
	Streaks->SetBoundsScale(1.5f);
}

void ACityAtmosphere::Force(EWeather Sky)
{
	bForced = true;
	Now = Sky == EWeather::Auto ? EWeather::Clear : Sky;
	Rain = Damp = Now == EWeather::Rain ? 1.f : 0.f;
	Fog = Now == EWeather::Fog ? 1.f : 0.f;
}

void ACityAtmosphere::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	TickSound(FMath::Min(DeltaSeconds > 0.f ? DeltaSeconds : 0.016f, 0.1f));
	if (!UGameplayStatics::IsGamePaused(this)) { TickWeather(DeltaSeconds); }
}

void ACityAtmosphere::TickSound(float DeltaSeconds)
{
	const FHeroSettings& Settings = FHeroSettings::Get();
	const AHeroCharacter* Hero = Cast<AHeroCharacter>(UGameplayStatics::GetPlayerPawn(this, 0));
	const float Time = GetWorld()->GetTimeSeconds();
	if (Hero && Time > NextLookout)
	{
		NextLookout = Time + 0.4f;
		if (Time - Hero->GetLastDamageTime() < 5.f && Hero->GetLastDamageTime() > 0.f) { FightUntil = Time + 6.f; }
		for (TActorIterator<AEnemyCharacter> It(GetWorld()); It; ++It)
		{
			if (!It->IsDead() && It->IsAggro() && FVector::Dist(It->GetActorLocation(), Hero->GetActorLocation()) < (It->GetKind() == EEnemyKind::Boss ? 12000.f : 3000.f))
			{
				FightUntil = Time + 6.f;
				break;
			}
		}
	}
	// In quickly, out slowly.
	const bool bFight = Time < FightUntil;
	Fight = FMath::FInterpConstantTo(Fight, bFight ? 1.f : 0.f, DeltaSeconds, bFight ? 1.1f : 0.28f);

	const float Speed = Hero ? Hero->GetVelocity().Size() : 0.f;
	const float Height = Hero ? FMath::Clamp(float(Hero->GetActorLocation().Z) / 14000.f, 0.f, 1.f) : 0.f;
	const float Music = Settings.MusicVolume(), Effects = Settings.EffectsVolume();
	const float Levels[] = {
		Music * 0.55f * FMath::Cos(Fight * UE_HALF_PI),
		Music * 0.62f * FMath::Sin(Fight * UE_HALF_PI),
		Effects * 0.42f * (1.f - 0.65f * Height),
		Effects * 0.75f * Rain,
		Effects * FMath::Clamp(0.12f * Height + FMath::Square(FMath::Clamp((Speed - 700.f) / 2600.f, 0.f, 1.f)) * 0.95f, 0.f, 1.f) };
	for (int32 i = 0; i < LoopCount; ++i)
	{
		if (Loops[i]->Sound) { Loops[i]->SetVolumeMultiplier(FMath::Max(0.001f, Levels[i])); }
	}
	Loops[Wind]->SetPitchMultiplier(0.8f + FMath::Clamp(Speed / 5000.f, 0.f, 0.6f));
}

void ACityAtmosphere::TickWeather(float DeltaSeconds)
{
	const EWeather Wish = FHeroSettings::Get().Weather;
	const float Time = GetWorld()->GetTimeSeconds();
	if (!bForced)
	{
		if (Wish != EWeather::Auto) { Now = Wish; }
		else if (Time > NextChange)
		{
			NextChange = Time + FMath::FRandRange(200.f, 380.f);
			const float Roll = FMath::FRand();
			Now = Now != EWeather::Clear || Roll < 0.35f ? EWeather::Clear : Roll < 0.78f ? EWeather::Rain : EWeather::Fog;
			UE_LOG(LogTemp, Log, TEXT("HeroVerse: weather turns to %d"), static_cast<int32>(Now));
		}
	}
	Rain = FMath::FInterpConstantTo(Rain, Now == EWeather::Rain ? 1.f : 0.f, DeltaSeconds, 0.1f);
	Fog = FMath::FInterpConstantTo(Fog, Now == EWeather::Fog ? 1.f : 0.f, DeltaSeconds, 0.08f);
	// Streets soak quickly and dry slowly.
	Damp = FMath::FInterpConstantTo(Damp, Rain > 0.15f ? 1.f : 0.f, DeltaSeconds, Rain > 0.15f ? 0.12f : 0.02f);

	if (GroundParams)
	{
		// The new streets carry their own water (MPC_Ground): all but dry by day, a little damp in the evening, standing puddles in the rain.
		const ACityClock* Sky = ACityClock::Get(GetWorld());
		const float Hour = Sky ? Sky->GetHour() : 12.f;
		const float Fair = FMath::Lerp(0.04f, 0.12f, FMath::Max(FMath::SmoothStep(15.f, 18.5f, Hour), 1.f - FMath::SmoothStep(5.f, 8.f, Hour)));
		UKismetMaterialLibrary::SetScalarParameterValue(this, GroundParams, TEXT("Wet"), FMath::Max(Fair, Damp));
	}
	if (ACityClock* Clock = ACityClock::Get(GetWorld())) { Clock->SetWeather(Rain, Fog); }
	const APlayerCameraManager* Camera = UGameplayStatics::GetPlayerCameraManager(this, 0);
	if (!Camera) { return; }
	const FVector Eye = Camera->GetCameraLocation();
	Streaks->SetVisibility(RainLook && Rain > 0.01f);
	if (Rain > 0.01f && RainLook)
	{
		Streaks->SetWorldLocation(Eye);
		RainLook->SetScalarParameterValue(TEXT("Amount"), Rain);
		const ACityClock* Clock = ACityClock::Get(GetWorld());
		const bool bNight = Clock && (Clock->GetHour() < 6.3f || Clock->GetHour() > 17.8f);
		RainLook->SetVectorParameterValue(TEXT("Tint"), bNight ? FLinearColor(0.35f, 0.45f, 0.6f) : FLinearColor(2.1f, 2.4f, 2.7f));
	}
	Wet->SetVisibility(WetLook && Damp > 0.01f);
	if (Damp > 0.01f && WetLook)
	{
		Wet->SetWorldLocation(FVector(Eye.X, Eye.Y, 4000.f));
		WetLook->SetScalarParameterValue(TEXT("Amount"), Damp);
	}
}

void ACityAtmosphere::Play(const UObject* Context, const TCHAR* Kind, const FVector& At, float Volume, float Pitch)
{
	const ACityAtmosphere* Self = Context && Context->GetWorld() ? Get(Context->GetWorld()) : nullptr;
	const float Level = Volume * FHeroSettings::Get().EffectsVolume();
	if (!Self || Level <= 0.001f || !Context->GetWorld()->AllowAudioPlayback()) { return; }
	const FString Name = FCString::Strcmp(Kind, TEXT("Step")) == 0 ? FString::Printf(TEXT("Step_%d"), FMath::RandRange(1, 4)) : FString(Kind);
	for (USoundWave* Clip : Self->Clips)
	{
		if (Clip && Clip->GetName() == Name)
		{
			if (Name.StartsWith(TEXT("UI"))) { UGameplayStatics::PlaySound2D(Context, Clip, Level, Pitch, 0.f, nullptr, nullptr, true); }
			else { UGameplayStatics::PlaySoundAtLocation(Context, Clip, At, Level, Pitch); }
			return;
		}
	}
}
