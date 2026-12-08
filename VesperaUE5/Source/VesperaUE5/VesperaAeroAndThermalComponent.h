#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "VesperaVehicleSpecData.h"
#include "VesperaAeroAndThermalComponent.generated.h"

/**
 * Real-Time Motorsport Aerodynamics, Tire Thermal Window & Carbon-Ceramic Brake Glow Component.
 * Runs safely with clamped physics velocity (immune to teleport velocity spikes) and exposes
 * dynamic brake rotor glow (600-950 C) + Pacejka thermal grip multiplier per wheel.
 */
UCLASS(ClassGroup = (Vespera), meta = (BlueprintSpawnableComponent))
class VESPERAUE5_API UVesperaAeroAndThermalComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UVesperaAeroAndThermalComponent();

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Vespera|Spec")
	TObjectPtr<UVesperaVehicleSpecData> VehicleSpec;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Vespera|Aero")
	bool bDrsRequested = false;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Vespera|Aero")
	float SetupWingAngleDeg = 6.0f; // 0 deg low-drag Monza -> 14 deg high-downforce Alpine!

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Aero")
	float CurrentDownforceN = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Aero")
	float CurrentDragN = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Thermal")
	TArray<float> TireTempC;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Thermal")
	TArray<float> BrakeTempC;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Thermal")
	TArray<float> TireThermalGripMultiplier;

	UFUNCTION(BlueprintCallable, Category = "Vespera|Aero")
	void BindChassisAndCacheSpec(UPrimitiveComponent* InChassisBody);

	UFUNCTION(BlueprintCallable, Category = "Vespera|Aero")
	void StepAeroAndThermal(UPrimitiveComponent* ChassisBody, float DeltaTime, float BrakeInput01, const TArray<float>& WheelSlipRatios, float ActiveFrontBrakeBias = -1.0f);

	UFUNCTION(BlueprintCallable, Category = "Vespera|Physics")
	void SetAsyncGravelWheelsCount(int32 InWheelsOnGravel) { AsyncWheelsOnGravel.Store(FMath::Clamp(InWheelsOnGravel, 0, 4)); }

	UFUNCTION(BlueprintPure, Category = "Vespera|Thermal")
	float GetNormalizedBrakeGlow(int32 WheelIndex) const;

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual void OnUnregister() override;
	virtual void AsyncPhysicsTickComponent(float DeltaTime, float SimTime) override;

private:
	TWeakObjectPtr<UPrimitiveComponent> TrackedChassisBody;
	TAtomic<bool> bAsyncDrsActive{ false };
	TAtomic<int32> AsyncWheelsOnGravel{ 0 };
	TAtomic<float> CachedFrontalAreaSqM{ 2.08f };
	TAtomic<float> CachedCdBase{ 0.42f };
	TAtomic<float> CachedCdDrs{ 0.36f };
	TAtomic<float> CachedClBase{ 1.45f };
	TAtomic<float> CachedClDrs{ 1.10f };
	TAtomic<float> AsyncReportedDragN{ 0.0f };
	TAtomic<float> AsyncReportedDownforceN{ 0.0f };
};
