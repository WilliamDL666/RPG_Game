#include "HeroHUD.h"

#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "Rendering/SlateRenderer.h"

#include "CanvasItem.h"
#include "CanvasTypes.h"
#include "CityInfo.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/Font.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GlobalRenderResources.h"
#include "HeroCharacter.h"
#include "EnemyCharacter.h"
#include "HeroCombat.h"
#include "HeroPlayerController.h"
#include "TimeStop.h"
#include "HeroLocale.h"
#include "HeroSuits.h"
#include "MissionDirector.h"
#include "Camera/PlayerCameraManager.h"
#include "HeroCinema.h"

namespace
{
	const FLinearColor Cyan(0.25f, 0.85f, 1.f);
	const FLinearColor CyanDim(0.25f, 0.85f, 1.f, 0.35f);
	const FLinearColor PanelColor(0.01f, 0.03f, 0.06f);
	const FLinearColor White(0.95f, 0.97f, 1.f);
	const FLinearColor Dim(0.65f, 0.72f, 0.8f);
	const FLinearColor HudGold(1.f, 0.78f, 0.2f);
	const FLinearColor HealthRed(0.95f, 0.18f, 0.18f);
	const FLinearColor Shadow(0.f, 0.f, 0.f, 0.6f);

	constexpr float RefHeight = 1080.f;

	FString Initials(const FText& Name)
	{
		TArray<FString> Words;
		Name.ToString().Replace(TEXT("-"), TEXT(" ")).ParseIntoArray(Words, TEXT(" "));
		FString Result;
		for (const FString& Word : Words)
		{
			if (!Word.IsEmpty() && Result.Len() < 2)
			{
				Result.AppendChar(FChar::ToUpper(Word[0]));
			}
		}
		return Result;
	}

	FLinearColor WithAlpha(FLinearColor Color, float Alpha)
	{
		Color.A = Alpha;
		return Color;
	}
}

// ---------------------------------------------------------------------------
// Entry point

void AHeroHUD::DrawHUD()
{
	Super::DrawHUD();

	const AHeroPlayerController* PC = Cast<AHeroPlayerController>(GetOwningPlayerController());
	if (!PC || !Canvas)
	{
		return;
	}
	const AHeroCharacter* Hero = Cast<AHeroCharacter>(PC->GetPawn());
	S = Canvas->ClipY / RefHeight;

	if (const AHeroCinema* Cam = AHeroCinema::Get(this); Cam && Cam->GetBars() > 0.01f)
	{
		// A framed shot: scope bars slide in and the readouts step aside.
		const float Bar = RefHeight * 0.115f * Cam->GetBars(), Wide = Canvas->ClipX / S;
		Rect(0.f, 0.f, Wide, Bar, FLinearColor::Black);
		Rect(0.f, RefHeight - Bar, Wide, Bar + 2.f, FLinearColor::Black);
		if (Cam->GetBars() > 0.12f && !PC->IsPowerMenuOpen() && !PC->IsPauseOpen()) { return; }
	}
	if (Hero && Hero->IsCockpitView())
	{
		DrawCockpit(); // under the panels, so the canopy frames the view without hiding the readouts
	}
	if (Hero)
	{
		DrawHeroPanel(Hero);
		DrawMovementReadout(Hero);
		DrawAbilityBar(Hero);
		DrawLocationBanner(Hero);
		DrawMinimap(PC, Hero);
		DrawWaypoint(PC, Hero);
	}
	DrawObjectives(PC);
	DrawMission();
	DrawReticle();
	if (Hero)
	{
		DrawCombat(PC, Hero);
	}
	DrawFormPanel(PC, Hero);
	const FString Hint = PC->MechPrompt();
	if (!Hint.IsEmpty() && !PC->IsPowerMenuOpen())
	{
		const float CX = Canvas->ClipX / S * .5f;
		Panel(CX-206.f, RefHeight-254.f, 412.f, 42.f, .74f);
		Text(Hint, CX, RefHeight-244.f, 20.f, HudGold, true);
	}
	DrawTimeStop();
	DrawSwitchFlash(PC);
	if (PC->IsPowerMenuOpen())
	{
		DrawPowerMenu(PC, Hero);
	}
	if (PC->IsPauseOpen())
	{
		DrawPause(PC);
	}
	if (PC->GetCurtain() > 0.f)
	{
		DrawCurtain(PC);
	}
}

UCityInfo* AHeroHUD::GetCity() const
{
	return GetWorld()->GetSubsystem<UCityInfo>();
}

// ---------------------------------------------------------------------------
// Widgets

void AHeroHUD::DrawHeroPanel(const AHeroCharacter* Hero)
{
	Emblem(Hero, Hero->Portrait, 88.f, 92.f, 56.f, true);
	Text(Hero->HeroName.ToString().ToUpper(), 88.f, 152.f, 13.f, Hero->HeroColor, true);

	Panel(150.f, 44.f, 380.f, 96.f);

	if (const AHeroPlayerController* PC = Cast<AHeroPlayerController>(GetOwningPlayerController()))
	{
		// Rank, on a tab under the panel.
		const FString Rank = HeroLocale::Tr(TEXT("RANK")) + FString::Printf(TEXT(" %d"), PC->GetRank());
		Text(Rank, 172.f, 143.f, 14.f, HudGold);
		Bar(180.f + TextWidth(Rank, 14.f), 151.f, 150.f, 4.f, PC->GetRankProgress(), HudGold);
	}
	Text(TEXT("HEALTH"), 172.f, 52.f, 15.f, White);
	const FString HealthStr = FString::Printf(TEXT("%d / %d"), FMath::CeilToInt(Hero->Health), FMath::RoundToInt(Hero->MaxHealth));
	Text(HealthStr, 512.f - TextWidth(HealthStr, 15.f), 52.f, 15.f, White);
	if (!SkinBar(172.f, 74.f, 340.f, 11.f, Hero->Health / Hero->MaxHealth, TEXT("ThinFrame"), TEXT("FillRed")))
	{
		Bar(172.f, 74.f, 340.f, 9.f, Hero->Health / Hero->MaxHealth, HealthRed);
	}

	Text(Hero->ResourceName.ToString(), 172.f, 92.f, 15.f, White);
	const FString EnergyStr = FString::Printf(TEXT("%d / %d"), FMath::FloorToInt(Hero->Energy), FMath::RoundToInt(Hero->MaxEnergy));
	Text(EnergyStr, 512.f - TextWidth(EnergyStr, 15.f), 92.f, 15.f, White);
	const bool bRage = Hero->ResourceName.ToString() == TEXT("RAGE");
	if (!SkinBar(172.f, 113.f, 340.f, 12.f, Hero->Energy / Hero->MaxEnergy, TEXT("ThinFrame"), bRage ? TEXT("FillOrange") : TEXT("FillCyan")))
	{
		Bar(172.f, 114.f, 340.f, 9.f, Hero->Energy / Hero->MaxEnergy, bRage ? FLinearColor(0.95f, 0.45f, 0.1f) : Cyan, 12);
	}
}

void AHeroHUD::DrawObjectives(const AHeroPlayerController* PC)
{
	const float X = 30.f, Y = 190.f;
	// The full list shows for the first seconds of play and while choosing powers; otherwise one compact line,
	// so the top-left of the screen stays open.
	const AMissionDirector* Director = AMissionDirector::Get(GetWorld());
	const bool bMission = Director && Director->GetStage() != EMissionStage::Quiet;
	if (bMission && !PC->IsPowerMenuOpen()) { return; } // the mission panel takes this spot
	const bool bFull = !bEnemyActivity && (GetWorld()->GetTimeSeconds() < 12.f || PC->IsPowerMenuOpen());
	if (!bFull)
	{
		// Just the current objective, small.
		if (UTexture2D* Row = Skin(TEXT("ObjRowActive")))
		{
			Sprite(Row, X - 6.f, Y - 9.f, 350.f, 58.f);
		}
		else
		{
			Panel(X, Y, 330.f, 40.f, 0.45f);
		}
		Diamond(X + 22.f, Y + 20.f, 7.f, HudGold);
		const FString Current = !PC->HasReachedTallestTower() ? TEXT("Reach the Summit")
			: PC->GetPowersUsedCount() < 6 ? TEXT("Master Your Powers") : TEXT("Patrol the City");
		Text(Current, X + 40.f, Y + 10.f, 16.f, HudGold);
		return;
	}
	Panel(X, Y, 430.f, 200.f);
	Diamond(X + 26.f, Y + 24.f, 10.f, Cyan);
	Text(TEXT("CURRENT OBJECTIVES"), X + 46.f, Y + 12.f, 19.f, White);

	struct FRow { FString Title; FString Detail; bool bDone; };
	const float Km = PC->GetDistanceTravelled() / 100000.f;
	const FRow Rows[] = {
		{ TEXT("Reach the Summit"), TEXT("Climb or fly to the tallest tower's roof"), PC->HasReachedTallestTower() },
		{ TEXT("Master Your Powers"), FString::Printf(TEXT("Use 6 different powers (%d/6)  -  TAB to choose"), FMath::Min(6, PC->GetPowersUsedCount())), PC->GetPowersUsedCount() >= 6 },
		{ TEXT("Patrol the City"), FString::Printf(TEXT("Travel 3 km (%.1f / 3.0)"), FMath::Min(Km, 3.f)), Km >= 3.f },
	};

	bool bHighlighted = false;
	float RowY = Y + 52.f;
	for (const FRow& Row : Rows)
	{
		// Checkbox
		const FLinearColor BoxColor = Row.bDone ? Cyan : White;
		if (UTexture2D* Box = Skin(Row.bDone ? TEXT("CheckOn") : TEXT("CheckEmpty")))
		{
			SpriteAt(Box, X + 28.f, RowY + 12.f, Row.bDone ? 27.f : 23.f, Row.bDone ? 26.f : 23.f);
		}
		else
		{
			Line(X + 20.f, RowY + 4.f, X + 36.f, RowY + 4.f, BoxColor);
			Line(X + 20.f, RowY + 20.f, X + 36.f, RowY + 20.f, BoxColor);
			Line(X + 20.f, RowY + 4.f, X + 20.f, RowY + 20.f, BoxColor);
			Line(X + 36.f, RowY + 4.f, X + 36.f, RowY + 20.f, BoxColor);
			if (Row.bDone)
			{
				Line(X + 23.f, RowY + 12.f, X + 27.f, RowY + 17.f, Cyan, 2.5f);
				Line(X + 27.f, RowY + 17.f, X + 34.f, RowY + 7.f, Cyan, 2.5f);
			}
		}

		// The first unfinished objective gets the gold highlight.
		FLinearColor TitleColor = Row.bDone ? Dim : White;
		if (!Row.bDone && !bHighlighted)
		{
			TitleColor = HudGold;
			bHighlighted = true;
		}
		Text(Row.Title, X + 50.f, RowY, 19.f, TitleColor);
		Text(Row.Detail, X + 50.f, RowY + 24.f, 14.f, Dim);
		RowY += 48.f;
	}
}

