#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Pawn.h"
#include "VesperaVehicleSpecData.h"
#include "VesperaTelemetrySubsystem.h"
#include "VesperaRaceVehicle.generated.h"

class UBoxComponent;
class UPoseableMeshComponent;
class UVehicleAsyncSpringArmComponent;
class UCameraComponent;
class UVehicleDriveAssemblyComponent;
class UVehicleWheelComponent;
class UVesperaAeroAndThermalComponent;
class UVesperaAudioBridgeComponent;
class UFMODAudioComponent;
class USkeletalMesh;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UDecalComponent;
class UStaticMeshComponent;
class UPointLightComponent;
class USpotLightComponent;
class AVesperaCircuitSpline;
class UInputMappingContext;
class UInputAction;
struct FInputActionValue;
class UNiagaraSystem;
class UNiagaraComponent;

USTRUCT(BlueprintType)
struct FVesperaChassisSetup
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	float RideHeightOffsetMm = 0.0f; // -20 .. +20 mm (visibly drops/raises chassis against laser beam!)

	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	float FrontCamberDeg = -2.4f; // -4.5 .. -0.5 deg (visibly tilts front wheel hubs!)

	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	float RearCamberDeg = -1.8f; // -4.0 .. -0.5 deg (visibly tilts rear wheel hubs!)

	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	float RearWingAngleDeg = 6.0f; // 0 .. 14 deg (visibly pitches rear wing + scales 120Hz downforce/drag!)

	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	float SpringStiffnessMult = 1.0f; // 0.80 .. 1.30

	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	float EcuBoostScale = 1.0f; // 0.90 .. 1.08
};

UENUM(BlueprintType)
enum class EVesperaCameraMode : uint8
{
	Chase,
	Cockpit,
	BonnetTCam,
	TVTrackside
};

USTRUCT()
struct FVesperaSmokePuff
{
	GENERATED_BODY()

	UPROPERTY()
	TObjectPtr<UStaticMeshComponent> MeshComp = nullptr;

	UPROPERTY()
	TObjectPtr<UMaterialInstanceDynamic> MID = nullptr;

	FVector WorldLocation = FVector::ZeroVector;
	FVector WorldVelocity = FVector::ZeroVector;
	float Age = 99.0f;
	float Lifetime = 0.65f;
	float BaseScale = 0.25f;
	float MaxAlpha = 0.45f;
	bool bIsSpark = false;
};

/**
 * Project Vespera — Commercial C++ Motorsport Vehicle Base Class (Default = BMW M4 GT3).
 * Features:
 *  - KinetiForge Async 240Hz Pacejka Combined-Slip + Double-Wishbone + 2-Way LSD + Bosch TCS/ABS
 *  - Native 120Hz Async Chaos Ground-Effect Aerodynamics & DRS
 *  - F1 ERS/MGU-K Battery & Overtake (P1MotorTorque), Porsche Speed-Sensitive Rear-Axle Steering,
 *    Live Cockpit Brake Bias & TC Map, Tire Wear, Fuel Burn, Gravel-Trap Physics & Pit Service
 *  - 4 Cameras (Chase, Cockpit w/ G-Force, Hood/F1 T-Cam, Auto-Cutting F1 TV Trackside Cranes)
 *  - Dual LED Motorsport Headlights (Night/Sunset), Brake Lights, Glowing Ceramic Discs
 *  - Full Physics-Driven AI Control Support (exact same 240Hz vehicle model!)
 */
UCLASS(BlueprintType, Blueprintable)
class VESPERAUE5_API AVesperaRaceVehicle : public APawn
{
	GENERATED_BODY()

public:
	AVesperaRaceVehicle();

