#include "VesperaBroadcastHUD.h"
#include "VesperaRaceVehicle.h"
#include "VesperaAeroAndThermalComponent.h"
#include "VesperaTelemetrySubsystem.h"
#include "VesperaRaceGameState.h"
#include "VesperaGameInstance.h"
#include "VesperaCircuitSpline.h"
#include "VehicleDriveAssemblyComponent.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Widgets/SWeakWidget.h"

FLinearColor AVesperaBroadcastHUD::GetTireThermalColor(float TempC) const
{
	if (TempC < 70.0f) return FLinearColor(0.22f, 0.62f, 0.96f, 1.0f);
	if (TempC <= 106.0f) return FLinearColor(0.18f, 0.86f, 0.46f, 1.0f);
	if (TempC <= 118.0f) return FLinearColor(0.96f, 0.68f, 0.14f, 1.0f);
	return FLinearColor(0.95f, 0.22f, 0.20f, 1.0f);
}

FLinearColor AVesperaBroadcastHUD::GetBrakeThermalColor(float TempC) const
{
	if (TempC < 280.0f) return FLinearColor(0.55f, 0.60f, 0.66f, 1.0f);
	if (TempC < 520.0f) return FLinearColor(0.94f, 0.72f, 0.18f, 1.0f);
	return FLinearColor(1.0f, 0.30f, 0.12f, 1.0f);
}

void AVesperaBroadcastHUD::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	CloseMenuOverlay();
	Super::EndPlay(EndPlayReason);
}

void AVesperaBroadcastHUD::ShowMenuScreen(EVesperaMenuScreen Screen)
{
	if (Screen == EVesperaMenuScreen::None)
	{
		CloseMenuOverlay();
		return;
	}

	ActiveMenuScreen = Screen;
	if (!MenuWidget.IsValid())
	{
		MenuWidget = SNew(SVesperaMenuOverlay)
			.OwnerHUD(this)
			.InitialScreen(Screen);
		if (GEngine && GEngine->GameViewport)
		{
			MenuViewportWrapper = SNew(SWeakWidget).PossiblyNullContent(MenuWidget.ToSharedRef());
			GEngine->GameViewport->AddViewportWidgetContent(MenuViewportWrapper.ToSharedRef(), 100);
		}
	}
	else
	{
		MenuWidget->SetActiveScreen(Screen);
	}

	if (APlayerController* PC = GetOwningPlayerController())
	{
		PC->bShowMouseCursor = true;
		FInputModeGameAndUI Mode;
		Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
		PC->SetInputMode(Mode);
	}

	if (Screen == EVesperaMenuScreen::PauseMenu)
	{
		UGameplayStatics::SetGamePaused(GetWorld(), true);
	}
}

void AVesperaBroadcastHUD::CloseMenuOverlay()
{
	ActiveMenuScreen = EVesperaMenuScreen::None;
	if (MenuViewportWrapper.IsValid() && GEngine && GEngine->GameViewport)
	{
		GEngine->GameViewport->RemoveViewportWidgetContent(MenuViewportWrapper.ToSharedRef());
	}
	MenuViewportWrapper.Reset();
	MenuWidget.Reset();

	UGameplayStatics::SetGamePaused(GetWorld(), false);
	if (APlayerController* PC = GetOwningPlayerController())
	{
		PC->bShowMouseCursor = false;
		PC->SetInputMode(FInputModeGameOnly());
	}
}

void AVesperaBroadcastHUD::TogglePauseMenu()
{
	// Guard against same-frame Slate + EnhancedInput double-triggering on Escape
	static double LastToggleRealSec = -1.0;
	const double NowRealSec = FPlatformTime::Seconds();
	if (NowRealSec - LastToggleRealSec < 0.14)
	{
		return;
	}
	LastToggleRealSec = NowRealSec;

	if (ActiveMenuScreen == EVesperaMenuScreen::MainMenu ||
		ActiveMenuScreen == EVesperaMenuScreen::Credits ||
		ActiveMenuScreen == EVesperaMenuScreen::RaceFinished)
	{
		return;
	}
	if (ActiveMenuScreen == EVesperaMenuScreen::FactorySetupDyno)
	{
		if (AVesperaRaceVehicle* Veh = Cast<AVesperaRaceVehicle>(GetOwningPawn()))
		{
			Veh->RollOutToPitLane();
		}
		else
		{
			CloseMenuOverlay();
		}
		return;
	}
	if (ActiveMenuScreen == EVesperaMenuScreen::Settings)
	{
		if (MenuWidget.IsValid())
		{
			if (AVesperaRaceGameState* RGS = GetWorld() ? GetWorld()->GetGameState<AVesperaRaceGameState>() : nullptr)
			{
				if (RGS->RacePhase == EVesperaRacePhase::MainMenuOrbit)
				{
					ShowMenuScreen(EVesperaMenuScreen::MainMenu);
					return;
				}
			}
			ShowMenuScreen(EVesperaMenuScreen::PauseMenu);
			return;
		}
	}
	if (ActiveMenuScreen != EVesperaMenuScreen::None)
	{
		CloseMenuOverlay();
	}
	else
	{
		ShowMenuScreen(EVesperaMenuScreen::PauseMenu);
	}
}

void AVesperaBroadcastHUD::DrawFrostedGlassPanel(float X, float Y, float W, float H, const FLinearColor& AccentTopCol)
{
	// Subtle soft outer drop shadow for broadcast depth
	DrawRect(FLinearColor(0.0f, 0.0f, 0.0f, 0.34f), X + 3.0f, Y + 4.0f, W, H);
	// Smoked obsidian frosted-glass core
	DrawRect(FLinearColor(0.025f, 0.032f, 0.048f, 0.78f), X, Y, W, H);
	// Subtle upper glass specular reflection band
	DrawRect(FLinearColor(1.0f, 1.0f, 1.0f, 0.045f), X + 1.0f, Y + 3.0f, W - 2.0f, FMath::Min(28.0f, H * 0.28f));
	// Crisp 1px frosted glass hairline rim (left, right, bottom)
	const FLinearColor RimCol(1.0f, 1.0f, 1.0f, 0.13f);
	DrawRect(RimCol, X, Y + H - 1.0f, W, 1.0f);
	DrawRect(RimCol, X, Y, 1.0f, H);
	DrawRect(RimCol, X + W - 1.0f, Y, 1.0f, H);
	// Motorsport top accent bar
	DrawRect(AccentTopCol, X, Y, W, 2.5f);
}

