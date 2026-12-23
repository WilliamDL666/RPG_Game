#include "HeroSuits.h"

#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "HeroCharacter.h"
#include "HeroFX.h"
#include "HeroPlayerController.h"
#include "PowerEffect.h"
#include "UObject/ConstructorHelpers.h"

const TArray<FHeroSuit>& HeroSuits::All()
{
	static const TArray<FHeroSuit> Suits = {
		{ TEXT("Paragon"), TEXT("Balanced. Moves 10% faster."), TEXT("SKM_Suit_Paragon"),
			FLinearColor(0.05f, 0.12f, 0.32f), FLinearColor(0.7f, 0.74f, 0.8f), FLinearColor(0.25f, 0.85f, 1.f), 1.f, 0.f, 1.f, 1.f, 1.f, 1.1f },
		{ TEXT("Bulwark"), TEXT("Heavy plate: +50% health, much tougher, a little slower."), TEXT("SKM_Suit_Bulwark"),
			FLinearColor(0.5f, 0.03f, 0.03f), FLinearColor(0.8f, 0.5f, 0.12f), FLinearColor(1.f, 0.42f, 0.08f), 1.5f, 40.f, 1.f, 1.f, 1.f, 0.9f },
		{ TEXT("Phantom"), TEXT("Powers recharge 30% faster. 10% less health."), TEXT("SKM_Suit_Phantom"),
			FLinearColor(0.02f, 0.015f, 0.035f), FLinearColor(0.12f, 0.08f, 0.2f), FLinearColor(0.6f, 0.18f, 1.f), 0.9f, 0.f, 1.f, 0.7f, 1.f, 1.1f },
		{ TEXT("Solaris"), TEXT("Energy returns twice as fast."), TEXT("SKM_Suit_Solaris"),
			FLinearColor(0.85f, 0.85f, 0.82f), FLinearColor(0.85f, 0.55f, 0.14f), FLinearColor(1.f, 0.72f, 0.25f), 1.f, 10.f, 1.f, 1.f, 2.f, 1.f },
		{ TEXT("Tempest"), TEXT("Hits and powers do 35% more damage."), TEXT("SKM_Suit_Tempest"),
			FLinearColor(0.4f, 0.45f, 0.52f), FLinearColor(0.02f, 0.09f, 0.4f), FLinearColor(0.16f, 0.48f, 1.f), 1.f, 0.f, 1.35f, 1.f, 1.f, 1.f },
	};
	return Suits;
}

bool AHeroCharacter::UseArmor()
{
	for (const FHeroSuit& Suit : HeroSuits::All())
	{
		const FString Path = FString::Printf(TEXT("/Game/Characters/Hero/%s"), Suit.Mesh);
		ConstructorHelpers::FObjectFinder<USkeletalMesh> Plates(*Path);
		SuitMeshes.Add(Plates.Object);
	}
	if (!SuitMeshes[0])
	{
		return false;
	}
	Armor = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Armor"));
	Armor->SetupAttachment(GetMesh());
	Armor->SetSkeletalMeshAsset(SuitMeshes[0]);
	Armor->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Armor->bReceivesDecals = false;
	return true;
}

void AHeroCharacter::WearSuit(int32 Index, bool bShow)
{
	if (!Armor || !HeroSuits::All().IsValidIndex(Index) || !SuitMeshes.IsValidIndex(Index) || !SuitMeshes[Index])
	{
		return; // the mech has no wardrobe
	}
	const FHeroSuit& Suit = HeroSuits::All()[Index];
	SuitIndex = Index;
	if (Armor->GetSkeletalMeshAsset() != SuitMeshes[Index])
	{
		Armor->SetSkeletalMesh(SuitMeshes[Index]);
		Armor->SetLeaderPoseComponent(GetMesh(), true);
	}

	// Always worked out from the class defaults, so changing back and forth never adds up.
	const AHeroCharacter* Base = GetClass()->GetDefaultObject<AHeroCharacter>();
	const float Fraction = MaxHealth > 0.f ? Health / MaxHealth : 1.f;
	MaxHealth = Base->MaxHealth * Suit.Health;
	Health = MaxHealth * Fraction;
	Defense = Base->Defense + Suit.Defense;
	const AHeroPlayerController* PC = Cast<AHeroPlayerController>(GetController());
	AttackPower = Base->AttackPower * Suit.Attack * (PC ? 1.f + 0.02f * (PC->GetRank() - 1) : 1.f);
	EnergyRegenPerSecond = Base->EnergyRegenPerSecond * Suit.Regen;
	WalkSpeed = Base->WalkSpeed * Suit.Speed;
	SprintSpeed = Base->SprintSpeed * Suit.Speed;
	for (int32 i = 0; i < Abilities.Num() && i < Base->Abilities.Num(); ++i)
	{
		Abilities[i].Cooldown = Base->Abilities[i].Cooldown * Suit.Cooldown;
	}
	HeroColor = Suit.Glow;
	ApplySpeed();

	if (bShow)
	{
		if (APowerEffect* Assemble = APowerEffect::Play(EPowerEffect::SuitUp, this, GetActorLocation(), 0.95f))
		{
			Assemble->SetHue(Suit.Glow);
		}
		AHeroFX::Sound(GetWorld(), GetActorLocation(), EHeroCue::Fold, 1.35f);
		StartScalePulse(1.07f, 0.4f);
		SetInvulnerable(0.4f);
		AddCameraShake(3.f);
	}
	UE_LOG(LogTemp, Log, TEXT("HeroVerse: wearing %s hp=%.0f def=%.0f atk=%.2f regen=%.0f walk=%.0f"), Suit.Name, MaxHealth, Defense, AttackPower,
		EnergyRegenPerSecond, WalkSpeed);
}
