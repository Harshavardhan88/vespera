#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "VesperaTelemetrySubsystem.generated.h"

class FSocket;
class FInternetAddr;

USTRUCT(BlueprintType)
struct FVesperaLiveTelemetry
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	float SpeedKmh = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	float EngineRpm = 1000.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	float RedlineRpm = 8000.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	int32 CurrentGear = 1;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	int32 MaxForwardGears = 6;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	float EngineLoad = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	float TurboBoostBar = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	float DrivetrainSpeedKmh = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	float MaxTireSlip = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	float KerbIntensity = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	float WetSprayIntensity = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	float GravelIntensity = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	float LongitudinalG = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	float LateralG = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	bool bDrsActive = false;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	bool bDrsZoneAvailable = false;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	bool bWetWeather = false;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	int32 ActiveCarSlot = 1; // 1 = BMW M4 GT3, 2 = Apex F1-26, 3 = Porsche 911 GT3 RS

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	float AverageThermalGripMult = 1.0f;

	// M3 Car-Specific Sim Depth Telemetry
	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	float ErsBattery01 = 1.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	bool bErsDeploying = false;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	float FrontBrakeBiasPct = 60.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	int32 TractionControlLevel = 2; // 0 = OFF .. 5 = WET

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	float TireWearRemaining01 = 1.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	float FuelRemainingKg = 45.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	bool bInPitService = false;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	float Throttle01 = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	float Brake01 = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	float SteerMinus1To1 = 0.0f;

	// M1 Circuit & Timing Telemetry (populated cleanly for HUD & Rust UDP!)
	uint32 SessionId = 1;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	float TrackDistanceM = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	int32 CurrentLap = 1;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	int32 CompletedLaps = 0;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	float CurrentLapTimeSec = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	float LastCompletedLapTimeSec = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	bool bLastCompletedLapValid = false;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	float BestLapTimeSec = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	float LiveDeltaSec = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	int32 RacePosition = 1;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	float LastZeroToHundredSec = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	float LastHundredToZeroMeters = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	float PeakLateralG = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	TArray<float> BrakeRotorTempC = { 120.0f, 120.0f, 100.0f, 100.0f };

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	TArray<float> TireTempC = { 78.0f, 78.0f, 80.0f, 80.0f };

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	float CockpitOcclusion = 0.0f;
};

DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FOnVesperaGearShift, int32, NewGear);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FOnVesperaBackfireEvent, float, Intensity);

/**
 * Central 120Hz Telemetry Bus bridging KinetiForge Async Physics -> FMOD Studio, Broadcast HUD,
 * AND non-blocking binary UDP stream (127.0.0.1:20777) for the Rust Vespera Telemetry Server.
 */
UCLASS()
class VESPERAUE5_API UVesperaTelemetrySubsystem : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;

	UPROPERTY(BlueprintReadOnly, Category = "Telemetry")
	FVesperaLiveTelemetry LiveTelemetry;

	UPROPERTY(BlueprintAssignable, Category = "Telemetry|Events")
	FOnVesperaGearShift OnGearShift;

	UPROPERTY(BlueprintAssignable, Category = "Telemetry|Events")
	FOnVesperaBackfireEvent OnBackfireEvent;

	UFUNCTION(BlueprintCallable, Category = "Telemetry")
	void PublishTelemetry(const FVesperaLiveTelemetry& NewData);

	void BumpSessionId();
	uint32 GetActiveSessionId() const { return ActiveSessionId; }

private:
	void InitUdpSocket();
	void ShutdownUdpSocket();
	void StreamUdpPacket(const FVesperaLiveTelemetry& Data);

	FSocket* UdpSocket = nullptr;
	TSharedPtr<FInternetAddr> UdpTargetAddr;
	uint32 UdpPacketSeq = 0;
	uint32 ActiveSessionId = 1;
};