void AHeroHUD::DrawCurtain(const AHeroPlayerController* PC)
{
	const float A = FMath::InterpEaseInOut(0.f, 1.f, PC->GetCurtain(), 2.f);
	const float W = Canvas->ClipX / S, Mid = W * 0.5f, Y = RefHeight * 0.46f;
	Rect(0.f, 0.f, W, RefHeight, FLinearColor(0.002f, 0.005f, 0.012f, A));
	const float Spin = GetWorld()->GetRealTimeSeconds() * 70.f;
	for (int32 i = 0; i < 3; ++i)
	{
		Arc(Mid, Y - 130.f, 62.f - i * 13.f, (i % 2 ? -Spin : Spin) + i * 50.f, 230.f - i * 45.f, WithAlpha(i == 1 ? HudGold : Cyan, A), 3.f);
	}
	Text(TEXT("H E R O V E R S E"), Mid, Y - 30.f, 64.f, WithAlpha(White, A), true);
	Rect(Mid - 260.f, Y + 74.f, 520.f, 3.f, WithAlpha(Cyan, 0.2f * A));
	Rect(Mid - 260.f, Y + 74.f, 520.f * PC->GetCurtainProgress(), 3.f, WithAlpha(Cyan, A));
	Text(TEXT("Lighting the city"), Mid, Y + 92.f, 18.f, WithAlpha(Dim, A), true);
	static const TCHAR* Tips[] = { TEXT("Press ESC for settings and keys"), TEXT("Press TAB to choose your four powers and your suit"), TEXT("Hold the right mouse button in the air to swing") };
	Text(Tips[GetWorld()->GetUniqueID() % 3u], Mid, RefHeight - 110.f, 18.f, WithAlpha(HudGold, A), true);
}

void AHeroHUD::DrawPause(const AHeroPlayerController* PC)
{
	const float ScreenW = Canvas->ClipX / S, Mid = ScreenW * 0.5f;
	Rect(0.f, 0.f, ScreenW, RefHeight, FLinearColor(0.f, 0.008f, 0.02f, 0.72f));
	const TArray<AHeroPlayerController::FPauseRow>& Rows = PC->GetPauseRows();
	const float W = 760.f, RowH = PC->IsKeyPage() ? 40.f : 46.f, H = Rows.Num() * RowH + 130.f;
	const float X = Mid - W * 0.5f, Y = (RefHeight - H) * 0.5f;
	Panel(X, Y, W, H, 0.9f);
	Text(PC->IsKeyPage() ? TEXT("Key bindings") : TEXT("PAUSED"), Mid, Y + 26.f, 32.f, HudGold, true);
	Rect(Mid - 60.f, Y + 72.f, 120.f, 2.f, HudGold);

	float MX = -1.f, MY = -1.f;
	PC->GetMousePosition(MX, MY);
	const FVector2D Mouse(MX / S, MY / S);
	const bool bMoved = !Mouse.Equals(LastMouse, 0.5f);
	LastMouse = Mouse;
	PauseHover = INDEX_NONE;
	for (int32 i = 0; i < Rows.Num(); ++i)
	{
		const float RY = Y + 92.f + i * RowH;
		if (Mouse.X > X + 30.f && Mouse.X < X + W - 30.f && Mouse.Y >= RY && Mouse.Y < RY + RowH)
		{
			PauseHover = i;
			bPauseHoverLeft = Rows[i].bChange && Mouse.X > X + W - 330.f && Mouse.X < X + W - 185.f;
			// The mouse takes the highlight only when it moves, so it does not fight the arrow keys.
			if (bMoved) { const_cast<AHeroPlayerController*>(PC)->PauseRow = i; }
		}
		const bool bOn = PC->PauseRow == i;
		if (bOn)
		{
			Rect(X + 30.f, RY + 2.f, W - 60.f, RowH - 4.f, WithAlpha(Cyan, 0.16f));
			Rect(X + 30.f, RY + 2.f, 4.f, RowH - 4.f, Cyan);
		}
		const float TY = RY + (RowH - 27.f) * 0.5f;
		Text(Rows[i].Label, X + 56.f, TY, 20.f, bOn ? White : Dim);
		if (!Rows[i].Value.IsEmpty())
		{
			const float VX = X + W - 190.f;
			Text(Rows[i].Value, VX, TY, 20.f, bOn ? Cyan : White, true);
			if (Rows[i].bChange)
			{
				Text(TEXT("<"), VX - 120.f, TY, 20.f, bOn ? Cyan : Dim, true);
				Text(TEXT(">"), VX + 120.f, TY, 20.f, bOn ? Cyan : Dim, true);
			}
		}
	}
}

bool AHeroHUD::GetGoal(const AHeroPlayerController* PC, FVector& Out) const
{
	const AMissionDirector* Director = AMissionDirector::Get(GetWorld());
	return (Director && Director->GetWaypoint(Out)) || (!PC->HasReachedTallestTower() && PC->GetTowerWaypoint(Out));
}

void AHeroHUD::DrawMission()
{
	const AMissionDirector* Director = AMissionDirector::Get(GetWorld());
	const AHeroPlayerController* PC = Cast<AHeroPlayerController>(GetOwningPlayerController());
	if (!Director || !PC || PC->IsPowerMenuOpen())
	{
		return;
	}
	const float Mid = Canvas->ClipX / S * 0.5f;
	const float Since = GetWorld()->GetTimeSeconds() - Director->ResultTime;
	if (Since < 4.5f)
	{
		// The verdict slides in across the middle of the screen, then fades.
		const float In = FMath::InterpEaseOut(0.f, 1.f, FMath::Clamp(Since / 0.35f, 0.f, 1.f), 3.f), Out = 1.f - FMath::Clamp((Since - 3.7f) / 0.8f, 0.f, 1.f);
		const FLinearColor Color = Director->bWon ? HudGold : HealthRed;
		Rect(Mid - 420.f * In, 250.f, 840.f * In, 70.f, FLinearColor(0.f, 0.012f, 0.03f, 0.72f * Out));
		Rect(Mid - 420.f * In, 250.f, 840.f * In, 2.f, WithAlpha(Color, Out));
		Rect(Mid - 420.f * In, 318.f, 840.f * In, 2.f, WithAlpha(Color, Out));
		Text(Director->Result, Mid, 266.f, 32.f, WithAlpha(Color, In * Out), true);
	}
	if (Director->GetStage() == EMissionStage::Quiet)
	{
		return;
	}

	const bool bActive = Director->GetStage() == EMissionStage::Active;
	const float X = 30.f, Y = 190.f;
	Panel(X, Y, 400.f, bActive ? 104.f : 78.f, 0.6f);
	Diamond(X + 26.f, Y + 26.f, 9.f, HudGold);
	Text(Director->Title(), X + 46.f, Y + 13.f, 19.f, HudGold);
	Text(Director->Detail(), X + 46.f, Y + 42.f, 14.f, White);
	if (bActive)
	{
		Bar(X + 46.f, Y + 74.f, 326.f, 7.f, Director->Progress(), Cyan, 20);
		if (Director->TimeLeft() >= 0.f)
		{
			const int32 Left = FMath::CeilToInt(Director->TimeLeft());
			const FString Time = FString::Printf(TEXT("%d:%02d"), Left / 60, Left % 60);
			Text(Time, X + 376.f - TextWidth(Time, 19.f), Y + 13.f, 19.f, Left <= 20 ? HealthRed : White);
		}
	}

	if (const AEnemyCharacter* Boss = Director->GetBoss(); Boss && !Boss->IsDead())
	{
		const float W = 760.f, BarY = 158.f;
		Text(TEXT("APEX COLOSSUS"), Mid, BarY - 28.f, 20.f, White, true);
		Rect(Mid - W * 0.5f - 3.f, BarY - 3.f, W + 6.f, 16.f, FLinearColor(0.f, 0.f, 0.f, 0.6f));
		Rect(Mid - W * 0.5f, BarY, W * Boss->Health / Boss->MaxHealth, 10.f, HealthRed);
		Rect(Mid - 1.f, BarY - 5.f, 2.f, 20.f, White); // it turns savage at half health
	}
}