void AVesperaBroadcastHUD::DrawPitRadioCommsBar(float W, float H)
{
	if (ActiveMenuScreen == EVesperaMenuScreen::PauseMenu ||
		ActiveMenuScreen == EVesperaMenuScreen::Settings ||
		ActiveMenuScreen == EVesperaMenuScreen::Credits ||
		ActiveMenuScreen == EVesperaMenuScreen::RaceFinished)
	{
		return;
	}
	AVesperaRaceGameState* RGS = GetWorld() ? GetWorld()->GetGameState<AVesperaRaceGameState>() : nullptr;
	if (!RGS || RGS->ActiveRadio.TimeRemainingSec <= 0.01f || RGS->ActiveRadio.Message.IsEmpty())
	{
		return;
	}

	UFont* SmallFont = GEngine->GetSmallFont();
	const FVesperaPitRadioTransmission& Rad = RGS->ActiveRadio;
	const float BarW = FMath::Clamp(W * 0.38f, 400.0f, 560.0f);
	const float BarH = 56.0f;
	float BX = (W - BarW) * 0.5f;
	float BY = 24.0f;

	// Avoid overlapping the top-left Timing Panel (X=32..370) and top-right Telemetry Panel (X=W-478..W-32, Y=24..100)
	// when running under 125%-150% Windows DPI scaling (logical W ~ 1280px).
	const bool bTopPanelsActive =
		!bHudHiddenByPlayer &&
		RGS->RacePhase != EVesperaRacePhase::FactoryGarage &&
		RGS->RacePhase != EVesperaRacePhase::MainMenuOrbit &&
		ActiveMenuScreen == EVesperaMenuScreen::None;
	if (bTopPanelsActive)
	{
		const float TopCorridorW = (W - 494.0f) - 386.0f;
		if (TopCorridorW < BarW)
		{
			const bool bStartLightsVisible = (RGS->StartLightsLit > 0 || RGS->LightsOutBannerTimer > 0.0f);
			BY = bStartLightsVisible ? 186.0f : 112.0f;
			BX = FMath::Clamp((W - BarW) * 0.5f, 386.0f, FMath::Max(386.0f, W - BarW - 32.0f));
		}
	}

	DrawFrostedGlassPanel(BX, BY, BarW, BarH, Rad.AccentColor);

	// Live telemetry radio waveform bars on the left
	const float TimeNow = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0f;
	for (int32 b = 0; b < 5; ++b)
	{
		const float Wave = 0.25f + 0.75f * FMath::Abs(FMath::Sin(TimeNow * (9.5f + b * 2.3f) + b * 1.1f));
		const float HBar = 6.0f + Wave * 22.0f;
		DrawRect(Rad.AccentColor, BX + 14.0f + b * 5.0f, BY + 42.0f - HBar, 3.0f, HBar);
	}

	const FString Header = FString::Printf(TEXT("PIT RADIO  |  %s  |  %s"), *Rad.SpeakerName, *Rad.RoleTag);
	DrawText(Header, Rad.AccentColor, BX + 48.0f, BY + 8.0f, SmallFont, 0.80f);
	DrawText(Rad.Message, FLinearColor(0.95f, 0.96f, 0.98f, 1.0f), BX + 48.0f, BY + 26.0f, SmallFont, 0.86f);
}

void AVesperaBroadcastHUD::DrawOpticalRainOverlay(float W, float H, float SpeedKmh, float LatG)
{
	// M3.1: Flat 2D screen-space white rain lines removed permanently!
	// Wet storm visuals are now driven 100% by the 3D optical M_Vespera_RainStreaks_V2 veil,
	// animated concentric asphalt puddle ripples, and 6-car rear-wheel rooster-tail spray plumes.
}

void AVesperaBroadcastHUD::DrawStartLightsOverlay(float W, float H, int32 LightsLit, float LightsOutBannerTimer)
{
	UFont* LargeFont = GEngine->GetLargeFont();
	const float BoxW = 352.0f;
	const float BoxH = 84.0f;
	const float BX = (W - BoxW) * 0.5f;
	const float BY = 92.0f;

	if (LightsLit > 0)
	{
		DrawFrostedGlassPanel(BX, BY, BoxW, BoxH, FLinearColor(0.92f, 0.14f, 0.16f, 1.0f));
		for (int32 i = 0; i < 5; ++i)
		{
			const float LX = BX + 28.0f + i * 62.0f;
			const bool bLit = (i < LightsLit);
			if (bLit)
			{
				// Subtle outer crimson bloom ring
				DrawRect(FLinearColor(1.0f, 0.14f, 0.10f, 0.30f), LX - 4.0f, BY + 16.0f, 52.0f, 52.0f);
			}
			DrawRect(bLit ? FLinearColor(0.98f, 0.12f, 0.08f, 1.0f) : FLinearColor(0.12f, 0.14f, 0.17f, 0.95f), LX, BY + 20.0f, 44.0f, 44.0f);
		}
	}
	else if (LightsOutBannerTimer > 0.0f)
	{
		DrawFrostedGlassPanel(BX, BY + 12.0f, BoxW, 56.0f, FLinearColor(0.14f, 0.90f, 0.42f, 1.0f));
		DrawRect(FLinearColor(0.06f, 0.52f, 0.22f, 0.45f), BX + 2.0f, BY + 15.0f, BoxW - 4.0f, 51.0f);
		DrawText(TEXT("LIGHTS OUT — GO!"), FLinearColor::White, BX + 62.0f, BY + 24.0f, LargeFont, 1.55f);
	}
}

