#pragma once

#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "HeroHUD.generated.h"

class AHeroCharacter;
class AHeroPlayerController;
class UCityInfo;
class UTexture2D;

/**
 * Sci-fi style HUD drawn on the canvas, laid out on a 1920x1080 reference and scaled to the viewport:
 * hero panel, objectives, location banner, minimap, reticle, waypoint, ability bar and hero switcher.
 */
UCLASS()
class HEROVERSE_API AHeroHUD : public AHUD
{
	GENERATED_BODY()

public:
	virtual void DrawHUD() override;
	/** Pause menu row under the cursor, and whether the cursor is on its "less" arrow. */
	int32 PauseHover = INDEX_NONE;
	bool bPauseHoverLeft = false;
	FVector2D LastMouse = FVector2D::ZeroVector;

private:
	void DrawHeroPanel(const AHeroCharacter* Hero);
	void DrawMission();
	void DrawCurtain(const AHeroPlayerController* PC);
	void DrawPause(const AHeroPlayerController* PC);
	/** The mission marker when there is one, otherwise the tallest tower. */
	bool GetGoal(const AHeroPlayerController* PC, FVector& Out) const;
	void DrawObjectives(const AHeroPlayerController* PC);
	void DrawLocationBanner(const AHeroCharacter* Hero);
	void DrawMinimap(const AHeroPlayerController* PC, const AHeroCharacter* Hero);
	void DrawReticle();
	void DrawWaypoint(const AHeroPlayerController* PC, const AHeroCharacter* Hero);
	void DrawAbilityBar(const AHeroCharacter* Hero);
	/** Bottom right: which form the hero is in, and the keys for the power menu and changing back. */
	void DrawFormPanel(const AHeroPlayerController* PC, const AHeroCharacter* Hero);
	/** Full-screen power loadout: every power as a card, and the four key slots to bind them to. */
	void DrawPowerMenu(const AHeroPlayerController* PC, const AHeroCharacter* Hero);
	void DrawTimeStop();
	void DrawCockpit();
	/** One hexagonal power button (icon or glyph), shared by the ability bar and the menu. */
	void PowerGlyph(const FString& Key, float X, float Y, float R, FLinearColor Tint);
	void PowerIcon(const struct FHeroAbility& Ability, float CX, float CY, float R, const FLinearColor& Border, const FLinearColor& Tint);
	/** Draws Str wrapped to MaxWidth; returns the height used. */
	float WrappedText(const FString& Str, float X, float Y, float Size, float MaxWidth, const FLinearColor& Color);
	void DrawMovementReadout(const AHeroCharacter* Hero);
	void DrawSwitchFlash(const AHeroPlayerController* PC);
	/** Enemy health bars and attack warnings, spider-sense arcs, damage numbers, combo counter. */
	void DrawCombat(const AHeroPlayerController* PC, const AHeroCharacter* Hero);
	/** World point to 1080p reference units; false when behind the camera. */
	bool ToScreen(const AHeroPlayerController* PC, const FVector& World, FVector2D& Out) const;

	bool bEnemyActivity = false;

	// What the cursor is over in the power menu, refreshed every frame it is drawn.
	int32 MenuHoverCard = INDEX_NONE;
	int32 MenuHoverSlot = INDEX_NONE;
	int32 MenuHoverSuit = INDEX_NONE;

public:
	/** Power card and key slot under the cursor in the power menu (INDEX_NONE when neither). */
	void GetMenuHover(int32& OutCard, int32& OutSlot) const { OutCard = MenuHoverCard; OutSlot = MenuHoverSlot; }
	int32 GetMenuHoverSuit() const { return MenuHoverSuit; }

private:

	// Drawing helpers, all in 1080p reference units.
	void Panel(float X, float Y, float W, float H, float Alpha = 0.6f);
	void Text(const FString& Str, float X, float Y, float Size, const FLinearColor& Color, bool bCenter = false);
	float TextWidth(const FString& Str, float Size);
	void Line(float X1, float Y1, float X2, float Y2, const FLinearColor& Color, float Thickness = 1.5f);
	void Rect(float X, float Y, float W, float H, const FLinearColor& Color);
	void Arc(float CX, float CY, float R, float StartDeg, float SweepDeg, const FLinearColor& Color, float Thickness = 2.f, int32 Segments = 48);
	void Polygon(const TArray<FVector2D>& Points, const FLinearColor& Color);
	void Hexagon(float CX, float CY, float R, const FLinearColor& Fill, const FLinearColor& Border, float BorderThickness = 2.f);
	void Bar(float X, float Y, float W, float H, float Fraction, const FLinearColor& Color, int32 Segments = 0);
	void Emblem(const AHeroCharacter* HeroCDO, UTexture2D* Portrait, float CX, float CY, float R, bool bActive);
	void Diamond(float CX, float CY, float R, const FLinearColor& Fill);

	UCityInfo* GetCity() const;

	// --- Skin: the holographic UI art in /Game/UI/Skin (cut from the concept sheets by Scripts/slice_ui_skin.py). ---
	// Every use falls back to the old line drawing when a texture is missing.
	/** /Game/UI/Skin/T_Skin_<Name>, loaded once; null if it isn't there. */
	UTexture2D* Skin(const TCHAR* Name);
	/** Draws a texture stretched over a rectangle given in reference units. U1 < 1 shows only its left part. */
	void Sprite(UTexture2D* Texture, float X, float Y, float W, float H, const FLinearColor& Tint = FLinearColor::White, float U1 = 1.f);
	/** A texture centred on a point and turned by Degrees. */
	void SpriteAt(UTexture2D* Texture, float CX, float CY, float W, float H, float Degrees = 0.f, const FLinearColor& Tint = FLinearColor::White);
	/** Nine-slice: corners keep their size (Corner, in reference units), edges and middle stretch. */
	void Slice9(UTexture2D* Texture, float X, float Y, float W, float H, float Corner, float TexCorner, const FLinearColor& Tint = FLinearColor::White);
	/** A framed bar from the skin: Frame around, Fill cut off at Fraction. False if the skin has neither. */
	bool SkinBar(float X, float Y, float W, float H, float Fraction, const TCHAR* Frame, const TCHAR* Fill);

	UPROPERTY()
	TMap<FName, TObjectPtr<UTexture2D>> SkinCache;

	float S = 1.f;
};