void AHeroHUD::DrawLocationBanner(const AHeroCharacter* Hero)
{
	const float CX = Canvas->ClipX / S * 0.5f;
	const FString District = GetCity()->GetDistrictName(Hero->GetActorLocation());

	// Slanted banner: a parallelogram with a bright edge.
	const float W = 360.f, H = 34.f, Y = 26.f;
	// Red "enemy activity" while any robot is hunting you, otherwise free roam.
	const FLinearColor BannerFill = bEnemyActivity ? FLinearColor(0.45f, 0.03f, 0.03f, 0.8f) : FLinearColor(0.03f, 0.25f, 0.35f, 0.75f);
	if (UTexture2D* Banner = Skin(TEXT("Banner")))
	{
		Slice9(Banner, CX - W * 0.5f - 24.f, Y - 8.f, W + 48.f, H + 16.f, 24.f, 70.f, bEnemyActivity ? FLinearColor(1.f, 0.45f, 0.4f) : FLinearColor::White);
	}
	else
	{
		Polygon({ FVector2D(CX - W * 0.5f, Y), FVector2D(CX + W * 0.5f + 14.f, Y), FVector2D(CX + W * 0.5f, Y + H), FVector2D(CX - W * 0.5f - 14.f, Y + H) }, BannerFill);
		Line(CX - W * 0.5f - 14.f, Y + H, CX + W * 0.5f, Y + H, bEnemyActivity ? HealthRed : Cyan, 2.f);
	}
	Text(bEnemyActivity ? TEXT("/!\\  ENEMY ACTIVITY") : TEXT("FREE ROAM"), CX, Y + 5.f, 21.f, White, true);

	if (UTexture2D* Tag = Skin(TEXT("Tag")))
	{
		Slice9(Tag, CX - 160.f, Y + H + 10.f, 320.f, 42.f, 20.f, 50.f);
		if (UTexture2D* Pin = Skin(TEXT("Pin")))
		{
			SpriteAt(Pin, CX - TextWidth(District, 17.f) * 0.5f - 22.f, Y + H + 31.f, 18.f, 21.f);
		}
		Text(District, CX, Y + H + 20.f, 17.f, White, true);
	}
	else
	{
		Rect(CX - 170.f, Y + H + 6.f, 340.f, 28.f, WithAlpha(PanelColor, 0.6f));
		Text(FString::Printf(TEXT("@  %s"), *District), CX, Y + H + 10.f, 16.f, White, true);
	}
}

void AHeroHUD::DrawMinimap(const AHeroPlayerController* PC, const AHeroCharacter* Hero)
{
	const float R = 125.f;
	const float CX = Canvas->ClipX / S - R - 30.f;
	const float CY = R + 30.f;
	const float Range = 12000.f; // world cm from center to the rim
	const float K = R / Range;

	const FVector Center = Hero->GetActorLocation();
	const float CamYaw = PC->GetControlRotation().Yaw;
	const FVector Fwd = FRotator(0.f, CamYaw, 0.f).Vector();
	const FVector Right = FRotator(0.f, CamYaw + 90.f, 0.f).Vector();

	// World -> minimap, with camera-forward pointing up.
	auto ToMap = [&](const FVector& World)
	{
		const FVector D = World - Center;
		return FVector2D(CX + FVector::DotProduct(D, Right) * K, CY - FVector::DotProduct(D, Fwd) * K);
	};
	auto ClampToRim = [&](FVector2D P, float Rim)
	{
		const FVector2D D = P - FVector2D(CX, CY);
		const float Len = D.Size();
		return Len > Rim ? FVector2D(CX, CY) + D / Len * Rim : P;
	};

	// Background disc
	TArray<FVector2D> Disc;
	for (int32 i = 0; i < 48; ++i)
	{
		const float A = 2.f * PI * i / 48.f;
		Disc.Add(FVector2D(CX + FMath::Cos(A) * R, CY + FMath::Sin(A) * R));
	}
	Polygon(Disc, FLinearColor(0.02f, 0.1f, 0.15f, 0.8f));

	// Buildings as rotated footprints, squashed onto the rim at the edge.
	if (UCityInfo* City = GetCity())
	{
		for (const FBox& Box : City->GetBuildings())
		{
			if (FVector::Dist2D(Box.GetCenter(), Center) > Range * 1.3f)
			{
				continue;
			}
			const FVector2D Corners[] = {
				ToMap(FVector(Box.Min.X, Box.Min.Y, 0.f)), ToMap(FVector(Box.Max.X, Box.Min.Y, 0.f)),
				ToMap(FVector(Box.Max.X, Box.Max.Y, 0.f)), ToMap(FVector(Box.Min.X, Box.Max.Y, 0.f)),
			};
			bool bAnyInside = false;
			TArray<FVector2D> Clipped;
			for (const FVector2D& C : Corners)
			{
				bAnyInside |= FVector2D::Distance(C, FVector2D(CX, CY)) < R;
				Clipped.Add(ClampToRim(C, R - 2.f));
			}
			if (bAnyInside)
			{
				// Taller buildings read brighter.
				const float Height01 = FMath::Clamp(Box.Max.Z / 20000.f, 0.f, 1.f);
				Polygon(Clipped, FLinearColor(0.2f, 0.4f + 0.2f * Height01, 0.5f + 0.25f * Height01, 0.85f));
			}
		}
	}

	// Rim and north marker (+X is north).
	if (UTexture2D* Rim = Skin(TEXT("Minimap")))
	{
		// The ring art is a frame only; its inner edge sits at about 86% of its size.
		const float Outer = R / 0.86f;
		Sprite(Rim, CX - Outer, CY - Outer * 1.03f, Outer * 2.f, Outer * 2.05f);
	}
	else
	{
		Arc(CX, CY, R, 0.f, 360.f, Cyan, 2.5f, 64);
		Arc(CX, CY, R + 6.f, 0.f, 360.f, CyanDim, 1.f, 64);
	}
	const FVector2D North = ClampToRim(ToMap(Center + FVector(1.f, 0.f, 0.f) * Range * 2.f), R + 16.f);
	Text(TEXT("N"), North.X, North.Y - 10.f, 17.f, White, true);

	// Waypoint
	FVector Roof;
	if (GetGoal(PC, Roof))
	{
		const FVector2D P = ClampToRim(ToMap(Roof), R - 8.f);
		if (UTexture2D* Marker = Skin(TEXT("Waypoint")))
		{
			SpriteAt(Marker, P.X, P.Y, 24.f, 24.f);
		}
		else
		{
			Diamond(P.X, P.Y, 9.f, HudGold);
		}
	}

	// Enemies: red dots, brighter when they're hunting you.
	for (TActorIterator<AEnemyCharacter> It(GetWorld()); It; ++It)
	{
		if (It->IsDead() || FVector::Dist2D(It->GetActorLocation(), Center) > Range)
		{
			continue;
		}
		const FVector2D P = ToMap(It->GetActorLocation());
		const float DotSize = It->GetKind() == EEnemyKind::Boss ? 11.f : It->GetKind() == EEnemyKind::Heavy ? 6.f : 4.5f;
		if (UTexture2D* Dot = Skin(TEXT("EnemyDot")))
		{
			SpriteAt(Dot, P.X, P.Y, DotSize * 3.6f, DotSize * 3.4f, 0.f, FLinearColor(1.f, 1.f, 1.f, It->IsAggro() ? 1.f : 0.55f));
		}
		else
		{
			Diamond(P.X, P.Y, DotSize, WithAlpha(HealthRed, It->IsAggro() ? 1.f : 0.55f));
		}
	}

	// Player arrow, turned by the hero's facing relative to the camera.
	const float Rel = FMath::DegreesToRadians(Hero->GetActorRotation().Yaw - CamYaw);
	auto Rot = [&](float X, float Y) { return FVector2D(CX + X * FMath::Cos(Rel) - Y * FMath::Sin(Rel), CY + X * FMath::Sin(Rel) + Y * FMath::Cos(Rel)); };
	if (UTexture2D* Arrow = Skin(TEXT("PlayerArrow")))
	{
		SpriteAt(Arrow, CX, CY, 30.f, 30.f, Hero->GetActorRotation().Yaw - CamYaw);
	}
	else
	{
		Polygon({ Rot(0.f, -14.f), Rot(10.f, 10.f), Rot(0.f, 5.f), Rot(-10.f, 10.f) }, Cyan);
	}
}

void AHeroHUD::DrawReticle()
{
	const float CX = Canvas->ClipX / S * 0.5f;
	const float CY = RefHeight * 0.5f;
	if (UTexture2D* Cross = Skin(TEXT("Crosshair")))
	{
		SpriteAt(Cross, CX, CY, 58.f, 49.f);
	}
	else
	{
		for (float Start : { -70.f, 20.f, 110.f, 200.f })
		{
			Arc(CX, CY, 24.f, Start, 40.f, WithAlpha(White, 0.85f), 2.f, 8);
		}
		Rect(CX - 1.5f, CY - 1.5f, 3.f, 3.f, White);
	}

	// Hit marker: a quick X when a hit lands.
	if (const UCombatFeed* Feed = GetWorld()->GetSubsystem<UCombatFeed>())
	{
		const float Since = GetWorld()->GetTimeSeconds() - Feed->LastComboTime;
		if (Since < 0.18f)
		{
			const FLinearColor Mark = WithAlpha(White, 1.f - Since / 0.18f);
			if (UTexture2D* Hit = Skin(TEXT("HitMarker")))
			{
				// Pops outward as it fades.
				const float Grow = 44.f + 30.f * (Since / 0.18f);
				SpriteAt(Hit, CX, CY, Grow, Grow * 0.92f, 0.f, Mark);
			}
			else
			for (const FVector2D D : { FVector2D(1, 1), FVector2D(-1, 1), FVector2D(1, -1), FVector2D(-1, -1) })
			{
				Line(CX + D.X * 8.f, CY + D.Y * 8.f, CX + D.X * 16.f, CY + D.Y * 16.f, Mark, 2.5f);
			}
		}
	}
}