void AVesperaBroadcastHUD::DrawTimingAndPositionTower(float W, float H)
{
	AVesperaRaceGameState* RGS = GetWorld() ? GetWorld()->GetGameState<AVesperaRaceGameState>() : nullptr;
	if (!RGS || !RGS->ActiveCircuit || !RGS->ActiveCircuit->IsCircuitLoaded())
	{
		return;
	}

	UVesperaGameInstance* GI = Cast<UVesperaGameInstance>(GetGameInstance());
	UFont* SmallFont = GEngine->GetSmallFont();
	UFont* MedFont = GEngine->GetMediumFont();
	const FLinearColor AccentRed(0.90f, 0.16f, 0.18f, 1.0f);
	const FLinearColor TextWhite(0.96f, 0.97f, 0.99f, 1.0f);
	const FLinearColor TextMuted(0.60f, 0.65f, 0.72f, 1.0f);
	const FLinearColor Purple(0.76f, 0.24f, 0.98f, 1.0f);
	const FLinearColor Green(0.16f, 0.88f, 0.44f, 1.0f);
	const FLinearColor Amber(0.96f, 0.72f, 0.14f, 1.0f);
	const FLinearColor RedBad(0.95f, 0.22f, 0.20f, 1.0f);

	const float X = 32.0f;
	float Y = 24.0f;

	// 1. Player FIA Lap, Sector S1/S2/S3 & Animated Diverging Live Delta Bar
	if (const FVesperaRacerTiming* P = RGS->GetPlayerTiming())
	{
		const bool bShowWeekendTag = (GI && GI->bWeekendStoryMode);
		const float PW = 338.0f;
		const float PH = bShowWeekendTag ? 138.0f : 122.0f;
		DrawFrostedGlassPanel(X, Y, PW, PH, P->bCurrentLapValid ? AccentRed : Amber);

		float CurY = Y + 9.0f;
		if (bShowWeekendTag)
		{
			const TCHAR* DayLabel = (GI->CurrentWeekendDay == EVesperaWeekendDay::FridayShakedown)
				? TEXT("THE LAST 72H  |  FRI DAMP SHAKEDOWN")
				: (GI->CurrentWeekendDay == EVesperaWeekendDay::SaturdayQualifying)
					? TEXT("THE LAST 72H  |  SAT QUALIFYING")
					: TEXT("THE LAST 72H  |  SUN FEATURE RACE");
			DrawText(DayLabel, Amber, X + 14.0f, CurY, SmallFont, 0.74f);
			CurY += 16.0f;
		}

		const FString LapHeader = (RGS->SessionMode == EVesperaSessionMode::QuickRace)
			? FString::Printf(TEXT("P%d/%d   |   LAP %d / %d"), P->RacePosition, RGS->Racers.Num(), FMath::Min(P->CurrentLap, RGS->TotalRaceLaps), RGS->TotalRaceLaps)
			: FString::Printf(TEXT("LAP %d   |   %s"), P->CurrentLap, RGS->SessionMode == EVesperaSessionMode::Hotlap ? TEXT("HOTLAP") : TEXT("PRACTICE"));
		DrawText(LapHeader, TextWhite, X + 14.0f, CurY, MedFont, 0.94f);

		if (!P->bCurrentLapValid)
		{
			DrawRect(FLinearColor(0.84f, 0.14f, 0.12f, 0.95f), X + PW - 86.0f, CurY, 74.0f, 18.0f);
			DrawText(TEXT("INVALID"), TextWhite, X + PW - 76.0f, CurY + 2.0f, SmallFont, 0.76f);
		}
		else if (GI && GI->bHasCarbonRepairScar)
		{
			DrawRect(FLinearColor(0.28f, 0.20f, 0.10f, 0.92f), X + PW - 102.0f, CurY, 90.0f, 18.0f);
			DrawText(TEXT("CARBON +18KG"), Amber, X + PW - 96.0f, CurY + 2.0f, SmallFont, 0.70f);
		}

		DrawText(FString::Printf(TEXT("CUR  %s"), *AVesperaRaceGameState::FormatLapTime(P->CurrentLapTimeSec)), TextWhite, X + 14.0f, CurY + 26.0f, SmallFont, 0.92f);
		DrawText(FString::Printf(TEXT("BEST %s"), *AVesperaRaceGameState::FormatLapTime(P->BestLapTimeSec)), Green, X + 174.0f, CurY + 26.0f, SmallFont, 0.90f);

		// Animated diverging live +/- Delta Bar (-2.5s .. +2.5s full scale)
		const float DeltaBarX = X + 14.0f;
		const float DeltaBarY = CurY + 49.0f;
		const float DeltaBarW = PW - 28.0f;
		const float DeltaBarH = 14.0f;
		DrawRect(FLinearColor(0.08f, 0.10f, 0.14f, 0.92f), DeltaBarX, DeltaBarY, DeltaBarW, DeltaBarH);
		const float CenterX = DeltaBarX + DeltaBarW * 0.5f;
		DrawRect(FLinearColor(1.0f, 1.0f, 1.0f, 0.35f), CenterX - 1.0f, DeltaBarY, 2.0f, DeltaBarH);

		if (P->BestLapTimeSec > 1.0f)
		{
			const float Norm = FMath::Clamp(P->LiveDeltaSec / 2.5f, -1.0f, 1.0f);
			const float FillW = FMath::Abs(Norm) * (DeltaBarW * 0.5f - 2.0f);
			const bool bFaster = (P->LiveDeltaSec <= 0.0f);
			if (bFaster)
			{
				DrawRect(Green, CenterX - FillW, DeltaBarY + 2.0f, FillW, DeltaBarH - 4.0f);
			}
			else
			{
				DrawRect(RedBad, CenterX + 1.0f, DeltaBarY + 2.0f, FillW, DeltaBarH - 4.0f);
			}
			DrawText(FString::Printf(TEXT("%+.3fs"), P->LiveDeltaSec), bFaster ? Green : RedBad, DeltaBarX + 6.0f, DeltaBarY + 1.0f, SmallFont, 0.78f);
		}
		else
		{
			DrawText(TEXT("DELTA  SET REFERENCE LAP"), TextMuted, DeltaBarX + 6.0f, DeltaBarY + 1.0f, SmallFont, 0.76f);
		}

		// S1 / S2 / S3 Split Chips
		for (int32 s = 0; s < 3; ++s)
		{
			const float SX = X + 14.0f + s * 105.0f;
			const float St = P->SectorTimesSec[s];
			FLinearColor SCol = TextMuted;
			if (St > 0.1f)
			{
				if (RGS->SessionBestSectorSec[s] > 0.1f && St <= RGS->SessionBestSectorSec[s] + 0.01f) SCol = Purple;
				else if (P->BestSectorTimesSec[s] > 0.1f && St <= P->BestSectorTimesSec[s] + 0.01f) SCol = Green;
				else SCol = Amber;
			}
			DrawRect(FLinearColor(0.08f, 0.10f, 0.14f, 0.85f), SX, CurY + 72.0f, 96.0f, 20.0f);
			DrawRect(SCol, SX, CurY + 72.0f, 3.0f, 20.0f);
			const FString SStr = (St > 0.1f) ? FString::Printf(TEXT("S%d %.2f"), s + 1, St) : FString::Printf(TEXT("S%d --"), s + 1);
			DrawText(SStr, SCol, SX + 8.0f, CurY + 75.0f, SmallFont, 0.82f);
		}
		Y += PH + 10.0f;
	}

	// 2. Live FIA Position Tower in Quick Race (P1..P6 with live gaps)
	if (RGS->SessionMode == EVesperaSessionMode::QuickRace && RGS->Racers.Num() > 1)
	{
		const float TW = 252.0f;
		const float RowH = 22.0f;
		const float TH = 28.0f + RGS->Racers.Num() * RowH;
		DrawFrostedGlassPanel(X, Y, TW, TH, AccentRed);
		DrawText(TEXT("LIVE CLASSIFICATION"), TextMuted, X + 12.0f, Y + 7.0f, SmallFont, 0.76f);

		for (int32 i = 0; i < RGS->Racers.Num(); ++i)
		{
			const FVesperaRacerTiming& R = RGS->Racers[i];
			const float RY = Y + 25.0f + i * RowH;
			if (R.bIsPlayer)
			{
				DrawRect(FLinearColor(0.90f, 0.16f, 0.18f, 0.34f), X + 4.0f, RY - 1.0f, TW - 8.0f, RowH - 2.0f);
				DrawRect(AccentRed, X + 4.0f, RY - 1.0f, 3.0f, RowH - 2.0f);
			}
			const FString GapStr = (i == 0) ? TEXT("LEADER") : FString::Printf(TEXT("+%.2fs"), R.GapToLeaderSec);
			DrawText(FString::Printf(TEXT("%d"), R.RacePosition), R.bIsPlayer ? Amber : TextWhite, X + 12.0f, RY + 2.0f, SmallFont, 0.84f);
			DrawText(R.DriverName, R.bIsPlayer ? TextWhite : TextMuted, X + 32.0f, RY + 2.0f, SmallFont, 0.82f);
			DrawText(GapStr, (i == 0) ? Green : TextWhite, X + 172.0f, RY + 2.0f, SmallFont, 0.80f);
		}
	}
}