	virtual void Tick(float DeltaTime) override;
	virtual void PawnClientRestart() override;
	virtual void SetupPlayerInputComponent(class UInputComponent* PlayerInputComponent) override;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Vespera|Chassis")
	TObjectPtr<UBoxComponent> ChassisCollider;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Vespera|Visual")
	TObjectPtr<UPoseableMeshComponent> CarMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Vespera|Visual")
	TObjectPtr<UStaticMeshComponent> UnderbodyShadowMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Vespera|VFX")
	TObjectPtr<UStaticMeshComponent> ExhaustFlameMeshL;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Vespera|VFX")
	TObjectPtr<UStaticMeshComponent> ExhaustFlameMeshR;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Vespera|VFX")
	TObjectPtr<UStaticMeshComponent> ExhaustHeatHazeMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Vespera|VFX")
	TObjectPtr<UPointLightComponent> ExhaustFlashLight;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Vespera|VFX")
	TObjectPtr<UStaticMeshComponent> RainVeilMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Vespera|VFX")
	TObjectPtr<UStaticMeshComponent> RainVeilOuterMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Vespera|Physics")
	TObjectPtr<UVehicleDriveAssemblyComponent> DriveAssembly;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Vespera|Physics")
	TObjectPtr<UVesperaAeroAndThermalComponent> AeroThermal;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Vespera|Audio")
	TObjectPtr<UVesperaAudioBridgeComponent> AudioBridge;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Vespera|Audio")
	TObjectPtr<UFMODAudioComponent> EngineFmodAudio;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Vespera|Audio")
	TObjectPtr<UFMODAudioComponent> ExhaustPopFmodAudio;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Vespera|Camera")
	TObjectPtr<UVehicleAsyncSpringArmComponent> ChaseSpringArm;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Vespera|Camera")
	TObjectPtr<UCameraComponent> ChaseCamera;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Vespera|Camera")
	TObjectPtr<UCameraComponent> CockpitCamera;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Vespera|Camera")
	TObjectPtr<UCameraComponent> BonnetCamera;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Vespera|Camera")
	TObjectPtr<UCameraComponent> TvBroadcastCamera;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Vespera|Camera")
	TObjectPtr<UPointLightComponent> CockpitDashLight;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Vespera|Lighting")
	TObjectPtr<USpotLightComponent> LeftHeadlight;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Vespera|Lighting")
	TObjectPtr<USpotLightComponent> RightHeadlight;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Vespera|Spec")
	TObjectPtr<UVesperaVehicleSpecData> VehicleSpec;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Vespera|Visual")
	TObjectPtr<USkeletalMesh> DefaultCarSkeletalMesh;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Telemetry")
	FVesperaLiveTelemetry CurrentTelemetry;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Camera")
	bool bCockpitCameraActive = false;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Camera")
	EVesperaCameraMode ActiveCameraMode = EVesperaCameraMode::Chase;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Weather")
	bool bWetWeatherActive = false;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|AI")
	bool bIsAIControlled = false;

	// Accessors for Race Director, AI Controller & HUD
	int32 GetRosterSlotId() const { return RosterSlotId; }
	int32 GetMaxForwardGears() const { return ConfiguredNumGears; }
	float GetForwardSpeedKmh() const { return CurrentTelemetry.SpeedKmh; }

	void SetAIControlled(bool bInIsAI);
	void SetActiveCircuit(AVesperaCircuitSpline* InCircuit);
	void SetWeatherFromDirector(bool bInWet);
	void SetGridLiveryIndex(int32 InLiveryIdx);
	int32 GetGridLiveryIndex() const { return GridLiveryIndex; }
	bool IsNaturallyAspirated() const { return ConfiguredTurboBoostBar <= 0.01f; }
	float ComputeEffectiveVehicleMassKg() const;
	bool IsSessionLockedForSandboxMutations() const;
	void SetHeadlightsEnabled(bool bEnabled);
	void ApplyAIControlInputs(float InThrottle, float InBrake, float InSteer, bool bInDrs, bool bInErs);
	void TeleportToTrackTransform(const FTransform& NewTransform);
	void SetInitialWeatherAndCamera(bool bInWet, bool bInCockpit);

