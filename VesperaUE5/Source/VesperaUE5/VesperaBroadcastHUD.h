#pragma once

#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "VesperaSlateMenu.h"
#include "VesperaBroadcastHUD.generated.h"

class SWidget;

/**
 * Commercial GT7 / F1 TV Motorsport Broadcast HUD + Slate Menu Overlay Host.
 * Renders FIA 5-Red-Light Start Sequence, Live Position Tower (P1-P6), Lap/Sector/Delta Timing,
 * Real-Time Circuit Minimap, F1 ERS%, Tire Wear, Fuel, Brake Bias, TC Level, and full telemetry.
 */
UCLASS()
class VESPERAUE5_API AVesperaBroadcastHUD : public AHUD
{
	GENERATED_BODY()

public:
	virtual void DrawHUD() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

	void ShowMenuScreen(EVesperaMenuScreen Screen);
	void CloseMenuOverlay();
	void TogglePauseMenu();
	void ToggleHideHud() { bHudHiddenByPlayer = !bHudHiddenByPlayer; }
	void SetHudHidden(bool bInHidden) { bHudHiddenByPlayer = bInHidden; }
	bool IsHudHidden() const { return bHudHiddenByPlayer; }
	bool IsMenuOpen() const { return ActiveMenuScreen != EVesperaMenuScreen::None; }

private:
	FLinearColor GetTireThermalColor(float TempC) const;
	FLinearColor GetBrakeThermalColor(float TempC) const;
	void DrawStartLightsOverlay(float W, float H, int32 LightsLit, float LightsOutBannerTimer);
	void DrawTimingAndPositionTower(float W, float H);
	void DrawCircuitMinimap(float W, float H);
	void DrawFrostedGlassPanel(float X, float Y, float W, float H, const FLinearColor& AccentTopCol);
	void DrawPitRadioCommsBar(float W, float H);
	void DrawOpticalRainOverlay(float W, float H, float SpeedKmh, float LatG);
	void DrawCurvedArcTachometer(float RX, float RY, float RW, float RH, const struct FVesperaLiveTelemetry& T, float Throttle01, float Brake01, bool bRawPro, bool bOpticsOn);
	void DrawCarSilhouetteThermals(float LX, float LY, float LW, float LH, const struct FVesperaLiveTelemetry& T, float DownforceKgf, const FString& CarTitle, const FString& CamLabel);

	TSharedPtr<SVesperaMenuOverlay> MenuWidget;
	TSharedPtr<SWidget> MenuViewportWrapper;
	EVesperaMenuScreen ActiveMenuScreen = EVesperaMenuScreen::None;
	bool bShownFinishedOverlay = false;
	bool bHudHiddenByPlayer = false;
};
