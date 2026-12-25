#include "CrowdPace.h"

#include "CivilianCharacter.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "EnemyCharacter.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Camera/PlayerCameraManager.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"

namespace
{
	/** Seconds between two steps of a robot at this distance. */
	float StepFor(const ACharacter& Who, const FVector& Eye)
	{
		// Thrown, falling or held robots fly in full motion wherever they are.
		if (!Who.GetCharacterMovement()->IsMovingOnGround()) { return 0.f; }
		const double Away = FVector::DistSquared(Who.GetActorLocation(), Eye);
		if (Away < FMath::Square(1800.0)) { return 0.f; }
		if (!Who.GetMesh()->WasRecentlyRendered(0.4f)) { return 0.12f; }
		return Away < FMath::Square(4500.0) ? 0.f : Away < FMath::Square(8000.0) ? 0.033f : 0.066f;
	}

	template <typename T>
	void Pace(UWorld* World, const FVector& Eye)
	{
		for (TActorIterator<T> It(World); It; ++It)
		{
			UCharacterMovementComponent* Move = It->GetCharacterMovement();
			if (!Move) { continue; }
			const float Step = StepFor(**It, Eye);
			if (!FMath::IsNearlyEqual(Move->GetComponentTickInterval(), Step, 0.001f)) { Move->SetComponentTickInterval(Step); }
			// A robot standing still on the street needs no new look at the ground under it.
			Move->bAlwaysCheckFloor = false;
			// Nothing in the game listens for touches between capsules; powers ask the world directly.
			UCapsuleComponent* Body = It->GetCapsuleComponent();
			if (Body->GetGenerateOverlapEvents()) { Body->SetGenerateOverlapEvents(false); }
		}
	}
}

void UCrowdPace::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	Wait -= DeltaTime;
	if (Wait > 0.f) { return; }
	Wait = 0.2f;
	const APlayerController* Player = GetWorld()->GetFirstPlayerController();
	if (!Player || !Player->PlayerCameraManager) { return; }
	const FVector Eye = Player->PlayerCameraManager->GetCameraLocation();
	Pace<ACivilianCharacter>(GetWorld(), Eye);
	Pace<AEnemyCharacter>(GetWorld(), Eye);
}
