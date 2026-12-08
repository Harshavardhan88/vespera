#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameStateBase.h"
#include "VesperaGameInstance.h"
#include "VesperaRaceGameState.generated.h"

class AVesperaRaceVehicle;
class AVesperaCircuitSpline;
class APointLight;
class UHierarchicalInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;

USTRUCT(BlueprintType)
struct FVesperaTrackWearMark
{
	GENERATED_BODY()

	// 0 = Permanent Lockup Skidmark, 1 = Barrier Paint Scrape, 2 = Dragged Gravel Spill on Asphalt (reduces grip!)
	UPROPERTY()
	int32 MarkType = 0;

	UPROPERTY()
	FVector LocationCm = FVector::ZeroVector;

	UPROPERTY()
	float YawDeg = 0.0f;

	UPROPERTY()
	float Scale = 1.0f;
};

UENUM(BlueprintType)
enum class EVesperaFlagState : uint8
{
	Green,
	Yellow,
	Blue,
	Red
};

USTRUCT(BlueprintType)
struct FVesperaPitRadioTransmission
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly)
	FString SpeakerName; // "HEINRICH", "NADIA", or "MARCO"

	UPROPERTY(BlueprintReadOnly)
	FString RoleTag;     // "CHIEF ENGINEER", "RACE STRATEGIST", "LEAD MECHANIC"

	UPROPERTY(BlueprintReadOnly)
	FString Message;

	UPROPERTY(BlueprintReadOnly)
	float TimeRemainingSec = 0.0f;

	UPROPERTY(BlueprintReadOnly)
	FLinearColor AccentColor = FLinearColor(0.88f, 0.16f, 0.18f, 1.0f);
};

UENUM(BlueprintType)
enum class EVesperaRacePhase : uint8
{
	MainMenuOrbit,
	FactoryGarage,
	Countdown,
	Racing,
	Finished
};

USTRUCT(BlueprintType)
struct FVesperaRacerTiming
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly)
	TWeakObjectPtr<AVesperaRaceVehicle> Vehicle;

	UPROPERTY(BlueprintReadOnly)
	FString DriverName = TEXT("DRIVER");

	UPROPERTY(BlueprintReadOnly)
	FString CarShortCode = TEXT("BMW");

	UPROPERTY(BlueprintReadOnly)
	int32 CarSlotId = 1;

	UPROPERTY(BlueprintReadOnly)
	bool bIsPlayer = false;

	UPROPERTY(BlueprintReadOnly)
	int32 RacePosition = 1;

	UPROPERTY(BlueprintReadOnly)
	int32 CurrentLap = 1;

	UPROPERTY(BlueprintReadOnly)
	int32 CompletedLaps = 0;

	UPROPERTY(BlueprintReadOnly)
	int32 CurrentSector = 1;

	UPROPERTY(BlueprintReadOnly)
	float TrackDistanceM = 0.0f;

	UPROPERTY(BlueprintReadOnly)
	float PrevTrackDistanceM = 0.0f;

	UPROPERTY(BlueprintReadOnly)
	float TotalProgressM = 0.0f;

	UPROPERTY(BlueprintReadOnly)
	int32 LastSplineHintIdx = -1;

	UPROPERTY(BlueprintReadOnly)
	float CurrentLapTimeSec = 0.0f;

	UPROPERTY(BlueprintReadOnly)
	float CurrentSectorStartTimeSec = 0.0f;

	UPROPERTY(BlueprintReadOnly)
	float LastLapTimeSec = 0.0f;

	UPROPERTY(BlueprintReadOnly)
	float BestLapTimeSec = 0.0f;

	float SectorTimesSec[3] = { 0.0f, 0.0f, 0.0f };

	float BestSectorTimesSec[3] = { 0.0f, 0.0f, 0.0f };

	UPROPERTY(BlueprintReadOnly)
	bool bCurrentLapValid = true;

	UPROPERTY(BlueprintReadOnly)
	bool bLastCompletedLapValid = false;

	// Monotonic sector bitmask: bit0 = S1 entered, bit1 = S1->S2 passed, bit2 = S2->S3 passed
	uint8 PassedSectorMask = 1;

	float ForwardProgressAccumM = 0.0f;
	float SmoothedSpeedMs = 48.0f;

	UPROPERTY(BlueprintReadOnly)
	bool bOffTrackNow = false;

	UPROPERTY(BlueprintReadOnly)
	float LiveDeltaSec = 0.0f;

	UPROPERTY(BlueprintReadOnly)
	float GapToLeaderSec = 0.0f;

	UPROPERTY(BlueprintReadOnly)
	bool bFinished = false;

	UPROPERTY(BlueprintReadOnly)
	float TotalRaceTimeSec = 0.0f;

	// 256-bin distance->time curve for live +/- 0.000s delta calculation
	TArray<float> CurrentLapDistTimeBins;
	TArray<float> BestLapDistTimeBins;
};

/**
 * Authoritative FIA Race Director, Lap/Sector/Delta Timer, Track-Limit Steward,
 * Best-Lap Persistence Manager & Dynamic Time-of-Day Lighting Controller.
 */