	UFUNCTION(BlueprintCallable, Category = "Vespera|Input")
	void ApplyThrottle(float Value);

	UFUNCTION(BlueprintCallable, Category = "Vespera|Input")
	void ApplyBrake(float Value);

	UFUNCTION(BlueprintCallable, Category = "Vespera|Input")
	void ApplySteering(float Value);

	UFUNCTION(BlueprintCallable, Category = "Vespera|Input")
	void ApplyHandbrakePressed();

	UFUNCTION(BlueprintCallable, Category = "Vespera|Input")
	void ApplyHandbrakeReleased();

	UFUNCTION(BlueprintCallable, Category = "Vespera|Input")
	void ApplyErsPressed();

	UFUNCTION(BlueprintCallable, Category = "Vespera|Input")
	void ApplyErsReleased();

	UFUNCTION(BlueprintCallable, Category = "Vespera|Input")
	void ShiftUp();

	UFUNCTION(BlueprintCallable, Category = "Vespera|Input")
	void ShiftDown();

	UFUNCTION(BlueprintCallable, Category = "Vespera|Camera")
	void ToggleCameraView();

	UFUNCTION(BlueprintCallable, Category = "Vespera|Aero")
	void ToggleDRS();

	UFUNCTION(BlueprintCallable, Category = "Vespera|Weather")
	void ToggleWeather();

	UFUNCTION(BlueprintCallable, Category = "Vespera|Lighting")
	void CycleTimeOfDay();

	UFUNCTION(BlueprintCallable, Category = "Vespera|Setup")
	void AdjustBrakeBiasUp();

	UFUNCTION(BlueprintCallable, Category = "Vespera|Setup")
	void AdjustBrakeBiasDown();

	UFUNCTION(BlueprintCallable, Category = "Vespera|Setup")
	void AdjustTcUp();

	UFUNCTION(BlueprintCallable, Category = "Vespera|Setup")
	void AdjustTcDown();

	UFUNCTION(BlueprintCallable, Category = "Vespera|UI")
	void TogglePauseMenu();

	UFUNCTION(BlueprintCallable, Category = "Vespera|UI")
	void ToggleHideHud();

	UFUNCTION(BlueprintCallable, Category = "Vespera|UI")
	void ToggleCompactHudMode();

	UFUNCTION(BlueprintCallable, Category = "Vespera|Setup")
	void ToggleRawProMode();

	UFUNCTION(BlueprintCallable, Category = "Vespera|Setup")
	void ToggleFactoryGarage();

	UFUNCTION(BlueprintCallable, Category = "Vespera|Camera")
	void ToggleBroadcastOptics();

	// Stage 5 Interactive 3D Factory Setup Pad & Axle-Hub Dynamometer API
	void EnterFactoryGarage(bool bShowcaseNoUi = false);
	void RollOutToPitLane();
	void ApplyFactorySetupLive();
	void ToggleLaserStands();
	void ToggleAxleDynoPods();
	void StartAxleDynoPull();
	void RepairChassisCarbonScar();
	void ApplyChassisCarbonScarVisual(bool bScarred);
	void GetCornerWeightsKg(float& OutLF, float& OutRF, float& OutLR, float& OutRR, float& OutCrossPct) const;

	UPROPERTY(BlueprintReadWrite, Category = "Vespera|Setup")
	FVesperaChassisSetup FactorySetup;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Setup")
	bool bLaserStandsActive = true;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Setup")
	bool bAxleDynoPodsActive = true;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Setup")
	bool bDynoPullRunning = false;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Setup")
	float DynoPullProgress01 = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Setup")
	float DynoLiveRpm = 1050.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Setup")
	float DynoLiveTorqueNm = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Setup")
	float DynoLivePowerHp = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Setup")
	float DynoPeakTorqueNm = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Setup")
	float DynoPeakPowerHp = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Setup")
	TArray<float> DynoPowerCurveHp;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Setup")
	bool bRawProMode = false;

