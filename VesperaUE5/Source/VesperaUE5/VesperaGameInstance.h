#pragma once

#include "CoreMinimal.h"
#include "Engine/GameInstance.h"
#include "VesperaGameInstance.generated.h"

UENUM(BlueprintType)
enum class EVesperaSessionMode : uint8
{
	QuickRace      UMETA(DisplayName = "Quick Race (6 Cars)"),
	Hotlap         UMETA(DisplayName = "Hotlap Time Attack"),
	FreePractice   UMETA(DisplayName = "Free Practice"),
	ProvingGround  UMETA(DisplayName = "400m Skidpad & Runway")
};

UENUM(BlueprintType)
enum class EVesperaWeekendDay : uint8
{
	FridayShakedown    UMETA(DisplayName = "FRI — Damp Shakedown"),
	SaturdayQualifying UMETA(DisplayName = "SAT — Qualifying Shootout"),
	SundayFeature      UMETA(DisplayName = "SUN — Feature Race")
};

UENUM(BlueprintType)
enum class EVesperaTimeOfDay : uint8
{
	BroadcastDay  UMETA(DisplayName = "Broadcast Day"),
	GoldenSunset  UMETA(DisplayName = "Golden Sunset"),
	FloodlitNight UMETA(DisplayName = "Floodlit Night")
};

/**
 * Persistent Production GameInstance holding session configuration, user graphics/steering/audio settings,
 * and cross-level menu flow (GP Circuit <-> Proving Ground).
 */
UCLASS()
class VESPERAUE5_API UVesperaGameInstance : public UGameInstance
{
	GENERATED_BODY()

public:
	virtual void Init() override;
	virtual void Shutdown() override;

	UPROPERTY(BlueprintReadWrite, Category = "Vespera|Session")
	EVesperaSessionMode SelectedSessionMode = EVesperaSessionMode::QuickRace;

	UPROPERTY(BlueprintReadWrite, Category = "Vespera|Session")
	int32 SelectedCarSlot = 1; // 1 = BMW M4 GT3, 2 = Apex F1-26, 3 = Porsche 911 GT3 RS (992)

	UPROPERTY(BlueprintReadWrite, Category = "Vespera|Session")
	int32 SelectedRaceLaps = 3;

	UPROPERTY(BlueprintReadWrite, Category = "Vespera|Session")
	bool bSelectedWetWeather = false;

	UPROPERTY(BlueprintReadWrite, Category = "Vespera|Session")
	EVesperaTimeOfDay SelectedTimeOfDay = EVesperaTimeOfDay::BroadcastDay;

	UPROPERTY(BlueprintReadWrite, Category = "Vespera|Session")
	bool bShowMainMenuOnLoad = true;

	// User Hardware & Driving Settings (persisted to VesperaSettings.json)
	UPROPERTY(BlueprintReadWrite, Category = "Vespera|Settings")
	int32 GraphicsQualityPreset = 2; // 0 = Low, 1 = Medium 60FPS, 2 = High Lumen [Default]

	UPROPERTY(BlueprintReadWrite, Category = "Vespera|Settings")
	int32 ResolutionScalePct = 100; // 75, 85, 100

	UPROPERTY(BlueprintReadWrite, Category = "Vespera|Settings")
	int32 FrameRateLimit = 60; // 60, 90, 120, 0 (Unlimited)

	UPROPERTY(BlueprintReadWrite, Category = "Vespera|Settings")
	float SteeringSensitivity = 1.0f; // 0.7 .. 1.4

	UPROPERTY(BlueprintReadWrite, Category = "Vespera|Settings")
	float MasterAudioVolume = 0.85f; // 0.0 .. 1.0

	UPROPERTY(BlueprintReadWrite, Category = "Vespera|Settings")
	bool bEnableUdpTelemetry = true;

	UPROPERTY(BlueprintReadWrite, Category = "Vespera|Settings")
	bool bEnableBroadcastOptics = true;

	UPROPERTY(BlueprintReadWrite, Category = "Vespera|Settings")
	bool bAutoGearbox = false; // Manual sequential/PDK by default (toggleable in Settings)

	UPROPERTY(BlueprintReadWrite, Category = "Vespera|Settings")
	bool bEnableDevLabRoster = true; // Full 3-car roster (BMW M4 GT3, Apex F1-26, Porsche 911 GT3 RS) unlocked

	UPROPERTY(BlueprintReadWrite, Category = "Vespera|Settings")
	bool bCompactRaceHud = false; // Full Motorsport Broadcast HUD by default (toggleable with V)

	// Grounded 72-Hour Race Weekend + Persistent Physical Chassis Scars + Factory Garage Rollout
	UPROPERTY(BlueprintReadWrite, Category = "Vespera|Weekend")
	bool bWeekendStoryMode = false;

	UPROPERTY(BlueprintReadWrite, Category = "Vespera|Weekend")
	EVesperaWeekendDay CurrentWeekendDay = EVesperaWeekendDay::FridayShakedown;

	UPROPERTY(BlueprintReadWrite, Category = "Vespera|Weekend")
	int32 QualifyingGridSlot = 6; // 1..6 starting slot earned in Saturday Qualifying for Sunday Feature

	UPROPERTY(BlueprintReadWrite, Category = "Vespera|Weekend")
	float QualifyingBestLapSec = 0.0f;

	UPROPERTY(BlueprintReadWrite, Category = "Vespera|Weekend")
	bool bHasCarbonRepairScar = false;

	UPROPERTY(BlueprintReadWrite, Category = "Vespera|Weekend")
	float ChassisRepairBallastKg = 0.0f;

	UPROPERTY(BlueprintReadWrite, Category = "Vespera|Weekend")
	bool bLaunchIntoFactoryGarage = false;

	UFUNCTION(BlueprintCallable, Category = "Vespera|Settings")
	void ApplyUserSettings();

	UFUNCTION(BlueprintCallable, Category = "Vespera|Settings")
	void SaveSettingsToDisk() const;

	UFUNCTION(BlueprintCallable, Category = "Vespera|Settings")
	void LoadSettingsFromDisk();

	UFUNCTION(BlueprintCallable, Category = "Vespera|Session")
	void LaunchSelectedSession(UWorld* CurrentWorld);

private:
	void OnPostLoadMapWithWorld(UWorld* LoadedWorld);
	FDelegateHandle PostLoadMapHandle;
};