void AHeroHUD::DrawWaypoint(const AHeroPlayerController* PC, const AHeroCharacter* Hero)
{
	FVector Roof;
	if (!PC->PlayerCameraManager || !GetGoal(PC, Roof))
	{
		return;
	}
	const FVector Target = Roof + FVector(0.f, 0.f, 150.f);
	const FVector CamLoc = PC->PlayerCameraManager->GetCameraLocation();
	const FRotator CamRot = PC->PlayerCameraManager->GetCameraRotation();
	const FVector Local = CamRot.UnrotateVector(Target - CamLoc);

	const float RefW = Canvas->ClipX / S;
	const float Margin = 60.f;
	FVector2D P = FVector2D::ZeroVector;
	bool bOnScreen = false;
	if (Local.X > 10.f)
	{
		const FVector Screen = Canvas->Project(Target);
		P = FVector2D(Screen.X, Screen.Y) / S;
		bOnScreen = P.X > Margin && P.X < RefW - Margin && P.Y > Margin && P.Y < RefHeight - Margin;
	}
	if (!bOnScreen)
	{
		// Off screen or behind: pin to the screen edge in the target's direction.
		FVector2D Dir(Local.Y, -Local.Z);
		if (Dir.IsNearlyZero())
		{
			Dir = FVector2D(0.f, -1.f);
		}
		Dir.Normalize();
		const FVector2D Half(RefW * 0.5f - Margin, RefHeight * 0.5f - Margin);
		const float T = FMath::Min(Half.X / FMath::Max(FMath::Abs(Dir.X), 0.001f), Half.Y / FMath::Max(FMath::Abs(Dir.Y), 0.001f));
		P = FVector2D(RefW * 0.5f, RefHeight * 0.5f) + Dir * T;
	}

	// Keep clear of the panels along the top: slide down to just below whichever one it would cover.
	if (FMath::Abs(P.X - RefW * 0.5f) < 240.f) { P.Y = FMath::Max(P.Y, 150.f); }
	else if (P.X < 580.f) { P.Y = FMath::Max(P.Y, 165.f); }
	else if (P.X > RefW - 320.f) { P.Y = FMath::Max(P.Y, 335.f); }

	if (UTexture2D* Marker = Skin(TEXT("Waypoint")))
	{
		SpriteAt(Marker, P.X, P.Y, 48.f, 48.f);
	}
	else
	{
		Diamond(P.X, P.Y, 18.f, HudGold);
		Text(TEXT("!"), P.X, P.Y - 12.f, 20.f, FLinearColor(0.05f, 0.05f, 0.05f), true);
	}
	const int32 Meters = FMath::RoundToInt(FVector::Dist(Hero->GetActorLocation(), Roof) / 100.f);
	Text(FString::Printf(TEXT("%d m"), Meters), P.X, P.Y + 22.f, 17.f, White, true);
}

void AHeroHUD::DrawAbilityBar(const AHeroCharacter* Hero)
{
	const AHeroPlayerController* KeySource = Cast<AHeroPlayerController>(GetOwningPlayerController());
	const FString Keys[] = { KeySource->SlotKey(0), KeySource->SlotKey(1), KeySource->SlotKey(2), KeySource->SlotKey(3) };
	const float CX = Canvas->ClipX / S * 0.5f;
	const float CY = RefHeight - 118.f;
	const float R = 44.f;

	for (int32 Slot = 0; Slot < 4; ++Slot)
	{
		const float X = CX + (Slot - 1.5f) * 118.f;
		const int32 Index = Hero->GetLoadoutAbility(Slot);
		const bool bHas = Index != INDEX_NONE;

		if (!bHas)
		{
			if (UTexture2D* Button = Skin(TEXT("BtnDisabled")))
			{
				Sprite(Button, X - R * 1.3f, CY - R * 1.15f, R * 2.6f, R * 2.3f, FLinearColor(1.f, 1.f, 1.f, 0.6f));
			}
			else
			{
				Hexagon(X, CY, R, WithAlpha(PanelColor, 0.45f), CyanDim, 1.5f);
			}
			Text(TEXT("-"), X, CY - 14.f, 24.f, Dim, true);
		}
		else
		{
			const FHeroAbility& Ability = Hero->Abilities[Index];
			const float Remaining = Hero->GetAbilityCooldownRemaining(Index);
			const bool bAffordable = Hero->CanAffordAbility(Index);
			const bool bReady = Remaining <= 0.f && bAffordable;

			const TCHAR* Plate = Ability.bUltimate && bReady ? TEXT("BtnUltimate") : bReady ? TEXT("BtnReady") : TEXT("BtnDisabled");
			if (UTexture2D* Button = Skin(Plate))
			{
				Sprite(Button, X - R * 1.3f, CY - R * 1.15f, R * 2.6f, R * 2.3f);
			}
			else
			{
				Hexagon(X, CY, R, WithAlpha(PanelColor, 0.7f), bReady ? Cyan : WithAlpha(Cyan, 0.4f), 2.f);
			}
			if (Ability.Icon)
			{
				const float IconSize = R * 1.25f;
				const FLinearColor Tint = bReady ? FLinearColor::White : (bAffordable ? FLinearColor(0.45f, 0.5f, 0.55f) : FLinearColor(0.8f, 0.25f, 0.25f));
				DrawTexture(Ability.Icon, (X - IconSize * 0.5f) * S, (CY - IconSize * 0.62f) * S, IconSize * S, IconSize * S, 0.f, 0.f, 1.f, 1.f, Tint);
			}
			else
			{
				PowerGlyph(Ability.Glyph,X,CY-6.f,R*.6f,bReady ? White : Dim);
			}
			const bool bUltimate = Ability.bUltimate;
			Text(Ability.Name.ToString().ToUpper(), X, CY + (Ability.Icon ? 18.f : 12.f), 12.f, bAffordable ? Dim : (bUltimate ? Dim : HealthRed), true);
			if (bUltimate)
			{
				// The ultimate fills with charge instead of cooling down.
				const float Charge = Hero->UltimateCharge / 100.f;
				Arc(X, CY, R + 7.f, -90.f, 360.f * Charge, bAffordable ? HudGold : WithAlpha(HudGold, 0.6f), bAffordable ? 4.f : 3.f, 40);
				Text(bAffordable ? TEXT("READY") : FString::Printf(TEXT("%d%%"), FMath::RoundToInt(Charge * 100.f)), X, CY - R - 28.f, 14.f, HudGold, true);
			}

			// Cooldown sweep around the button, plus the seconds left.
			if (bUltimate)
			{
			}
			else if (Remaining > 0.f)
			{
				const float Done = 1.f - Remaining / FMath::Max(Ability.Cooldown, 0.01f);
				Arc(X, CY, R + 7.f, -90.f, 360.f * Done, Cyan, 3.f, 40);
				Text(FString::Printf(TEXT("%.1f"), Remaining), X, CY - R - 28.f, 15.f, Cyan, true);
			}
			else
			{
				Arc(X, CY, R + 7.f, -90.f, 360.f, WithAlpha(Cyan, bAffordable ? 0.6f : 0.15f), 2.f, 40);
			}
		}

		// Key cap under the button.
		if (UTexture2D* Cap = Skin(TEXT("KeyCap")))
		{
			Sprite(Cap, X - 21.f, CY + R + 9.f, 42.f, 38.f);
		}
		else
		{
			Rect(X - 15.f, CY + R + 14.f, 30.f, 26.f, WithAlpha(PanelColor, 0.8f));
			Line(X - 15.f, CY + R + 40.f, X + 15.f, CY + R + 40.f, Cyan, 1.5f);
		}
		Text(Keys[Slot], X, CY + R + 16.f, 17.f, White, true);
	}

	// Controls reminder: shown when play starts, then fades away (the power menu lists every power anyway).
	const float HintAlpha = FMath::Clamp((22.f - GetWorld()->GetTimeSeconds()) / 4.f, 0.f, 1.f);
	if (HintAlpha > 0.f)
	{
		Text(TEXT("LMB Attack   RMB Move power   Q/E/R/T Powers   TAB Powers and suits   B Suit   V Change back   C View   L Language   N Time of day   CTRL Dodge   X Dive   MMB Web zip"),
			CX, RefHeight - 24.f, 13.f, WithAlpha(Dim, 0.85f * HintAlpha), true);
	}
}

void AHeroHUD::DrawFormPanel(const AHeroPlayerController* PC, const AHeroCharacter* Hero)
{
	static const TCHAR* FormNames[] = { TEXT("HUMAN"), TEXT("MECH"), TEXT("TITAN") };
	const int32 Count = FMath::Min(PC->Roster.Num(), (int32)UE_ARRAY_COUNT(FormNames));
	const float Tile = 76.f, Gap = 18.f;
	const float W = Count * Tile + (Count - 1) * Gap + 36.f;
	const float H = 176.f;
	const float X0 = Canvas->ClipX / S - W - 30.f;
	const float Y0 = RefHeight - H - 30.f;
	const bool bTransformed = PC->GetCurrentHeroIndex() != AHeroPlayerController::FormBase;

	Panel(X0, Y0, W, H, 0.55f);
	Text(TEXT("FORM"), X0 + 18.f, Y0 + 10.f, 17.f, White);
	Rect(X0 + W - 92.f, Y0 + 9.f, 24.f, 22.f, WithAlpha(PanelColor, 0.9f));
	Line(X0 + W - 92.f, Y0 + 31.f, X0 + W - 68.f, Y0 + 31.f, Cyan, 1.5f);
	Text(TEXT("L"), X0 + W - 80.f, Y0 + 10.f, 14.f, White, true);
	Text(HeroLocale::IsChinese() ? TEXT("EN") : TEXT("\u4e2d\u6587"), X0 + W - 60.f, Y0 + 11.f, 13.f, Dim);

	for (int32 i = 0; i < Count; ++i)
	{
		const AHeroCharacter* CDO = PC->Roster[i] ? PC->Roster[i]->GetDefaultObject<AHeroCharacter>() : nullptr;
		if (!CDO)
		{
			continue;
		}
		const bool bActive = i == PC->GetCurrentHeroIndex();
		const float TX = X0 + 18.f + i * (Tile + Gap);
		const float TY = Y0 + 40.f;
		Emblem(CDO, CDO->Portrait, TX + Tile * 0.5f, TY + Tile * 0.5f, Tile * 0.5f, bActive);
		if (!bActive)
		{
			Hexagon(TX + Tile * 0.5f, TY + Tile * 0.5f, Tile * 0.5f, FLinearColor(0.f, 0.f, 0.f, 0.45f), CyanDim, 1.f);
		}
		Text(FormNames[i], TX + Tile * 0.5f, TY + Tile + 4.f, 12.f, bActive ? CDO->HeroColor : Dim, true);
	}

	// Key hints along the bottom edge.
	const float KY = Y0 + H - 34.f;
	Rect(X0 + 18.f, KY, 44.f, 24.f, WithAlpha(PanelColor, 0.9f));
	Line(X0 + 18.f, KY + 24.f, X0 + 62.f, KY + 24.f, Cyan, 1.5f);
	Text(TEXT("TAB"), X0 + 40.f, KY + 2.f, 14.f, White, true);
	Text(TEXT("Powers"), X0 + 70.f, KY + 3.f, 13.f, Dim);
	if (bTransformed)
	{
		Rect(X0 + W - 124.f, KY, 28.f, 24.f, WithAlpha(PanelColor, 0.9f));
		Line(X0 + W - 124.f, KY + 24.f, X0 + W - 96.f, KY + 24.f, HudGold, 1.5f);
		const bool bMech = PC->GetCurrentHeroIndex() == AHeroPlayerController::FormMech;
		Text(bMech ? TEXT("F") : TEXT("V"), X0 + W - 110.f, KY + 2.f, 14.f, White, true);
		Text(bMech ? TEXT("Exit") : TEXT("Change back"), X0 + W - 90.f, KY + 3.f, 13.f, HudGold);
	}
}