	UFUNCTION(BlueprintCallable, Category = "Vespera|Safety")
	void ResetVehicleOnTrack();

	UFUNCTION(BlueprintCallable, Category = "Vespera|Roster")
	void SelectCarBMW();

	UFUNCTION(BlueprintCallable, Category = "Vespera|Roster")
	void SelectCarF1();

	UFUNCTION(BlueprintCallable, Category = "Vespera|Roster")
	void SelectCarPorsche();

	// =========================================================================
	// GAME FEEL (game-feel): Decaying Trauma^2 Shake, Eased Speed FOV & Overlap-Safe Real-Time Hit-Stop
	// =========================================================================
	UFUNCTION(BlueprintCallable, Category = "Vespera|GameFeel")
	void AddCameraTrauma(float Amount);

	UFUNCTION(BlueprintCallable, Category = "Vespera|GameFeel")
	void TriggerCollisionHitStop(float RealDurationSec = 0.08f, float SlowTimeDilation = 0.08f);

	void StepHitStopRealTime(float RealDeltaSeconds);
	float GetCameraTrauma() const { return CameraTrauma; }
	float GetCameraShakeStrength() const { return CameraShakeStrength; }
	void SetCameraShakeStrength(float InStrength) { CameraShakeStrength = FMath::Clamp(InStrength, 0.0f, 1.0f); }
	FVector GetCurrentTraumaCameraOffset() const { return CurrentTraumaCameraOffset; }
	float GetCurrentTraumaCameraRollDeg() const { return CurrentTraumaCameraRollDeg; }
	int32 GetActiveHitStopId() const { return ActiveHitStopId; }
	bool IsHitStopActive() const { return HitStopRealTimeRemainingSec > 0.0f; }
	float GetCurrentDynamicFov() const { return CurrentDynamicFov; }

	// =========================================================================
	// PHYSICS TUNING (physics-tuning + unreal-cpp-gameplay): Per-Axle Damping & Rate-Independent Accessors
	// =========================================================================
	float GetFrontCompressionDamping() const { return FrontCompressionDamping; }
	float GetRearCompressionDamping() const { return RearCompressionDamping; }
	float GetFrontReboundDamping() const { return FrontReboundDamping; }
	float GetRearReboundDamping() const { return RearReboundDamping; }

	// =========================================================================
	// ENHANCED INPUT (unreal-enhanced-input): Reflected IA_ Actions & IMC_ Mapping Context
	// =========================================================================
	void EnsureEnhancedInputActionsInitialized();

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Vespera|EnhancedInput")
	TObjectPtr<UInputMappingContext> DefaultDrivingMappingContext;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Vespera|EnhancedInput")
	TObjectPtr<UInputAction> IA_Throttle;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Vespera|EnhancedInput")
	TObjectPtr<UInputAction> IA_Brake;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Vespera|EnhancedInput")
	TObjectPtr<UInputAction> IA_Steer;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Vespera|EnhancedInput")
	TObjectPtr<UInputAction> IA_Handbrake;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Vespera|EnhancedInput")
	TObjectPtr<UInputAction> IA_ShiftUp;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Vespera|EnhancedInput")
	TObjectPtr<UInputAction> IA_ShiftDown;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Vespera|EnhancedInput")
	TObjectPtr<UInputAction> IA_ToggleCamera;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Vespera|EnhancedInput")
	TObjectPtr<UInputAction> IA_ToggleDRS;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Vespera|EnhancedInput")
	TObjectPtr<UInputAction> IA_ErsDeploy;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Vespera|EnhancedInput")
	TObjectPtr<UInputAction> IA_PauseMenu;

