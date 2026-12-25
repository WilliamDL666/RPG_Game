#include "HeroCombat.h"

#include "CombatCharacter.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "Animation/AnimSequence.h"
#include "StreetTraffic.h"
#include "UObject/ConstructorHelpers.h"

void UCombatFeed::AddPopup(const FVector& Location, float Amount, bool bOnEnemy, float Now)
{
	// Drop popups older than their 1 s lifetime so the array stays small.
	Popups.RemoveAll([Now](const FDamagePopup& P) { return Now - P.Time > 1.f; });
	FDamagePopup& Popup = Popups.AddDefaulted_GetRef();
	Popup.Location = Location + FVector(FMath::FRandRange(-30.f, 30.f), FMath::FRandRange(-30.f, 30.f), 0.f);
	Popup.Amount = Amount;
	Popup.Time = Now;
	Popup.bOnEnemy = bOnEnemy;
}

void UCombatFeed::AddComboHit(float Now)
{
	Combo = GetCombo(Now) + 1;
	BestCombo = FMath::Max(BestCombo, Combo);
	LastComboTime = Now;
}

namespace HeroCombat
{
	TArray<ACombatCharacter*> FindEnemies(const ACombatCharacter* Attacker, const FVector& Center, float Radius, const FVector& Facing, float MinDot)
	{
		TArray<ACombatCharacter*> Found;
		if (!Attacker)
		{
			return Found;
		}
		TArray<FOverlapResult> Overlaps;
		FCollisionQueryParams Params(SCENE_QUERY_STAT(FindEnemies), false, Attacker);
		Attacker->GetWorld()->OverlapMultiByObjectType(Overlaps, Center, FQuat::Identity, FCollisionObjectQueryParams(ECC_Pawn), FCollisionShape::MakeSphere(Radius), Params);

		const FVector Dir = Facing.GetSafeNormal2D();
		for (const FOverlapResult& Overlap : Overlaps)
		{
			ACombatCharacter* Other = Cast<ACombatCharacter>(Overlap.GetActor());
			if (!Other || Other->Team == Attacker->Team || Other->IsDead() || Found.Contains(Other))
			{
				continue;
			}
			if (!Dir.IsNearlyZero() && FVector::DotProduct(Dir, (Other->GetActorLocation() - Center).GetSafeNormal2D()) < MinDot)
			{
				continue;
			}
			Found.Add(Other);
		}
		Found.Sort([&Center](const ACombatCharacter& A, const ACombatCharacter& B)
		{
			return FVector::DistSquared(A.GetActorLocation(), Center) < FVector::DistSquared(B.GetActorLocation(), Center);
		});
		return Found;
	}

	int32 HitSphere(ACombatCharacter* Attacker, const FVector& Center, float Radius, const FCombatHit& Hit, float KnockSpeed, float KnockUp)
	{
		int32 Count = 0;
		// Heroes push cars about through ApplyRadialPush; the enemies' heavy blows and shells do it here.
		if (Attacker && Attacker->Team == ECombatTeam::Enemies && KnockSpeed >= 500.f)
		{
			if (AStreetTraffic* Traffic = AStreetTraffic::Get(Attacker->GetWorld()))
			{
				Traffic->Shove(Center, Radius, KnockSpeed * 1.4f, 0.5f);
			}
		}
		for (ACombatCharacter* Victim : FindEnemies(Attacker, Center, Radius))
		{
			FCombatHit Applied = Hit;
			if (KnockSpeed > 0.f || KnockUp > 0.f)
			{
				const FVector Away = (Victim->GetActorLocation() - Center).GetSafeNormal2D();
				Applied.Knockback = Away * KnockSpeed + FVector(0.f, 0.f, KnockUp);
			}
			if (Victim->ReceiveHit(Applied, Attacker) > 0.f)
			{
				++Count;
			}
		}
		return Count;
	}

	ACombatCharacter* TraceEnemy(ACombatCharacter* Attacker, const FVector& Start, const FVector& End, float Radius)
	{
		TArray<FHitResult> Hits;
		FCollisionQueryParams Params(SCENE_QUERY_STAT(TraceEnemy), false, Attacker);
		FCollisionObjectQueryParams Objects;
		Objects.AddObjectTypesToQuery(ECC_Pawn);
		Objects.AddObjectTypesToQuery(ECC_WorldStatic);
		Attacker->GetWorld()->SweepMultiByObjectType(Hits, Start, End, FQuat::Identity, Objects, FCollisionShape::MakeSphere(Radius), Params);
		for (const FHitResult& Hit : Hits)
		{
			if (ACombatCharacter* Other = Cast<ACombatCharacter>(Hit.GetActor()))
			{
				if (Other->Team != Attacker->Team && !Other->IsDead())
				{
					return Other;
				}
			}
			else if (Hit.bBlockingHit)
			{
				return nullptr; // a wall is in the way
			}
		}
		return nullptr;
	}

	UAnimSequence* FindMartialAnim(const TCHAR* Name)
	{
		const FString Path = FString::Printf(TEXT("/Game/MartialArtsFightGame/UE5/%s_UE5"), Name);
		ConstructorHelpers::FObjectFinder<UAnimSequence> Anim(*Path);
		return Anim.Object;
	}

	void RecordDamage(UWorld* World, const FVector& Location, float Amount, bool bOnEnemy)
	{
		if (UCombatFeed* Feed = World ? World->GetSubsystem<UCombatFeed>() : nullptr)
		{
			Feed->AddPopup(Location, Amount, bOnEnemy, World->GetTimeSeconds());
			if (bOnEnemy)
			{
				Feed->AddComboHit(World->GetTimeSeconds());
			}
		}
	}
}