void AHeroHUD::DrawCockpit()
{
	const float W = Canvas->ClipX / S, H = RefHeight;
	// Horizon ticks either side of the reticle.
	for (const float Side : { -1.f, 1.f })
	{
		Line(W * 0.5f + Side * 150.f, H * 0.5f, W * 0.5f + Side * 330.f, H * 0.5f, CyanDim, 1.5f);
		Line(W * 0.5f + Side * 330.f, H * 0.5f - 10.f, W * 0.5f + Side * 330.f, H * 0.5f + 10.f, CyanDim, 1.5f);
	}
	Text(TEXT("COCKPIT VIEW"), W * 0.5f, 226.f, 15.f, WithAlpha(Cyan, 0.8f), true);
}

void AHeroHUD::DrawTimeStop()
{
	const UTimeStop* Stop = GetWorld()->GetSubsystem<UTimeStop>();
	if (!Stop || !Stop->IsActive())
	{
		return;
	}
	const float CX = Canvas->ClipX / S * 0.5f;
	const FLinearColor Ice(0.75f, 0.88f, 1.f);
	Text(TEXT("TIME STOPPED"), CX, 150.f, 26.f, Ice, true);
	Bar(CX - 150.f, 190.f, 300.f, 6.f, Stop->GetRemaining() / 5.f, Ice);
}

void AHeroHUD::PowerGlyph(const FString& Key,float X,float Y,float R,FLinearColor Tint)
{
	auto Stroke=[&](float A,float B,float C,float D,float Thickness=.09f)
	{
		Line(X+A*R,Y+B*R,X+C*R,Y+D*R,Tint,FMath::Max(1.2f,Thickness*R));
	};
	if(Key==TEXT("TK"))
	{
		Diamond(X,Y-R*.32f,R*.4f,Tint);
		for (float Sgn:{-1.f,1.f})
		{
			Stroke(0,.49f,.64f*Sgn,.18f);
			Stroke(.64f*Sgn,.18f,.88f*Sgn,-.44f);
			Stroke(.18f*Sgn,.76f,.72f*Sgn,.5f,.062f);
		}
	}
	else if(Key==TEXT("FLY"))
	{
		for(float Sgn:{-1.f,1.f})
		{
			Polygon({FVector2D(X,Y-R*.88f),FVector2D(X+R*.65f*Sgn,Y+R*.4f),
				FVector2D(X,Y)},Tint);
			Stroke(.8f*Sgn,.04f,.49f*Sgn,-.49f,.072f);
			Stroke(.17f*Sgn,.39f,.17f*Sgn,.77f);
		}
	}
	else if(Key==TEXT("WELL"))
	{
		for(int32 J=0;J<3;++J)
		{
			auto Arm=[&](float U)
			{
				const float A=U*2.85f+J*2.094395f;
				return FVector2D(FMath::Cos(A),FMath::Sin(A))*(.14f+U*.75f);
			};
			for(int32 I=0;I<16;++I)
			{
				const auto A=Arm(I/16.f), B=Arm((I+1)/16.f);
				Stroke(A.X,A.Y,B.X,B.Y,.125f-I*.005f);
			}
		}
	}
	else { Text(Key,X,Y-.46f*R,R,Tint,true); }
}

void AHeroHUD::PowerIcon(const FHeroAbility& Ability, float CX, float CY, float R, const FLinearColor& Border, const FLinearColor& Tint)
{
	if (UTexture2D* Button = Skin(TEXT("BtnReady")))
	{
		Sprite(Button, CX - R * 1.3f, CY - R * 1.15f, R * 2.6f, R * 2.3f, FLinearColor(1.f, 1.f, 1.f, Border.A < 0.5f ? 0.6f : 1.f));
	}
	else
	{
		Hexagon(CX, CY, R, WithAlpha(PanelColor, 0.7f), Border, 2.f);
	}
	if (Ability.Icon)
	{
		const float IconSize = R * 1.3f;
		DrawTexture(Ability.Icon, (CX - IconSize * 0.5f) * S, (CY - IconSize * 0.5f) * S, IconSize * S, IconSize * S, 0.f, 0.f, 1.f, 1.f, Tint);
	}
	else
	{
		PowerGlyph(Ability.Glyph,CX,CY,R*.62f,Tint);
	}
}

float AHeroHUD::WrappedText(const FString& InStr, float X, float Y, float Size, float MaxWidth, const FLinearColor& Color)
{
	const FString Str = HeroLocale::Tr(InStr);
	if (HeroLocale::IsChinese())
	{
		// Chinese has no spaces to break on: fill each line character by character.
		float Used = 0.f;
		FString LineStr;
		for (int32 i = 0; i <= Str.Len(); ++i)
		{
			// A line never starts with punctuation: let it hang past the edge instead.
			const bool bHang = i < Str.Len() && FString(TEXT("，。；、：！？）.,")).Contains(FString::Chr(Str[i]));
			if (i == Str.Len() || (!bHang && TextWidth(LineStr + Str[i], Size) > MaxWidth))
			{
				Text(LineStr, X, Y + Used, Size, Color);
				Used += Size * 1.45f;
				LineStr.Reset();
			}
			if (i < Str.Len())
			{
				LineStr.AppendChar(Str[i]);
			}
		}
		return Used;
	}
	TArray<FString> Words;
	Str.ParseIntoArray(Words, TEXT(" "));
	FString LineStr;
	float Used = 0.f;
	for (int32 i = 0; i <= Words.Num(); ++i)
	{
		const FString Candidate = i < Words.Num() ? (LineStr.IsEmpty() ? Words[i] : LineStr + TEXT(" ") + Words[i]) : FString();
		if (i == Words.Num() || (TextWidth(Candidate, Size) > MaxWidth && !LineStr.IsEmpty()))
		{
			Text(LineStr, X, Y + Used, Size, Color);
			Used += Size * 1.35f;
			LineStr = i < Words.Num() ? Words[i] : FString();
		}
		else
		{
			LineStr = Candidate;
		}
	}
	return Used;
}