UCLASS()
class VESPERAUE5_API AVesperaRaceGameState : public AGameStateBase
{
	GENERATED_BODY()

public:
	AVesperaRaceGameState();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaTime) override;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Session")
	EVesperaSessionMode SessionMode = EVesperaSessionMode::FreePractice;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Session")
	EVesperaRacePhase RacePhase = EVesperaRacePhase::Racing;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Session")
	int32 TotalRaceLaps = 3;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Session")
	int32 StartLightsLit = 0; // 0..5 red lights

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Session")
	float LightsOutBannerTimer = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Session")
	float SessionElapsedSec = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Session")
	EVesperaTimeOfDay ActiveTimeOfDay = EVesperaTimeOfDay::BroadcastDay;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Session")
	EVesperaFlagState ActiveFlagState = EVesperaFlagState::Green;

	// Stage 6 Grounded Narrative ("The Last 72 Hours of Vespera") + Telemetry-Reactive Pit Radio
	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Radio")
	FVesperaPitRadioTransmission ActiveRadio;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Session")
	float PlayerJumpStartPenaltySec = 0.0f;

	void TriggerPitRadio(const FString& Speaker, const FString& RoleTag, const FString& Message, float DurationSec = 6.5f);
	void SetFactoryGarageEquipmentVisible(bool bLaserOn, bool bDynoOn);
	static bool LoadLatestRustCoachCallouts(TArray<FString>& OutCallouts);
	FString GetGroundedWeekendOutcomeSummary(int32 FinalPos) const;

	// Persistent World Wear Memory API (skidmarks, barrier scrapes & dragged gravel reducing grip across sessions!)
	void RecordPersistentWearMark(int32 MarkType, const FVector& WorldLocCm, float YawDeg, float Scale = 1.0f);
	float GetGravelSpillGripMultiplierAt(const FVector& WorldLocCm) const;
	void SaveTrackWearToDisk() const;
	void LoadAndSpawnTrackWearFromDisk();

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Timing")
	TArray<FVesperaRacerTiming> Racers;

	float SessionBestSectorSec[3] = { 0.0f, 0.0f, 0.0f };

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Timing")
	float SessionBestLapSec = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Track")
	TObjectPtr<AVesperaCircuitSpline> ActiveCircuit;

	void RegisterVehicle(AVesperaRaceVehicle* Vehicle, const FString& DriverName, bool bIsPlayer);
	void UnregisterVehicle(AVesperaRaceVehicle* Vehicle);
	void NotifyVehicleReset(AVesperaRaceVehicle* Vehicle);
	void BeginRaceCountdown(int32 NumLaps);
	void SetPhaseImmediate(EVesperaRacePhase NewPhase);
	bool IsStartHoldActive() const { return RacePhase == EVesperaRacePhase::Countdown || RacePhase == EVesperaRacePhase::MainMenuOrbit || RacePhase == EVesperaRacePhase::FactoryGarage; }

	const FVesperaRacerTiming* FindTimingForVehicle(const AVesperaRaceVehicle* Vehicle) const;
	const FVesperaRacerTiming* GetPlayerTiming() const;

	void ApplyTimeOfDayPreset(EVesperaTimeOfDay NewPreset);
	void CycleTimeOfDay();
	void SetWetWeatherAtmosphere(bool bInWet);
	void SetSessionWeather(bool bInWet);

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Session")
	bool bWetAtmosphereActive = false;

	void SavePlayerBestLapToDisk(const FVesperaRacerTiming& PlayerEntry) const;
	void LoadPlayerBestLapFromDisk(FVesperaRacerTiming& PlayerEntry) const;

	static FString FormatLapTime(float TimeSec);

private:
	void UpdateCountdown(float DeltaTime);
	void UpdateAllRacerTiming(float DeltaTime);
	void SortStandingsAndGaps();
	void EnsureNightFloodlights(bool bEnableLights);
	void SpawnInstancedCircuitForest();
	void UpdateSkyDomeTimeOfDay(EVesperaTimeOfDay Preset);
	void UpdateLiveFiaFlagPanels(float DeltaTime);
	void UpdateTelemetryPitRadio(float DeltaTime);
	void SpawnDecalForWearMark(const FVesperaTrackWearMark& Mark);

	float CountdownTimer = 0.0f;
	float LightsOutHoldSec = 0.85f;
	float PostFinishSimTimerSec = 0.0f;
	bool bWaitingForLightsOut = false;
	bool bDeferredSkyRecaptureDone = false;
	bool bSentSessionBriefingRadio = false;
	bool bSearchedCircuitOnce = false;
	bool bSearchedFlagPanelsOnce = false;
	float FlagPulsePhase = 0.0f;
	float WearSaveDirtyTimer = -1.0f;
	float RadioCooldownSec = 0.0f;
	bool bWarnedHotTires = false;
	bool bWarnedHotBrakes = false;
	bool bWarnedLowWear = false;

	UPROPERTY(Transient)
	TArray<TObjectPtr<APointLight>> SpawnedFloodlights;

	UPROPERTY(Transient)
	TObjectPtr<AActor> EcosystemHostActor;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UHierarchicalInstancedStaticMeshComponent>> EcosystemHISMs;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> SkyDomeMID;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> FlagPanelsMID;

	UPROPERTY(Transient)
	TArray<FVesperaTrackWearMark> PersistentWearMarks;

	UPROPERTY(Transient)
	TArray<TObjectPtr<class UDecalComponent>> PersistentWearDecals;

	UPROPERTY(Transient)
	TObjectPtr<class UMaterialInterface> WearSkidMat;

	UPROPERTY(Transient)
	TObjectPtr<class UMaterialInterface> WearScrapeMat;

	UPROPERTY(Transient)
	TObjectPtr<class UMaterialInterface> WearGravelMat;

	bool bPerfLogActive = false;
	float PerfLogDurationSec = 0.0f;
	float PerfLogElapsedSec = 0.0f;
	TArray<float> PerfWarmFrameMs;

	static constexpr int32 DeltaBinCount = 256;
};