	// =========================================================================
	// UNREAL NIAGARA (unreal-niagara): Pooled One-Shot & User-Parameter Driven Looping VFX
	// =========================================================================
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Vespera|Niagara")
	TObjectPtr<UNiagaraSystem> ExhaustBackfireNiagaraSystem;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Vespera|Niagara")
	TObjectPtr<UNiagaraSystem> CollisionSparkNiagaraSystem;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Vespera|Niagara")
	TObjectPtr<UNiagaraSystem> TireSmokeSprayNiagaraSystem;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Vespera|Niagara")
	TObjectPtr<UNiagaraComponent> ActiveTireVfxNiagaraComp;

	UFUNCTION(BlueprintCallable, Category = "Vespera|Niagara")
	void TriggerNiagaraOneShotImpact(UNiagaraSystem* SystemAsset, const FVector& WorldLocation, const FRotator& WorldRotation, float Intensity = 1.0f);

	int32 GetNiagaraBackfireTriggerCount() const { return NiagaraBackfireTriggerCount; }
	int32 GetNiagaraImpactTriggerCount() const { return NiagaraImpactTriggerCount; }
	float GetLastNiagaraUserSpawnRate() const { return LastNiagaraUserSpawnRate; }

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Vespera|Suspension")
	float FrontCompressionDamping = 0.60f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Vespera|Suspension")
	float RearCompressionDamping = 0.58f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Vespera|Suspension")
	float FrontReboundDamping = 0.76f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Vespera|Suspension")
	float RearReboundDamping = 0.74f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Vespera|Suspension")
	float SuspensionBottomOutStiffness = 0.95f;

	int32 RosterSlotId = 1;
	FString EngineFmodEventPath = TEXT("/Game/FMOD/Events/Vehicles/BMW_M4_GT3_S58.BMW_M4_GT3_S58");
	FVector CockpitBaseOffset = FVector(24.0f, -34.0f, 62.0f);
	FVector BonnetBaseOffset = FVector(68.0f, 0.0f, 78.0f);
	FVector ComNudgeCm = FVector(18.0f, 0.0f, -18.0f);
	float FrontWheelRadiusCm = 36.26f;
	float RearWheelRadiusCm = 37.10f;
	float FrontWheelWidthCm = 28.88f;
	float RearWheelWidthCm = 29.56f;
	float FrontTrackWidthCm = 157.76f;
	float RearTrackWidthCm = 163.35f;
	float FrontFrictionMu = 2.02f;
	float RearFrictionMu = 2.24f;
	float FrontMaxFy = 1.08f;
	float RearMaxFy = 1.26f;
	float FrontSwaybarStiffness = 780.0f;
	float RearSwaybarStiffness = 320.0f;
	float FrontSpringStiffness = 1150.0f;
	float RearSpringStiffness = 1020.0f;
	float MaxSteerAngleDeg = 28.0f;
	float SpeedSteerDecayKmh = 105.0f;
	float TargetPeakCrankTorqueNm = 670.0f;
	float ConfiguredTurboBoostBar = 1.55f;
	float ConfiguredBoostEfficiency = 0.55f;
	float ConfiguredFinalDrive = 3.55f;
	int32 ConfiguredNumGears = 6;
	float ConfiguredFirstGear = 3.25f;
	float ConfiguredTopGear = 0.94f;
	float ConfiguredLsdDrive = 0.30f;
	float ConfiguredLsdCoast = 0.45f;
	float ConfiguredTcsSlip = 0.065f;
	float SuspensionStrokeCm = 14.0f;
	float SuspensionMinStrutCm = 35.0f;
	float SuspensionDesignExtRatio = 0.78f;
	float ChassisCenterHeightCm = 52.0f;

private:
	void ConfigureKinetiForgeForSpec();
	void HideKinetiForgePlaceholderWheels();
	void SetupDynamicCarMaterials();
	void SetupSkidAndSmokePools();
	void ApplyTrackWeatherMPC();
	void ApplyLiveBrakeBiasAndTc();
	void SwitchToRosterClass(TSubclassOf<AVesperaRaceVehicle> NewVehicleClass);