void AHeroHUD::DrawPowerMenu(const AHeroPlayerController* PC, const AHeroCharacter* Hero)
{
	const AHeroPlayerController* KeySource = Cast<AHeroPlayerController>(GetOwningPlayerController());
	const FString Keys[] = { KeySource->SlotKey(0), KeySource->SlotKey(1), KeySource->SlotKey(2), KeySource->SlotKey(3) };
	const AHeroCharacter* Base = PC->GetBaseHeroDefaults();
	if (!Base)
	{
		return;
	}
	// Cooldowns come from the live hero when it is the base form; otherwise the defaults are enough to list powers.
	const AHeroCharacter* Source = Hero && PC->GetCurrentHeroIndex() == AHeroPlayerController::FormBase ? Hero : Base;
	const TArray<int32>& Loadout = PC->GetLoadout();
	const float ScreenW = Canvas->ClipX / S;

	float MouseX = -1.f, MouseY = -1.f;
	PC->GetMousePosition(MouseX, MouseY);
	MouseX /= S;
	MouseY /= S;
	auto Inside = [MouseX, MouseY](float X, float Y, float W, float H)
	{
		return MouseX >= X && MouseX <= X + W && MouseY >= Y && MouseY <= Y + H;
	};
	auto Frame = [this](float X, float Y, float W, float H, const FLinearColor& Color, float Thickness)
	{
		Line(X, Y, X + W, Y, Color, Thickness);
		Line(X, Y + H, X + W, Y + H, Color, Thickness);
		Line(X, Y, X, Y + H, Color, Thickness);
		Line(X + W, Y, X + W, Y + H, Color, Thickness);
	};
	auto CategoryColor = [](const FString& Category)
	{
		return Category == TEXT("WEB") ? FLinearColor(1.f, 0.4f, 0.4f) : Category == TEXT("TIME") ? FLinearColor(0.72f, 0.55f, 1.f)
			: Category == TEXT("FORM") ? HudGold : Category == TEXT("ELEMENT") ? FLinearColor(0.45f, 0.75f, 1.f) : Cyan;
	};

	Rect(0.f, 0.f, ScreenW, RefHeight, FLinearColor(0.f, 0.01f, 0.03f, 0.8f));

	const int32 Columns = 5;
	const float CardW = 352.f, CardH = 134.f, Gap = 12.f;
	const float GridW = Columns * CardW + (Columns - 1) * Gap;
	const float X0 = (ScreenW - GridW) * 0.5f;
	const float Y0 = 134.f;

	Text(TEXT("POWERS"), X0, 36.f, 40.f, White);
	Text(TEXT("Click a power, then click the key to put it on  -  or point at a power and press Q / E / R / T.     TAB closes."),
		X0, 94.f, 16.f, Dim);

	const int32 Selected = PC->GetMenuSelection();
	MenuHoverCard = INDEX_NONE;
	MenuHoverSlot = INDEX_NONE;
	MenuHoverSuit = INDEX_NONE;

	for (int32 i = 0; i < Source->Abilities.Num(); ++i)
	{
		const FHeroAbility& Ability = Source->Abilities[i];
		const float X = X0 + (i % Columns) * (CardW + Gap);
		const float Y = Y0 + (i / Columns) * (CardH + Gap);
		const bool bHover = Inside(X, Y, CardW, CardH);
		const bool bSelected = i == Selected;
		const int32 OnKey = Loadout.IndexOfByKey(i);
		if (bHover)
		{
			MenuHoverCard = i;
		}

		const FLinearColor Accent = CategoryColor(Ability.Category);
		if (UTexture2D* CardArt = Skin(bSelected ? TEXT("CardSelected") : bHover ? TEXT("CardHover") : TEXT("Card")))
		{
			Slice9(CardArt, X, Y, CardW, CardH, 40.f, 70.f);
			Rect(X + 10.f, Y + 26.f, 3.f, CardH - 52.f, Accent);
		}
		else
		{
			Rect(X, Y, CardW, CardH, WithAlpha(bSelected ? FLinearColor(0.06f, 0.14f, 0.2f) : PanelColor, bHover || bSelected ? 0.95f : 0.8f));
			Rect(X, Y, 5.f, CardH, Accent);
			Frame(X, Y, CardW, CardH, bSelected ? HudGold : bHover ? White : CyanDim, bSelected ? 3.f : bHover ? 2.f : 1.f);
		}

		PowerIcon(Ability, X + 54.f, Y + 58.f, 36.f, OnKey != INDEX_NONE ? Cyan : CyanDim, White);
		Text(Ability.Category, X + 54.f, Y + 104.f, 12.f, Accent, true);

		Text(Ability.Name.ToString().ToUpper(), X + 104.f, Y + 17.f, 19.f, White);
		WrappedText(Ability.Description, X + 104.f, Y + 42.f, 13.f, CardW - 122.f, Dim);
		const FString Cost = Ability.bUltimate ? FString(TEXT("ULTIMATE  -  charged by dealing damage"))
			: Ability.EnergyCost > 0.f ? FString::Printf(TEXT("%.0fs cooldown   %.0f energy"), Ability.Cooldown, Ability.EnergyCost)
			: Ability.Cooldown<1.f ? FString::Printf(TEXT("%.1fs cooldown"), Ability.Cooldown) : FString::Printf(TEXT("%.0fs cooldown"),Ability.Cooldown);
		Text(Cost, X + 104.f, Y + CardH - 28.f, 13.f, Ability.bUltimate ? HudGold : WithAlpha(Cyan, 0.9f));

		if (OnKey != INDEX_NONE)
		{
			// Key badge in the corner of powers that are on the bar.
			Rect(X + CardW - 42.f, Y + 10.f, 30.f, 28.f, Cyan);
			Text(Keys[OnKey], X + CardW - 27.f, Y + 12.f, 18.f, FLinearColor(0.f, 0.05f, 0.1f), true);
		}
	}

	// The four key slots.
	const float SlotW = 300.f, SlotH = 86.f, SlotGap = 24.f;
	const int32 Rows = (Source->Abilities.Num() + Columns - 1) / Columns;
	const float SlotsY = Y0 + Rows * (CardH + Gap) + 30.f;
	const float SlotsX = (ScreenW - (4 * SlotW + 3 * SlotGap)) * 0.5f;
	Text(Selected != INDEX_NONE ? HeroLocale::Tr(Source->Abilities[Selected].Name.ToString()).ToUpper() + TEXT("  -  ") + HeroLocale::Tr(TEXT("ON WHICH KEY?")) : FString(TEXT("YOUR KEYS")),
		SlotsX, SlotsY - 28.f, 18.f, Selected != INDEX_NONE ? HudGold : White);
	for (int32 Slot = 0; Slot < 4; ++Slot)
	{
		const float X = SlotsX + Slot * (SlotW + SlotGap);
		const bool bHover = Inside(X, SlotsY, SlotW, SlotH);
		if (bHover)
		{
			MenuHoverSlot = Slot;
		}
		const bool bTarget = Selected != INDEX_NONE;
		if (UTexture2D* SlotArt = Skin(bTarget ? (bHover ? TEXT("CardHover") : TEXT("CardSelected")) : TEXT("Card")))
		{
			Slice9(SlotArt, X, SlotsY, SlotW, SlotH, 40.f, 70.f);
		}
		else
		{
			Rect(X, SlotsY, SlotW, SlotH, WithAlpha(PanelColor, 0.9f));
			Frame(X, SlotsY, SlotW, SlotH, bTarget ? (bHover ? White : HudGold) : Cyan, bTarget ? 2.5f : 1.5f);
		}

		Rect(X + 14.f, SlotsY + 23.f, 40.f, 40.f, Cyan);
		Text(Keys[Slot], X + 34.f, SlotsY + 27.f, 26.f, FLinearColor(0.f, 0.05f, 0.1f), true);

		const int32 Index = Loadout.IsValidIndex(Slot) ? Loadout[Slot] : INDEX_NONE;
		if (Source->Abilities.IsValidIndex(Index))
		{
			const FHeroAbility& Ability = Source->Abilities[Index];
			PowerIcon(Ability, X + 106.f, SlotsY + 43.f, 32.f, Cyan, White);
			Text(Ability.Name.ToString().ToUpper(), X + 152.f, SlotsY + 20.f, 18.f, White);
			Text(Ability.Category, X + 152.f, SlotsY + 47.f, 13.f, CategoryColor(Ability.Category));
		}
		else
		{
			Text(TEXT("EMPTY"), X + 152.f, SlotsY + 30.f, 18.f, Dim);
		}
	}

	// The wardrobe.
	const TArray<FHeroSuit>& Suits = HeroSuits::All();
	const float SuitsY = SlotsY + SlotH + 48.f, SuitH = 104.f;
	const FString Title = HeroLocale::Tr(TEXT("ARMOUR SUITS"));
	Text(Title, X0, SuitsY - 30.f, 18.f, White);
	Text(TEXT("Click one to put it on, or press B at any time."), X0 + TextWidth(Title, 18.f) + 20.f, SuitsY - 26.f, 14.f, Dim);
	for (int32 i = 0; i < Suits.Num(); ++i)
	{
		const FHeroSuit& Suit = Suits[i];
		const float X = X0 + i * (CardW + Gap);
		const bool bHover = Inside(X, SuitsY, CardW, SuitH);
		const bool bWorn = i == PC->GetSuit();
		if (bHover) { MenuHoverSuit = i; }
		if (UTexture2D* CardArt = Skin(bWorn ? TEXT("CardSelected") : bHover ? TEXT("CardHover") : TEXT("Card")))
		{
			Slice9(CardArt, X, SuitsY, CardW, SuitH, 36.f, 70.f);
		}
		else
		{
			Rect(X, SuitsY, CardW, SuitH, WithAlpha(PanelColor, 0.9f));
			Frame(X, SuitsY, CardW, SuitH, bWorn ? HudGold : bHover ? White : CyanDim, bWorn ? 3.f : 1.f);
		}
		// Paint chip in the suit's own colours with its light in the middle.
		Hexagon(X + 52.f, SuitsY + SuitH * 0.5f, 32.f, Suit.Paint, Suit.Trim, 4.f);
		Diamond(X + 52.f, SuitsY + SuitH * 0.5f, 13.f, Suit.Glow);
		Text(FString(Suit.Name).ToUpper(), X + 98.f, SuitsY + 18.f, 19.f, White);
		if (bWorn) { Text(TEXT("WORN"), X + CardW - 40.f, SuitsY + 21.f, 13.f, HudGold, true); }
		WrappedText(Suit.Perk, X + 98.f, SuitsY + 44.f, 14.f, CardW - 116.f, Dim);
	}

	if (PC->GetCurrentHeroIndex() != AHeroPlayerController::FormBase)
	{
		Text(PC->GetCurrentHeroIndex()==AHeroPlayerController::FormMech ? TEXT("The selected powers will be available after leaving the mech (F).") : TEXT("You are transformed: these keys apply again once you change back (V)."), X0 + 700.f, SuitsY - 26.f, 14.f, HudGold);
	}
}

void AHeroHUD::DrawMovementReadout(const AHeroCharacter* Hero)
{
	// One slim strip: how fast, how high, and the state only when there is something to say.
	const float X = 30.f, Y = RefHeight - 74.f;
	const int32 Kmh = FMath::RoundToInt(Hero->GetVelocity().Size() * 0.036f);
	const int32 Height = FMath::Max(0, FMath::RoundToInt(Hero->GetActorLocation().Z / 100.f));
	Panel(X, Y, 236.f, 46.f, 0.45f);
	const FString Fast = FString::FromInt(Kmh);
	Text(Fast, X + 18.f, Y + 8.f, 24.f, Cyan);
	Text(TEXT("km/h"), X + 22.f + TextWidth(Fast, 24.f), Y + 19.f, 13.f, Dim);
	Text(FString::Printf(TEXT("ALT %d m"), Height), X + 138.f, Y + 16.f, 15.f, White);
	const FString Status = Hero->GetStatusText().ToUpper();
	if (!Status.IsEmpty()) { Text(Status, X + 4.f, Y - 26.f, 16.f, Hero->HeroColor); }
	const float Hints = FMath::Clamp((40.f - GetWorld()->GetTimeSeconds()) / 4.f, 0.f, 1.f);
	if (Hints > 0.f) { Text(FString::Printf(TEXT("RMB  %s"), *Hero->GetTraversalHint()), X + 4.f, Y + 50.f, 12.f, WithAlpha(Dim, Hints)); }
}

bool AHeroHUD::ToScreen(const AHeroPlayerController* PC, const FVector& World, FVector2D& Out) const
{
	if (!PC->PlayerCameraManager)
	{
		return false;
	}
	const FVector Local = PC->PlayerCameraManager->GetCameraRotation().UnrotateVector(World - PC->PlayerCameraManager->GetCameraLocation());
	if (Local.X < 10.f)
	{
		return false;
	}
	const FVector Screen = Canvas->Project(World);
	Out = FVector2D(Screen.X, Screen.Y) / S;
	return true;
}