void AVesperaBroadcastHUD::DrawCircuitMinimap(float W, float H)
{
	AVesperaRaceGameState* RGS = GetWorld() ? GetWorld()->GetGameState<AVesperaRaceGameState>() : nullptr;
	if (!RGS || !RGS->ActiveCircuit || RGS->ActiveCircuit->MinimapNormalizedPoints.Num() < 8)
	{
		return;
	}

	const AVesperaCircuitSpline* Circuit = RGS->ActiveCircuit;
	const UVesperaGameInstance* GI = Cast<UVesperaGameInstance>(GetGameInstance());
	const bool bCompactHud = GI ? GI->bCompactRaceHud : true;
	const float MapSize = 164.0f;
	const float MX = W - MapSize - 32.0f;
	const float MY = bCompactHud ? 68.0f : 112.0f;

	DrawFrostedGlassPanel(MX, MY, MapSize, MapSize, FLinearColor(1.0f, 1.0f, 1.0f, 0.25f));
	const float Pad = 16.0f;
	const float DrawS = MapSize - Pad * 2.0f;

	const TArray<FVector2D>& Pts = Circuit->MinimapNormalizedPoints;
	const int32 N = Pts.Num();
	for (int32 i = 0; i < N; ++i)
	{
		const FVector2D& A = Pts[i];
		const FVector2D& B = Pts[(i + 1) % N];
		// Subtle dark backing stroke + crisp silver-white track ribbon
		DrawLine(MX + Pad + A.X * DrawS, MY + Pad + A.Y * DrawS, MX + Pad + B.X * DrawS, MY + Pad + B.Y * DrawS, FLinearColor(0.0f, 0.0f, 0.0f, 0.65f), 4.6f);
		DrawLine(MX + Pad + A.X * DrawS, MY + Pad + A.Y * DrawS, MX + Pad + B.X * DrawS, MY + Pad + B.Y * DrawS, FLinearColor(0.80f, 0.84f, 0.90f, 0.92f), 2.2f);
	}

	// Start/Finish line marker
	if (Circuit->Samples.Num() > 0)
	{
		const FVector2D SF = Circuit->WorldToMinimapNormalized(Circuit->Samples[0].LocationCm);
		DrawRect(FLinearColor::White, MX + Pad + SF.X * DrawS - 3.5f, MY + Pad + SF.Y * DrawS - 3.5f, 7.0f, 7.0f);
	}

	// Moving car dots (AI cyan, Player glowing FIA crimson with white core)
	for (const FVesperaRacerTiming& R : RGS->Racers)
	{
		if (AVesperaRaceVehicle* Veh = R.Vehicle.Get())
		{
			const FVector2D P = Circuit->WorldToMinimapNormalized(Veh->GetActorLocation());
			const float CX = MX + Pad + P.X * DrawS;
			const float CY = MY + Pad + P.Y * DrawS;
			if (R.bIsPlayer)
			{
				DrawRect(FLinearColor(1.0f, 0.18f, 0.16f, 0.98f), CX - 5.0f, CY - 5.0f, 10.0f, 10.0f);
				DrawRect(FLinearColor::White, CX - 2.0f, CY - 2.0f, 4.0f, 4.0f);
			}
			else
			{
				DrawRect(FLinearColor(0.22f, 0.80f, 0.98f, 0.95f), CX - 3.0f, CY - 3.0f, 6.0f, 6.0f);
			}
		}
	}
}