	void UpdatePrecisionSteering(float DeltaTime);
	void UpdatePlayerAutoGearbox(float DeltaTime, float SpeedKmh);
	void UpdateCarSpecificSystems(float DeltaTime, float SpeedKmh, bool bInPitBox, int32 WheelsOnGravel);
	void UpdateVisualWheelBones(float DeltaTime);
	void UpdateDynamicLightsAndBrakes(float DeltaTime);
	void UpdateDynamicCamera(float DeltaTime);
	void UpdateThermalGripCoupling(float DeltaTime);
	void UpdateSkidsAndSmoke(float DeltaTime, const TArray<float>& SlipRatios);
	void UpdateNeuroAdrenalineSystem(float DeltaTime, float SpeedKmh, const TArray<float>& SlipRatios);
	void UpdateExhaustBackfireVfx(float DeltaTime);
	void UpdateNiagaraTireAndExhaustVfx(float DeltaTime, float MaxSlipRatio, float SpeedKmh);
	void UpdateFactoryGarageAndDyno(float DeltaTime);
	void UpdatePerformanceBenchmarks(float DeltaTime, float SpeedKmh, float AbsLatG);
	void PublishAllTelemetry(float DeltaTime);

	void EnhancedThrottle(const FInputActionValue& Value);
	void EnhancedBrake(const FInputActionValue& Value);
	void EnhancedSteer(const FInputActionValue& Value);

	UFUNCTION()
	void HandleFmodAudioParams(
		float EngineRpm,
		float EngineLoad,
		float TurboBoostBar,
		float DrivetrainSpeedKmh,
		float MaxTireSlip,
		float CockpitOcclusion,
		float KerbIntensity,
		float WetSprayIntensity,
		float GravelIntensity
	);

	UFUNCTION()
	void HandleExhaustPop(float Intensity);

	UFUNCTION()
	void HandleChassisHit(
		UPrimitiveComponent* HitComp,
		AActor* OtherActor,
		UPrimitiveComponent* OtherComp,
		FVector NormalImpulse,
		const FHitResult& Hit);

	float CachedThrottleInput = 0.0f;
	float CachedBrakeInput = 0.0f;
	float CachedSteerInput = 0.0f;
	float FilteredSteerInput = 0.0f;
	float CachedHandbrakeInput = 0.0f;
	bool bErsRequested = false;

	// M3 Live Cockpit Setup, ERS, Wear & Fuel State
	float LiveFrontBrakeBias = 0.60f;
	int32 LiveTcLevel = 2; // 0=OFF, 1=RACE, 2=STD, 3=MED, 4=SAFE, 5=WET
	float ErsBattery01 = 1.0f;
	float TireWearRemaining01 = 1.0f;
	float FuelRemainingKg = 45.0f;
	float BaseDryMassKg = 1300.0f;
	float LastRearSteerAngleCmd = 0.0f;
	float MenuOrbitYawDeg = -28.0f;

	FVector PrevWorldVelocityMs = FVector::ZeroVector;
	FTransform SafeSpawnTransform;
	TWeakObjectPtr<AVesperaCircuitSpline> CachedCircuit;

	FVector SmoothedCockpitOffset = FVector::ZeroVector;
	FRotator SmoothedCockpitRot = FRotator::ZeroRotator;
	float CockpitVibPhase = 0.0f;
	float ChaseVibPhase = 0.0f;
	float SmoothedChaseYawSwing = 0.0f;
	float SmoothedChaseRollDeg = 0.0f;
	float SmoothedChaseArmOffset = 0.0f;
	float CurrentDrsFlapPitchDeg = 0.0f;
	float CurrentRearWingFlexDeg = 0.0f;
	float RainStrobePhase = 0.0f;
	float GravelCarryTimer = 0.0f;
	float ExhaustFlameTimer = 0.0f;
	float SparkSpawnTimer = 0.0f;
	float NeuroAdrenaline01 = 0.0f;
	float PrevNeuroAdrenaline01 = 0.0f;
	float AcousticReleaseSnapTimer = 0.0f;
	float PrevRearSlipRatio = 0.0f;
	float VestibularCueRollDeg = 0.0f;
	float GarageOrbitYawDeg = -142.0f;
	float DynoPullElapsedSec = 0.0f;
	float ParcFermeTickTimer = 0.0f;
	float LensDustAccum01 = 0.0f;
	int32 SavedTcBeforeRawPro = 2;
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInterface> OriginalPrimaryBodyMat;
	int32 PrimaryBodyMatSlotIdx = INDEX_NONE;

