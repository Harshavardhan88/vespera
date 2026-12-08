#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "VesperaTelemetrySubsystem.h"
#include "VesperaAudioBridgeComponent.generated.h"

DECLARE_DYNAMIC_MULTICAST_DELEGATE_NineParams(
	FOnVesperaAudioParamsUpdated,
	float, EngineRpm,
	float, EngineLoad,
	float, TurboBoostBar,
	float, DrivetrainSpeedKmh,
	float, MaxTireSlip,
	float, CockpitOcclusion,
	float, KerbIntensity,
	float, WetSprayIntensity,
	float, GravelIntensity
);

/**
 * Telemetry -> FMOD Studio 2.03.15 Audio Parameter Bridge.
 * Smooths physical RPM, Engine Load, Boost Pressure, Speed/Wind/Gearbox, Tire Slip, Kerb Rumble,
 * Wet Tire Spray, Gravel Trap Rattle, and Cockpit Occlusion for jitter-free real-time audio modulation.
 */
UCLASS(ClassGroup = (Vespera), meta = (BlueprintSpawnableComponent))
class VESPERAUE5_API UVesperaAudioBridgeComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UVesperaAudioBridgeComponent();

	UPROPERTY(BlueprintAssignable, Category = "Vespera|Audio")
	FOnVesperaAudioParamsUpdated OnAudioParamsUpdated;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Vespera|Audio")
	float ParameterSmoothingHz = 14.0f;

	UFUNCTION(BlueprintCallable, Category = "Vespera|Audio")
	void PushLiveTelemetry(const FVesperaLiveTelemetry& Telemetry, float DeltaTime);

private:
	float SmoothedRpm = 1050.0f;
	float SmoothedLoad = 0.0f;
	float SmoothedBoost = 0.0f;
	float SmoothedGearboxKmh = 0.0f;
	float SmoothedTireSlip = 0.0f;
	float SmoothedKerb = 0.0f;
	float SmoothedWetSpray = 0.0f;
	float SmoothedGravel = 0.0f;
};