void AVesperaBroadcastHUD::DrawCurvedArcTachometer(float RX, float RY, float RW, float RH, const FVesperaLiveTelemetry& T, float Throttle01, float Brake01, bool bRawPro, bool bOpticsOn)
{
	UFont* SmallFont = GEngine->GetSmallFont();
	UFont* LargeFont = GEngine->GetLargeFont();
	const FLinearColor AccentRed(0.90f, 0.16f, 0.18f, 1.0f);
	const FLinearColor WetCyan(0.18f, 0.76f, 0.98f, 1.0f);
	const FLinearColor TextWhite(0.96f, 0.97f, 0.99f, 1.0f);
	const FLinearColor TextMuted(0.60f, 0.65f, 0.72f, 1.0f);

	DrawFrostedGlassPanel(RX, RY, RW, RH, bRawPro ? FLinearColor(0.96f, 0.56f, 0.10f, 1.0f) : AccentRed);

	const float RpmFrac = FMath::Clamp(T.EngineRpm / FMath::Max(1000.0f, T.RedlineRpm), 0.0f, 1.0f);
	const float TimeNow = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0f;
	const bool bRedlineFlash = (RpmFrac > 0.945f) && (FMath::Fmod(TimeNow, 0.14f) < 0.07f);

	// 1. 42-Segment Curved Broadcast Rev Arc (Left Cluster inside panel)
	const float ArcCX = RX + 96.0f;
	const float ArcCY = RY + 98.0f;
	const float InnerR = 62.0f;
	const float OuterR = 76.0f;
	constexpr int32 NumSegs = 42;
	const float StartDeg = 142.0f; // Bottom-left
	const float SweepDeg = 256.0f; // Sweeps clockwise over top to bottom-right

	for (int32 i = 0; i < NumSegs; ++i)
	{
		const float Frac = static_cast<float>(i) / static_cast<float>(NumSegs - 1);
		const float Deg = StartDeg + Frac * SweepDeg;
		const float Rad = FMath::DegreesToRadians(Deg);
		const float CosA = FMath::Cos(Rad);
		const float SinA = FMath::Sin(Rad);

		const bool bLit = (RpmFrac >= Frac) || bRedlineFlash;
		const bool bMajorTick = (i % 6 == 0);
		const float R0 = bMajorTick ? (InnerR - 3.0f) : InnerR;
		const float R1 = OuterR;

		FLinearColor SegCol(0.14f, 0.17f, 0.22f, 0.85f);
		if (bLit)
		{
			if (bRedlineFlash) SegCol = FLinearColor(0.24f, 0.74f, 1.0f, 1.0f);
			else if (Frac > 0.86f) SegCol = FLinearColor(0.98f, 0.18f, 0.16f, 1.0f);
			else if (Frac > 0.70f) SegCol = FLinearColor(0.98f, 0.66f, 0.12f, 1.0f);
			else SegCol = FLinearColor(0.92f, 0.95f, 0.99f, 1.0f);
		}

		DrawLine(
			ArcCX + CosA * R0, ArcCY + SinA * R0,
			ArcCX + CosA * R1, ArcCY + SinA * R1,
			SegCol,
			bMajorTick ? 3.8f : 2.8f
		);
	}

	// Center Gear Readout inside Curved Arc
	FString GearText = TEXT("N");
	if (T.CurrentGear < 0) GearText = TEXT("R");
	else if (T.CurrentGear > 0) GearText = FString::Printf(TEXT("%d"), T.CurrentGear);

	const bool bShiftGlow = (T.CurrentGear > 0 && T.CurrentGear < T.MaxForwardGears && RpmFrac > 0.92f);
	DrawRect(bShiftGlow ? FLinearColor(0.84f, 0.14f, 0.14f, 0.92f) : FLinearColor(0.06f, 0.08f, 0.12f, 0.92f), ArcCX - 25.0f, ArcCY - 30.0f, 50.0f, 52.0f);
	DrawText(GearText, TextWhite, ArcCX - 9.0f, ArcCY - 22.0f, LargeFont, 2.25f);
	DrawText(FString::Printf(TEXT("%d RPM"), FMath::RoundToInt(T.EngineRpm)), bShiftGlow ? FLinearColor(1.0f, 0.45f, 0.40f, 1.0f) : TextMuted, ArcCX - 32.0f, ArcCY + 30.0f, SmallFont, 0.82f);

	// 2. Right Cluster: Digital Speed, DRS, Boost/NA, ERS / TC / Brake Bias & Dual Pedals
	const float InfoX = RX + 190.0f;
	const float InfoW = RW - 206.0f;

	DrawText(FString::Printf(TEXT("%03d"), FMath::RoundToInt(T.SpeedKmh)), TextWhite, InfoX, RY + 18.0f, LargeFont, 2.35f);
	DrawText(TEXT("KM/H"), TextMuted, InfoX + 104.0f, RY + 44.0f, SmallFont, 0.90f);

	// DRS Active / Available Pill
	const FLinearColor DrsCol = T.bDrsActive
		? FLinearColor(0.15f, 0.88f, 0.42f, 1.0f)
		: (T.bDrsZoneAvailable ? FLinearColor(0.95f, 0.72f, 0.12f, 1.0f) : FLinearColor(0.14f, 0.17f, 0.22f, 0.90f));
	DrawRect(DrsCol, RX + RW - 62.0f, RY + 16.0f, 46.0f, 20.0f);
	DrawText(TEXT("DRS"), (T.bDrsActive || T.bDrsZoneAvailable) ? FLinearColor::Black : TextMuted, RX + RW - 52.0f, RY + 19.0f, SmallFont, 0.84f);

	const FString BoostStr = (T.ActiveCarSlot == 3)
		? TEXT("NA FLAT-6  |  RWS")
		: FString::Printf(TEXT("BOOST %.2f BAR"), FMath::Max(0.0f, T.TurboBoostBar));
	DrawText(BoostStr, TextMuted, InfoX, RY + 70.0f, SmallFont, 0.80f);

	// ERS Battery OR Cockpit TC/BB readout
	if (T.ActiveCarSlot == 2)
	{
		DrawRect(FLinearColor(0.09f, 0.12f, 0.16f, 0.95f), InfoX, RY + 92.0f, InfoW, 14.0f);
		DrawRect(T.bErsDeploying ? FLinearColor(0.98f, 0.82f, 0.12f, 1.0f) : WetCyan, InfoX, RY + 92.0f, InfoW * FMath::Clamp(T.ErsBattery01, 0.0f, 1.0f), 14.0f);
		DrawText(FString::Printf(TEXT("ERS %d%% [B] | TC %d | BB %d%%"), FMath::RoundToInt(T.ErsBattery01 * 100.0f), T.TractionControlLevel, FMath::RoundToInt(T.FrontBrakeBiasPct)), TextWhite, InfoX + 4.0f, RY + 92.0f, SmallFont, 0.70f);
	}
	else
	{
		DrawText(FString::Printf(TEXT("TC: %s  |  BIAS %d%% F"),
			T.TractionControlLevel == 0 ? TEXT("OFF") : *FString::Printf(TEXT("MAP %d"), T.TractionControlLevel),
			FMath::RoundToInt(T.FrontBrakeBiasPct)), TextWhite, InfoX, RY + 92.0f, SmallFont, 0.78f);
	}

	// Crisp Throttle (Green) & Brake (Crimson) Dual Input Bars
	const float PedalY = RY + 118.0f;
	DrawText(TEXT("THR"), FLinearColor(0.18f, 0.88f, 0.44f, 1.0f), InfoX, PedalY - 2.0f, SmallFont, 0.70f);
	DrawRect(FLinearColor(0.10f, 0.12f, 0.16f, 0.95f), InfoX + 32.0f, PedalY, InfoW - 32.0f, 9.0f);
	DrawRect(FLinearColor(0.16f, 0.88f, 0.44f, 1.0f), InfoX + 32.0f, PedalY, (InfoW - 32.0f) * FMath::Clamp(Throttle01, 0.0f, 1.0f), 9.0f);

	DrawText(TEXT("BRK"), FLinearColor(0.96f, 0.24f, 0.22f, 1.0f), InfoX, PedalY + 14.0f, SmallFont, 0.70f);
	DrawRect(FLinearColor(0.10f, 0.12f, 0.16f, 0.95f), InfoX + 32.0f, PedalY + 16.0f, InfoW - 32.0f, 9.0f);
	DrawRect(FLinearColor(0.96f, 0.22f, 0.20f, 1.0f), InfoX + 32.0f, PedalY + 16.0f, (InfoW - 32.0f) * FMath::Clamp(Brake01, 0.0f, 1.0f), 9.0f);

	// Bottom micro-telemetry mode strip (RAW PRO / OPTICS)
	const FString ModeBadge = FString::Printf(TEXT("%s  •  OPTICS: %s  •  FUEL %.1fkg"),
		bRawPro ? TEXT("RAW PRO") : TEXT("PRO SIM"),
		bOpticsOn ? TEXT("CINEMA") : TEXT("FLAT"),
		T.FuelRemainingKg);
	DrawText(ModeBadge, TextMuted, InfoX, RY + 150.0f, SmallFont, 0.72f);
}