	float ThermalGripSyncTimer = 0.0f;
	float ExhaustPopCooldown = 0.0f;
	float ManualShiftOverrideTimer = 0.0f;
	float AutoShiftCooldownTimer = 0.0f;
	int32 GridLiveryIndex = 0;

	bool bZeroToHundredArmed = true;
	bool bZeroToHundredRunning = false;
	float ZeroToHundredElapsed = 0.0f;
	bool bHundredToZeroArmed = false;
	bool bHundredToZeroRunning = false;
	float HundredToZeroDistanceM = 0.0f;

	TArray<FName> WheelBoneNames;
	TArray<FVector> InitialWheelBoneMeshLocations;
	TArray<float> WheelSpinPitchDeg;
	bool bKinetiForgeConfigured = false;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> BrakeLightMIDs;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> RainLightMIDs;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> BrakeGlowMIDs;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> UnderbodyShadowMID;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> TarmacWeatherMIDs;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInterface> SkidmarkMaterial;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInterface> TireSmokeMaterial;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInterface> TitaniumSparkMaterial;

	UPROPERTY(Transient)
	TArray<FVesperaSmokePuff> SparkPool;
	int32 NextSparkIndex = 0;

	UPROPERTY(Transient)
	TObjectPtr<class UCurveFloat> RuntimeTorqueCurve;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UDecalComponent>> SkidmarkPool;
	int32 NextSkidIndex = 0;
	FVector LastSkidWheelLoc[4] = { FVector::ZeroVector, FVector::ZeroVector, FVector::ZeroVector, FVector::ZeroVector };

	UPROPERTY(Transient)
	TArray<FVesperaSmokePuff> SmokePool;
	int32 NextSmokeIndex = 0;
	float SmokeSpawnTimer = 0.0f;

	// game-feel state: Trauma^2 Camera Shake, Eased Speed FOV Tween & Overlap-Safe Real-Time Hit-Stop
	float CameraTrauma = 0.0f;
	float CameraTraumaDecay = 1.35f;
	float CameraShakeStrength = 1.0f;
	float TraumaOscillatorTime = 0.0f;
	FVector CurrentTraumaCameraOffset = FVector::ZeroVector;
	float CurrentTraumaCameraRollDeg = 0.0f;
	float CurrentDynamicFov = 68.0f;
	float FovBoostTweenDeg = 0.0f;
	int32 ActiveHitStopId = 0;
	int32 OwningHitStopId = 0;
	float HitStopRealTimeRemainingSec = 0.0f;

	// unreal-niagara telemetry & User parameter state
	int32 NiagaraBackfireTriggerCount = 0;
	int32 NiagaraImpactTriggerCount = 0;
	float LastNiagaraUserSpawnRate = 0.0f;
};

UCLASS(BlueprintType, Blueprintable)
class VESPERAUE5_API AVesperaApexF1Vehicle : public AVesperaRaceVehicle
{
	GENERATED_BODY()

public:
	AVesperaApexF1Vehicle();
};

UCLASS(BlueprintType, Blueprintable)
class VESPERAUE5_API AVesperaPorscheGT3RSVehicle : public AVesperaRaceVehicle
{
	GENERATED_BODY()

public:
	AVesperaPorscheGT3RSVehicle();
};