void AHeroHUD::DrawCombat(const AHeroPlayerController* PC, const AHeroCharacter* Hero)
{
	UWorld* World = GetWorld();
	const float Now = World->GetTimeSeconds();
	const float RefW = Canvas->ClipX / S;
	const FVector2D Mid(RefW * 0.5f, RefHeight * 0.5f);
	bEnemyActivity = false;

	for (TActorIterator<AEnemyCharacter> It(World); It; ++It)
	{
		AEnemyCharacter* Enemy = *It;
		if (Enemy->IsDead())
		{
			continue;
		}
		bEnemyActivity |= Enemy->IsAggro();
		const float Dist = FVector::Dist(Enemy->GetActorLocation(), Hero->GetActorLocation());
		const float Windup = Enemy->GetWindUpAlpha();
		FVector2D P;
		const bool bOnScreen = ToScreen(PC, Enemy->GetActorLocation() + FVector(0.f, 0.f, 115.f * Enemy->GetActorScale3D().Z), P)
			&& P.X > 0.f && P.X < RefW && P.Y > 0.f && P.Y < RefHeight;

		if (bOnScreen && Dist < 3500.f && (Enemy->IsAggro() || Enemy->Health < Enemy->MaxHealth))
		{
			// Health bar over the head; heavies get a wider one.
			if (Enemy->GetKind() == EEnemyKind::Boss) { continue; } // it has the big bar
			const float W = Enemy->GetKind() == EEnemyKind::Heavy ? 90.f : 60.f;
			if (!SkinBar(P.X - W * 0.5f, P.Y, W, 7.f, Enemy->Health / Enemy->MaxHealth, TEXT("ThinFrame"), TEXT("ThinRed")))
			{
				Bar(P.X - W * 0.5f, P.Y, W, 6.f, Enemy->Health / Enemy->MaxHealth, HealthRed);
			}
			if (Enemy->IsBound())
			{
				Text(TEXT("WEBBED"), P.X, P.Y - 20.f, 11.f, White, true);
			}
		}

		if (Windup > 0.f && Dist < 3500.f)
		{
			if (bOnScreen)
			{
				// Attack warning over the head, growing as the strike gets closer.
				const float R = 10.f + 10.f * Windup;
				if (UTexture2D* Warn = Skin(TEXT("Warning")))
				{
					SpriteAt(Warn, P.X, P.Y - 30.f, R * 3.6f, R * 2.7f, 0.f, FLinearColor(1.f, 1.f, 1.f, 0.6f + 0.4f * Windup));
				}
				else
				{
					Diamond(P.X, P.Y - 28.f, R, WithAlpha(HealthRed, 0.6f + 0.4f * Windup));
					Text(TEXT("!"), P.X, P.Y - 28.f - R * 0.55f, R * 1.1f, White, true);
				}
			}
			else
			{
				// Spider-sense: an arc around the crosshair toward the attacker you can't see.
				const FVector Local = PC->PlayerCameraManager->GetCameraRotation().UnrotateVector(Enemy->GetActorLocation() - PC->PlayerCameraManager->GetCameraLocation());
				const float Deg = FMath::RadiansToDegrees(FMath::Atan2(-Local.Z * 0.f + Local.Y, Local.X)) - 90.f;
				if (UTexture2D* Threat = Skin(TEXT("ThreatArc")))
				{
					// The art is an arc bulging upward; put it on a circle around the crosshair, turned to face the attacker.
					const float Rad = FMath::DegreesToRadians(Deg);
					SpriteAt(Threat, Mid.X + FMath::Cos(Rad) * 84.f, Mid.Y + FMath::Sin(Rad) * 84.f, 150.f, 48.f, Deg + 90.f,
						FLinearColor(1.f, 1.f, 1.f, 0.5f + 0.5f * Windup));
				}
				else
				{
					Arc(Mid.X, Mid.Y, 70.f, Deg - 18.f, 36.f, WithAlpha(HealthRed, 0.5f + 0.5f * Windup), 4.f, 12);
				}
			}
		}
	}

	// Floating damage numbers.
	if (UCombatFeed* Feed = World->GetSubsystem<UCombatFeed>())
	{
		for (const FDamagePopup& Popup : Feed->Popups)
		{
			const float Age = Now - Popup.Time;
			FVector2D P;
			if (Age > 1.f || !ToScreen(PC, Popup.Location + FVector(0.f, 0.f, 80.f * Age), P))
			{
				continue;
			}
			const FLinearColor Color = Popup.bOnEnemy ? (Popup.Amount >= 25.f ? HudGold : White) : HealthRed;
			Text(FString::FromInt(FMath::RoundToInt(Popup.Amount)), P.X, P.Y, Popup.Amount >= 25.f ? 26.f : 19.f, WithAlpha(Color, 1.f - Age * Age), true);
		}

		// Combo counter above the movement panel.
		const int32 Combo = Feed->GetCombo(Now);
		if (Combo >= 2)
		{
			const float X = 30.f, Y = RefHeight - 236.f;
			const float Left = 1.f - (Now - Feed->LastComboTime) / UCombatFeed::ComboWindow;
			Text(TEXT("COMBO"), X + 20.f, Y + 14.f, 20.f, White);
			Text(FString::Printf(TEXT("x%d"), Combo), X + 108.f, Y, 38.f, Cyan);
			Bar(X + 20.f, Y + 50.f, 220.f, 6.f, Left, Cyan, 8);
		}
		if (Feed->EnemiesDefeated > 0)
		{
			Text(FString::Printf(TEXT("APEX UNITS DOWN  %d"), Feed->EnemiesDefeated), 30.f, 400.f, 13.f, Dim);
		}
	}

	// Taking a hit tints the screen edge red.
	const float SinceHurt = Now - Hero->GetLastDamageTime();
	if (SinceHurt < 0.35f)
	{
		const float A = 0.35f * (1.f - SinceHurt / 0.35f);
		Rect(0.f, 0.f, RefW, 18.f, WithAlpha(HealthRed, A));
		Rect(0.f, RefHeight - 18.f, RefW, 18.f, WithAlpha(HealthRed, A));
		Rect(0.f, 0.f, 18.f, RefHeight, WithAlpha(HealthRed, A));
		Rect(RefW - 18.f, 0.f, 18.f, RefHeight, WithAlpha(HealthRed, A));
	}
}

void AHeroHUD::DrawSwitchFlash(const AHeroPlayerController* PC)
{
	// Keep the costume and the growth trails legible through the swap.
	const float SinceSwitch = GetWorld()->GetTimeSeconds() - PC->GetLastSwitchTime();
	if (SinceSwitch < 0.25f)
	{
		DrawRect(FLinearColor(1.f, .68f, .32f, .115f * (1.f - SinceSwitch / 0.25f)), 0.f, 0.f, Canvas->ClipX, Canvas->ClipY);
	}
}

// ---------------------------------------------------------------------------
// Drawing helpers

UTexture2D* AHeroHUD::Skin(const TCHAR* Name)
{
	const FName Key(Name);
	if (const TObjectPtr<UTexture2D>* Found = SkinCache.Find(Key))
	{
		return Found->Get();
	}
	const FString Path = FString::Printf(TEXT("/Game/UI/Skin/T_Skin_%s.T_Skin_%s"), Name, Name);
	UTexture2D* Texture = LoadObject<UTexture2D>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
	SkinCache.Add(Key, Texture);
	return Texture;
}

void AHeroHUD::Sprite(UTexture2D* Texture, float X, float Y, float W, float H, const FLinearColor& Tint, float U1)
{
	if (Texture && W > 0.f && H > 0.f)
	{
		DrawTexture(Texture, X * S, Y * S, W * U1 * S, H * S, 0.f, 0.f, U1, 1.f, Tint);
	}
}

void AHeroHUD::SpriteAt(UTexture2D* Texture, float CX, float CY, float W, float H, float Degrees, const FLinearColor& Tint)
{
	if (Texture)
	{
		DrawTexture(Texture, (CX - W * 0.5f) * S, (CY - H * 0.5f) * S, W * S, H * S, 0.f, 0.f, 1.f, 1.f, Tint, BLEND_Translucent, 1.f, false,
			Degrees, FVector2D(0.5f, 0.5f));
	}
}

void AHeroHUD::Slice9(UTexture2D* Texture, float X, float Y, float W, float H, float Corner, float TexCorner, const FLinearColor& Tint)
{
	if (!Texture)
	{
		return;
	}
	Corner = FMath::Min3(Corner, W * 0.5f, H * 0.5f);
	const float U = TexCorner / Texture->GetSizeX(), V = TexCorner / Texture->GetSizeY();
	const float Xs[] = { X, X + Corner, X + W - Corner, X + W };
	const float Ys[] = { Y, Y + Corner, Y + H - Corner, Y + H };
	const float Us[] = { 0.f, U, 1.f - U, 1.f };
	const float Vs[] = { 0.f, V, 1.f - V, 1.f };
	for (int32 Row = 0; Row < 3; ++Row)
	{
		for (int32 Col = 0; Col < 3; ++Col)
		{
			const float PW = Xs[Col + 1] - Xs[Col], PH = Ys[Row + 1] - Ys[Row];
			if (PW > 0.f && PH > 0.f)
			{
				// Snap to whole pixels (with a hair of overlap) so no seams show between the nine pieces.
				const float PX0 = FMath::FloorToFloat(Xs[Col] * S), PY0 = FMath::FloorToFloat(Ys[Row] * S);
				const float PX1 = FMath::CeilToFloat(Xs[Col + 1] * S), PY1 = FMath::CeilToFloat(Ys[Row + 1] * S);
				DrawTexture(Texture, PX0, PY0, PX1 - PX0, PY1 - PY0, Us[Col], Vs[Row], Us[Col + 1] - Us[Col], Vs[Row + 1] - Vs[Row], Tint);
			}
		}
	}
}