void AVesperaBroadcastHUD::DrawCarSilhouetteThermals(float LX, float LY, float LW, float LH, const FVesperaLiveTelemetry& T, float DownforceKgf, const FString& CarTitle, const FString& CamLabel)
{
	UFont* SmallFont = GEngine->GetSmallFont();
	UFont* MedFont = GEngine->GetMediumFont();
	const FLinearColor TextWhite(0.96f, 0.97f, 0.99f, 1.0f);
	const FLinearColor TextMuted(0.60f, 0.65f, 0.72f, 1.0f);

	DrawFrostedGlassPanel(LX, LY, LW, LH, FLinearColor(1.0f, 1.0f, 1.0f, 0.22f));

	DrawText(CarTitle, TextWhite, LX + 14.0f, LY + 10.0f, MedFont, 0.92f);
	DrawText(FString::Printf(TEXT("CAM: %s  •  SLICKS %d%%  •  AERO %d kgf"), *CamLabel, FMath::RoundToInt(T.TireWearRemaining01 * 100.0f), FMath::RoundToInt(DownforceKgf)),
		TextMuted, LX + 14.0f, LY + 30.0f, SmallFont, 0.76f);

	// 1. Graphic Overhead Car Silhouette + 4-Corner Thermal Tires & Brake Calipers (Left side)
	const float CarCX = LX + 98.0f;
	const float CarCY = LY + 92.0f;
	const FLinearColor ChassisOutline(0.42f, 0.48f, 0.56f, 0.85f);
	const FLinearColor ChassisFill(0.10f, 0.13f, 0.18f, 0.88f);

	// Overhead chassis core, front splitter, cockpit glass, rear wing
	DrawRect(ChassisFill, CarCX - 18.0f, CarCY - 36.0f, 36.0f, 72.0f);
	DrawRect(ChassisOutline, CarCX - 20.0f, CarCY - 38.0f, 40.0f, 4.0f);  // Front splitter
	DrawRect(FLinearColor(0.22f, 0.28f, 0.36f, 0.90f), CarCX - 11.0f, CarCY - 14.0f, 22.0f, 26.0f); // Cockpit canopy
	DrawRect(ChassisOutline, CarCX - 22.0f, CarCY + 34.0f, 44.0f, 5.0f);  // Rear GT3 wing
	// Axles connecting wheels
	DrawLine(CarCX - 28.0f, CarCY - 22.0f, CarCX + 28.0f, CarCY - 22.0f, ChassisOutline, 2.0f);
	DrawLine(CarCX - 28.0f, CarCY + 22.0f, CarCX + 28.0f, CarCY + 22.0f, ChassisOutline, 2.0f);

	// 4 Corner Wheels (0=FL, 1=FR, 2=RL, 3=RR) with live thermal colors + exact °C & brake °C!
	const float WheelOX[4] = { -32.0f, 20.0f, -32.0f, 20.0f };
	const float WheelOY[4] = { -32.0f, -32.0f, 12.0f, 12.0f };
	const float LabelOX[4] = { -82.0f, 38.0f, -82.0f, 38.0f };
	const TCHAR* CornerTag[4] = { TEXT("FL"), TEXT("FR"), TEXT("RL"), TEXT("RR") };

	for (int32 i = 0; i < 4; ++i)
	{
		const float TireT = T.TireTempC.IsValidIndex(i) ? T.TireTempC[i] : 78.0f;
		const float BrakeT = T.BrakeRotorTempC.IsValidIndex(i) ? T.BrakeRotorTempC[i] : 140.0f;
		const float WX = CarCX + WheelOX[i];
		const float WY = CarCY + WheelOY[i];

		// Tire block colored by real tire thermal model
		DrawRect(GetTireThermalColor(TireT), WX, WY, 12.0f, 22.0f);
		// Inner brake rotor thermal bar
		const float BX = (i % 2 == 0) ? (WX + 13.0f) : (WX - 4.0f);
		DrawRect(GetBrakeThermalColor(BrakeT), BX, WY + 3.0f, 3.0f, 16.0f);

		DrawText(FString::Printf(TEXT("%s %dC"), CornerTag[i], FMath::RoundToInt(TireT)), TextWhite, CarCX + LabelOX[i], WY, SmallFont, 0.78f);
		DrawText(FString::Printf(TEXT("B %dC"), FMath::RoundToInt(BrakeT)), GetBrakeThermalColor(BrakeT), CarCX + LabelOX[i], WY + 11.0f, SmallFont, 0.70f);
	}

	// 2. Live 2D G-Force Circle Plot (Right side of bottom-left panel)
	const float GCX = LX + LW - 76.0f;
	const float GCY = LY + 90.0f;
	const float GRad = 38.0f;
	const FLinearColor RingCol(1.0f, 1.0f, 1.0f, 0.18f);
	for (int32 s = 0; s < 24; ++s)
	{
		const float A0 = (s / 24.0f) * TWO_PI;
		const float A1 = ((s + 1) / 24.0f) * TWO_PI;
		DrawLine(GCX + FMath::Cos(A0) * GRad, GCY + FMath::Sin(A0) * GRad, GCX + FMath::Cos(A1) * GRad, GCY + FMath::Sin(A1) * GRad, RingCol, 1.4f);
		DrawLine(GCX + FMath::Cos(A0) * GRad * 0.5f, GCY + FMath::Sin(A0) * GRad * 0.5f, GCX + FMath::Cos(A1) * GRad * 0.5f, GCY + FMath::Sin(A1) * GRad * 0.5f, FLinearColor(1.0f, 1.0f, 1.0f, 0.09f), 1.0f);
	}
	DrawLine(GCX - GRad, GCY, GCX + GRad, GCY, RingCol, 1.0f);
	DrawLine(GCX, GCY - GRad, GCX, GCY + GRad, RingCol, 1.0f);

	// Live G-ball clamped to 3.0G circle
	const float DotX = GCX + FMath::Clamp(T.LateralG / 3.0f, -1.0f, 1.0f) * (GRad - 4.0f);
	const float DotY = GCY - FMath::Clamp(T.LongitudinalG / 3.0f, -1.0f, 1.0f) * (GRad - 4.0f);
	DrawLine(GCX, GCY, DotX, DotY, FLinearColor(0.96f, 0.24f, 0.20f, 0.65f), 2.0f);
	DrawRect(FLinearColor(1.0f, 0.28f, 0.18f, 1.0f), DotX - 4.0f, DotY - 4.0f, 8.0f, 8.0f);

	DrawText(FString::Printf(TEXT("LAT %+.1fG"), T.LateralG), TextMuted, GCX - 38.0f, LY + 132.0f, SmallFont, 0.70f);
	DrawText(FString::Printf(TEXT("LON %+.1fG"), T.LongitudinalG), TextMuted, GCX + 12.0f, LY + 132.0f, SmallFont, 0.70f);

	// Concise bottom control ribbon (fits cleanly inside 418px panel with zero clipping)
	DrawText(TEXT("1/2/3 Car | Q/E Shift | C Cam | G Dyno | V HUD | ESC"), TextMuted, LX + 14.0f, LY + LH - 19.0f, SmallFont, 0.72f);
}

