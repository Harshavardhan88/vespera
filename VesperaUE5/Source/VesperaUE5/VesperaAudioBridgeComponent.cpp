#include "VesperaAudioBridgeComponent.h"

UVesperaAudioBridgeComponent::UVesperaAudioBridgeComponent()
{
	PrimaryComponentTick.bCanEverTick = false;
}

void UVesperaAudioBridgeComponent::PushLiveTelemetry(const FVesperaLiveTelemetry& Telemetry, float DeltaTime)
{
	const float Alpha = FMath::Clamp(DeltaTime * ParameterSmoothingHz, 0.0f, 1.0f);
	const float FastAlpha = FMath::Clamp(DeltaTime * 28.0f, 0.0f, 1.0f);

	SmoothedRpm = FMath::Lerp(SmoothedRpm, Telemetry.EngineRpm, Alpha);
	SmoothedLoad = FMath::Lerp(SmoothedLoad, Telemetry.EngineLoad, Alpha);
	SmoothedBoost = FMath::Lerp(SmoothedBoost, Telemetry.TurboBoostBar, Alpha);
	SmoothedGearboxKmh = FMath::Lerp(SmoothedGearboxKmh, Telemetry.DrivetrainSpeedKmh, Alpha);
	SmoothedTireSlip = FMath::Lerp(SmoothedTireSlip, Telemetry.MaxTireSlip, Alpha);
	SmoothedKerb = FMath::Lerp(SmoothedKerb, Telemetry.KerbIntensity, FastAlpha);
	SmoothedWetSpray = FMath::Lerp(SmoothedWetSpray, Telemetry.WetSprayIntensity, Alpha);
	SmoothedGravel = FMath::Lerp(SmoothedGravel, Telemetry.GravelIntensity, FastAlpha);

	OnAudioParamsUpdated.Broadcast(
		SmoothedRpm,
		SmoothedLoad,
		SmoothedBoost,
		SmoothedGearboxKmh,
		SmoothedTireSlip,
		Telemetry.CockpitOcclusion,
		SmoothedKerb,
		SmoothedWetSpray,
		SmoothedGravel
	);
}
