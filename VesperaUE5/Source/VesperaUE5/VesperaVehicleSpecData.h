#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "VesperaVehicleSpecData.generated.h"

UENUM(BlueprintType)
enum class EVesperaEngineArchitecture : uint8
{
	F1_V6_TurboHybrid_90Deg    UMETA(DisplayName = "F1 1.6L 90-Deg V6 Turbo-Hybrid"),
	BMW_S58_Inline6_TwinTurbo  UMETA(DisplayName = "BMW S58 3.0L Inline-6 Twin-Turbo"),
	Porsche_Flat6_Boxer_4L_NA  UMETA(DisplayName = "Porsche 4.0L Flat-6 Boxer NA")
};

USTRUCT(BlueprintType)
struct FPacejkaTireCompoundSpec
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Pacejka MF6.2")
	float StiffnessB = 12.4f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Pacejka MF6.2")
	float ShapeC = 1.65f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Pacejka MF6.2")
	float PeakFrictionMu = 1.85f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Pacejka MF6.2")
	float CurvatureE = -0.35f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Pacejka MF6.2")
	float LoadSensitivitySlope = 0.000045f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Thermal")
	float OptimalTempCelsius = 92.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Thermal")
	float ThermalWindowHalfWidthC = 18.0f;
};

/**
 * Authoritative Motorsport Vehicle Spec DataAsset.
 * Captures real chassis kinematics, Pacejka MF6.2 tire parameters, ground-effect aero + active DRS,
 * 2-way LSD ramps, ceramic brake thermal curves, and combustion acoustic metadata.
 */
UCLASS(BlueprintType)
class VESPERAUE5_API UVesperaVehicleSpecData : public UPrimaryDataAsset
{
	GENERATED_BODY()

public:
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Identity")
	FName VehicleId = "BMW_M4_GT3";

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Identity")
	FText DisplayName = FText::FromString("BMW M4 GT3 (G82)");

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Identity")
	EVesperaEngineArchitecture EngineLayout = EVesperaEngineArchitecture::BMW_S58_Inline6_TwinTurbo;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Chassis & Kinematics")
	float DryMassKg = 1300.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Chassis & Kinematics", meta = (ClampMin = "0.25", ClampMax = "0.65"))
	float FrontWeightDistribution = 0.50f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Chassis & Kinematics", meta = (ClampMin = "0.0", ClampMax = "0.85"))
	float FrontAntiDiveRatio = 0.32f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Chassis & Kinematics", meta = (ClampMin = "0.0", ClampMax = "0.85"))
	float RearAntiSquatRatio = 0.40f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Powertrain")
	float IdleRpm = 1050.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Powertrain")
	float RedlineRpm = 7800.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Powertrain")
	float PeakTorqueNm = 700.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Powertrain")
	float MaxBoostBar = 1.85f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Powertrain")
	TArray<float> ForwardGearRatios = { 3.50f, 2.38f, 1.74f, 1.32f, 1.04f, 0.84f };

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Powertrain")
	float FinalDriveRatio = 3.46f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Powertrain")
	float LsdPowerLockRatio = 0.55f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Powertrain")
	float LsdCoastLockRatio = 0.35f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Aerodynamics")
	float FrontalAreaSqM = 2.08f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Aerodynamics")
	float DragCoefficientBase = 0.42f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Aerodynamics")
	float DragCoefficientDRS = 0.35f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Aerodynamics")
	float DownforceCoefficientBase = 1.45f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Aerodynamics")
	float DownforceCoefficientDRS = 1.05f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Aerodynamics", meta = (ClampMin = "0.25", ClampMax = "0.65"))
	float FrontAeroBalance = 0.44f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Tires & Brakes")
	FPacejkaTireCompoundSpec SlickTireCompound;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Tires & Brakes")
	float MaxBrakeTorqueNm = 5200.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Tires & Brakes")
	float FrontBrakeBias = 0.60f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Tires & Brakes")
	float BrakeThermalCapacityJ = 420000.0f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Acoustics")
	FString FiringOrderLabel = TEXT("1-5-3-6-2-4");

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Acoustics")
	FString EngineSimScriptPath = TEXT("V:/VesperaStudio/EngineSim/engine-sim-v0.1.14a/assets/engines/vespera/vespera_bmw_s58_gt3.mr");
};