void AVesperaBroadcastHUD::DrawHUD()
{
	Super::DrawHUD();
	if (!Canvas || !GEngine)
	{
		return;
	}

	// Ensure Main Menu opens cleanly on frame 1 AND auto-open FIA Classification screen on Checkered Flag!
	if (AVesperaRaceGameState* RGS = GetWorld() ? GetWorld()->GetGameState<AVesperaRaceGameState>() : nullptr)
	{
		if (RGS->RacePhase == EVesperaRacePhase::MainMenuOrbit && ActiveMenuScreen == EVesperaMenuScreen::None)
		{
			ShowMenuScreen(EVesperaMenuScreen::MainMenu);
		}
		if (RGS->RacePhase == EVesperaRacePhase::Finished && !bShownFinishedOverlay)
		{
			bShownFinishedOverlay = true;
			ShowMenuScreen(EVesperaMenuScreen::RaceFinished);
		}
	}

	AVesperaRaceGameState* MenuCheckRGS = GetWorld() ? GetWorld()->GetGameState<AVesperaRaceGameState>() : nullptr;
	const bool bInGaragePhase = (MenuCheckRGS && MenuCheckRGS->RacePhase == EVesperaRacePhase::FactoryGarage);
	const bool bInMainMenuOrbit = (MenuCheckRGS && MenuCheckRGS->RacePhase == EVesperaRacePhase::MainMenuOrbit);
	const bool bSuppressDrivingHud =
		ActiveMenuScreen == EVesperaMenuScreen::MainMenu ||
		ActiveMenuScreen == EVesperaMenuScreen::Credits ||
		ActiveMenuScreen == EVesperaMenuScreen::FactorySetupDyno ||
		ActiveMenuScreen == EVesperaMenuScreen::RaceFinished ||
		(ActiveMenuScreen == EVesperaMenuScreen::Settings && bInMainMenuOrbit) ||
		bInGaragePhase;
	if (bSuppressDrivingHud)
	{
		DrawPitRadioCommsBar(Canvas->ClipX, Canvas->ClipY);
		return; // Clean unobstructed showcase / Settings / Credits / Factory Dyno Bay view!
	}
	if (bHudHiddenByPlayer)
	{
		// Pure immersion / RAW PRO zero-HUD mode (keep optical rain in WET mode + start lights + Pit Radio!)
		if (AVesperaRaceGameState* RGS = GetWorld() ? GetWorld()->GetGameState<AVesperaRaceGameState>() : nullptr)
		{
			if (RGS->bWetAtmosphereActive)
			{
				DrawOpticalRainOverlay(Canvas->ClipX, Canvas->ClipY, 120.0f, 0.0f);
			}
			if (RGS->StartLightsLit > 0 || RGS->LightsOutBannerTimer > 0.0f)
			{
				DrawStartLightsOverlay(Canvas->ClipX, Canvas->ClipY, RGS->StartLightsLit, RGS->LightsOutBannerTimer);
			}
		}
		DrawPitRadioCommsBar(Canvas->ClipX, Canvas->ClipY);
		return;
	}

	FVesperaLiveTelemetry T;
	float DownforceKgf = 0.0f;
	float Throttle01 = 0.0f;
	float Brake01 = 0.0f;
	bool bRawPro = false;
	bool bOpticsOn = true;
	FString CarTitle = TEXT("BMW M4 GT3 (G82)");
	FString CamLabel = TEXT("CHASE");

	if (UGameInstance* GI = GetGameInstance())
	{
		if (UVesperaTelemetrySubsystem* Sub = GI->GetSubsystem<UVesperaTelemetrySubsystem>())
		{
			T = Sub->LiveTelemetry;
		}
		if (UVesperaGameInstance* VGI = Cast<UVesperaGameInstance>(GI))
		{
			bOpticsOn = VGI->bEnableBroadcastOptics;
		}
	}

	if (AVesperaRaceVehicle* Veh = Cast<AVesperaRaceVehicle>(GetOwningPawn()))
	{
		if (Veh->VehicleSpec)
		{
			CarTitle = Veh->VehicleSpec->DisplayName.ToString();
		}
		if (Veh->AeroThermal)
		{
			DownforceKgf = Veh->AeroThermal->CurrentDownforceN / 9.81f;
		}
		if (Veh->DriveAssembly)
		{
			Throttle01 = Veh->DriveAssembly->GetThrottleValue();
			Brake01 = Veh->DriveAssembly->GetBrakeValue();
		}
		bRawPro = Veh->bRawProMode;
		if (Veh->ActiveCameraMode == EVesperaCameraMode::Cockpit) CamLabel = TEXT("COCKPIT");
		else if (Veh->ActiveCameraMode == EVesperaCameraMode::BonnetTCam) CamLabel = (T.ActiveCarSlot == 2) ? TEXT("F1 T-CAM") : TEXT("HOOD CAM");
		else if (Veh->ActiveCameraMode == EVesperaCameraMode::TVTrackside) CamLabel = TEXT("TV CRANE");
		else CamLabel = TEXT("CHASE");
	}

	const float W = Canvas->ClipX;
	const float H = Canvas->ClipY;
	UFont* SmallFont = GEngine->GetSmallFont();
	const FLinearColor AccentRed(0.90f, 0.16f, 0.18f, 1.0f);
	const FLinearColor WetCyan(0.18f, 0.76f, 0.98f, 1.0f);
	const FLinearColor TextWhite(0.96f, 0.97f, 0.99f, 1.0f);
	const FLinearColor TextMuted(0.60f, 0.65f, 0.72f, 1.0f);

	// 0. Live Optical Rainfall Parallax Overlay in WET Storm Mode (before HUD panels so UI stays 100% crisp!)
	if (T.bWetWeather)
	{
		DrawOpticalRainOverlay(W, H, T.SpeedKmh, T.LateralG);
	}

	// 1. FIA Start Lights + Pit-Radio Comms Bar + Timing/Tower + Circuit Minimap
	AVesperaRaceGameState* RGS = GetWorld() ? GetWorld()->GetGameState<AVesperaRaceGameState>() : nullptr;
	if (RGS)
	{
		DrawStartLightsOverlay(W, H, RGS->StartLightsLit, RGS->LightsOutBannerTimer);
	}
	DrawPitRadioCommsBar(W, H);
	DrawTimingAndPositionTower(W, H);
	DrawCircuitMinimap(W, H);

	if (T.bInPitService)
	{
		DrawFrostedGlassPanel((W - 290.0f) * 0.5f, 88.0f, 290.0f, 34.0f, FLinearColor(0.14f, 0.90f, 0.44f, 1.0f));
		DrawText(TEXT("PIT SERVICE: FRESH SLICKS & FUEL"), FLinearColor(0.18f, 0.94f, 0.50f, 1.0f), (W - 252.0f) * 0.5f, 98.0f, SmallFont, 0.90f);
	}

	// 1. TOP-RIGHT FIA FLAG & WEATHER STATUS (Compact Race Essential Pill by default; Full Telemetry on [V]!)
	const UVesperaGameInstance* VGI = Cast<UVesperaGameInstance>(GetGameInstance());
	const bool bCompactHud = VGI ? VGI->bCompactRaceHud : true;
	const bool bDevLabRoster = VGI && VGI->bEnableDevLabRoster;

	const EVesperaFlagState FlagNow = RGS ? RGS->ActiveFlagState : EVesperaFlagState::Green;
	FLinearColor FlagCol(0.14f, 0.82f, 0.40f, 1.0f);
	const TCHAR* FlagText = TEXT("GREEN");
	if (RGS && RGS->RacePhase == EVesperaRacePhase::Countdown) { FlagCol = FLinearColor(0.96f, 0.64f, 0.12f, 1.0f); FlagText = TEXT("GRID"); }
	else if (FlagNow == EVesperaFlagState::Yellow) { FlagCol = FLinearColor(0.98f, 0.78f, 0.10f, 1.0f); FlagText = TEXT("YELLOW"); }
	else if (FlagNow == EVesperaFlagState::Blue) { FlagCol = FLinearColor(0.18f, 0.62f, 0.98f, 1.0f); FlagText = TEXT("BLUE"); }
	else if (FlagNow == EVesperaFlagState::Red) { FlagCol = FLinearColor(0.95f, 0.16f, 0.16f, 1.0f); FlagText = TEXT("RED"); }

	if (bCompactHud)
	{
		const float PillW = 164.0f;
		const float PillH = 34.0f;
		const float PX = W - PillW - 32.0f;
		const float PY = 24.0f;
		DrawFrostedGlassPanel(PX, PY, PillW, PillH, T.bWetWeather ? WetCyan : FlagCol);
		DrawRect(FlagCol, PX + 10.0f, PY + 7.0f, 76.0f, 20.0f);
		DrawText(FlagText, FLinearColor::Black, PX + 24.0f, PY + 10.0f, SmallFont, 0.80f);
		DrawRect(T.bWetWeather ? WetCyan : FLinearColor(0.14f, 0.17f, 0.22f, 0.92f), PX + 94.0f, PY + 7.0f, 60.0f, 20.0f);
		DrawText(T.bWetWeather ? TEXT("WET") : TEXT("DRY"), T.bWetWeather ? FLinearColor::Black : TextWhite, PX + 109.0f, PY + 10.0f, SmallFont, 0.80f);
	}
	else
	{
		const float TPanelW = 446.0f;
		const float TPanelH = 76.0f;
		const float TX = W - TPanelW - 32.0f;
		const float TY = 24.0f;

		DrawFrostedGlassPanel(TX, TY, TPanelW, TPanelH, T.bWetWeather ? WetCyan : AccentRed);

		if (bDevLabRoster)
		{
			const TCHAR* RosterLabels[3] = { TEXT("[1] M4 GT3"), TEXT("[2] F1-26"), TEXT("[3] 911 GT3") };
			for (int32 r = 0; r < 3; ++r)
			{
				const bool bActive = (T.ActiveCarSlot == (r + 1));
				const float TabX = TX + 12.0f + r * 92.0f;
				DrawRect(bActive ? AccentRed : FLinearColor(0.09f, 0.11f, 0.15f, 0.90f), TabX, TY + 10.0f, 86.0f, 22.0f);
				DrawText(RosterLabels[r], bActive ? TextWhite : TextMuted, TabX + 7.0f, TY + 14.0f, SmallFont, 0.78f);
			}
		}
		else
		{
			DrawRect(AccentRed, TX + 12.0f, TY + 10.0f, 268.0f, 22.0f);
			DrawText(TEXT("911 GT3 RS (992) ONE-MAKE CUP"), TextWhite, TX + 22.0f, TY + 14.0f, SmallFont, 0.80f);
		}

		DrawRect(FlagCol, TX + 294.0f, TY + 10.0f, 76.0f, 22.0f);
		DrawText(FlagText, FLinearColor::Black, TX + 308.0f, TY + 14.0f, SmallFont, 0.82f);

		const float WxX = TX + 378.0f;
		DrawRect(T.bWetWeather ? WetCyan : FLinearColor(0.14f, 0.17f, 0.22f, 0.92f), WxX, TY + 10.0f, 56.0f, 22.0f);
		DrawText(T.bWetWeather ? TEXT("WET") : TEXT("DRY"), T.bWetWeather ? FLinearColor::Black : TextWhite, WxX + 14.0f, TY + 14.0f, SmallFont, 0.84f);

		const FString Zero100Str = (T.LastZeroToHundredSec > 0.1f) ? FString::Printf(TEXT("0-100: %.2fs"), T.LastZeroToHundredSec) : TEXT("0-100: --");
		const FString BrakeStr = (T.LastHundredToZeroMeters > 0.5f) ? FString::Printf(TEXT("100-0: %.1fm"), T.LastHundredToZeroMeters) : TEXT("100-0: --");
		const FString PeakGStr = FString::Printf(TEXT("PEAK LAT: %.2fG"), T.PeakLateralG);
		const FString GripStr = FString::Printf(TEXT("GRIP: %d%%"), FMath::RoundToInt(T.AverageThermalGripMult * 100.0f));

		DrawText(Zero100Str, TextWhite, TX + 14.0f, TY + 46.0f, SmallFont, 0.84f);
		DrawText(BrakeStr, TextWhite, TX + 124.0f, TY + 46.0f, SmallFont, 0.84f);
		DrawText(PeakGStr, TextMuted, TX + 236.0f, TY + 46.0f, SmallFont, 0.84f);
		DrawText(GripStr, T.bWetWeather ? WetCyan : FLinearColor(0.18f, 0.88f, 0.46f, 1.0f), TX + 358.0f, TY + 46.0f, SmallFont, 0.84f);
	}

	// 2. BOTTOM-RIGHT FROSTED-GLASS CURVED 42-SEGMENT ARC TACHOMETER
	const float RPanelW = 412.0f;
	const float RPanelH = 178.0f;
	DrawCurvedArcTachometer(W - RPanelW - 32.0f, H - RPanelH - 24.0f, RPanelW, RPanelH, T, Throttle01, Brake01, bRawPro, bOpticsOn);

	// 3. BOTTOM-LEFT THERMALS (Compact 4-Corner Bar in Essential HUD; Full Silhouette + G-Plot when [V] toggled!)
	if (bCompactHud)
	{
		const float CW = 296.0f;
		const float CH = 82.0f;
		const float CX = 32.0f;
		const float CY = H - CH - 24.0f;
		DrawFrostedGlassPanel(CX, CY, CW, CH, FLinearColor(1.0f, 1.0f, 1.0f, 0.22f));
		DrawText(CarTitle, TextWhite, CX + 12.0f, CY + 8.0f, SmallFont, 0.84f);
		DrawText(FString::Printf(TEXT("%s  |  AERO %d kgf  |  [V] FULL"), *CamLabel, FMath::RoundToInt(DownforceKgf)), TextMuted, CX + 12.0f, CY + 24.0f, SmallFont, 0.72f);
		static const TCHAR* MiniCorner[4] = { TEXT("FL"), TEXT("FR"), TEXT("RL"), TEXT("RR") };
		for (int32 c = 0; c < 4; ++c)
		{
			const float TireT = T.TireTempC.IsValidIndex(c) ? T.TireTempC[c] : 78.0f;
			const float BrakeT = T.BrakeRotorTempC.IsValidIndex(c) ? T.BrakeRotorTempC[c] : 140.0f;
			const float BX = CX + 12.0f + c * 69.0f;
			const float BY = CY + 46.0f;
			DrawRect(FLinearColor(0.08f, 0.10f, 0.14f, 0.90f), BX, BY, 62.0f, 24.0f);
			DrawRect(GetTireThermalColor(TireT), BX, BY, 4.0f, 24.0f);
			DrawRect(GetBrakeThermalColor(BrakeT), BX + 59.0f, BY, 3.0f, 24.0f);
			DrawText(FString::Printf(TEXT("%s %dC"), MiniCorner[c], FMath::RoundToInt(TireT)), TextWhite, BX + 8.0f, BY + 5.0f, SmallFont, 0.74f);
		}
	}
	else
	{
		const float LPanelW = 418.0f;
		const float LPanelH = 174.0f;
		DrawCarSilhouetteThermals(32.0f, H - LPanelH - 24.0f, LPanelW, LPanelH, T, DownforceKgf, CarTitle, CamLabel);
	}
}