bool AHeroHUD::SkinBar(float X, float Y, float W, float H, float Fraction, const TCHAR* Frame, const TCHAR* Fill)
{
	UTexture2D* FrameTex = Skin(Frame);
	UTexture2D* FillTex = Skin(Fill);
	if (!FrameTex || !FillTex)
	{
		return false;
	}
	// The frame art is a good deal taller than the fill that sits in it.
	Sprite(FrameTex, X - W * 0.03f, Y - H * 0.45f, W * 1.06f, H * 1.9f);
	Sprite(FillTex, X, Y, W, H, FLinearColor::White, FMath::Clamp(Fraction, 0.f, 1.f));
	return true;
}

void AHeroHUD::Panel(float X, float Y, float W, float H, float Alpha)
{
	if (UTexture2D* Glass = Skin(TEXT("Panel")))
	{
		Slice9(Glass, X, Y, W, H, FMath::Min(44.f, H * 0.45f), 120.f, FLinearColor(1.f, 1.f, 1.f, FMath::Clamp(Alpha + 0.35f, 0.f, 1.f)));
		return;
	}
	// Chamfered top-right and bottom-left corners, a bright accent strip down the left edge.
	const float K = FMath::Min(14.f, H * 0.25f);
	const TArray<FVector2D> Shape = { FVector2D(X, Y), FVector2D(X + W - K, Y), FVector2D(X + W, Y + K), FVector2D(X + W, Y + H),
		FVector2D(X + K, Y + H), FVector2D(X, Y + H - K) };
	Polygon(Shape, WithAlpha(PanelColor, Alpha));
	for (int32 i = 0; i < Shape.Num(); ++i)
	{
		const FVector2D& A = Shape[i];
		const FVector2D& B = Shape[(i + 1) % Shape.Num()];
		Line(A.X, A.Y, B.X, B.Y, CyanDim, 1.f);
	}
	Rect(X, Y + 6.f, 3.f, H - K - 10.f, WithAlpha(Cyan, 0.8f));

	// Bright corner bracket on the open corner.
	const float C = 16.f;
	Line(X + W, Y + H, X + W - C, Y + H, Cyan, 2.5f);
	Line(X + W, Y + H, X + W, Y + H - C, Cyan, 2.5f);
}

namespace
{
	/** Roboto as a vector (runtime) font: text is rasterised at its final pixel size, so it stays sharp at any scale.
	 *  Slate's fallback font covers Chinese. */
	UFont* HudFont()
	{
		static TWeakObjectPtr<UFont> Cached;
		if (!Cached.IsValid())
		{
			Cached = LoadObject<UFont>(nullptr, TEXT("/Engine/EngineFonts/Roboto.Roboto"));
		}
		return Cached.Get();
	}

	/** HUD sizes are in 1080p reference pixels; Slate sizes are points at 96 DPI (1 pt = 4/3 px). */
	FSlateFontInfo HudFontInfo(float SizeRef, float Scale)
	{
		const bool bHeading = SizeRef >= 17.f;
		return FSlateFontInfo(HudFont(), FMath::Max(6, FMath::RoundToInt(SizeRef * Scale * 0.72f)), bHeading ? FName(TEXT("Bold")) : FName(TEXT("Regular")));
	}
}

void AHeroHUD::Text(const FString& InStr, float X, float Y, float Size, const FLinearColor& Color, bool bCenter)
{
	// Every string on the HUD goes through here, so this is where the language switch happens.
	const FString Str = HeroLocale::Tr(InStr);
	if (!HudFont())
	{
		UFont* Font = GEngine->GetLargeFont();
		const float Scale = Size * S / FMath::Max(1.f, (float)Font->GetMaxCharHeight());
		const float PX = X * S - (bCenter ? TextWidth(Str, Size) * S * 0.5f : 0.f);
		DrawText(Str, WithAlpha(Shadow, Shadow.A * Color.A), PX + 1.5f * S, Y * S + 1.5f * S, Font, Scale);
		DrawText(Str, Color, PX, Y * S, Font, Scale);
		return;
	}
	FCanvasTextItem Item(FVector2D(X * S, Y * S), FText::FromString(Str), HudFontInfo(Size, S), Color);
	Item.bCentreX = bCenter;
	Item.EnableShadow(WithAlpha(Shadow, Shadow.A * Color.A * 0.9f), FVector2D(1.f, 1.f) * FMath::Max(1.f, S * 1.2f));
	Canvas->DrawItem(Item);
}

float AHeroHUD::TextWidth(const FString& InStr, float Size)
{
	const FString Str = HeroLocale::Tr(InStr);
	if (!HudFont())
	{
		UFont* Font = GEngine->GetLargeFont();
		float W = 0.f, H = 0.f;
		GetTextSize(Str, W, H, Font, Size / FMath::Max(1.f, (float)Font->GetMaxCharHeight()));
		return W;
	}
	// Measured at the real pixel size, then back in reference units.
	const TSharedRef<FSlateFontMeasure> Measure = FSlateApplication::Get().GetRenderer()->GetFontMeasureService();
	return Measure->Measure(Str, HudFontInfo(Size, S)).X / FMath::Max(S, 0.01f);
}

void AHeroHUD::Line(float X1, float Y1, float X2, float Y2, const FLinearColor& Color, float Thickness)
{
	DrawLine(X1 * S, Y1 * S, X2 * S, Y2 * S, Color, Thickness * S);
}

void AHeroHUD::Rect(float X, float Y, float W, float H, const FLinearColor& Color)
{
	DrawRect(Color, X * S, Y * S, W * S, H * S);
}

void AHeroHUD::Arc(float CX, float CY, float R, float StartDeg, float SweepDeg, const FLinearColor& Color, float Thickness, int32 Segments)
{
	const int32 Steps = FMath::Max(1, FMath::CeilToInt(Segments * FMath::Abs(SweepDeg) / 360.f));
	FVector2D Prev;
	for (int32 i = 0; i <= Steps; ++i)
	{
		const float A = FMath::DegreesToRadians(StartDeg + SweepDeg * i / Steps);
		const FVector2D P(CX + FMath::Cos(A) * R, CY + FMath::Sin(A) * R);
		if (i > 0)
		{
			Line(Prev.X, Prev.Y, P.X, P.Y, Color, Thickness);
		}
		Prev = P;
	}
}

void AHeroHUD::Polygon(const TArray<FVector2D>& Points, const FLinearColor& Color)
{
	if (Points.Num() < 3)
	{
		return;
	}
	// Triangle fan; fine for the convex shapes the HUD uses.
	TArray<FCanvasUVTri> Tris;
	for (int32 i = 1; i + 1 < Points.Num(); ++i)
	{
		FCanvasUVTri Tri;
		Tri.V0_Pos = Points[0] * S;
		Tri.V1_Pos = Points[i] * S;
		Tri.V2_Pos = Points[i + 1] * S;
		Tri.V0_Color = Tri.V1_Color = Tri.V2_Color = Color;
		Tris.Add(Tri);
	}
	FCanvasTriangleItem Item(Tris, GWhiteTexture);
	Item.BlendMode = SE_BLEND_Translucent;
	Canvas->DrawItem(Item);
}

void AHeroHUD::Hexagon(float CX, float CY, float R, const FLinearColor& Fill, const FLinearColor& Border, float BorderThickness)
{
	TArray<FVector2D> Points;
	for (int32 i = 0; i < 6; ++i)
	{
		const float A = FMath::DegreesToRadians(60.f * i + 30.f);
		Points.Add(FVector2D(CX + FMath::Cos(A) * R, CY + FMath::Sin(A) * R));
	}
	Polygon(Points, Fill);
	for (int32 i = 0; i < 6; ++i)
	{
		const FVector2D& A = Points[i];
		const FVector2D& B = Points[(i + 1) % 6];
		Line(A.X, A.Y, B.X, B.Y, Border, BorderThickness);
	}
}

void AHeroHUD::Bar(float X, float Y, float W, float H, float Fraction, const FLinearColor& Color, int32 Segments)
{
	Fraction = FMath::Clamp(Fraction, 0.f, 1.f);
	Rect(X, Y, W, H, FLinearColor(0.f, 0.f, 0.f, 0.55f));
	if (Segments <= 0)
	{
		Rect(X, Y, W * Fraction, H, Color);
		return;
	}
	const float Gap = 3.f;
	const float SegW = (W - Gap * (Segments - 1)) / Segments;
	for (int32 i = 0; i < Segments; ++i)
	{
		const float Fill = FMath::Clamp(Fraction * Segments - i, 0.f, 1.f);
		if (Fill > 0.f)
		{
			Rect(X + i * (SegW + Gap), Y, SegW * Fill, H, Color);
		}
	}
}

void AHeroHUD::Emblem(const AHeroCharacter* HeroCDO, UTexture2D* Portrait, float CX, float CY, float R, bool bActive)
{
	const FLinearColor Border = bActive ? Cyan : WithAlpha(Cyan, 0.35f);
	if (Portrait)
	{
		DrawTexture(Portrait, (CX - R) * S, (CY - R) * S, R * 2.f * S, R * 2.f * S, 0.f, 0.f, 1.f, 1.f,
			bActive ? FLinearColor::White : FLinearColor(0.55f, 0.55f, 0.55f));
		Hexagon(CX, CY, R, FLinearColor::Transparent, Border, bActive ? 3.f : 1.5f);
		return;
	}

	// No portrait yet: hero-colored hexagon with initials.
	const FLinearColor Fill = HeroCDO->HeroColor * (bActive ? 0.55f : 0.25f);
	Hexagon(CX, CY, R, WithAlpha(Fill, 0.9f), Border, bActive ? 3.f : 1.5f);
	Hexagon(CX, CY, R * 0.78f, FLinearColor::Transparent, WithAlpha(HeroCDO->HeroColor, bActive ? 0.9f : 0.4f), 1.5f);
	Text(Initials(HeroCDO->HeroName), CX, CY - R * 0.36f, R * 0.62f, bActive ? White : Dim, true);
}

void AHeroHUD::Diamond(float CX, float CY, float R, const FLinearColor& Fill)
{
	Polygon({ FVector2D(CX, CY - R), FVector2D(CX + R, CY), FVector2D(CX, CY + R), FVector2D(CX - R, CY) }, Fill);
}
