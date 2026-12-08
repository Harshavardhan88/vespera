#include "VesperaRaceVehicle.h"
#include "VesperaAeroAndThermalComponent.h"
#include "VesperaAudioBridgeComponent.h"
#include "VesperaCircuitSpline.h"
#include "VesperaRaceGameState.h"
#include "VesperaGameInstance.h"
#include "VesperaBroadcastHUD.h"
#include "Components/BoxComponent.h"
#include "Components/PoseableMeshComponent.h"
#include "Components/InputComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/DecalComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SpotLightComponent.h"
#include "VehicleAsyncSpringArmComponent.h"
#include "Camera/CameraComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "Materials/Material.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Curves/CurveFloat.h"
#include "EngineUtils.h"
#include "Engine/StaticMeshActor.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "UObject/ConstructorHelpers.h"
#include "VehicleDriveAssemblyComponent.h"
#include "VehicleAxleAssemblyComponent.h"
#include "VehicleWheelComponent.h"
#include "VehicleEngineComponent.h"
#include "VehicleGearboxComponent.h"
#include "VehicleClutchComponent.h"
#include "VehicleDifferentialComponent.h"
#include "VehicleWheelCoordinatorComponent.h"
#include "FMODAudioComponent.h"
#include "FMODEvent.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "InputMappingContext.h"
#include "InputAction.h"
#include "InputModifiers.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraComponent.h"
#include "NiagaraSystem.h"
#include "Kismet/GameplayStatics.h"

AVesperaRaceVehicle::AVesperaRaceVehicle()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = ETickingGroup::TG_PostPhysics;

	// 1. Authoritative Chaos Rigidbody Chassis Collider (Default = BMW M4 GT3 + CCD anti-tunneling)
	// Raised underbody belly (HalfZ = 24 cm -> +15.4 cm clearance even at 100% bumpstop compression at 380 km/h!)
	ChassisCollider = CreateDefaultSubobject<UBoxComponent>(TEXT("ChassisCollider"));
	ChassisCollider->InitBoxExtent(FVector(232.0f, 96.0f, 24.0f));
	ChassisCollider->SetCollisionProfileName(TEXT("Vehicle"));
	ChassisCollider->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	ChassisCollider->SetCollisionObjectType(ECC_Vehicle);
	ChassisCollider->SetCollisionResponseToAllChannels(ECR_Block);
	// Zero fake Chaos linear damping — VesperaAeroAndThermalComponent applies 100% real 0.5*rho*Cd*A*v^2 air drag!
	ChassisCollider->SetSimulatePhysics(true);
	ChassisCollider->SetLinearDamping(0.0f);
	ChassisCollider->SetAngularDamping(0.38f);
	ChassisCollider->BodyInstance.bUseCCD = true;
	RootComponent = ChassisCollider;

	// 2. High-Poly Skeletal Mesh driven directly via UPoseableMeshComponent
	CarMesh = CreateDefaultSubobject<UPoseableMeshComponent>(TEXT("CarMesh"));
	CarMesh->SetupAttachment(ChassisCollider);
	CarMesh->SetRelativeLocation(FVector(0.0f, 0.0f, -ChassisCenterHeightCm));
	CarMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	CarMesh->SetCastShadow(true);

	// 2B. Soft Radial Underbody Contact AO Shadow Plane (grounds chassis onto tarmac under all lighting!)
	UnderbodyShadowMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("UnderbodyShadowMesh"));
	UnderbodyShadowMesh->SetupAttachment(ChassisCollider);
	UnderbodyShadowMesh->SetRelativeLocation(FVector(0.0f, 0.0f, -ChassisCenterHeightCm + 2.2f));
	UnderbodyShadowMesh->SetRelativeScale3D(FVector(5.15f, 2.38f, 1.0f));
	UnderbodyShadowMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	UnderbodyShadowMesh->SetCastShadow(false);
	UnderbodyShadowMesh->bReceivesDecals = false;
	static ConstructorHelpers::FObjectFinder<UStaticMesh> ShadowPlaneFinder(TEXT("/Engine/BasicShapes/Plane.Plane"));
	if (ShadowPlaneFinder.Succeeded())
	{
		UnderbodyShadowMesh->SetStaticMesh(ShadowPlaneFinder.Object);
	}
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> UnderbodyAoFinder(
		TEXT("/Game/Materials/M_VesperaUnderbodyAO.M_VesperaUnderbodyAO")
	);
	if (UnderbodyAoFinder.Succeeded())
	{
		UnderbodyShadowMesh->SetMaterial(0, UnderbodyAoFinder.Object);
	}

	// 2C. Stage 4 Exhaust Backfire Flames + Asphalt PointLight Flash + Refractive Heat-Haze + Live Rain Veil!
	static ConstructorHelpers::FObjectFinder<UStaticMesh> ConeMeshFinder(TEXT("/Engine/BasicShapes/Cone.Cone"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CylMeshFinder(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> FlameMatFinder(TEXT("/Game/Materials/M_Vespera_ExhaustFlame.M_Vespera_ExhaustFlame"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> HazeMatFinder(TEXT("/Game/Materials/M_Vespera_HeatHaze.M_Vespera_HeatHaze"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> RainMatFinder(TEXT("/Game/Materials/M_Vespera_RainStreaks_V3.M_Vespera_RainStreaks_V3"));

	auto InitExhaustCone = [&](const TCHAR* Name, const FVector& RelLoc) -> UStaticMeshComponent*
	{
		UStaticMeshComponent* Comp = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		Comp->SetupAttachment(ChassisCollider);
		Comp->SetRelativeLocation(RelLoc);
		Comp->SetRelativeRotation(FRotator(90.0f, 0.0f, 0.0f)); // Tip pointing cleanly rearward (-X)
		Comp->SetRelativeScale3D(FVector(0.14f, 0.14f, 0.58f));
		Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Comp->SetCastShadow(false);
		Comp->SetVisibility(false);
		if (ConeMeshFinder.Succeeded()) Comp->SetStaticMesh(ConeMeshFinder.Object);
		if (FlameMatFinder.Succeeded()) Comp->SetMaterial(0, FlameMatFinder.Object);
		return Comp;
	};
	ExhaustFlameMeshL = InitExhaustCone(TEXT("ExhaustFlameMeshL"), FVector(-252.0f, -22.0f, -24.0f));
	ExhaustFlameMeshR = InitExhaustCone(TEXT("ExhaustFlameMeshR"), FVector(-252.0f,  22.0f, -24.0f));

	ExhaustHeatHazeMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ExhaustHeatHazeMesh"));
	ExhaustHeatHazeMesh->SetupAttachment(ChassisCollider);
	ExhaustHeatHazeMesh->SetRelativeLocation(FVector(-268.0f, 0.0f, -14.0f));
	ExhaustHeatHazeMesh->SetRelativeRotation(FRotator(90.0f, 0.0f, 0.0f));
	ExhaustHeatHazeMesh->SetRelativeScale3D(FVector(1.1f, 0.65f, 1.0f));
	ExhaustHeatHazeMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	ExhaustHeatHazeMesh->SetCastShadow(false);
	if (ShadowPlaneFinder.Succeeded()) ExhaustHeatHazeMesh->SetStaticMesh(ShadowPlaneFinder.Object);
	if (HazeMatFinder.Succeeded()) ExhaustHeatHazeMesh->SetMaterial(0, HazeMatFinder.Object);

	ExhaustFlashLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("ExhaustFlashLight"));
	ExhaustFlashLight->SetupAttachment(ChassisCollider);
	ExhaustFlashLight->SetRelativeLocation(FVector(-268.0f, 0.0f, -20.0f));
	ExhaustFlashLight->SetIntensity(0.0f);
	ExhaustFlashLight->SetAttenuationRadius(480.0f);
	ExhaustFlashLight->SetLightColor(FLinearColor(1.0f, 0.42f, 0.06f));
	ExhaustFlashLight->SetCastShadows(false);
	ExhaustFlashLight->SetVisibility(false);

	RainVeilMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("RainVeilMesh"));
	RainVeilMesh->SetupAttachment(ChassisCollider);
	RainVeilMesh->SetRelativeLocation(FVector(0.0f, 0.0f, 200.0f));
	RainVeilMesh->SetRelativeScale3D(FVector(15.0f, 15.0f, 9.5f));
	RainVeilMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	RainVeilMesh->SetCastShadow(false);
	RainVeilMesh->bReceivesDecals = false;
	RainVeilMesh->SetVisibility(false);
	if (CylMeshFinder.Succeeded()) RainVeilMesh->SetStaticMesh(CylMeshFinder.Object);
	if (RainMatFinder.Succeeded()) RainVeilMesh->SetMaterial(0, RainMatFinder.Object);

	RainVeilOuterMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("RainVeilOuterMesh"));
	RainVeilOuterMesh->SetupAttachment(ChassisCollider);
	RainVeilOuterMesh->SetRelativeLocation(FVector(240.0f, 0.0f, 240.0f));
	RainVeilOuterMesh->SetRelativeRotation(FRotator(0.0f, 38.0f, 0.0f));
	RainVeilOuterMesh->SetRelativeScale3D(FVector(21.0f, 21.0f, 11.5f));
	RainVeilOuterMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	RainVeilOuterMesh->SetCastShadow(false);
	RainVeilOuterMesh->bReceivesDecals = false;
	RainVeilOuterMesh->SetVisibility(false);
	if (CylMeshFinder.Succeeded()) RainVeilOuterMesh->SetStaticMesh(CylMeshFinder.Object);
	if (RainMatFinder.Succeeded()) RainVeilOuterMesh->SetMaterial(0, RainMatFinder.Object);

	static ConstructorHelpers::FObjectFinder<USkeletalMesh> BmwMeshFinder(
		TEXT("/Game/Vehicles/BMW_M4_GT3/SK_BMW_M4_GT3.SK_BMW_M4_GT3")
	);
	if (BmwMeshFinder.Succeeded())
	{
		DefaultCarSkeletalMesh = BmwMeshFinder.Object;
		CarMesh->SetSkinnedAssetAndUpdate(DefaultCarSkeletalMesh);
	}

	static ConstructorHelpers::FObjectFinder<UVesperaVehicleSpecData> BmwSpecFinder(
		TEXT("/Game/Data/Vehicles/DA_Spec_BMW_M4_GT3.DA_Spec_BMW_M4_GT3")
	);
	if (BmwSpecFinder.Succeeded())
	{
		VehicleSpec = BmwSpecFinder.Object;
	}

	// 3. KinetiForge Async 240Hz Motorsport Drivetrain & Double-Wishbone Suspension Assembly
	DriveAssembly = CreateDefaultSubobject<UVehicleDriveAssemblyComponent>(TEXT("DriveAssembly"));
	DriveAssembly->SetupAttachment(ChassisCollider);
	DriveAssembly->bUpdatePhysicsAutomatically = true;
	DriveAssembly->bDrivetrainSubstepping = true;
	DriveAssembly->SubstepDeltaTime = 1.0f / 240.0f;

	// 100% PURE MANUAL SEQUENTIAL PADDLE-SHIFT GEARBOX (ZERO automatic upshifts or downshifts!)
	DriveAssembly->AutoGearboxConfig.bAutomaticGearbox = false;
	DriveAssembly->AutoGearboxConfig.bArcadeAutoGearbox = false;
	DriveAssembly->AutoGearboxConfig.bSportMode = false;

	// Progressive motorsport pedal modulation + symmetric precision steering pipeline
	DriveAssembly->InputConfig.Throttle.InterpSpeed = FVector2f(8.5f, 18.0f);
	DriveAssembly->InputConfig.Brake.InterpSpeed = FVector2f(14.0f, 24.0f);
	DriveAssembly->InputConfig.Steering.InterpSpeed = FVector2f(0.0f, 0.0f);
	DriveAssembly->InputConfig.Steering.ResponseCurve = nullptr;
	DriveAssembly->InputConfig.HighSpeedSteeringScale = nullptr;
	DriveAssembly->InputAssistConfig.bAutomaticClutch = true;
	DriveAssembly->InputAssistConfig.AutoClutchRange = FVector2f(1050.0f, 1800.0f);
	DriveAssembly->InputAssistConfig.bRevMatching = true;
	DriveAssembly->InputAssistConfig.RevMatchMaxThrottle = 0.72f;
	DriveAssembly->InputAssistConfig.bAutoHold = true;

	// Exact Blender/UE5-verified BMW M4 GT3 Front & Rear Axle Templates
	FVehicleAxleSpawnTemplate FrontAxle;
	FrontAxle.AxlePosition = FVector(153.44f, 0.0f, 38.06f - ChassisCenterHeightCm);
	FrontAxle.TrackWidthOverride = 157.76f;
	FrontAxle.TorqueWeightOverride = 0.0f;
	FrontAxle.bDiasbleSteering = false;
	FrontAxle.bDisableHandbrake = true;
	FrontAxle.bDisableTractionControl = true;

	FVehicleAxleSpawnTemplate RearAxle;
	RearAxle.AxlePosition = FVector(-131.97f, 0.0f, 37.10f - ChassisCenterHeightCm);
	RearAxle.TrackWidthOverride = 163.35f;
	RearAxle.TorqueWeightOverride = 1.0f;
	RearAxle.bDiasbleSteering = true;
	RearAxle.bDisableHandbrake = false;
	RearAxle.bDisableTractionControl = false;

	DriveAssembly->AxleTemplates = { FrontAxle, RearAxle };

	// 4. Vespera Ground-Effect Aero, Tire Thermal & Brake Rotor Glow Component
	AeroThermal = CreateDefaultSubobject<UVesperaAeroAndThermalComponent>(TEXT("AeroThermal"));
	AeroThermal->VehicleSpec = VehicleSpec;

	// 5. FMOD Studio 2.03.15 Bridge + Engine + Exhaust Shift-Pop Components
	AudioBridge = CreateDefaultSubobject<UVesperaAudioBridgeComponent>(TEXT("AudioBridge"));

	EngineFmodAudio = CreateDefaultSubobject<UFMODAudioComponent>(TEXT("EngineFmodAudio"));
	EngineFmodAudio->SetupAttachment(ChassisCollider);
	EngineFmodAudio->SetRelativeLocation(FVector(-120.0f, 0.0f, -10.0f));
	EngineFmodAudio->bAutoActivate = false;

	ExhaustPopFmodAudio = CreateDefaultSubobject<UFMODAudioComponent>(TEXT("ExhaustPopFmodAudio"));
	ExhaustPopFmodAudio->SetupAttachment(ChassisCollider);
	ExhaustPopFmodAudio->SetRelativeLocation(FVector(-200.0f, 0.0f, -12.0f));
	ExhaustPopFmodAudio->bAutoActivate = false;

	// 6. Heroic GT7-Framed Async-Physics Chase Camera + Dynamic G-Force Cockpit Camera
	ChaseSpringArm = CreateDefaultSubobject<UVehicleAsyncSpringArmComponent>(TEXT("ChaseSpringArm"));
	ChaseSpringArm->SetupAttachment(ChassisCollider);
	ChaseSpringArm->SetRelativeLocation(FVector(-18.0f, 0.0f, 76.0f));
	ChaseSpringArm->SetRelativeRotation(FRotator(-7.0f, 0.0f, 0.0f));
	ChaseSpringArm->TargetOffset = FVector(0.0f, 0.0f, 44.0f);
	ChaseSpringArm->SocketOffset = FVector(0.0f, 0.0f, 14.0f);
	ChaseSpringArm->TargetArmLength = 685.0f;
	ChaseSpringArm->bDoCollisionTest = true;
	ChaseSpringArm->bEnableCameraLag = false;
	ChaseSpringArm->bEnableCameraRotationLag = true;
	ChaseSpringArm->CameraRotationLagSpeed = 14.0f;
	ChaseSpringArm->bLookAtVelocity = true;
	ChaseSpringArm->bInheritPitch = false;
	ChaseSpringArm->bInheritRoll = false;
	ChaseSpringArm->bInheritYaw = true;

	ChaseCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("ChaseCamera"));
	ChaseCamera->SetupAttachment(ChaseSpringArm, USpringArmComponent::SocketName);
	ChaseCamera->SetFieldOfView(68.0f);
	ChaseCamera->SetActive(true);

	CockpitCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("CockpitCamera"));
	CockpitCamera->SetupAttachment(ChassisCollider);
	CockpitCamera->SetRelativeLocation(CockpitBaseOffset);
	CockpitCamera->SetRelativeRotation(FRotator(-2.5f, 0.0f, 0.0f));
	CockpitCamera->SetFieldOfView(84.0f);
	CockpitCamera->SetActive(false);

	BonnetCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("BonnetCamera"));
	BonnetCamera->SetupAttachment(ChassisCollider);
	BonnetCamera->SetRelativeLocation(BonnetBaseOffset);
	BonnetCamera->SetRelativeRotation(FRotator(-4.0f, 0.0f, 0.0f));
	BonnetCamera->SetFieldOfView(82.0f);
	BonnetCamera->SetActive(false);

	TvBroadcastCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("TvBroadcastCamera"));
	TvBroadcastCamera->SetupAttachment(ChassisCollider);
	TvBroadcastCamera->SetAbsolute(true, true, true);
	TvBroadcastCamera->SetFieldOfView(40.0f);
	TvBroadcastCamera->SetActive(false);

	// Zero-shadow soft interior fill light so steering wheel, dash & gauges stay crisp in Cockpit View!
	CockpitDashLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("CockpitDashLight"));
	CockpitDashLight->SetupAttachment(ChassisCollider);
	CockpitDashLight->SetRelativeLocation(FVector(34.0f, -12.0f, 68.0f));
	CockpitDashLight->SetIntensity(350.0f);
	CockpitDashLight->SetAttenuationRadius(175.0f);
	CockpitDashLight->SetLightColor(FLinearColor(0.95f, 0.97f, 1.0f));
	CockpitDashLight->SetCastShadows(false);
	CockpitDashLight->SetVisibility(false);

	// High-Output Laser/LED Motorsport Headlights (Le Mans 24h reach: 190m throw for Night, Sunset & Storm Rain!)
	LeftHeadlight = CreateDefaultSubobject<USpotLightComponent>(TEXT("LeftHeadlight"));
	LeftHeadlight->SetupAttachment(ChassisCollider);
	LeftHeadlight->SetRelativeLocation(FVector(222.0f, -64.0f, 16.0f));
	LeftHeadlight->SetRelativeRotation(FRotator(-3.0f, -2.5f, 0.0f));
	LeftHeadlight->SetIntensity(680000.0f);
	LeftHeadlight->SetAttenuationRadius(19500.0f);
	LeftHeadlight->SetInnerConeAngle(24.0f);
	LeftHeadlight->SetOuterConeAngle(52.0f);
	LeftHeadlight->SetLightColor(FLinearColor(0.95f, 0.98f, 1.0f));
	LeftHeadlight->SetCastShadows(false);
	LeftHeadlight->SetVisibility(false);

	RightHeadlight = CreateDefaultSubobject<USpotLightComponent>(TEXT("RightHeadlight"));
	RightHeadlight->SetupAttachment(ChassisCollider);
	RightHeadlight->SetRelativeLocation(FVector(222.0f, 64.0f, 16.0f));
	RightHeadlight->SetRelativeRotation(FRotator(-3.0f, 2.5f, 0.0f));
	RightHeadlight->SetIntensity(680000.0f);
	RightHeadlight->SetAttenuationRadius(19500.0f);
	RightHeadlight->SetInnerConeAngle(24.0f);
	RightHeadlight->SetOuterConeAngle(52.0f);
	RightHeadlight->SetLightColor(FLinearColor(0.95f, 0.98f, 1.0f));
	RightHeadlight->SetCastShadows(false);
	RightHeadlight->SetVisibility(false);

	WheelBoneNames = { TEXT("Wheel_FL"), TEXT("Wheel_FR"), TEXT("Wheel_RL"), TEXT("Wheel_RR") };
	WheelSpinPitchDeg = { 0.0f, 0.0f, 0.0f, 0.0f };

	// BMW M4 GT3 (1300 kg front-engine GT3): balanced critical damping ratios (0.60/0.76 front, 0.58/0.74 rear)
	FrontCompressionDamping = 0.60f;
	RearCompressionDamping = 0.58f;
	FrontReboundDamping = 0.76f;
	RearReboundDamping = 0.74f;
	SuspensionBottomOutStiffness = 0.95f;

	EnsureEnhancedInputActionsInitialized();

	// AVesperaGameMode explicitly possesses Player0 so spawned AI pawns never steal player control!
	AutoPossessPlayer = EAutoReceiveInput::Disabled;
}

// =========================================================================
// CAR SLOT [2]: APEX F1-26 HYBRID (2026 FORMULA 1 GROUND-EFFECT SPEC)
// =========================================================================
AVesperaApexF1Vehicle::AVesperaApexF1Vehicle()
{
	RosterSlotId = 2;
	EngineFmodEventPath = TEXT("/Game/FMOD/Events/Vehicles/Apex_F1_26_V6Hybrid.Apex_F1_26_V6Hybrid");
	ChassisCenterHeightCm = 46.0f;
	CockpitBaseOffset = FVector(-2.0f, 0.0f, 49.0f);  // Open-wheel F1 helmet eye behind Halo & display wheel
	BonnetBaseOffset = FVector(-46.0f, 0.0f, 78.0f);  // Official F1 TV Overhead T-Cam!
	ComNudgeCm = FVector(-12.0f, 0.0f, -22.0f);       // Authentic 46/54 ultra-low F1 carbon monocoque CG

	FrontWheelRadiusCm = 36.30f;
	RearWheelRadiusCm = 36.30f;
	FrontWheelWidthCm = 33.72f;
	RearWheelWidthCm = 43.03f;
	FrontTrackWidthCm = 154.22f;
	RearTrackWidthCm = 147.05f;

	// Formula 1 Pirelli C3 slick grip + authentic stiff ground-effect aero suspension (zero floor scrape at 380 km/h!)
	FrontFrictionMu = 2.48f;
	RearFrictionMu = 2.74f;
	FrontMaxFy = 1.16f;
	RearMaxFy = 1.34f;
	FrontSwaybarStiffness = 1100.0f;
	RearSwaybarStiffness = 460.0f;
	FrontSpringStiffness = 2200.0f;
	RearSpringStiffness = 2050.0f;
	FrontCompressionDamping = 0.68f;
	RearCompressionDamping = 0.66f;
	FrontReboundDamping = 0.84f;
	RearReboundDamping = 0.82f;
	SuspensionBottomOutStiffness = 0.98f;
	SuspensionStrokeCm = 11.0f;
	SuspensionMinStrutCm = 32.0f;
	SuspensionDesignExtRatio = 0.90f;

	MaxSteerAngleDeg = 24.0f;
	SpeedSteerDecayKmh = 120.0f;

	// 1.6L 90-deg V6 Turbo-Hybrid (12,800 RPM, ~1,030 HP, 8-speed seamless pulling relentlessly through 7th & 8th to 369-377 km/h!)
	TargetPeakCrankTorqueNm = 710.0f;
	ConfiguredTurboBoostBar = 2.80f;
	ConfiguredBoostEfficiency = 0.48f;
	ConfiguredFinalDrive = 4.55f;
	ConfiguredNumGears = 8;
	ConfiguredFirstGear = 3.00f;
	ConfiguredTopGear = 1.02f;
	ConfiguredLsdDrive = 0.34f;
	ConfiguredLsdCoast = 0.48f;
	ConfiguredTcsSlip = 0.06f;

	// Raised underbody belly (HalfZ = 19 cm -> +18.5 cm clearance even at 100% bumpstop compression under 3,300 kgf downforce!)
	ChassisCollider->InitBoxExtent(FVector(268.0f, 88.0f, 19.0f));
	CarMesh->SetRelativeLocation(FVector(0.0f, 0.0f, -ChassisCenterHeightCm));
	if (UnderbodyShadowMesh)
	{
		UnderbodyShadowMesh->SetRelativeLocation(FVector(0.0f, 0.0f, -ChassisCenterHeightCm + 2.0f));
		UnderbodyShadowMesh->SetRelativeScale3D(FVector(5.75f, 2.25f, 1.0f));
	}
	CockpitCamera->SetRelativeLocation(CockpitBaseOffset);
	BonnetCamera->SetRelativeLocation(BonnetBaseOffset);
	CockpitDashLight->SetRelativeLocation(FVector(24.0f, 0.0f, 44.0f));
	ChaseSpringArm->SetRelativeLocation(FVector(-24.0f, 0.0f, 56.0f));
	ChaseSpringArm->SocketOffset = FVector(0.0f, 0.0f, 42.0f);
	ChaseSpringArm->TargetArmLength = 560.0f;

	static ConstructorHelpers::FObjectFinder<USkeletalMesh> F1MeshFinder(
		TEXT("/Game/Vehicles/ApexF1_26/SK_ApexF1_26.SK_ApexF1_26")
	);
	if (F1MeshFinder.Succeeded())
	{
		DefaultCarSkeletalMesh = F1MeshFinder.Object;
		CarMesh->SetSkinnedAssetAndUpdate(DefaultCarSkeletalMesh);
	}

	static ConstructorHelpers::FObjectFinder<UVesperaVehicleSpecData> F1SpecFinder(
		TEXT("/Game/Data/Vehicles/DA_Spec_ApexF1_26.DA_Spec_ApexF1_26")
	);
	if (F1SpecFinder.Succeeded())
	{
		VehicleSpec = F1SpecFinder.Object;
		AeroThermal->VehicleSpec = VehicleSpec;
	}

	DriveAssembly->InputAssistConfig.AutoClutchRange = FVector2f(3000.0f, 4400.0f);

	FVehicleAxleSpawnTemplate FrontAxle;
	FrontAxle.AxlePosition = FVector(146.82f, 0.0f, 36.32f - ChassisCenterHeightCm);
	FrontAxle.TrackWidthOverride = FrontTrackWidthCm;
	FrontAxle.TorqueWeightOverride = 0.0f;
	FrontAxle.bDiasbleSteering = false;
	FrontAxle.bDisableHandbrake = true;
	FrontAxle.bDisableTractionControl = true;

	FVehicleAxleSpawnTemplate RearAxle;
	RearAxle.AxlePosition = FVector(-196.73f, 0.0f, 36.31f - ChassisCenterHeightCm);
	RearAxle.TrackWidthOverride = RearTrackWidthCm;
	RearAxle.TorqueWeightOverride = 1.0f;
	RearAxle.bDiasbleSteering = true;
	RearAxle.bDisableHandbrake = false;
	RearAxle.bDisableTractionControl = false;

	DriveAssembly->AxleTemplates = { FrontAxle, RearAxle };
}

// =========================================================================
// CAR SLOT [3]: 2023 PORSCHE 911 GT3 RS (992) (REAR-ENGINE 9,000 RPM FLAT-6 NA)
// =========================================================================
AVesperaPorscheGT3RSVehicle::AVesperaPorscheGT3RSVehicle()
{
	RosterSlotId = 3;
	EngineFmodEventPath = TEXT("/Game/FMOD/Events/Vehicles/Porsche_911_GT3RS_Flat6.Porsche_911_GT3RS_Flat6");
	ChassisCenterHeightCm = 50.0f;
	CockpitBaseOffset = FVector(18.0f, -34.0f, 61.0f); // LHD 992 GT3 RS eye over 9,000-RPM tach & wheel
	BonnetBaseOffset = FVector(58.0f, 0.0f, 76.0f);    // Crisp Porsche hood camera
	// Restored snappy Porsche 911 GT3 RS (992) chassis balance, dimensions & planted grip
	ComNudgeCm = FVector(-14.0f, 0.0f, -19.0f);

	// Original ue5_vehicle_rig_manifest.json wheel geometry matching textured SK_Porsche_911_GT3RS
	FrontWheelRadiusCm = 33.10f;
	RearWheelRadiusCm = 33.10f;
	FrontWheelWidthCm = 33.90f;
	RearWheelWidthCm = 33.90f;
	FrontTrackWidthCm = 154.32f;
	RearTrackWidthCm = 154.32f;

	// Restored planted high-grip track handling
	FrontFrictionMu = 2.25f;
	RearFrictionMu = 2.40f;
	FrontMaxFy = 1.24f;
	RearMaxFy = 1.38f;
	FrontSwaybarStiffness = 820.0f;
	RearSwaybarStiffness = 300.0f;
	FrontSpringStiffness = 1240.0f;
	RearSpringStiffness = 1180.0f;
	// Rear-engine 911 GT3 RS (39/61 weight distribution): firmer rear compression/rebound damping controls squat & kerb rebound!
	FrontCompressionDamping = 0.56f;
	RearCompressionDamping = 0.64f;
	FrontReboundDamping = 0.74f;
	RearReboundDamping = 0.80f;
	SuspensionBottomOutStiffness = 0.96f;
	SuspensionStrokeCm = 14.0f;
	SuspensionMinStrutCm = 34.0f;
	SuspensionDesignExtRatio = 0.78f;

	MaxSteerAngleDeg = 28.0f;
	SpeedSteerDecayKmh = 108.0f;

	// Restored snappy 530 Nm / 9,000 RPM 7-speed PDK response
	TargetPeakCrankTorqueNm = 530.0f;
	ConfiguredTurboBoostBar = 0.0f;
	ConfiguredBoostEfficiency = 0.0f;
	ConfiguredFinalDrive = 4.27f;
	ConfiguredNumGears = 7;
	ConfiguredFirstGear = 3.75f;
	ConfiguredTopGear = 0.84f;
	ConfiguredLsdDrive = 0.30f;
	ConfiguredLsdCoast = 0.45f;
	ConfiguredTcsSlip = 0.065f;

	// Raised underbody belly (HalfZ = 22 cm -> ample clearance under 860 kgf downforce!)
	ChassisCollider->InitBoxExtent(FVector(222.0f, 94.0f, 22.0f));
	CarMesh->SetRelativeLocation(FVector(0.0f, 0.0f, -ChassisCenterHeightCm));
	if (UnderbodyShadowMesh)
	{
		UnderbodyShadowMesh->SetRelativeLocation(FVector(0.0f, 0.0f, -ChassisCenterHeightCm + 2.2f));
		UnderbodyShadowMesh->SetRelativeScale3D(FVector(4.90f, 2.28f, 1.0f));
	}
	CockpitCamera->SetRelativeLocation(CockpitBaseOffset);
	BonnetCamera->SetRelativeLocation(BonnetBaseOffset);
	CockpitDashLight->SetRelativeLocation(FVector(32.0f, -14.0f, 66.0f));

	static ConstructorHelpers::FObjectFinder<USkeletalMesh> PorscheMeshFinder(
		TEXT("/Game/Vehicles/Porsche_911_GT3RS/SK_Porsche_911_GT3RS.SK_Porsche_911_GT3RS")
	);
	if (PorscheMeshFinder.Succeeded())
	{
		DefaultCarSkeletalMesh = PorscheMeshFinder.Object;
		CarMesh->SetSkinnedAssetAndUpdate(DefaultCarSkeletalMesh);
	}

	static ConstructorHelpers::FObjectFinder<UVesperaVehicleSpecData> PorscheSpecFinder(
		TEXT("/Game/Data/Vehicles/DA_Spec_Porsche_911_GT3RS.DA_Spec_Porsche_911_GT3RS")
	);
	if (PorscheSpecFinder.Succeeded())
	{
		VehicleSpec = PorscheSpecFinder.Object;
		AeroThermal->VehicleSpec = VehicleSpec;
	}

	DriveAssembly->InputAssistConfig.AutoClutchRange = FVector2f(1150.0f, 1950.0f);

	// Restored original ue5_vehicle_rig_manifest.json Porsche 911 GT3 RS wheel hubs
	FVehicleAxleSpawnTemplate FrontAxle;
	FrontAxle.AxlePosition = FVector(121.40f, 0.0f, 38.77f - ChassisCenterHeightCm);
	FrontAxle.TrackWidthOverride = FrontTrackWidthCm;
	FrontAxle.TorqueWeightOverride = 0.0f;
	FrontAxle.bDiasbleSteering = false;
	FrontAxle.bDisableHandbrake = true;
	FrontAxle.bDisableTractionControl = true;

	FVehicleAxleSpawnTemplate RearAxle;
	RearAxle.AxlePosition = FVector(-124.06f, 0.0f, 38.77f - ChassisCenterHeightCm);
	RearAxle.TrackWidthOverride = RearTrackWidthCm;
	RearAxle.TorqueWeightOverride = 1.0f;
	RearAxle.bDiasbleSteering = true;
	RearAxle.bDisableHandbrake = false;
	RearAxle.bDisableTractionControl = false;

	DriveAssembly->AxleTemplates = { FrontAxle, RearAxle };
}

void AVesperaRaceVehicle::SetInitialWeatherAndCamera(bool bInWet, bool bInCockpit)
{
	bWetWeatherActive = bInWet;
	bCockpitCameraActive = bInCockpit;
}

void AVesperaRaceVehicle::SetActiveCircuit(AVesperaCircuitSpline* InCircuit)
{
	CachedCircuit = InCircuit;
}

void AVesperaRaceVehicle::SetWeatherFromDirector(bool bInWet)
{
	bWetWeatherActive = bInWet;
	ApplyTrackWeatherMPC();
	ThermalGripSyncTimer = 10.0f;
}

void AVesperaRaceVehicle::SetGridLiveryIndex(int32 InLiveryIdx)
{
	GridLiveryIndex = FMath::Clamp(InLiveryIdx, 0, 5);
}

float AVesperaRaceVehicle::ComputeEffectiveVehicleMassKg() const
{
	float RepairBallastKg = 0.0f;
	if (!bIsAIControlled)
	{
		if (const UVesperaGameInstance* GI = Cast<UVesperaGameInstance>(GetGameInstance()))
		{
			if (GI->bHasCarbonRepairScar)
			{
				RepairBallastKg = FMath::Clamp(GI->ChassisRepairBallastKg, 0.0f, 60.0f);
			}
		}
	}
	return FMath::Max(600.0f, BaseDryMassKg + FuelRemainingKg + RepairBallastKg + 78.0f);
}

bool AVesperaRaceVehicle::IsSessionLockedForSandboxMutations() const
{
	// Restored full live sandbox shortcuts (1/2/3 car swap, G Factory Garage, T weather toggle)
	return false;
}

void AVesperaRaceVehicle::SetAIControlled(bool bInIsAI)
{
	bIsAIControlled = bInIsAI;
	if (bIsAIControlled)
	{
		if (CockpitDashLight) CockpitDashLight->SetVisibility(false);
		if (ChaseCamera) ChaseCamera->SetActive(false);
		if (CockpitCamera) CockpitCamera->SetActive(false);
		if (BonnetCamera) BonnetCamera->SetActive(false);
		if (TvBroadcastCamera) TvBroadcastCamera->SetActive(false);
	}
}

void AVesperaRaceVehicle::SetHeadlightsEnabled(bool bEnabled)
{
	if (LeftHeadlight) LeftHeadlight->SetVisibility(bEnabled);
	if (RightHeadlight) RightHeadlight->SetVisibility(bEnabled);
}

void AVesperaRaceVehicle::ApplyAIControlInputs(float InThrottle, float InBrake, float InSteer, bool bInDrs, bool bInErs)
{
	CachedThrottleInput = FMath::Clamp(InThrottle, 0.0f, 1.0f);
	CachedBrakeInput = FMath::Clamp(InBrake, 0.0f, 1.0f);
	CachedSteerInput = FMath::Clamp(InSteer, -1.0f, 1.0f);
	FilteredSteerInput = CachedSteerInput;
	bErsRequested = bInErs;

	if (AeroThermal)
	{
		AeroThermal->bDrsRequested = (CachedBrakeInput > 0.12f) ? false : bInDrs;
	}
	if (DriveAssembly)
	{
		DriveAssembly->InputThrottle(CachedThrottleInput, false);
		DriveAssembly->InputBrake(CachedBrakeInput, false);
		DriveAssembly->InputSteering(CachedSteerInput, true);
	}
}

void AVesperaRaceVehicle::TeleportToTrackTransform(const FTransform& NewTransform)
{
	if (ChassisCollider)
	{
		ChassisCollider->SetPhysicsLinearVelocity(FVector::ZeroVector);
		ChassisCollider->SetPhysicsAngularVelocityInDegrees(FVector::ZeroVector);
	}
	SetActorLocationAndRotation(NewTransform.GetLocation(), NewTransform.GetRotation().Rotator(), false, nullptr, ETeleportType::TeleportPhysics);
	SafeSpawnTransform = NewTransform;
	if (DriveAssembly)
	{
		if (UVehicleWheelCoordinatorComponent* Coordinator = DriveAssembly->GetWheelCoordinator())
		{
			Coordinator->ResetChassisMomentumHistory();
		}
	}
	PrevWorldVelocityMs = FVector::ZeroVector;
}

void AVesperaRaceVehicle::BeginPlay()
{
	Super::BeginPlay();

	SafeSpawnTransform = GetActorTransform();
	CachedCircuit = AVesperaCircuitSpline::FindInWorld(GetWorld());
	BaseDryMassKg = VehicleSpec ? VehicleSpec->DryMassKg : 1300.0f;
	LiveFrontBrakeBias = VehicleSpec ? VehicleSpec->FrontBrakeBias : 0.60f;
	FuelRemainingKg = (RosterSlotId == 2) ? 35.0f : 48.0f;
	ErsBattery01 = 1.0f;
	TireWearRemaining01 = 1.0f;

	if (DefaultCarSkeletalMesh && CarMesh)
	{
		CarMesh->SetSkinnedAssetAndUpdate(DefaultCarSkeletalMesh);
	}

	if (AeroThermal && VehicleSpec)
	{
		AeroThermal->VehicleSpec = VehicleSpec;
		AeroThermal->BindChassisAndCacheSpec(ChassisCollider);
	}

	if (AudioBridge)
	{
		AudioBridge->OnAudioParamsUpdated.AddDynamic(this, &AVesperaRaceVehicle::HandleFmodAudioParams);
	}

	if (!bIsAIControlled)
	{
		if (ChassisCollider)
		{
			ChassisCollider->SetNotifyRigidBodyCollision(true);
			ChassisCollider->OnComponentHit.AddDynamic(this, &AVesperaRaceVehicle::HandleChassisHit);
		}
		if (UGameInstance* GI = GetGameInstance())
		{
			if (UVesperaTelemetrySubsystem* TelemetrySub = GI->GetSubsystem<UVesperaTelemetrySubsystem>())
			{
				TelemetrySub->OnBackfireEvent.AddDynamic(this, &AVesperaRaceVehicle::HandleExhaustPop);
			}
		}
	}

	// Bind vehicle-specific FMOD Studio 2.03.15 Real Dyno Engine Bank + Exhaust Pop SFX
	if (EngineFmodAudio && !EngineFmodAudio->Event)
	{
		if (UFMODEvent* EngineEv = Cast<UFMODEvent>(StaticLoadObject(
			UFMODEvent::StaticClass(),
			nullptr,
			*EngineFmodEventPath)))
		{
			EngineFmodAudio->SetEvent(EngineEv);
			EngineFmodAudio->Play();
		}
	}

	if (!bIsAIControlled && ExhaustPopFmodAudio && !ExhaustPopFmodAudio->Event)
	{
		if (UFMODEvent* PopEv = Cast<UFMODEvent>(StaticLoadObject(
			UFMODEvent::StaticClass(),
			nullptr,
			TEXT("/Game/FMOD/Events/Vehicles/SFX_ExhaustPop.SFX_ExhaustPop"))))
		{
			ExhaustPopFmodAudio->SetEvent(PopEv);
		}
	}

	// Bind dynamic tarmac material instances for instant Dry/Wet reflective puddles (T key) on both GP Circuit & Proving Ground!
	if (!bIsAIControlled)
	{
		TarmacWeatherMIDs.Empty();
		if (UWorld* World = GetWorld())
		{
			for (TActorIterator<AStaticMeshActor> It(World); It; ++It)
			{
				AStaticMeshActor* SMA = *It;
				if (!SMA) continue;
				const FString Name = SMA->GetName();
				if (SMA->ActorHasTag(TEXT("Vespera_Tarmac")) || Name.Contains(TEXT("TarmacSlab")) || Name.Contains(TEXT("VesperaGP_Road")))
				{
					if (UStaticMeshComponent* SMComp = SMA->GetStaticMeshComponent())
					{
						if (UMaterialInstanceDynamic* MID = SMComp->CreateAndSetMaterialInstanceDynamic(0))
						{
							TarmacWeatherMIDs.Add(MID);
						}
					}
				}
			}
		}
	}
	TireSmokeMaterial = Cast<UMaterialInterface>(StaticLoadObject(
		UMaterialInterface::StaticClass(),
		nullptr,
		TEXT("/Game/Materials/M_VesperaTireSmoke.M_VesperaTireSmoke")));
	if (!bIsAIControlled)
	{
		SkidmarkMaterial = Cast<UMaterialInterface>(StaticLoadObject(
			UMaterialInterface::StaticClass(),
			nullptr,
			TEXT("/Game/Materials/M_VesperaSkidmark.M_VesperaSkidmark")));
		TitaniumSparkMaterial = Cast<UMaterialInterface>(StaticLoadObject(
			UMaterialInterface::StaticClass(),
			nullptr,
			TEXT("/Game/Materials/M_Vespera_TitaniumSpark.M_Vespera_TitaniumSpark")));
	}

	ActiveCameraMode = bCockpitCameraActive ? EVesperaCameraMode::Cockpit : EVesperaCameraMode::Chase;
	if (!bIsAIControlled && ChaseCamera && CockpitCamera && BonnetCamera && TvBroadcastCamera)
	{
		ChaseCamera->SetActive(ActiveCameraMode == EVesperaCameraMode::Chase);
		CockpitCamera->SetActive(ActiveCameraMode == EVesperaCameraMode::Cockpit);
		BonnetCamera->SetActive(ActiveCameraMode == EVesperaCameraMode::BonnetTCam);
		TvBroadcastCamera->SetActive(false);
	}
	if (CockpitDashLight)
	{
		CockpitDashLight->SetVisibility(!bIsAIControlled && ActiveCameraMode == EVesperaCameraMode::Cockpit);
	}

	InitialWheelBoneMeshLocations.SetNum(4);
	for (int32 i = 0; i < 4; ++i)
	{
		if (CarMesh && CarMesh->GetBoneIndex(WheelBoneNames[i]) != INDEX_NONE)
		{
			InitialWheelBoneMeshLocations[i] = CarMesh->GetBoneLocationByName(WheelBoneNames[i], EBoneSpaces::ComponentSpace);
		}
		else
		{
			InitialWheelBoneMeshLocations[i] = FVector::ZeroVector;
		}
	}

	SetupDynamicCarMaterials();
	SetupSkidAndSmokePools();
	if (!bIsAIControlled)
	{
		if (UVesperaGameInstance* GI = Cast<UVesperaGameInstance>(GetGameInstance()))
		{
			if (GI->bHasCarbonRepairScar)
			{
				ApplyChassisCarbonScarVisual(true);
			}
		}
	}
	ConfigureKinetiForgeForSpec();
	HideKinetiForgePlaceholderWheels();
	ApplyTrackWeatherMPC();
}

void AVesperaRaceVehicle::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (UWorld* World = GetWorld())
	{
		if (AVesperaRaceGameState* RGS = World->GetGameState<AVesperaRaceGameState>())
		{
			RGS->UnregisterVehicle(this);
		}
	}
	if (EngineFmodAudio)
	{
		EngineFmodAudio->Stop();
	}
	if (ExhaustPopFmodAudio)
	{
		ExhaustPopFmodAudio->Stop();
	}
	if (ActiveTireVfxNiagaraComp)
	{
		ActiveTireVfxNiagaraComp->Deactivate();
	}
	if (HitStopRealTimeRemainingSec > 0.0f && GetWorld())
	{
		UGameplayStatics::SetGlobalTimeDilation(GetWorld(), 1.0f);
		HitStopRealTimeRemainingSec = 0.0f;
	}
	if (!bIsAIControlled)
	{
		if (UGameInstance* GI = GetGameInstance())
		{
			if (UVesperaTelemetrySubsystem* TelemetrySub = GI->GetSubsystem<UVesperaTelemetrySubsystem>())
			{
				TelemetrySub->OnBackfireEvent.RemoveDynamic(this, &AVesperaRaceVehicle::HandleExhaustPop);
			}
		}
	}
	for (UDecalComponent* Decal : SkidmarkPool)
	{
		if (IsValid(Decal))
		{
			Decal->DestroyComponent();
		}
	}
	SkidmarkPool.Empty();
	for (FVesperaSmokePuff& Puff : SmokePool)
	{
		if (IsValid(Puff.MeshComp))
		{
			Puff.MeshComp->DestroyComponent();
		}
	}
	SmokePool.Empty();
	for (FVesperaSmokePuff& Sp : SparkPool)
	{
		if (IsValid(Sp.MeshComp))
		{
			Sp.MeshComp->DestroyComponent();
		}
	}
	SparkPool.Empty();

	Super::EndPlay(EndPlayReason);
}

void AVesperaRaceVehicle::SetupDynamicCarMaterials()
{
	BrakeLightMIDs.Empty();
	RainLightMIDs.Empty();
	BrakeGlowMIDs.Empty();
	UnderbodyShadowMID = nullptr;

	if (UnderbodyShadowMesh)
	{
		if (UMaterialInterface* AoMat = UnderbodyShadowMesh->GetMaterial(0))
		{
			UnderbodyShadowMID = UnderbodyShadowMesh->CreateAndSetMaterialInstanceDynamic(0);
		}
	}

	if (!CarMesh)
	{
		return;
	}

	static const FLinearColor PorscheCupLiveries[6] = {
		FLinearColor(0.76f, 0.04f, 0.04f, 1.0f),  // #01 Guards Red
		FLinearColor(0.90f, 0.91f, 0.92f, 1.0f),  // #02 Weissach White
		FLinearColor(0.92f, 0.72f, 0.04f, 1.0f),  // #03 Racing Yellow
		FLinearColor(0.05f, 0.16f, 0.56f, 1.0f),  // #04 Gentian Blue
		FLinearColor(0.08f, 0.54f, 0.16f, 1.0f),  // #05 Python Green
		FLinearColor(0.56f, 0.58f, 0.62f, 1.0f),  // #06 GT Silver Metallic
	};

	const int32 NumMats = CarMesh->GetNumMaterials();
	for (int32 i = 0; i < NumMats; ++i)
	{
		UMaterialInterface* Mat = CarMesh->GetMaterial(i);
		if (!Mat)
		{
			continue;
		}
		Mat->EnsureIsComplete();
		const FString LowerName = Mat->GetName().ToLower();
		const bool bIsPrimaryBodyPaint =
			LowerName.Contains(TEXT("mat_gt3rs_bodypaint")) ||
			LowerName.Contains(TEXT("white41")) ||
			LowerName.Contains(TEXT("paint_secondary")) ||
			LowerName.Contains(TEXT("carpaint_003"));
		if (PrimaryBodyMatSlotIdx == INDEX_NONE && bIsPrimaryBodyPaint)
		{
			PrimaryBodyMatSlotIdx = i;
			OriginalPrimaryBodyMat = Mat;
			if (LowerName.Contains(TEXT("mat_gt3rs_bodypaint")))
			{
				if (UMaterialInstanceDynamic* PaintMID = CarMesh->CreateAndSetMaterialInstanceDynamic(i))
				{
					PaintMID->SetVectorParameterValue(TEXT("LiveryTint"), PorscheCupLiveries[FMath::Clamp(GridLiveryIndex, 0, 5)]);
					OriginalPrimaryBodyMat = PaintMID;
				}
			}
		}
		const bool bIsRainLight =
			LowerName.Contains(TEXT("rainlight")) ||
			LowerName.Contains(TEXT("clearled_security"));
		const bool bIsBrakeLight =
			LowerName.Contains(TEXT("redlight")) ||
			LowerName.Contains(TEXT("rearoled")) ||
			LowerName.Contains(TEXT("tail")) ||
			LowerName.Contains(TEXT("brakelight")) ||
			LowerName.Contains(TEXT("indicator"));
		const bool bIsBrakeDisc =
			LowerName.Contains(TEXT("brakerotor")) ||
			LowerName.Contains(TEXT("caliper")) ||
			(LowerName.Contains(TEXT("brake")) && !LowerName.Contains(TEXT("brakelight")));

		if (bIsRainLight || bIsBrakeLight || bIsBrakeDisc)
		{
			if (UMaterialInstanceDynamic* MID = CarMesh->CreateAndSetMaterialInstanceDynamic(i))
			{
				if (bIsRainLight)
				{
					RainLightMIDs.Add(MID);
				}
				if (bIsBrakeLight)
				{
					BrakeLightMIDs.Add(MID);
				}
				if (bIsBrakeDisc)
				{
					BrakeGlowMIDs.Add(MID);
				}
			}
		}
	}
}

void AVesperaRaceVehicle::SetupSkidAndSmokePools()
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}

	if (!bIsAIControlled && SkidmarkMaterial)
	{
		constexpr int32 SkidPoolSize = 48;
		SkidmarkPool.Reserve(SkidPoolSize);
		for (int32 i = 0; i < SkidPoolSize; ++i)
		{
			UDecalComponent* Decal = NewObject<UDecalComponent>(this);
			if (Decal)
			{
				Decal->RegisterComponentWithWorld(World);
				Decal->SetDecalMaterial(SkidmarkMaterial);
				Decal->DecalSize = FVector(10.0f, 18.0f, 34.0f);
				Decal->SetVisibility(false);
				SkidmarkPool.Add(Decal);
			}
		}
	}

	UStaticMesh* PlaneMesh = Cast<UStaticMesh>(StaticLoadObject(
		UStaticMesh::StaticClass(), nullptr, TEXT("/Engine/BasicShapes/Plane.Plane")));
	if (TireSmokeMaterial && PlaneMesh)
	{
		// Lightweight 6-puff AI rear-wheel wet spray plume pool vs 32-puff player smoke/spray pool!
		const int32 SmokePoolSize = bIsAIControlled ? 6 : 32;
		SmokePool.Reserve(SmokePoolSize);
		for (int32 i = 0; i < SmokePoolSize; ++i)
		{
			UStaticMeshComponent* PuffMesh = NewObject<UStaticMeshComponent>(this);
			if (PuffMesh)
			{
				PuffMesh->RegisterComponentWithWorld(World);
				PuffMesh->SetStaticMesh(PlaneMesh);
				PuffMesh->SetMaterial(0, TireSmokeMaterial);
				UMaterialInstanceDynamic* PuffMID = PuffMesh->CreateAndSetMaterialInstanceDynamic(0);
				PuffMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				PuffMesh->SetCastShadow(false);
				PuffMesh->bReceivesDecals = false;
				PuffMesh->SetVisibility(false);
				PuffMesh->SetWorldScale3D(FVector(0.5f));

				FVesperaSmokePuff Puff;
				Puff.MeshComp = PuffMesh;
				Puff.MID = PuffMID;
				Puff.Age = 99.0f;
				SmokePool.Add(Puff);
			}
		}
	}

	// F1 Titanium Floor Skid-Block Spark Pool (player only!)
	if (!bIsAIControlled && TitaniumSparkMaterial && PlaneMesh)
	{
		constexpr int32 SparkPoolSize = 14;
		SparkPool.Reserve(SparkPoolSize);
		for (int32 i = 0; i < SparkPoolSize; ++i)
		{
			UStaticMeshComponent* SpMesh = NewObject<UStaticMeshComponent>(this);
			if (SpMesh)
			{
				SpMesh->RegisterComponentWithWorld(World);
				SpMesh->SetStaticMesh(PlaneMesh);
				SpMesh->SetMaterial(0, TitaniumSparkMaterial);
				SpMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				SpMesh->SetCastShadow(false);
				SpMesh->bReceivesDecals = false;
				SpMesh->SetVisibility(false);

				FVesperaSmokePuff Sp;
				Sp.MeshComp = SpMesh;
				Sp.Age = 99.0f;
				Sp.bIsSpark = true;
				SparkPool.Add(Sp);
			}
		}
	}
}

void AVesperaRaceVehicle::ConfigureKinetiForgeForSpec()
{
	if (!DriveAssembly)
	{
		return;
	}

	const float MassKg = ComputeEffectiveVehicleMassKg();
	const float IdleRpm = VehicleSpec ? VehicleSpec->IdleRpm : 1050.0f;
	const float RedlineRpm = VehicleSpec ? VehicleSpec->RedlineRpm : 7800.0f;
	const float MaxBrakeNm = VehicleSpec ? VehicleSpec->MaxBrakeTorqueNm : 5200.0f;
	const float FrontBias = VehicleSpec ? VehicleSpec->FrontBrakeBias : 0.60f;

	if (ChassisCollider)
	{
		ChassisCollider->SetMassOverrideInKg(NAME_None, MassKg, true);
		ChassisCollider->BodyInstance.COMNudge = ComNudgeCm;
		ChassisCollider->BodyInstance.UpdateMassProperties();
	}

	// 1. Engine & Turbo (Calibrated exactly to TargetPeakCrankTorqueNm!)
	if (UVehicleEngineComponent* Engine = DriveAssembly->GetEngine())
	{
		FVehicleEngineTurboConfig TurboCfg = Engine->GetTurboConfig();
		TurboCfg.MaxBoostPressure = ConfiguredTurboBoostBar;
		TurboCfg.SpoolStartRPM = IdleRpm + 750.0f;
		TurboCfg.FullBoostRPM = FMath::Lerp(IdleRpm, RedlineRpm, 0.42f);
		TurboCfg.SpoolUpDuration = 0.34f;
		TurboCfg.PressureDecayDuration = 0.16f;
		TurboCfg.BoostEfficiency = ConfiguredBoostEfficiency;
		TurboCfg.bEnableAntiLag = false;
		Engine->SetTurboConfig(TurboCfg);

		const float BoostTorqueMult = 1.0f + FMath::Max(0.0f, TurboCfg.MaxBoostPressure * TurboCfg.BoostEfficiency);

		FVehicleNaturallyAspiratedEngineConfig NACfg = Engine->GetNaturallyAspiratedEngineConfig();
		// Build a real motorsport dyno torque curve spanning exact [IdleRpm .. RedlineRpm]
		// (Replaces KinetiForge's 6,000 RPM road-car default curve that collapsed torque above 6,000 RPM!)
		RuntimeTorqueCurve = NewObject<UCurveFloat>(this);
		if (RuntimeTorqueCurve)
		{
			FRichCurve& Curve = RuntimeTorqueCurve->FloatCurve;
			const float Span = FMath::Max(1000.0f, RedlineRpm - IdleRpm);
			if (RosterSlotId == 2)
			{
				// 2026 F1 V6 Hybrid: fierce high-RPM powerband peaking at 10,500-12,200 RPM (~1,000 HP!)
				Curve.AddKey(IdleRpm,                0.76f);
				Curve.AddKey(IdleRpm + Span * 0.30f, 0.90f);
				Curve.AddKey(IdleRpm + Span * 0.65f, 1.00f);
				Curve.AddKey(IdleRpm + Span * 0.90f, 0.96f);
				Curve.AddKey(RedlineRpm,             0.88f);
			}
			else if (RosterSlotId == 3)
			{
				// 2023 Porsche 911 GT3 RS (992) 4.0L NA Flat-6: 465 Nm @ 6,300 RPM -> 525 PS (386 kW) @ 8,500 RPM, 9,000 RPM redline!
				Curve.AddKey(IdleRpm,                0.70f);
				Curve.AddKey(IdleRpm + Span * 0.35f, 0.87f);
				Curve.AddKey(IdleRpm + Span * 0.66f, 1.00f);
				Curve.AddKey(IdleRpm + Span * 0.935f, 0.946f);
				Curve.AddKey(RedlineRpm,             0.89f);
			}
			else
			{
				// BMW M4 GT3 S58 3.0L Twin-Turbo I6: broad meaty plateau 3,800-6,800 RPM (~595 HP!)
				Curve.AddKey(IdleRpm,                0.78f);
				Curve.AddKey(IdleRpm + Span * 0.35f, 0.98f);
				Curve.AddKey(IdleRpm + Span * 0.68f, 1.00f);
				Curve.AddKey(IdleRpm + Span * 0.90f, 0.92f);
				Curve.AddKey(RedlineRpm,             0.84f);
			}
			NACfg.EngineTorqueCurve = RuntimeTorqueCurve;
		}
		NACfg.MaxEngineTorque = TargetPeakCrankTorqueNm / FMath::Max(1.0f, BoostTorqueMult);
		NACfg.EngineIdleRPM = IdleRpm;
		NACfg.EngineMaxRPM = RedlineRpm;
		NACfg.EngineInertia = (RosterSlotId == 2) ? 0.11f : 0.17f;
		NACfg.RevLimiterTime = 0.042f;
		NACfg.MaxPowerLambda = 0.84f;
		NACfg.DeceleratingLambda = 0.88f;
		Engine->SetNaturallyAspiratedEngineConfig(NACfg);

		Engine->StartVehicleEngine();
	}

	// 2. Manual Sequential / PDK Motorsport Gearbox (Starts ready in 1st Gear!)
	if (UVehicleGearboxComponent* Gearbox = DriveAssembly->GetGearbox())
	{
		FVehicleGearboxConfig GBCfg = Gearbox->GetConfig();
		GBCfg.NumberOfGears = ConfiguredNumGears;
		GBCfg.FirstGear = ConfiguredFirstGear;
		GBCfg.TopGear = ConfiguredTopGear;
		GBCfg.GearRatioBias = 0.48f;
		GBCfg.ShiftDelay = (RosterSlotId == 2) ? 0.018f : 0.030f;
		GBCfg.Efficiency = 0.94f;
		GBCfg.bSequentialGearbox = true;
		if (VehicleSpec && VehicleSpec->ForwardGearRatios.Num() == ConfiguredNumGears)
		{
			GBCfg.CustomForwardGearRatios = VehicleSpec->ForwardGearRatios;
		}
		else
		{
			GBCfg.CustomForwardGearRatios.Reset();
		}
		Gearbox->SetConfig(GBCfg);
	}
	// Engage 1st gear immediately on spawn since gearbox is 100% pure manual
	DriveAssembly->ShiftToTargetGear(1, 0.0f, true);

	// 3. Friction Clutch
	if (UVehicleClutchComponent* Clutch = DriveAssembly->GetClutch())
	{
		FVehicleClutchConfig ClutchCfg = Clutch->GetConfig();
		ClutchCfg.SimMode = EClutchSimMode::FrictionClutch;
		ClutchCfg.TorsionalStiffness = 12000.0f;
		ClutchCfg.DampingRatio = 0.14f;
		ClutchCfg.Capacity = 1.70f;
		Clutch->SetConfig(ClutchCfg);
	}

	// 4. Axles, Swaybars, 2-Way LSD, Bosch TCS, Double-Wishbone Suspension & Constant-Mode Pacejka Slicks
	const float WetScale = bWetWeatherActive ? 0.74f : 1.0f;
	TArray<UVehicleAxleAssemblyComponent*> Axles = DriveAssembly->GetAxles();
	for (int32 AxleIdx = 0; AxleIdx < Axles.Num(); ++AxleIdx)
	{
		UVehicleAxleAssemblyComponent* Axle = Axles[AxleIdx];
		if (!Axle)
		{
			continue;
		}
		const bool bFront = (AxleIdx == 0);

		FVehicleAxleConfig AxleCfg = Axle->GetAxleConfig();
		AxleCfg.TorqueWeight = bFront ? 0.0f : 1.0f;
		AxleCfg.TrackWidth = bFront ? FrontTrackWidthCm : RearTrackWidthCm;
		AxleCfg.SwaybarStiffness = bFront ? FrontSwaybarStiffness : RearSwaybarStiffness;
		AxleCfg.MaxBrakeTorque = MaxBrakeNm * (bFront ? FrontBias : (1.0f - FrontBias));
		AxleCfg.bAffectedByHandbrake = !bFront;
		AxleCfg.MaxHandbrakeTorque = 3600.0f;
		Axle->SetAxleConfig(AxleCfg);

		FVehicleAxleSteeringConfig SteerCfg = Axle->GetAxleSteeringConfig();
		SteerCfg.bAffectedBySteering = bFront;
		SteerCfg.MaxSteeringAngle = MaxSteerAngleDeg;
		SteerCfg.bAckermannSteering = true;
		SteerCfg.AckermannRatio = 1.0f;
		Axle->SetAxleSteeringConfig(SteerCfg);

		FVehicleSteeringAssistConfig AssistCfg = Axle->GetSteeringAssistConfig();
		AssistCfg.bSteeringAssistEnabled = true;
		AssistCfg.Level = 0.42f;
		AssistCfg.ActivationSpeed = 2.0f;
		AssistCfg.ActivationAngle = 3.5f;
		AssistCfg.MaxSteerRate = 10.0f;
		Axle->SetSteeringAssistConfig(AssistCfg);

		FVehicleTCSConfig TcsCfg = Axle->GetTCSConfig();
		TcsCfg.bTractionControlSystemEnabled = !bFront;
		TcsCfg.OptimalSlip = ConfiguredTcsSlip;
		TcsCfg.ActivationSpeed = 0.5f;
		TcsCfg.Sensitivity = 16.0f;
		Axle->SetTCSConfig(TcsCfg);

		UVehicleDifferentialComponent* Diff = nullptr;
		Axle->GetDifferential(Diff);
		if (Diff)
		{
			FVehicleLimitedSlipDifferentialConfig DiffCfg = Diff->GetConfig();
			DiffCfg.GearRatio = ConfiguredFinalDrive;
			DiffCfg.DriveLockRatio = bFront ? 0.0f : ConfiguredLsdDrive;
			DiffCfg.CoastLockRatio = bFront ? 0.0f : ConfiguredLsdCoast;
			Diff->SetConfig(DiffCfg);
		}

		UVehicleWheelComponent* LeftWheel = nullptr;
		UVehicleWheelComponent* RightWheel = nullptr;
		Axle->GetWheels(LeftWheel, RightWheel);

		const float AxleTrackW = bFront ? FrontTrackWidthCm : RearTrackWidthCm;
		const FVector AxleRelLoc = Axle->GetRelativeLocation();
		UVehicleWheelComponent* WheelPair[2] = { LeftWheel, RightWheel };

		for (int32 SideIdx = 0; SideIdx < 2; ++SideIdx)
		{
			UVehicleWheelComponent* Wheel = WheelPair[SideIdx];
			if (!Wheel)
			{
				continue;
			}
			const float SideSign = (SideIdx == 0) ? -1.0f : 1.0f;

			FVehicleWheelConfig WCfg = Wheel->GetWheelConfig();
			WCfg.Radius = bFront ? FrontWheelRadiusCm : RearWheelRadiusCm;
			WCfg.Width = bFront ? FrontWheelWidthCm : RearWheelWidthCm;
			WCfg.Inertia = (RosterSlotId == 2) ? 0.95f : 1.25f;
			WCfg.RollingRisistance = 6.0f;
			Wheel->SetWheelConfig(WCfg);

			FVehicleTireConfig TCfg = Wheel->GetTireConfig();
			TCfg.TireFrictionCombineMode = ETireFrictionCombineMode::Constant;
			TCfg.FrictionMultiplier = (bFront ? FrontFrictionMu : RearFrictionMu) * WetScale;
			TCfg.MaxFx = bFront ? 1.04f : 1.12f;
			TCfg.MaxFy = bFront ? FrontMaxFy : RearMaxFy;
			TCfg.WheelLoadInfluenceFactor = 0.75f;
			TCfg.CombinedSlipBias = bFront ? 0.56f : 0.58f;
			TCfg.LongitudinalToLateralInterference = bFront ? 0.68f : 0.62f;
			TCfg.LateralToLongitudinalInterference = 0.70f;
			TCfg.RelaxationLength = FVector2f(0.14f, 0.24f);
			Wheel->SetTireConfig(TCfg);

			FVehicleABSConfig AbsCfg = Wheel->GetABSConfig();
			AbsCfg.bAntiBrakeSystemEnabled = true;
			AbsCfg.OptimalSlip = 0.10f;
			Wheel->SetABSConfig(AbsCfg);

			FVehicleSuspensionKinematicsConfig KineCfg = Wheel->GetSuspensionKinematicsConfig();
			KineCfg.SuspensionType = EVehicleIndependentSuspensionType::DoubleWishbone;
			KineCfg.RayCastMode = EVehicleSuspensionRayCastMode::SphereTrace;
			KineCfg.TraceChannel = ECC_Visibility;
			KineCfg.Stroke = SuspensionStrokeCm;
			KineCfg.MinStrutLength = SuspensionMinStrutCm;
			KineCfg.StaticSpindleRotation = FRotator3f(0.0f, 0.0f, bFront ? -2.4f : -1.8f);
			Wheel->SetSuspensionKinematicsConfig(KineCfg);

			// Re-place WheelComponent for the exact new DoubleWishbone + Stroke + MinStrut geometry!
			// (Fixes KinetiForge OnRegister PlaceWheel using default 40+20cm strut which pulled hubs too high!)
			FVector WheelCompPos = AxleRelLoc;
			WheelCompPos.Y += SideSign * AxleTrackW * 0.5f;
			Wheel->SetRelativeLocation(WheelCompPos);
			Wheel->CacheDesignedHubTransform(SuspensionDesignExtRatio);
			const FVector DesignedHubLocal = (FVector)Wheel->GetDesignedHubLocalTransform().GetLocation();
			const FQuat WheelRelRot = Wheel->GetRelativeRotation().Quaternion();
			WheelCompPos -= WheelRelRot.RotateVector(DesignedHubLocal);
			Wheel->SetRelativeLocation(WheelCompPos);
			Wheel->SetWheelConfig(WCfg); // Submits fresh ComponentRelativeTransform & DesignedHubLocalTransform to async bridge!

			FVehicleSuspensionSpringConfig SprCfg = Wheel->GetSuspensionSpringConfig();
			SprCfg.SpringStiffness = bFront ? FrontSpringStiffness : RearSpringStiffness;
			SprCfg.CompressionDamping = bFront ? FrontCompressionDamping : RearCompressionDamping;
			SprCfg.ReboundDamping = bFront ? FrontReboundDamping : RearReboundDamping;
			SprCfg.bUseDampingRatio = true;
			SprCfg.BottomOutStiffness = SuspensionBottomOutStiffness;
			Wheel->SetSuspensionSpringConfig(SprCfg);
		}
	}

	bKinetiForgeConfigured = true;
}

void AVesperaRaceVehicle::HideKinetiForgePlaceholderWheels()
{
	if (!DriveAssembly)
	{
		return;
	}
	TArray<UVehicleWheelComponent*> Wheels = DriveAssembly->GetWheels();
	for (UVehicleWheelComponent* Wheel : Wheels)
	{
		if (!Wheel)
		{
			continue;
		}
		Wheel->SetMesh(nullptr, FTransform::Identity, nullptr, FTransform::Identity);
		if (UStaticMeshComponent* WMesh = Wheel->GetWheelMeshComponent())
		{
			WMesh->SetStaticMesh(nullptr);
			WMesh->SetVisibility(false, true);
			WMesh->SetHiddenInGame(true, true);
			WMesh->SetCastShadow(false);
		}
		if (UStaticMeshComponent* BMesh = Wheel->GetBrakeMeshComponent())
		{
			BMesh->SetStaticMesh(nullptr);
			BMesh->SetVisibility(false, true);
			BMesh->SetHiddenInGame(true, true);
			BMesh->SetCastShadow(false);
		}
	}
}

void AVesperaRaceVehicle::EnsureEnhancedInputActionsInitialized()
{
	if (DefaultDrivingMappingContext && IA_Throttle && IA_Brake && IA_Steer)
	{
		return;
	}

	auto MakeAction = [this](const TCHAR* Name, EInputActionValueType ValType, bool bTriggerPaused = false) -> UInputAction*
	{
		UInputAction* Act = NewObject<UInputAction>(this, FName(Name));
		if (Act)
		{
			Act->ValueType = ValType;
			Act->bTriggerWhenPaused = bTriggerPaused;
		}
		return Act;
	};

	IA_Throttle     = MakeAction(TEXT("IA_Vespera_Throttle"),     EInputActionValueType::Axis1D);
	IA_Brake        = MakeAction(TEXT("IA_Vespera_Brake"),        EInputActionValueType::Axis1D);
	IA_Steer        = MakeAction(TEXT("IA_Vespera_Steer"),        EInputActionValueType::Axis1D);
	IA_Handbrake    = MakeAction(TEXT("IA_Vespera_Handbrake"),    EInputActionValueType::Boolean);
	IA_ShiftUp      = MakeAction(TEXT("IA_Vespera_ShiftUp"),      EInputActionValueType::Boolean);
	IA_ShiftDown    = MakeAction(TEXT("IA_Vespera_ShiftDown"),    EInputActionValueType::Boolean);
	IA_ToggleCamera = MakeAction(TEXT("IA_Vespera_ToggleCamera"), EInputActionValueType::Boolean);
	IA_ToggleDRS    = MakeAction(TEXT("IA_Vespera_ToggleDRS"),    EInputActionValueType::Boolean);
	IA_ErsDeploy    = MakeAction(TEXT("IA_Vespera_ErsDeploy"),    EInputActionValueType::Boolean);
	IA_PauseMenu    = MakeAction(TEXT("IA_Vespera_PauseMenu"),    EInputActionValueType::Boolean, true);

	DefaultDrivingMappingContext = NewObject<UInputMappingContext>(this, TEXT("IMC_Vespera_DrivingDefault"));
	if (DefaultDrivingMappingContext)
	{
		DefaultDrivingMappingContext->MapKey(IA_Throttle, EKeys::W);
		DefaultDrivingMappingContext->MapKey(IA_Throttle, EKeys::Up);
		DefaultDrivingMappingContext->MapKey(IA_Throttle, EKeys::Gamepad_RightTriggerAxis);

		DefaultDrivingMappingContext->MapKey(IA_Brake, EKeys::S);
		DefaultDrivingMappingContext->MapKey(IA_Brake, EKeys::Down);
		DefaultDrivingMappingContext->MapKey(IA_Brake, EKeys::Gamepad_LeftTriggerAxis);

		DefaultDrivingMappingContext->MapKey(IA_Steer, EKeys::D);
		DefaultDrivingMappingContext->MapKey(IA_Steer, EKeys::Right);
		{
			FEnhancedActionKeyMapping& LeftKey = DefaultDrivingMappingContext->MapKey(IA_Steer, EKeys::A);
			LeftKey.Modifiers.Add(NewObject<UInputModifierNegate>(DefaultDrivingMappingContext));
		}
		{
			FEnhancedActionKeyMapping& LeftArrow = DefaultDrivingMappingContext->MapKey(IA_Steer, EKeys::Left);
			LeftArrow.Modifiers.Add(NewObject<UInputModifierNegate>(DefaultDrivingMappingContext));
		}
		{
			FEnhancedActionKeyMapping& StickSteer = DefaultDrivingMappingContext->MapKey(IA_Steer, EKeys::Gamepad_LeftX);
			UInputModifierDeadZone* DeadZone = NewObject<UInputModifierDeadZone>(DefaultDrivingMappingContext);
			if (DeadZone)
			{
				DeadZone->LowerThreshold = 0.06f;
				DeadZone->UpperThreshold = 0.98f;
				StickSteer.Modifiers.Add(DeadZone);
			}
		}

		DefaultDrivingMappingContext->MapKey(IA_Handbrake,    EKeys::SpaceBar);
		DefaultDrivingMappingContext->MapKey(IA_Handbrake,    EKeys::Gamepad_FaceButton_Bottom);
		DefaultDrivingMappingContext->MapKey(IA_ShiftUp,      EKeys::E);
		DefaultDrivingMappingContext->MapKey(IA_ShiftUp,      EKeys::Gamepad_RightShoulder);
		DefaultDrivingMappingContext->MapKey(IA_ShiftDown,    EKeys::Q);
		DefaultDrivingMappingContext->MapKey(IA_ShiftDown,    EKeys::Gamepad_LeftShoulder);
		DefaultDrivingMappingContext->MapKey(IA_ToggleCamera, EKeys::C);
		DefaultDrivingMappingContext->MapKey(IA_ToggleCamera, EKeys::Gamepad_FaceButton_Top);
		DefaultDrivingMappingContext->MapKey(IA_ToggleDRS,    EKeys::F);
		DefaultDrivingMappingContext->MapKey(IA_ErsDeploy,    EKeys::B);
		DefaultDrivingMappingContext->MapKey(IA_PauseMenu,    EKeys::Escape);
		DefaultDrivingMappingContext->MapKey(IA_PauseMenu,    EKeys::P);
		DefaultDrivingMappingContext->MapKey(IA_PauseMenu,    EKeys::Gamepad_Special_Right);
	}
}

void AVesperaRaceVehicle::PawnClientRestart()
{
	Super::PawnClientRestart();
	EnsureEnhancedInputActionsInitialized();
	// unreal-enhanced-input Pattern #1: Register IMC in PawnClientRestart after possession on the owning client!
	if (APlayerController* PC = Cast<APlayerController>(GetController()))
	{
		if (ULocalPlayer* LP = PC->GetLocalPlayer())
		{
			if (UEnhancedInputLocalPlayerSubsystem* Subsystem = LP->GetSubsystem<UEnhancedInputLocalPlayerSubsystem>())
			{
				if (DefaultDrivingMappingContext)
				{
					Subsystem->AddMappingContext(DefaultDrivingMappingContext, /*Priority*/ 0);
				}
			}
		}
	}
}

void AVesperaRaceVehicle::EnhancedThrottle(const FInputActionValue& Value)
{
	ApplyThrottle(Value.Get<float>());
}

void AVesperaRaceVehicle::EnhancedBrake(const FInputActionValue& Value)
{
	ApplyBrake(Value.Get<float>());
}

void AVesperaRaceVehicle::EnhancedSteer(const FInputActionValue& Value)
{
	ApplySteering(Value.Get<float>());
}

void AVesperaRaceVehicle::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
	Super::SetupPlayerInputComponent(PlayerInputComponent);
	if (!PlayerInputComponent)
	{
		return;
	}

	EnsureEnhancedInputActionsInitialized();

	// Bind Unreal Enhanced Input actions when UEnhancedInputComponent is active (unreal-enhanced-input Pattern #1).
	// IMPORTANT: Never bind the same 10 driving/pause actions to BOTH EnhancedInput and Legacy Input simultaneously,
	// or a single press of Escape/DRS/Camera/Shift fires TWICE in the same frame and cancels itself out!
	if (UEnhancedInputComponent* EIC = Cast<UEnhancedInputComponent>(PlayerInputComponent))
	{
		if (IA_Throttle)
		{
			EIC->BindAction(IA_Throttle, ETriggerEvent::Triggered, this, &AVesperaRaceVehicle::EnhancedThrottle);
			EIC->BindAction(IA_Throttle, ETriggerEvent::Completed, this, &AVesperaRaceVehicle::EnhancedThrottle);
		}
		if (IA_Brake)
		{
			EIC->BindAction(IA_Brake, ETriggerEvent::Triggered, this, &AVesperaRaceVehicle::EnhancedBrake);
			EIC->BindAction(IA_Brake, ETriggerEvent::Completed, this, &AVesperaRaceVehicle::EnhancedBrake);
		}
		if (IA_Steer)
		{
			EIC->BindAction(IA_Steer, ETriggerEvent::Triggered, this, &AVesperaRaceVehicle::EnhancedSteer);
			EIC->BindAction(IA_Steer, ETriggerEvent::Completed, this, &AVesperaRaceVehicle::EnhancedSteer);
		}
		if (IA_Handbrake)
		{
			EIC->BindAction(IA_Handbrake, ETriggerEvent::Started,   this, &AVesperaRaceVehicle::ApplyHandbrakePressed);
			EIC->BindAction(IA_Handbrake, ETriggerEvent::Completed, this, &AVesperaRaceVehicle::ApplyHandbrakeReleased);
		}
		if (IA_ErsDeploy)
		{
			EIC->BindAction(IA_ErsDeploy, ETriggerEvent::Started,   this, &AVesperaRaceVehicle::ApplyErsPressed);
			EIC->BindAction(IA_ErsDeploy, ETriggerEvent::Completed, this, &AVesperaRaceVehicle::ApplyErsReleased);
		}
		if (IA_ShiftUp)      { EIC->BindAction(IA_ShiftUp,      ETriggerEvent::Started, this, &AVesperaRaceVehicle::ShiftUp); }
		if (IA_ShiftDown)    { EIC->BindAction(IA_ShiftDown,    ETriggerEvent::Started, this, &AVesperaRaceVehicle::ShiftDown); }
		if (IA_ToggleCamera) { EIC->BindAction(IA_ToggleCamera, ETriggerEvent::Started, this, &AVesperaRaceVehicle::ToggleCameraView); }
		if (IA_ToggleDRS)    { EIC->BindAction(IA_ToggleDRS,    ETriggerEvent::Started, this, &AVesperaRaceVehicle::ToggleDRS); }
		if (IA_PauseMenu)    { EIC->BindAction(IA_PauseMenu,    ETriggerEvent::Started, this, &AVesperaRaceVehicle::TogglePauseMenu); }
	}
	else
	{
		// Fallback only when UEnhancedInputComponent is not active
		PlayerInputComponent->BindAxis(TEXT("Throttle"), this, &AVesperaRaceVehicle::ApplyThrottle);
		PlayerInputComponent->BindAxis(TEXT("Brake"), this, &AVesperaRaceVehicle::ApplyBrake);
		PlayerInputComponent->BindAxis(TEXT("Steer"), this, &AVesperaRaceVehicle::ApplySteering);

		PlayerInputComponent->BindAction(TEXT("Handbrake"), IE_Pressed, this, &AVesperaRaceVehicle::ApplyHandbrakePressed);
		PlayerInputComponent->BindAction(TEXT("Handbrake"), IE_Released, this, &AVesperaRaceVehicle::ApplyHandbrakeReleased);
		PlayerInputComponent->BindAction(TEXT("ErsDeploy"), IE_Pressed, this, &AVesperaRaceVehicle::ApplyErsPressed);
		PlayerInputComponent->BindAction(TEXT("ErsDeploy"), IE_Released, this, &AVesperaRaceVehicle::ApplyErsReleased);
		PlayerInputComponent->BindAction(TEXT("ShiftUp"), IE_Pressed, this, &AVesperaRaceVehicle::ShiftUp);
		PlayerInputComponent->BindAction(TEXT("ShiftDown"), IE_Pressed, this, &AVesperaRaceVehicle::ShiftDown);
		PlayerInputComponent->BindAction(TEXT("ToggleCamera"), IE_Pressed, this, &AVesperaRaceVehicle::ToggleCameraView);
		PlayerInputComponent->BindAction(TEXT("ToggleDRS"), IE_Pressed, this, &AVesperaRaceVehicle::ToggleDRS);
		FInputActionBinding& PauseBind = PlayerInputComponent->BindAction(TEXT("PauseMenu"), IE_Pressed, this, &AVesperaRaceVehicle::TogglePauseMenu);
		PauseBind.bExecuteWhenPaused = true;
	}

	// Non-overlapping sandbox/setup/roster shortcuts (bound once)
	PlayerInputComponent->BindAction(TEXT("ToggleWeather"), IE_Pressed, this, &AVesperaRaceVehicle::ToggleWeather);
	PlayerInputComponent->BindAction(TEXT("CycleTimeOfDay"), IE_Pressed, this, &AVesperaRaceVehicle::CycleTimeOfDay);
	PlayerInputComponent->BindAction(TEXT("BrakeBiasUp"), IE_Pressed, this, &AVesperaRaceVehicle::AdjustBrakeBiasUp);
	PlayerInputComponent->BindAction(TEXT("BrakeBiasDown"), IE_Pressed, this, &AVesperaRaceVehicle::AdjustBrakeBiasDown);
	PlayerInputComponent->BindAction(TEXT("TcUp"), IE_Pressed, this, &AVesperaRaceVehicle::AdjustTcUp);
	PlayerInputComponent->BindAction(TEXT("TcDown"), IE_Pressed, this, &AVesperaRaceVehicle::AdjustTcDown);
	PlayerInputComponent->BindAction(TEXT("ToggleHideHud"), IE_Pressed, this, &AVesperaRaceVehicle::ToggleHideHud);
	PlayerInputComponent->BindAction(TEXT("ToggleRawPro"), IE_Pressed, this, &AVesperaRaceVehicle::ToggleRawProMode);
	PlayerInputComponent->BindAction(TEXT("ToggleFactoryGarage"), IE_Pressed, this, &AVesperaRaceVehicle::ToggleFactoryGarage);
	PlayerInputComponent->BindAction(TEXT("ToggleBroadcastOptics"), IE_Pressed, this, &AVesperaRaceVehicle::ToggleBroadcastOptics);
	PlayerInputComponent->BindAction(TEXT("ResetVehicle"), IE_Pressed, this, &AVesperaRaceVehicle::ResetVehicleOnTrack);
	PlayerInputComponent->BindAction(TEXT("SelectCarBMW"), IE_Pressed, this, &AVesperaRaceVehicle::SelectCarBMW);
	PlayerInputComponent->BindAction(TEXT("SelectCarF1"), IE_Pressed, this, &AVesperaRaceVehicle::SelectCarF1);
	PlayerInputComponent->BindAction(TEXT("SelectCarPorsche"), IE_Pressed, this, &AVesperaRaceVehicle::SelectCarPorsche);
	PlayerInputComponent->BindKey(EKeys::V, IE_Pressed, this, &AVesperaRaceVehicle::ToggleCompactHudMode);
}

void AVesperaRaceVehicle::ApplyThrottle(float Value)
{
	if (bIsAIControlled)
	{
		return;
	}
	CachedThrottleInput = FMath::Clamp(Value, 0.0f, 1.0f);
	if (DriveAssembly)
	{
		DriveAssembly->InputThrottle(CachedThrottleInput, false);
	}
}

void AVesperaRaceVehicle::ApplyBrake(float Value)
{
	if (bIsAIControlled)
	{
		return;
	}
	CachedBrakeInput = FMath::Clamp(Value, 0.0f, 1.0f);

	bool bHoldStartBrakes = false;
	if (UWorld* World = GetWorld())
	{
		if (AVesperaRaceGameState* RGS = World->GetGameState<AVesperaRaceGameState>())
		{
			bHoldStartBrakes = RGS->IsStartHoldActive();
		}
	}

	// FIA F1/GT3 safety regulation: pressing the brake automatically closes active DRS!
	if (CachedBrakeInput > 0.12f && AeroThermal && AeroThermal->bDrsRequested)
	{
		AeroThermal->bDrsRequested = false;
	}
	// Progressive trail-braking pressure curve: smooth initial bite for turn-in rotation, full peak pressure above 70%!
	const float ShapedBrake = FMath::Clamp(0.45f * CachedBrakeInput + 0.55f * CachedBrakeInput * CachedBrakeInput, 0.0f, 1.0f);
	if (DriveAssembly)
	{
		DriveAssembly->InputBrake(bHoldStartBrakes ? 1.0f : ShapedBrake, false);
	}
}

void AVesperaRaceVehicle::ApplySteering(float Value)
{
	if (bIsAIControlled)
	{
		return;
	}
	CachedSteerInput = FMath::Clamp(Value, -1.0f, 1.0f);
}

void AVesperaRaceVehicle::UpdatePrecisionSteering(float DeltaTime)
{
	if (bIsAIControlled || !DriveAssembly)
	{
		return;
	}

	// Auto-detect analog Gamepad/Wheel steering vs digital Keyboard A/D input!
	float AnalogSteer = 0.0f;
	bool bUsingAnalog = false;
	if (APlayerController* PC = Cast<APlayerController>(GetController()))
	{
		AnalogSteer = PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftX);
		if (FMath::Abs(AnalogSteer) > 0.06f)
		{
			bUsingAnalog = true;
		}
	}

	float UserSteerSens = 1.0f;
	if (UVesperaGameInstance* GI = Cast<UVesperaGameInstance>(GetGameInstance()))
	{
		UserSteerSens = FMath::Clamp(GI->SteeringSensitivity, 0.6f, 1.5f);
	}

	float TargetSteer = CachedSteerInput;
	if (bUsingAnalog)
	{
		// Clean 0.06 deadzone remapped smoothly across 0..1 with fast analog tracking
		const float Sign = FMath::Sign(AnalogSteer);
		const float Mag = FMath::Clamp((FMath::Abs(AnalogSteer) - 0.06f) / 0.94f, 0.0f, 1.0f);
		TargetSteer = Sign * Mag;
		FilteredSteerInput = FMath::FInterpTo(FilteredSteerInput, TargetSteer, DeltaTime, 18.0f * UserSteerSens);
	}
	else
	{
		// Smooth, responsive symmetric keyboard turn-in (scaled cleanly by user steering sensitivity)
		// Crisp 7.8/s self-aligning castor return-to-center
		const bool bReleasingOrCounter =
			FMath::IsNearlyZero(TargetSteer, 0.01f) ||
			(TargetSteer * FilteredSteerInput < 0.0f) ||
			(FMath::Abs(TargetSteer) < FMath::Abs(FilteredSteerInput));
		const float SteerRate = bReleasingOrCounter ? 7.8f : (3.4f * UserSteerSens);
		FilteredSteerInput = FMath::FInterpConstantTo(FilteredSteerInput, TargetSteer, DeltaTime, SteerRate);
	}

	// Balanced progressive precision curve (smooth small taps + crisp corner rotation!)
	const float AbsSteer = FMath::Abs(FilteredSteerInput);
	const float NonLinearSteer = FMath::Sign(FilteredSteerInput) * (0.60f * AbsSteer + 0.40f * AbsSteer * AbsSteer);

	// Speed-sensitive motorsport rack lock envelope (crisp rotation at every speed while staying planted!)
	const float SpeedKmh = FMath::Abs(DriveAssembly->GetVehicleForwardSpeed()) * 3.6f;
	const float SpeedScale = FMath::Lerp(0.28f, 1.0f, FMath::Exp(-SpeedKmh / FMath::Max(45.0f, SpeedSteerDecayKmh)));

	const float CommandedSteer = FMath::Clamp(NonLinearSteer * SpeedScale + ((TireWearRemaining01 < 0.42f && CachedBrakeInput > 0.35f) ? 0.045f : 0.0f), -1.0f, 1.0f);
	DriveAssembly->InputSteering(CommandedSteer, true);
}

void AVesperaRaceVehicle::ApplyHandbrakePressed()
{
	CachedHandbrakeInput = 1.0f;
	if (DriveAssembly)
	{
		DriveAssembly->InputHandbrake(1.0f, false);
	}
}

void AVesperaRaceVehicle::ApplyHandbrakeReleased()
{
	CachedHandbrakeInput = 0.0f;
	if (DriveAssembly)
	{
		DriveAssembly->InputHandbrake(0.0f, false);
	}
}

void AVesperaRaceVehicle::ApplyErsPressed()
{
	bErsRequested = true;
}

void AVesperaRaceVehicle::ApplyErsReleased()
{
	bErsRequested = false;
}

void AVesperaRaceVehicle::ShiftUp()
{
	if (!bIsAIControlled)
	{
		ManualShiftOverrideTimer = 4.0f;
		// game-feel Small Tier (+0.12 trauma + 1.4 deg Back-Ease-Out FOV kick on upshift under load!)
		if (CachedThrottleInput > 0.35f)
		{
			AddCameraTrauma(0.12f);
			FovBoostTweenDeg = FMath::Max(FovBoostTweenDeg, 1.45f);
		}
	}
	if (DriveAssembly)
	{
		DriveAssembly->ShiftUp(0.0f, false);
	}
}

void AVesperaRaceVehicle::ShiftDown()
{
	if (!bIsAIControlled)
	{
		ManualShiftOverrideTimer = 4.0f;
		AddCameraTrauma(0.10f);
	}
	if (DriveAssembly)
	{
		DriveAssembly->ShiftDown(0.0f, false);
	}
}

void AVesperaRaceVehicle::UpdatePlayerAutoGearbox(float DeltaTime, float SpeedKmh)
{
	if (bIsAIControlled || bDynoPullRunning || !DriveAssembly)
	{
		return;
	}
	ManualShiftOverrideTimer = FMath::Max(0.0f, ManualShiftOverrideTimer - DeltaTime);
	AutoShiftCooldownTimer = FMath::Max(0.0f, AutoShiftCooldownTimer - DeltaTime);

	const UVesperaGameInstance* GI = Cast<UVesperaGameInstance>(GetGameInstance());
	if ((GI && !GI->bAutoGearbox) || ManualShiftOverrideTimer > 0.0f || AutoShiftCooldownTimer > 0.0f)
	{
		return;
	}

	if (UWorld* World = GetWorld())
	{
		if (const AVesperaRaceGameState* RGS = World->GetGameState<AVesperaRaceGameState>())
		{
			if (RGS->IsStartHoldActive())
			{
				return;
			}
		}
	}

	if (UVehicleEngineComponent* Eng = DriveAssembly->GetEngine())
	{
		const float Rpm = Eng->GetRPM();
		const float Redline = FMath::Max(1000.0f, Eng->GetMaxRPM());
		const int32 Gear = DriveAssembly->GetCurrentGear();

		if (Gear < 1 && CachedThrottleInput > 0.05f && SpeedKmh < 12.0f)
		{
			DriveAssembly->ShiftToTargetGear(1, 0.0f, true);
			AutoShiftCooldownTimer = 0.24f;
		}
		else if (Gear >= 1 && Gear < ConfiguredNumGears && Rpm > Redline * 0.935f && CachedThrottleInput > 0.20f)
		{
			DriveAssembly->ShiftUp(0.0f, false);
			AutoShiftCooldownTimer = 0.20f;
		}
		else if (Gear > 1 && Rpm < Redline * 0.58f && CachedBrakeInput > 0.15f)
		{
			DriveAssembly->ShiftDown(0.0f, false);
			AutoShiftCooldownTimer = 0.22f;
		}
		else if (Gear > 1 && Rpm < Redline * 0.43f)
		{
			DriveAssembly->ShiftDown(0.0f, false);
			AutoShiftCooldownTimer = 0.22f;
		}
	}
}

void AVesperaRaceVehicle::ToggleCameraView()
{
	if (ActiveCameraMode == EVesperaCameraMode::Chase)
	{
		ActiveCameraMode = EVesperaCameraMode::Cockpit;
	}
	else if (ActiveCameraMode == EVesperaCameraMode::Cockpit)
	{
		ActiveCameraMode = EVesperaCameraMode::BonnetTCam;
	}
	else if (ActiveCameraMode == EVesperaCameraMode::BonnetTCam)
	{
		ActiveCameraMode = EVesperaCameraMode::TVTrackside;
	}
	else
	{
		ActiveCameraMode = EVesperaCameraMode::Chase;
	}

	bCockpitCameraActive = (ActiveCameraMode == EVesperaCameraMode::Cockpit);
	if (ChaseCamera)
	{
		ChaseCamera->SetActive(ActiveCameraMode == EVesperaCameraMode::Chase);
	}
	if (CockpitCamera)
	{
		CockpitCamera->SetActive(ActiveCameraMode == EVesperaCameraMode::Cockpit);
	}
	if (BonnetCamera)
	{
		BonnetCamera->SetActive(ActiveCameraMode == EVesperaCameraMode::BonnetTCam);
	}
	if (TvBroadcastCamera)
	{
		TvBroadcastCamera->SetActive(ActiveCameraMode == EVesperaCameraMode::TVTrackside);
	}
	if (CockpitDashLight)
	{
		CockpitDashLight->SetVisibility(!bIsAIControlled && ActiveCameraMode == EVesperaCameraMode::Cockpit);
	}
}

void AVesperaRaceVehicle::ToggleDRS()
{
	if (AeroThermal)
	{
		AeroThermal->bDrsRequested = !AeroThermal->bDrsRequested;
	}
}

void AVesperaRaceVehicle::ToggleWeather()
{
	if (IsSessionLockedForSandboxMutations())
	{
		return;
	}
	const bool bNewWet = !bWetWeatherActive;
	if (UWorld* World = GetWorld())
	{
		if (AVesperaRaceGameState* RGS = World->GetGameState<AVesperaRaceGameState>())
		{
			RGS->SetSessionWeather(bNewWet);
			return;
		}
	}
	SetWeatherFromDirector(bNewWet);
}

void AVesperaRaceVehicle::CycleTimeOfDay()
{
	if (UWorld* World = GetWorld())
	{
		if (AVesperaRaceGameState* RGS = World->GetGameState<AVesperaRaceGameState>())
		{
			RGS->CycleTimeOfDay();
		}
	}
}

void AVesperaRaceVehicle::AdjustBrakeBiasUp()
{
	LiveFrontBrakeBias = FMath::Clamp(LiveFrontBrakeBias + 0.01f, 0.50f, 0.68f);
	ApplyLiveBrakeBiasAndTc();
}

void AVesperaRaceVehicle::AdjustBrakeBiasDown()
{
	LiveFrontBrakeBias = FMath::Clamp(LiveFrontBrakeBias - 0.01f, 0.50f, 0.68f);
	ApplyLiveBrakeBiasAndTc();
}

void AVesperaRaceVehicle::AdjustTcUp()
{
	LiveTcLevel = FMath::Clamp(LiveTcLevel + 1, 0, 5);
	ApplyLiveBrakeBiasAndTc();
}

void AVesperaRaceVehicle::AdjustTcDown()
{
	LiveTcLevel = FMath::Clamp(LiveTcLevel - 1, 0, 5);
	ApplyLiveBrakeBiasAndTc();
}

void AVesperaRaceVehicle::ApplyLiveBrakeBiasAndTc()
{
	if (!DriveAssembly)
	{
		return;
	}
	const float MaxBrakeNm = VehicleSpec ? VehicleSpec->MaxBrakeTorqueNm : 5200.0f;
	// Map TC 0..5 -> OFF, 0.11, 0.08, 0.06, 0.045, 0.032
	static constexpr float TcSlipTargets[6] = { 0.20f, 0.11f, 0.08f, 0.06f, 0.045f, 0.032f };

	TArray<UVehicleAxleAssemblyComponent*> Axles = DriveAssembly->GetAxles();
	for (int32 AxleIdx = 0; AxleIdx < FMath::Min(2, Axles.Num()); ++AxleIdx)
	{
		UVehicleAxleAssemblyComponent* Axle = Axles[AxleIdx];
		if (!Axle)
		{
			continue;
		}
		const bool bFront = (AxleIdx == 0);
		FVehicleAxleConfig AxleCfg = Axle->GetAxleConfig();
		AxleCfg.MaxBrakeTorque = MaxBrakeNm * (bFront ? LiveFrontBrakeBias : (1.0f - LiveFrontBrakeBias));
		Axle->SetAxleConfig(AxleCfg);

		if (!bFront)
		{
			FVehicleTCSConfig TcsCfg = Axle->GetTCSConfig();
			TcsCfg.bTractionControlSystemEnabled = (LiveTcLevel > 0);
			TcsCfg.OptimalSlip = TcSlipTargets[FMath::Clamp(LiveTcLevel, 0, 5)];
			Axle->SetTCSConfig(TcsCfg);
		}
	}
}

void AVesperaRaceVehicle::TogglePauseMenu()
{
	if (bIsAIControlled)
	{
		return;
	}
	if (APlayerController* PC = Cast<APlayerController>(GetController()))
	{
		if (AVesperaBroadcastHUD* Hud = Cast<AVesperaBroadcastHUD>(PC->GetHUD()))
		{
			Hud->TogglePauseMenu();
		}
	}
}

void AVesperaRaceVehicle::ToggleHideHud()
{
	if (bIsAIControlled)
	{
		return;
	}
	if (APlayerController* PC = Cast<APlayerController>(GetController()))
	{
		if (AVesperaBroadcastHUD* Hud = Cast<AVesperaBroadcastHUD>(PC->GetHUD()))
		{
			Hud->ToggleHideHud();
		}
	}
}

void AVesperaRaceVehicle::ToggleCompactHudMode()
{
	if (bIsAIControlled)
	{
		return;
	}
	if (UVesperaGameInstance* GI = Cast<UVesperaGameInstance>(GetGameInstance()))
	{
		GI->bCompactRaceHud = !GI->bCompactRaceHud;
		GI->SaveSettingsToDisk();
	}
}

void AVesperaRaceVehicle::ToggleRawProMode()
{
	if (bIsAIControlled)
	{
		return;
	}
	bRawProMode = !bRawProMode;
	if (bRawProMode)
	{
		SavedTcBeforeRawPro = LiveTcLevel;
		LiveTcLevel = 0;
	}
	else
	{
		LiveTcLevel = SavedTcBeforeRawPro;
	}
	ApplyLiveBrakeBiasAndTc();

	if (DriveAssembly)
	{
		DriveAssembly->InputAssistConfig.bRevMatching = !bRawProMode;
		TArray<UVehicleAxleAssemblyComponent*> Axles = DriveAssembly->GetAxles();
		for (UVehicleAxleAssemblyComponent* Axle : Axles)
		{
			if (!Axle) continue;
			FVehicleSteeringAssistConfig AssistCfg = Axle->GetSteeringAssistConfig();
			AssistCfg.bSteeringAssistEnabled = !bRawProMode;
			Axle->SetSteeringAssistConfig(AssistCfg);

			UVehicleWheelComponent* WL = nullptr;
			UVehicleWheelComponent* WR = nullptr;
			Axle->GetWheels(WL, WR);
			for (UVehicleWheelComponent* W : { WL, WR })
			{
				if (!W) continue;
				FVehicleABSConfig AbsCfg = W->GetABSConfig();
				AbsCfg.bAntiBrakeSystemEnabled = !bRawProMode;
				W->SetABSConfig(AbsCfg);
			}
		}
	}

	if (APlayerController* PC = Cast<APlayerController>(GetController()))
	{
		if (AVesperaBroadcastHUD* Hud = Cast<AVesperaBroadcastHUD>(PC->GetHUD()))
		{
			Hud->SetHudHidden(bRawProMode);
		}
	}
}

void AVesperaRaceVehicle::ToggleBroadcastOptics()
{
	if (bIsAIControlled) return;
	if (UVesperaGameInstance* GI = Cast<UVesperaGameInstance>(GetGameInstance()))
	{
		GI->bEnableBroadcastOptics = !GI->bEnableBroadcastOptics;
		GI->SaveSettingsToDisk();
		if (UWorld* World = GetWorld())
		{
			if (AVesperaRaceGameState* RGS = World->GetGameState<AVesperaRaceGameState>())
			{
				RGS->TriggerPitRadio(TEXT("NADIA"), TEXT("BROADCAST OPTICS"),
					GI->bEnableBroadcastOptics ? TEXT("Real Helmet/Broadcast Optics ENABLED (Auto-Iris lag + CMOS high-RPM vibration).") : TEXT("Broadcast Optics DISABLED (Clean neutral sensor)."), 3.5f);
			}
		}
	}
}

void AVesperaRaceVehicle::ToggleFactoryGarage()
{
	if (bIsAIControlled) return;
	UWorld* World = GetWorld();
	AVesperaRaceGameState* RGS = World ? World->GetGameState<AVesperaRaceGameState>() : nullptr;
	if (!RGS) return;
	if (RGS->RacePhase == EVesperaRacePhase::FactoryGarage)
	{
		RollOutToPitLane();
	}
	else if (!IsSessionLockedForSandboxMutations())
	{
		EnterFactoryGarage(false);
	}
}

void AVesperaRaceVehicle::EnterFactoryGarage(bool bShowcaseNoUi)
{
	UWorld* World = GetWorld();
	AVesperaRaceGameState* RGS = World ? World->GetGameState<AVesperaRaceGameState>() : nullptr;
	if (!World || !RGS) return;
	if (RGS->RacePhase != EVesperaRacePhase::FactoryGarage && IsSessionLockedForSandboxMutations())
	{
		return;
	}

	// Place car centered cleanly onto the 4 CNC Billet Electronic Load-Cell Scale Pads in Pit Bay 0 (parallel to wide bay!)
	const FTransform Bay0Tf(FRotator(0.0f, 0.0f, 0.0f), FVector(-7800.0f, 3140.0f, 38.0f + ChassisCenterHeightCm + 6.0f));
	TeleportToTrackTransform(Bay0Tf);
	RGS->SetPhaseImmediate(EVesperaRacePhase::FactoryGarage);
	bLaserStandsActive = true;
	bAxleDynoPodsActive = true;
	bDynoPullRunning = false;
	GarageOrbitYawDeg = 135.0f;
	RGS->SetFactoryGarageEquipmentVisible(bLaserStandsActive, bAxleDynoPodsActive);
	ApplyFactorySetupLive();

	// Instant unobstructed Front-Left 3/4 Studio Camera INSIDE Pit Bay 0 (full car + billet scales + red lasers + crimson dyno pods!)
	if (ChaseSpringArm && ChaseCamera)
	{
		ChaseCamera->SetActive(true);
		if (CockpitCamera) CockpitCamera->SetActive(false);
		if (BonnetCamera) BonnetCamera->SetActive(false);
		if (TvBroadcastCamera) TvBroadcastCamera->SetActive(false);
		ChaseSpringArm->bDoCollisionTest = false;
		ChaseSpringArm->bEnableCameraRotationLag = false;
		ChaseSpringArm->TargetOffset = FVector(-10.0f, 0.0f, -54.0f);
		ChaseSpringArm->SocketOffset = FVector(0.0f, 0.0f, 0.0f);
		ChaseSpringArm->SetRelativeRotation(FRotator(-12.5f, GarageOrbitYawDeg, 0.0f));
		ChaseSpringArm->TargetArmLength = 465.0f;
		ChaseCamera->SetFieldOfView(58.0f);
	}

	if (!bShowcaseNoUi)
	{
		if (APlayerController* PC = Cast<APlayerController>(GetController()))
		{
			if (AVesperaBroadcastHUD* Hud = Cast<AVesperaBroadcastHUD>(PC->GetHUD()))
			{
				Hud->ShowMenuScreen(EVesperaMenuScreen::FactorySetupDyno);
			}
		}
	}
	RGS->TriggerPitRadio(TEXT("MARCO"), TEXT("FACTORY BAY 01"),
		TEXT("On billet load-cell scales. Lasers aligned, dyno pods coupled — adjust setup or run a pull."), 5.5f);
}

void AVesperaRaceVehicle::RollOutToPitLane()
{
	UWorld* World = GetWorld();
	AVesperaRaceGameState* RGS = World ? World->GetGameState<AVesperaRaceGameState>() : nullptr;
	if (!World || !RGS) return;

	bDynoPullRunning = false;
	RGS->SetFactoryGarageEquipmentVisible(false, false);
	RGS->SetPhaseImmediate(EVesperaRacePhase::Racing);
	if (ChaseSpringArm)
	{
		ChaseSpringArm->SetRelativeRotation(FRotator(-10.0f, 0.0f, 0.0f));
		ChaseSpringArm->TargetArmLength = 540.0f;
	}
	if (APlayerController* PC = Cast<APlayerController>(GetController()))
	{
		if (AVesperaBroadcastHUD* Hud = Cast<AVesperaBroadcastHUD>(PC->GetHUD()))
		{
			Hud->CloseMenuOverlay();
		}
	}
	if (DriveAssembly)
	{
		DriveAssembly->ShiftToTargetGear(1, 0.0f, true);
	}
	RGS->TriggerPitRadio(TEXT("HEINRICH"), TEXT("CHIEF ENGINEER"),
		TEXT("Pit lane is clear. Roll straight out of Bay 01, turn right onto Pit Lane and blend onto the circuit."), 5.0f);
}

void AVesperaRaceVehicle::ToggleLaserStands()
{
	bLaserStandsActive = !bLaserStandsActive;
	if (UWorld* World = GetWorld())
	{
		if (AVesperaRaceGameState* RGS = World->GetGameState<AVesperaRaceGameState>())
		{
			RGS->SetFactoryGarageEquipmentVisible(bLaserStandsActive, bAxleDynoPodsActive);
		}
	}
}

void AVesperaRaceVehicle::ToggleAxleDynoPods()
{
	bAxleDynoPodsActive = !bAxleDynoPodsActive;
	if (!bAxleDynoPodsActive) bDynoPullRunning = false;
	if (UWorld* World = GetWorld())
	{
		if (AVesperaRaceGameState* RGS = World->GetGameState<AVesperaRaceGameState>())
		{
			RGS->SetFactoryGarageEquipmentVisible(bLaserStandsActive, bAxleDynoPodsActive);
		}
	}
}

void AVesperaRaceVehicle::ApplyFactorySetupLive()
{
	FactorySetup.RideHeightOffsetMm = FMath::Clamp(FactorySetup.RideHeightOffsetMm, -20.0f, 20.0f);
	FactorySetup.FrontCamberDeg     = FMath::Clamp(FactorySetup.FrontCamberDeg, -4.5f, -0.5f);
	FactorySetup.RearCamberDeg      = FMath::Clamp(FactorySetup.RearCamberDeg, -4.0f, -0.5f);
	FactorySetup.RearWingAngleDeg   = FMath::Clamp(FactorySetup.RearWingAngleDeg, 0.0f, 14.0f);
	FactorySetup.SpringStiffnessMult = FMath::Clamp(FactorySetup.SpringStiffnessMult, 0.80f, 1.30f);
	FactorySetup.EcuBoostScale      = FMath::Clamp(FactorySetup.EcuBoostScale, 0.90f, 1.08f);

	// 1. Physically drop / raise the 3D car body live against the glowing optical laser ride-height beam!
	if (CarMesh)
	{
		CarMesh->SetRelativeLocation(FVector(0.0f, 0.0f, -ChassisCenterHeightCm + FactorySetup.RideHeightOffsetMm * 0.12f));
	}

	// 2. Sync live 120Hz Aerodynamics Wing Angle!
	if (AeroThermal)
	{
		AeroThermal->SetupWingAngleDeg = FactorySetup.RearWingAngleDeg;
	}

	// 3. Sync live 240Hz KinetiForge Spring Stiffness, Camber Grip & ECU Boost/Torque!
	if (DriveAssembly)
	{
		TArray<UVehicleAxleAssemblyComponent*> Axles = DriveAssembly->GetAxles();
		for (int32 a = 0; a < FMath::Min(2, Axles.Num()); ++a)
		{
			if (!Axles[a]) continue;
			const bool bFront = (a == 0);
			UVehicleWheelComponent* WL = nullptr;
			UVehicleWheelComponent* WR = nullptr;
			Axles[a]->GetWheels(WL, WR);
			const float CamberBonus = 1.0f + FMath::Clamp((FMath::Abs(bFront ? FactorySetup.FrontCamberDeg : FactorySetup.RearCamberDeg) - 2.0f) * 0.025f, -0.04f, 0.06f);
			for (UVehicleWheelComponent* W : { WL, WR })
			{
				if (!W) continue;
				FVehicleSuspensionSpringConfig SpCfg = W->GetSuspensionSpringConfig();
				SpCfg.SpringStiffness = (bFront ? FrontSpringStiffness : RearSpringStiffness) * FactorySetup.SpringStiffnessMult;
				// physics-tuning: preserve critical damping stability as spring rate changes
				const float DampingScale = FMath::Sqrt(FactorySetup.SpringStiffnessMult);
				SpCfg.CompressionDamping = FMath::Clamp((bFront ? FrontCompressionDamping : RearCompressionDamping) * DampingScale, 0.35f, 0.95f);
				SpCfg.ReboundDamping     = FMath::Clamp((bFront ? FrontReboundDamping : RearReboundDamping) * DampingScale, 0.45f, 0.98f);
				SpCfg.BottomOutStiffness = SuspensionBottomOutStiffness;
				W->SetSuspensionSpringConfig(SpCfg);

				FVehicleTireConfig TCfg = W->GetTireConfig();
				TCfg.MaxFy = (bFront ? FrontMaxFy : RearMaxFy) * CamberBonus;
				W->SetTireConfig(TCfg);
			}
		}
		if (UVehicleEngineComponent* Engine = DriveAssembly->GetEngine())
		{
			FVehicleEngineTurboConfig TurboCfg = Engine->GetTurboConfig();
			TurboCfg.MaxBoostPressure = IsNaturallyAspirated() ? 0.0f : (ConfiguredTurboBoostBar * FactorySetup.EcuBoostScale);
			Engine->SetTurboConfig(TurboCfg);
		}
	}
}

void AVesperaRaceVehicle::StartAxleDynoPull()
{
	if (!bAxleDynoPodsActive)
	{
		bAxleDynoPodsActive = true;
		if (UWorld* World = GetWorld())
		{
			if (AVesperaRaceGameState* RGS = World->GetGameState<AVesperaRaceGameState>())
			{
				RGS->SetFactoryGarageEquipmentVisible(bLaserStandsActive, true);
			}
		}
	}
	bDynoPullRunning = true;
	DynoPullElapsedSec = 0.0f;
	DynoPullProgress01 = 0.0f;
	DynoPeakTorqueNm = 0.0f;
	DynoPeakPowerHp = 0.0f;
	DynoPowerCurveHp.Empty();
}

void AVesperaRaceVehicle::UpdateFactoryGarageAndDyno(float DeltaTime)
{
	if (bIsAIControlled) return;
	UWorld* World = GetWorld();
	AVesperaRaceGameState* RGS = World ? World->GetGameState<AVesperaRaceGameState>() : nullptr;

	// Parc Ferme Cooling-Down Ticks when stopped hot in Pit Service or Factory Garage!
	if (AeroThermal && CurrentTelemetry.SpeedKmh < 5.0f && (CurrentTelemetry.bInPitService || (RGS && RGS->RacePhase == EVesperaRacePhase::FactoryGarage)))
	{
		float MaxB = 0.0f;
		for (float B : AeroThermal->BrakeTempC) MaxB = FMath::Max(MaxB, B);
		if (MaxB > 240.0f)
		{
			ParcFermeTickTimer -= DeltaTime;
			if (ParcFermeTickTimer <= 0.0f)
			{
				ParcFermeTickTimer = FMath::FRandRange(0.55f, 1.35f);
				// Subtle thermal manifold contraction cadence while rotors cool naturally!
				for (float& B : AeroThermal->BrakeTempC)
				{
					B = FMath::Max(85.0f, B - 6.5f);
				}
			}
		}
	}

	if (!RGS || RGS->RacePhase != EVesperaRacePhase::FactoryGarage)
	{
		bDynoPullRunning = false;
		return;
	}

	// Keep Live Axle-Hub Dynamometer Sweep active (4.8s full-load sweep 2,000 -> Redline -> lift-off flame pop!)
	if (bDynoPullRunning)
	{
		constexpr float SweepDur = 4.6f;
		constexpr float CoastDur = 1.1f;
		DynoPullElapsedSec += DeltaTime;
		const float IdleR = VehicleSpec ? VehicleSpec->IdleRpm : 1050.0f;
		const float RedR  = VehicleSpec ? VehicleSpec->RedlineRpm : 7800.0f;

		if (DynoPullElapsedSec <= SweepDur)
		{
			const float EffectiveEcuScale = IsNaturallyAspirated() ? 1.0f : FactorySetup.EcuBoostScale;
			DynoPullProgress01 = FMath::Clamp(DynoPullElapsedSec / SweepDur, 0.0f, 1.0f);
			DynoLiveRpm = FMath::Lerp(IdleR + 950.0f, RedR * 0.99f, FMath::Pow(DynoPullProgress01, 0.88f));
			const float CurveShape = FMath::Sin(FMath::Clamp(DynoPullProgress01 * 0.85f + 0.15f, 0.0f, 1.0f) * PI * 0.72f);
			DynoLiveTorqueNm = TargetPeakCrankTorqueNm * EffectiveEcuScale * FMath::Clamp(0.72f + 0.28f * CurveShape, 0.70f, 1.00f);
			DynoLivePowerHp  = (DynoLiveTorqueNm * DynoLiveRpm) / 7127.0f;
			DynoPeakTorqueNm = FMath::Max(DynoPeakTorqueNm, DynoLiveTorqueNm);
			DynoPeakPowerHp  = FMath::Max(DynoPeakPowerHp, DynoLivePowerHp);

			if (DynoPowerCurveHp.Num() < 24 && DynoPullProgress01 >= (DynoPowerCurveHp.Num() / 23.0f))
			{
				DynoPowerCurveHp.Add(DynoLivePowerHp);
			}

			// Heat rear ceramic rotors & drive real FMOD Engine Studio audio resonant inside the concrete garage bay!
			if (AeroThermal && AeroThermal->BrakeTempC.Num() >= 4)
			{
				AeroThermal->BrakeTempC[2] = FMath::Min(760.0f, AeroThermal->BrakeTempC[2] + 165.0f * DeltaTime);
				AeroThermal->BrakeTempC[3] = FMath::Min(760.0f, AeroThermal->BrakeTempC[3] + 165.0f * DeltaTime);
			}
			if (EngineFmodAudio && EngineFmodAudio->Event)
			{
				if (!EngineFmodAudio->IsPlaying()) EngineFmodAudio->Play();
				EngineFmodAudio->SetParameter(TEXT("RPM"), DynoLiveRpm);
				EngineFmodAudio->SetParameter(TEXT("Load"), 1.0f);
				EngineFmodAudio->SetParameter(TEXT("Boost"), IsNaturallyAspirated() ? 0.0f : (ConfiguredTurboBoostBar * EffectiveEcuScale * DynoPullProgress01));
				EngineFmodAudio->SetParameter(TEXT("CockpitOcclusion"), 0.0f);
			}
		}
		else if (DynoPullElapsedSec <= SweepDur + CoastDur)
		{
			if (DynoPullElapsedSec - DeltaTime <= SweepDur)
			{
				// Redline lift-off backfire flames + warm orange asphalt flash + FMOD overrun pop!
				HandleExhaustPop(1.0f);
				RGS->TriggerPitRadio(TEXT("HEINRICH"), TEXT("DYNO TELEMETRY"),
					FString::Printf(TEXT("Dyno pull complete: %.0f HP peak / %.0f Nm torque at ECU %.0f%%."), DynoPeakPowerHp, DynoPeakTorqueNm, FactorySetup.EcuBoostScale * 100.0f), 5.5f);
			}
			const float CoastFrac = (DynoPullElapsedSec - SweepDur) / CoastDur;
			DynoLiveRpm = FMath::Lerp(RedR * 0.99f, IdleR, CoastFrac);
			if (EngineFmodAudio && EngineFmodAudio->Event)
			{
				EngineFmodAudio->SetParameter(TEXT("RPM"), DynoLiveRpm);
				EngineFmodAudio->SetParameter(TEXT("Load"), -0.85f);
				EngineFmodAudio->SetParameter(TEXT("Boost"), 0.0f);
			}
		}
		else
		{
			bDynoPullRunning = false;
			DynoPullProgress01 = 1.0f;
		}
	}
}

void AVesperaRaceVehicle::GetCornerWeightsKg(float& OutLF, float& OutRF, float& OutLR, float& OutRR, float& OutCrossPct) const
{
	float BallastKg = 0.0f;
	if (!bIsAIControlled)
	{
		if (const UVesperaGameInstance* GI = Cast<UVesperaGameInstance>(GetGameInstance()))
		{
			if (GI->bHasCarbonRepairScar)
			{
				BallastKg = FMath::Clamp(GI->ChassisRepairBallastKg, 0.0f, 60.0f);
			}
		}
	}
	const float TotalMass = ComputeEffectiveVehicleMassKg();
	// Support authentic rear-engine 911 GT3 RS (39/61) through front-engine GT3 (52/48) without clamping to 42%!
	const float FrontFrac = FMath::Clamp((VehicleSpec ? VehicleSpec->FrontWeightDistribution : 0.50f) - FactorySetup.RideHeightOffsetMm * 0.0008f, 0.36f, 0.58f);
	const float FrontKg = TotalMass * FrontFrac;
	const float RearKg  = TotalMass * (1.0f - FrontFrac);
	// Subtle realistic LHD driver bias + repair fender weight on front-right
	const float DriverBias = (RosterSlotId == 2) ? 0.0f : 12.0f;
	OutLF = FrontKg * 0.5f + DriverBias * 0.6f;
	OutRF = FrontKg * 0.5f - DriverBias * 0.6f + BallastKg * 0.7f;
	OutLR = RearKg * 0.5f + DriverBias * 0.4f;
	OutRR = RearKg * 0.5f - DriverBias * 0.4f + BallastKg * 0.3f;
	OutCrossPct = ((OutRF + OutLR) / FMath::Max(1.0f, OutLF + OutRF + OutLR + OutRR)) * 100.0f;
}

void AVesperaRaceVehicle::ApplyChassisCarbonScarVisual(bool bScarred)
{
	if (!CarMesh || PrimaryBodyMatSlotIdx == INDEX_NONE) return;
	if (bScarred)
	{
		if (UMaterialInterface* CarbonMat = Cast<UMaterialInterface>(StaticLoadObject(
			UMaterialInterface::StaticClass(), nullptr, TEXT("/Game/Materials/TrackGP/M_Dyno_DarkCarbon.M_Dyno_DarkCarbon"))))
		{
			CarMesh->SetMaterial(PrimaryBodyMatSlotIdx, CarbonMat);
		}
	}
	else if (OriginalPrimaryBodyMat)
	{
		CarMesh->SetMaterial(PrimaryBodyMatSlotIdx, OriginalPrimaryBodyMat);
	}
	if (ChassisCollider)
	{
		ChassisCollider->SetMassOverrideInKg(NAME_None, ComputeEffectiveVehicleMassKg(), true);
	}
}

void AVesperaRaceVehicle::RepairChassisCarbonScar()
{
	if (UVesperaGameInstance* GI = Cast<UVesperaGameInstance>(GetGameInstance()))
	{
		GI->bHasCarbonRepairScar = false;
		GI->ChassisRepairBallastKg = 0.0f;
		GI->SaveSettingsToDisk();
	}
	ApplyChassisCarbonScarVisual(false);
	if (UWorld* World = GetWorld())
	{
		if (AVesperaRaceGameState* RGS = World->GetGameState<AVesperaRaceGameState>())
		{
			RGS->TriggerPitRadio(TEXT("MARCO"), TEXT("LEAD MECHANIC"),
				TEXT("Replaced damaged fender with factory painted panel and pulled the 18 kg ballast. Chassis is back to baseline."), 5.0f);
		}
	}
}

void AVesperaRaceVehicle::ApplyTrackWeatherMPC()
{
	const float WetVal = bWetWeatherActive ? 1.0f : 0.0f;
	for (UMaterialInstanceDynamic* MID : TarmacWeatherMIDs)
	{
		if (IsValid(MID))
		{
			MID->SetScalarParameterValue(TEXT("Wetness"), WetVal);
		}
	}
	if (RainVeilMesh)
	{
		RainVeilMesh->SetVisibility(!bIsAIControlled && bWetWeatherActive);
	}
	if (RainVeilOuterMesh)
	{
		RainVeilOuterMesh->SetVisibility(!bIsAIControlled && bWetWeatherActive);
	}
	if (!bIsAIControlled && GetWorld())
	{
		if (AVesperaRaceGameState* RGS = GetWorld()->GetGameState<AVesperaRaceGameState>())
		{
			RGS->SetWetWeatherAtmosphere(bWetWeatherActive);
		}
	}
}

void AVesperaRaceVehicle::SelectCarBMW()
{
	if (RosterSlotId != 1)
	{
		SwitchToRosterClass(AVesperaRaceVehicle::StaticClass());
	}
}

void AVesperaRaceVehicle::SelectCarF1()
{
	if (RosterSlotId != 2)
	{
		SwitchToRosterClass(AVesperaApexF1Vehicle::StaticClass());
	}
}

void AVesperaRaceVehicle::SelectCarPorsche()
{
	if (RosterSlotId != 3)
	{
		SwitchToRosterClass(AVesperaPorscheGT3RSVehicle::StaticClass());
	}
}

void AVesperaRaceVehicle::SwitchToRosterClass(TSubclassOf<AVesperaRaceVehicle> NewVehicleClass)
{
	if (IsSessionLockedForSandboxMutations())
	{
		return;
	}
	UWorld* World = GetWorld();
	APlayerController* PC = Cast<APlayerController>(GetController());
	if (!World || !PC || !NewVehicleClass)
	{
		return;
	}

	FVector SpawnLoc = GetActorLocation();
	SpawnLoc.Z = FMath::Max(SpawnLoc.Z + 14.0f, 64.0f);
	const FRotator SpawnRot(0.0f, GetActorRotation().Yaw, 0.0f);
	const FTransform SpawnTransform(SpawnRot, SpawnLoc);

	AVesperaRaceVehicle* NewCar = World->SpawnActorDeferred<AVesperaRaceVehicle>(
		NewVehicleClass, SpawnTransform, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn);
	if (!NewCar)
	{
		return;
	}

	NewCar->SetActiveCircuit(CachedCircuit.Get());
	NewCar->SetInitialWeatherAndCamera(bWetWeatherActive, bCockpitCameraActive);
	NewCar->FinishSpawning(SpawnTransform);

	if (UVesperaGameInstance* GI = Cast<UVesperaGameInstance>(GetGameInstance()))
	{
		GI->SelectedCarSlot = NewCar->GetRosterSlotId();
	}
	if (AVesperaRaceGameState* RGS = World->GetGameState<AVesperaRaceGameState>())
	{
		const bool bLightsOn = (RGS->ActiveTimeOfDay != EVesperaTimeOfDay::BroadcastDay);
		NewCar->SetHeadlightsEnabled(bLightsOn);
		RGS->UnregisterVehicle(this);
		RGS->RegisterVehicle(NewCar, TEXT("YOU"), true);
	}

	if (EngineFmodAudio)
	{
		EngineFmodAudio->Stop();
	}

	PC->Possess(NewCar);
	if (AVesperaRaceGameState* PostRGS = World->GetGameState<AVesperaRaceGameState>())
	{
		if (PostRGS->RacePhase == EVesperaRacePhase::MainMenuOrbit)
		{
			PC->bShowMouseCursor = true;
			FInputModeGameAndUI Mode;
			Mode.SetHideCursorDuringCapture(false);
			PC->SetInputMode(Mode);
		}
	}
	Destroy();
}

void AVesperaRaceVehicle::ResetVehicleOnTrack()
{
	if (!ChassisCollider)
	{
		return;
	}
	if (UWorld* World = GetWorld())
	{
		if (AVesperaRaceGameState* RGS = World->GetGameState<AVesperaRaceGameState>())
		{
			if (RGS->RacePhase == EVesperaRacePhase::Countdown || RGS->RacePhase == EVesperaRacePhase::MainMenuOrbit)
			{
				return;
			}
			RGS->NotifyVehicleReset(this);
		}
	}

	FVector SafeLoc = GetActorLocation();
	FRotator SafeRot(0.0f, GetActorRotation().Yaw, 0.0f);

	if (CachedCircuit.IsValid() && CachedCircuit->IsCircuitLoaded())
	{
		const FVesperaTrackProjection Proj = CachedCircuit->ProjectWorldLocation(GetActorLocation());
		if (Proj.bValid)
		{
			SafeLoc = Proj.ClosestPointCm + FVector(0.0f, 0.0f, ChassisCenterHeightCm + 22.0f);
			SafeRot = FRotationMatrix::MakeFromX(Proj.TrackForward).Rotator();
			SafeRot.Pitch = 0.0f;
			SafeRot.Roll = 0.0f;
		}
	}
	else
	{
		SafeLoc.Z = FMath::Max(SafeLoc.Z + 55.0f, ChassisCenterHeightCm + 12.0f);
	}

	TeleportToTrackTransform(FTransform(SafeRot, SafeLoc));

	bZeroToHundredArmed = true;
	bZeroToHundredRunning = false;
	bHundredToZeroArmed = false;
	bHundredToZeroRunning = false;
	CurrentTelemetry.PeakLateralG = 0.0f;
}

void AVesperaRaceVehicle::AddCameraTrauma(float Amount)
{
	if (bIsAIControlled || Amount <= 0.0f)
	{
		return;
	}
	// game-feel Pattern #1: hits add and clamp to [0..1]; they never overwrite a stronger active trauma
	CameraTrauma = FMath::Clamp(CameraTrauma + Amount, 0.0f, 1.0f);
}

void AVesperaRaceVehicle::TriggerCollisionHitStop(float RealDurationSec, float SlowTimeDilation)
{
	if (bIsAIControlled)
	{
		return;
	}
	// game-feel Pattern #2 & Gotchas: cap freeze <= 0.15s real time; only the newest hit-stop ID owns restoring TimeDilation = 1.0
	const float ClampedDur  = FMath::Clamp(RealDurationSec, 0.01f, 0.15f);
	const float ClampedSlow = FMath::Clamp(SlowTimeDilation, 0.02f, 1.0f);
	++ActiveHitStopId;
	OwningHitStopId = ActiveHitStopId;
	HitStopRealTimeRemainingSec = ClampedDur;
	if (UWorld* World = GetWorld())
	{
		UGameplayStatics::SetGlobalTimeDilation(World, ClampedSlow);
	}
}

void AVesperaRaceVehicle::StepHitStopRealTime(float RealDeltaSeconds)
{
	if (HitStopRealTimeRemainingSec <= 0.0f || RealDeltaSeconds <= 0.0f)
	{
		return;
	}
	HitStopRealTimeRemainingSec = FMath::Max(0.0f, HitStopRealTimeRemainingSec - RealDeltaSeconds);
	if (HitStopRealTimeRemainingSec <= 0.0f && OwningHitStopId == ActiveHitStopId)
	{
		if (UWorld* World = GetWorld())
		{
			UGameplayStatics::SetGlobalTimeDilation(World, 1.0f);
		}
	}
}

void AVesperaRaceVehicle::TriggerNiagaraOneShotImpact(
	UNiagaraSystem* SystemAsset,
	const FVector& WorldLocation,
	const FRotator& WorldRotation,
	float Intensity)
{
	if (bIsAIControlled)
	{
		return;
	}
	if (SystemAsset != nullptr && SystemAsset == ExhaustBackfireNiagaraSystem)
	{
		++NiagaraBackfireTriggerCount;
	}
	else
	{
		++NiagaraImpactTriggerCount;
	}
	// unreal-niagara Pattern #1: null-check system asset & world, use AutoRelease pooling for frequent one-shots, and never cache AutoRelease pointer!
	if (!SystemAsset || !GetWorld())
	{
		return;
	}
	const float Scale = FMath::Clamp(0.75f + 0.50f * Intensity, 0.5f, 1.75f);
	UNiagaraFunctionLibrary::SpawnSystemAtLocation(
		GetWorld(),
		SystemAsset,
		WorldLocation,
		WorldRotation,
		FVector(Scale),
		/*bAutoDestroy*/ true,
		/*bAutoActivate*/ true,
		ENCPoolMethod::AutoRelease);
}

void AVesperaRaceVehicle::UpdateNiagaraTireAndExhaustVfx(float DeltaTime, float MaxSlipRatio, float SpeedKmh)
{
	if (bIsAIControlled)
	{
		return;
	}
	const bool bShouldEmit = (bWetWeatherActive && SpeedKmh > 45.0f) || (MaxSlipRatio > 0.34f && SpeedKmh > 10.0f) || (CurrentTelemetry.GravelIntensity > 0.12f && SpeedKmh > 12.0f);
	const float TargetSpawnRate = bShouldEmit
		? FMath::Clamp((bWetWeatherActive ? (SpeedKmh * 1.15f) : (MaxSlipRatio * 180.0f)) + CurrentTelemetry.GravelIntensity * 140.0f, 18.0f, 320.0f)
		: 0.0f;
	LastNiagaraUserSpawnRate = TargetSpawnRate;

	if (!TireSmokeSprayNiagaraSystem || !ChassisCollider)
	{
		return;
	}

	// unreal-niagara Pattern #1: Spawn looping system attached once, drive User.* parameters, and Deactivate() when done so components never leak!
	if (bShouldEmit && !ActiveTireVfxNiagaraComp)
	{
		ActiveTireVfxNiagaraComp = UNiagaraFunctionLibrary::SpawnSystemAttached(
			TireSmokeSprayNiagaraSystem,
			ChassisCollider,
			NAME_None,
			FVector(-135.0f, 0.0f, -ChassisCenterHeightCm + 12.0f),
			FRotator::ZeroRotator,
			EAttachLocation::KeepRelativeOffset,
			/*bAutoDestroy*/ false);
	}

	if (ActiveTireVfxNiagaraComp)
	{
		if (bShouldEmit)
		{
			if (!ActiveTireVfxNiagaraComp->IsActive())
			{
				ActiveTireVfxNiagaraComp->Activate(false);
			}
			const FLinearColor SmokeCol = (CurrentTelemetry.GravelIntensity > 0.12f)
				? FLinearColor(0.76f, 0.68f, 0.54f, 1.0f)
				: (bWetWeatherActive ? FLinearColor(0.84f, 0.89f, 0.95f, 1.0f) : FLinearColor(0.86f, 0.88f, 0.92f, 1.0f));
			ActiveTireVfxNiagaraComp->SetVariableFloat(TEXT("User.SpawnRate"), TargetSpawnRate);
			ActiveTireVfxNiagaraComp->SetVariableFloat(TEXT("User.SlipIntensity"), FMath::Clamp(MaxSlipRatio, 0.0f, 2.0f));
			ActiveTireVfxNiagaraComp->SetVariableLinearColor(TEXT("User.SmokeColor"), SmokeCol);
			ActiveTireVfxNiagaraComp->SetVariableBool(TEXT("User.WetMode"), bWetWeatherActive);
		}
		else if (ActiveTireVfxNiagaraComp->IsActive())
		{
			ActiveTireVfxNiagaraComp->SetVariableFloat(TEXT("User.SpawnRate"), 0.0f);
			ActiveTireVfxNiagaraComp->Deactivate();
		}
	}
}

void AVesperaRaceVehicle::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	if (!bKinetiForgeConfigured)
	{
		ConfigureKinetiForgeForSpec();
		HideKinetiForgePlaceholderWheels();
	}

	// Real unscaled delta time for hit-stop & trauma decay (game-feel Pattern #1 & #2)
	const float CurrentDilation = GetWorld() ? FMath::Max(UGameplayStatics::GetGlobalTimeDilation(GetWorld()), 0.0001f) : 1.0f;
	const float RealDt = FMath::Min(DeltaTime / CurrentDilation, 0.10f);
	StepHitStopRealTime(RealDt);

	// Hitch-guarded simulation delta time (physics-tuning Gotcha: clamp large dt after a frame hitch)
	const float SimDt = FMath::Min(DeltaTime, 1.0f / 30.0f);

	ExhaustPopCooldown = FMath::Max(0.0f, ExhaustPopCooldown - SimDt);

	UpdatePrecisionSteering(SimDt);
	UpdatePlayerAutoGearbox(SimDt, DriveAssembly ? (FMath::Abs(DriveAssembly->GetVehicleForwardSpeed()) * 3.6f) : 0.0f);
	UpdateVisualWheelBones(SimDt);
	UpdateDynamicLightsAndBrakes(SimDt);
	UpdateExhaustBackfireVfx(SimDt);
	UpdateFactoryGarageAndDyno(SimDt);
	UpdateDynamicCamera(RealDt);
	UpdateThermalGripCoupling(DeltaTime);
	PublishAllTelemetry(DeltaTime);
}

void AVesperaRaceVehicle::UpdateCarSpecificSystems(float DeltaTime, float SpeedKmh, bool bInPitBox, int32 WheelsOnGravel)
{
	if (!DriveAssembly)
	{
		return;
	}

	// 1. F1 2026 ERS / MGU-K Hybrid Energy Recovery & Overtake Deployment (via KinetiForge SetP1MotorTorque!)
	bool bDeployingNow = false;
	if (RosterSlotId == 2)
	{
		if (UVehicleEngineComponent* Engine = DriveAssembly->GetEngine())
		{
			if (bErsRequested && CachedThrottleInput > 0.35f && ErsBattery01 > 0.02f && SpeedKmh > 35.0f)
			{
				bDeployingNow = true;
				Engine->SetP1MotorTorque(260.0f);
				ErsBattery01 = FMath::Clamp(ErsBattery01 - 0.14f * DeltaTime, 0.0f, 1.0f);
			}
			else
			{
				Engine->SetP1MotorTorque(0.0f);
				if (CachedBrakeInput > 0.15f && SpeedKmh > 45.0f)
				{
					// MGU-K kinetic braking harvest
					ErsBattery01 = FMath::Clamp(ErsBattery01 + 0.16f * CachedBrakeInput * DeltaTime, 0.0f, 1.0f);
				}
				else if (CachedThrottleInput > 0.50f && SpeedKmh > 140.0f)
				{
					// Subtle MGU-H exhaust thermal harvest on straights
					ErsBattery01 = FMath::Clamp(ErsBattery01 + 0.018f * DeltaTime, 0.0f, 1.0f);
				}
			}
		}
	}
	CurrentTelemetry.ErsBattery01 = ErsBattery01;
	CurrentTelemetry.bErsDeploying = bDeployingNow;

	// 2. Porsche 911 GT3 RS Active Speed-Sensitive Rear-Axle Steering (Counter-phase < 65 km/h, In-phase > 95 km/h!)
	if (RosterSlotId == 3)
	{
		TArray<UVehicleAxleAssemblyComponent*> Axles = DriveAssembly->GetAxles();
		if (Axles.Num() >= 2 && Axles[1])
		{
			float TargetRearMaxDeg = 0.0f;
			if (SpeedKmh < 65.0f)
			{
				TargetRearMaxDeg = FMath::GetMappedRangeValueClamped(FVector2D(10.0f, 65.0f), FVector2D(-2.0f, 0.0f), SpeedKmh);
			}
			else
			{
				TargetRearMaxDeg = FMath::GetMappedRangeValueClamped(FVector2D(70.0f, 145.0f), FVector2D(0.0f, 1.4f), SpeedKmh);
			}
			if (FMath::Abs(TargetRearMaxDeg - LastRearSteerAngleCmd) > 0.08f)
			{
				FVehicleAxleSteeringConfig RearSteerCfg = Axles[1]->GetAxleSteeringConfig();
				RearSteerCfg.bAffectedBySteering = true;
				RearSteerCfg.MaxSteeringAngle = TargetRearMaxDeg;
				RearSteerCfg.bAckermannSteering = false;
				Axles[1]->SetAxleSteeringConfig(RearSteerCfg);
				LastRearSteerAngleCmd = TargetRearMaxDeg;
			}
		}
	}

	// 3. Tire Degradation & Fuel Burn (Realistic endurance progression!)
	const float SpeedMs = SpeedKmh / 3.6f;
	const float SlipStress = 1.0f + FMath::Clamp(CurrentTelemetry.MaxTireSlip, 0.0f, 1.5f) * 3.2f;
	TireWearRemaining01 = FMath::Clamp(TireWearRemaining01 - 0.000018f * SpeedMs * SlipStress * DeltaTime, 0.25f, 1.0f);

	const float MaxFuelKg = (RosterSlotId == 2) ? 35.0f : 48.0f;
	FuelRemainingKg = FMath::Clamp(FuelRemainingKg - 0.045f * (0.12f + CachedThrottleInput) * DeltaTime, 1.0f, MaxFuelKg);

	// 4. Pit-Lane Full Service Box (Fresh Slicks + Refuel + Brake/Tire Cooling when < 80 km/h in pit box!)
	const bool bServicing = bInPitBox && SpeedKmh < 80.0f;
	if (bServicing)
	{
		TireWearRemaining01 = FMath::Clamp(TireWearRemaining01 + 0.35f * DeltaTime, 0.0f, 1.0f);
		FuelRemainingKg = FMath::Clamp(FuelRemainingKg + 14.0f * DeltaTime, 0.0f, MaxFuelKg);
		ErsBattery01 = FMath::Clamp(ErsBattery01 + 0.40f * DeltaTime, 0.0f, 1.0f);
		if (AeroThermal)
		{
			for (int32 i = 0; i < 4; ++i)
			{
				if (AeroThermal->TireTempC.IsValidIndex(i))
				{
					AeroThermal->TireTempC[i] = FMath::FInterpTo(AeroThermal->TireTempC[i], 82.0f, DeltaTime, 1.8f);
				}
				if (AeroThermal->BrakeTempC.IsValidIndex(i))
				{
					AeroThermal->BrakeTempC[i] = FMath::FInterpTo(AeroThermal->BrakeTempC[i], 140.0f, DeltaTime, 1.8f);
				}
			}
		}
	}
	CurrentTelemetry.bInPitService = bServicing;
	CurrentTelemetry.TireWearRemaining01 = TireWearRemaining01;
	CurrentTelemetry.FuelRemainingKg = FuelRemainingKg;

	// 5. Real Gravel Trap Rolling Sink (forwarded to 120Hz AsyncPhysicsTickComponent per physics-tuning!) & Persistent Dragged-Gravel Spilling onto Asphalt!
	if (AeroThermal)
	{
		AeroThermal->SetAsyncGravelWheelsCount(WheelsOnGravel);
	}
	if (WheelsOnGravel > 0)
	{
		GravelCarryTimer = 2.4f;
	}
	else if (GravelCarryTimer > 0.0f)
	{
		GravelCarryTimer = FMath::Max(0.0f, GravelCarryTimer - DeltaTime);
		if (SpeedKmh > 20.0f && GetWorld())
		{
			if (AVesperaRaceGameState* RGS = GetWorld()->GetGameState<AVesperaRaceGameState>())
			{
				RGS->RecordPersistentWearMark(2, GetActorLocation() - FVector(0.0f, 0.0f, ChassisCenterHeightCm), GetActorRotation().Yaw, 1.0f);
			}
		}
	}
}

void AVesperaRaceVehicle::UpdateVisualWheelBones(float DeltaTime)
{
	if (!DriveAssembly || !CarMesh)
	{
		return;
	}

	TArray<UVehicleAxleAssemblyComponent*> Axles = DriveAssembly->GetAxles();
	if (Axles.Num() < 2)
	{
		return;
	}

	UVehicleWheelComponent* WheelsOrdered[4] = { nullptr, nullptr, nullptr, nullptr };
	Axles[0]->GetWheels(WheelsOrdered[0], WheelsOrdered[1]);
	Axles[1]->GetWheels(WheelsOrdered[2], WheelsOrdered[3]);

	const FVector MeshRelOffset = CarMesh->GetRelativeLocation();

	const float LateralSidewallDeflectCm = FMath::Clamp(CurrentTelemetry.LateralG * 0.65f, -1.6f, 1.6f);

	for (int32 i = 0; i < 4; ++i)
	{
		UVehicleWheelComponent* Wheel = WheelsOrdered[i];
		if (!Wheel || CarMesh->GetBoneIndex(WheelBoneNames[i]) == INDEX_NONE)
		{
			continue;
		}

		const FVector HubInChassis = Wheel->GetHubChassisLocation();
		const FVector HubInMesh = HubInChassis - MeshRelOffset;
		FVector TargetBonePos = InitialWheelBoneMeshLocations.IsValidIndex(i)
			? InitialWheelBoneMeshLocations[i]
			: FVector::ZeroVector;
		if (!TargetBonePos.IsNearlyZero())
		{
			const float TravelDeltaZ = FMath::Clamp(HubInMesh.Z - TargetBonePos.Z, -14.0f, 14.0f);
			TargetBonePos.Z += TravelDeltaZ;
		}
		else
		{
			TargetBonePos = HubInMesh;
		}

		// Subtle physical tire sidewall lateral deflection under heavy cornering loads
		if (Wheel->GetIsWheelOnGround())
		{
			TargetBonePos.Y -= LateralSidewallDeflectCm;
		}

		const float AngVelRadS = Wheel->GetAngularVelocity();
		WheelSpinPitchDeg[i] = FMath::Fmod(WheelSpinPitchDeg[i] - FMath::RadiansToDegrees(AngVelRadS) * DeltaTime, 360.0f);

		const float SteerYawDeg = Wheel->GetSteeringAngle();
		// Apply real physical Front/Rear Camber visual hub roll tilt live in 3D (visible right inside Optical Laser Beams!)
		const float CamberDeg = (i < 2) ? FactorySetup.FrontCamberDeg : FactorySetup.RearCamberDeg;
		const float WheelSideSign = (i % 2 == 0) ? -1.0f : 1.0f;
		const FRotator BoneRot(WheelSpinPitchDeg[i], SteerYawDeg, WheelSideSign * CamberDeg);

		CarMesh->SetBoneLocationByName(WheelBoneNames[i], TargetBonePos, EBoneSpaces::ComponentSpace);
		CarMesh->SetBoneRotationByName(WheelBoneNames[i], BoneRot, EBoneSpaces::ComponentSpace);
	}

	// Animate real F1 DRS_Flap bone smoothly open (+20 deg) when DRS is active + static Setup Wing Angle!
	if (CarMesh->GetBoneIndex(TEXT("DRS_Flap")) != INDEX_NONE)
	{
		const float SetupOffset = (FactorySetup.RearWingAngleDeg - 6.0f) * 0.75f;
		const float TargetDrsPitch = (AeroThermal && AeroThermal->bDrsRequested) ? 20.0f : (-SetupOffset);
		CurrentDrsFlapPitchDeg = FMath::FInterpTo(CurrentDrsFlapPitchDeg, TargetDrsPitch, DeltaTime, 12.0f);
		CarMesh->SetBoneRotationByName(TEXT("DRS_Flap"), FRotator(CurrentDrsFlapPitchDeg, 0.0f, 0.0f), EBoneSpaces::ComponentSpace);
	}

	// Physical Carbon Rear Wing Setup Pitch + High-Speed Aero Deflection & Buffeting Flutter!
	if (CarMesh->GetBoneIndex(TEXT("RearWing")) != INDEX_NONE)
	{
		const float DownforceN = AeroThermal ? AeroThermal->CurrentDownforceN : 0.0f;
		const float SpeedKmh = CurrentTelemetry.SpeedKmh;
		const float Flutter = (SpeedKmh > 195.0f)
			? (FMath::Sin(ChaseVibPhase * 2.4f) * FMath::Clamp((SpeedKmh - 195.0f) / 140.0f, 0.0f, 1.0f) * 0.32f)
			: 0.0f;
		const float SetupAngleBias = (FactorySetup.RearWingAngleDeg - 6.0f) * 0.85f;
		const float TargetFlexDeg = SetupAngleBias + FMath::Clamp(DownforceN / 4200.0f, 0.0f, 2.8f) + Flutter;
		CurrentRearWingFlexDeg = FMath::FInterpTo(CurrentRearWingFlexDeg, TargetFlexDeg, DeltaTime, 14.0f);
		CarMesh->SetBoneRotationByName(TEXT("RearWing"), FRotator(-CurrentRearWingFlexDeg, 0.0f, 0.0f), EBoneSpaces::ComponentSpace);
	}
}

void AVesperaRaceVehicle::UpdateDynamicLightsAndBrakes(float DeltaTime)
{
	// 1. Always-On Crimson OLED Taillight Blades (3.4 daytime OLED -> 24.0 vivid blooming brake lamps!)
	const float BrakeLightVal = (CachedBrakeInput > 0.05f) ? FMath::Lerp(7.5f, 24.0f, CachedBrakeInput) : 3.4f;
	for (UMaterialInstanceDynamic* MID : BrakeLightMIDs)
	{
		if (IsValid(MID))
		{
			MID->SetScalarParameterValue(TEXT("BrakeLightIntensity"), BrakeLightVal);
		}
	}

	// 2. FIA Center Rear Rain / ERS Strobe LED (pulses cleanly at 3.8 Hz in Wet, Night, Sunset, Pit, or Braking!)
	RainStrobePhase += DeltaTime * 3.8f * TWO_PI;
	bool bStrobeActive = bWetWeatherActive || CachedBrakeInput > 0.20f || CurrentTelemetry.bInPitService;
	bool bNightMode = false;
	if (UWorld* World = GetWorld())
	{
		if (AVesperaRaceGameState* RGS = World->GetGameState<AVesperaRaceGameState>())
		{
			bNightMode = (RGS->ActiveTimeOfDay == EVesperaTimeOfDay::FloodlitNight);
			if (RGS->ActiveTimeOfDay != EVesperaTimeOfDay::BroadcastDay)
			{
				bStrobeActive = true;
			}
		}
	}
	const float Pulse01 = (FMath::Sin(RainStrobePhase) > 0.0f) ? 1.0f : 0.12f;
	const float RainLedVal = bStrobeActive ? (16.0f * Pulse01) : 2.6f;
	for (UMaterialInstanceDynamic* MID : RainLightMIDs)
	{
		if (IsValid(MID))
		{
			MID->SetScalarParameterValue(TEXT("RainLightIntensity"), RainLedVal);
			MID->SetScalarParameterValue(TEXT("BrakeLightIntensity"), RainLedVal);
		}
	}

	// 3. Carbon-Ceramic Brake Disc Thermal Glow (520C cherry-red -> 920C incandescent orange!)
	float MaxBrakeGlow01 = 0.0f;
	if (AeroThermal)
	{
		for (int32 i = 0; i < 4; ++i)
		{
			MaxBrakeGlow01 = FMath::Max(MaxBrakeGlow01, AeroThermal->GetNormalizedBrakeGlow(i));
		}
	}
	const float GlowEmissive = MaxBrakeGlow01 * 22.0f;
	for (UMaterialInstanceDynamic* MID : BrakeGlowMIDs)
	{
		if (IsValid(MID))
		{
			MID->SetScalarParameterValue(TEXT("BrakeGlowIntensity"), GlowEmissive);
		}
	}

	// 4. Keep Underbody Contact AO naturally balanced for Day / Sunset / Night
	if (IsValid(UnderbodyShadowMID))
	{
		UnderbodyShadowMID->SetScalarParameterValue(TEXT("AOStrength"), bNightMode ? 0.45f : 0.84f);
	}
}

void AVesperaRaceVehicle::UpdateDynamicCamera(float DeltaTime)
{
	if (bIsAIControlled || !DriveAssembly)
	{
		return;
	}

	const float SpeedMs = FMath::Abs(DriveAssembly->GetVehicleForwardSpeed());
	const float SpeedRatio = FMath::Clamp(SpeedMs / 88.0f, 0.0f, 1.0f); // 0 -> 317 km/h
	ChaseVibPhase += DeltaTime * (24.0f + SpeedRatio * 42.0f);

	// game-feel Pattern #1: Screen shake from decaying trauma (Shake = trauma^2 * strength, real-time decay, summed sines at unrelated rates)
	// Runs before any phase early-return so trauma and FOV boost always decay to exact 0 rest!
	const float DilationNow = GetWorld() ? FMath::Max(UGameplayStatics::GetGlobalTimeDilation(GetWorld()), 0.0001f) : 1.0f;
	const float RealDt = FMath::Min(DeltaTime / DilationNow, 0.10f);
	if (CurrentTelemetry.KerbIntensity > 0.35f && SpeedMs > 22.0f)
	{
		CameraTrauma = FMath::Max(CameraTrauma, FMath::Min(0.22f, CurrentTelemetry.KerbIntensity * 0.22f));
	}
	if (CameraTrauma > 0.0f)
	{
		CameraTrauma = FMath::Max(0.0f, CameraTrauma - CameraTraumaDecay * RealDt);
		const float TraumaShake = CameraTrauma * CameraTrauma * CameraShakeStrength;
		TraumaOscillatorTime += RealDt * 30.0f;
		// Summed sines at incommensurate frequencies (1.7, 2.3, 1.1): organic impact shudder, never random per-frame buzz!
		CurrentTraumaCameraOffset = FVector(
			0.0f,
			14.0f * TraumaShake * FMath::Sin(TraumaOscillatorTime * 1.7f),
			10.0f * TraumaShake * FMath::Sin(TraumaOscillatorTime * 2.3f));
		CurrentTraumaCameraRollDeg = 3.2f * TraumaShake * FMath::Sin(TraumaOscillatorTime * 1.1f);
		if (CameraTrauma <= 0.0f)
		{
			CurrentTraumaCameraOffset = FVector::ZeroVector;
			CurrentTraumaCameraRollDeg = 0.0f;
		}
	}
	else
	{
		CurrentTraumaCameraOffset = FVector::ZeroVector;
		CurrentTraumaCameraRollDeg = 0.0f;
	}

	// game-feel Workflow #4: Eased Speed FOV Tweening (Cubic Ease-Out) + transient shift/ERS overshoot boost decaying to exact rest!
	FovBoostTweenDeg = FMath::FInterpTo(FovBoostTweenDeg, 0.0f, RealDt, 7.5f);
	if (FovBoostTweenDeg < 0.01f)
	{
		FovBoostTweenDeg = 0.0f;
	}
	const float EasedSpeed01 = 1.0f - FMath::Pow(1.0f - SpeedRatio, 2.4f);

	// Live Showroom Orbit Camera (Main Menu) OR Factory Garage Setup Bay Inspection Camera!
	if (UWorld* World = GetWorld())
	{
		if (AVesperaRaceGameState* RGS = World->GetGameState<AVesperaRaceGameState>())
		{
			if (RGS->RacePhase == EVesperaRacePhase::FactoryGarage && ChaseSpringArm && ChaseCamera)
			{
				if (!ChaseCamera->IsActive())
				{
					ChaseCamera->SetActive(true);
					if (CockpitCamera) CockpitCamera->SetActive(false);
					if (BonnetCamera) BonnetCamera->SetActive(false);
					if (TvBroadcastCamera) TvBroadcastCamera->SetActive(false);
				}
				// Slow dramatic Front-Left 3/4 studio inspection pan INSIDE Pit Bay 0 (frames full car + lasers + dyno pods!)
				GarageOrbitYawDeg = 135.0f + FMath::Sin(GetWorld()->GetTimeSeconds() * 0.16f) * 14.0f;
				ChaseSpringArm->bDoCollisionTest = false;
				ChaseSpringArm->bEnableCameraRotationLag = false;
				ChaseSpringArm->TargetOffset = FVector(-10.0f, 0.0f, -54.0f);
				ChaseSpringArm->SocketOffset = FVector(0.0f, 0.0f, 0.0f);
				ChaseSpringArm->SetRelativeRotation(FRotator(-12.5f, GarageOrbitYawDeg, 0.0f));
				ChaseSpringArm->TargetArmLength = 465.0f;
				ChaseCamera->SetFieldOfView(58.0f);
				return;
			}
			else if (ChaseSpringArm)
			{
				ChaseSpringArm->bDoCollisionTest = true;
				ChaseSpringArm->bEnableCameraRotationLag = true;
			}
			if (RGS->RacePhase == EVesperaRacePhase::MainMenuOrbit && ChaseSpringArm && ChaseCamera)
			{
				if (!ChaseCamera->IsActive())
				{
					ChaseCamera->SetActive(true);
					if (CockpitCamera) CockpitCamera->SetActive(false);
					if (BonnetCamera) BonnetCamera->SetActive(false);
					if (TvBroadcastCamera) TvBroadcastCamera->SetActive(false);
				}
				MenuOrbitYawDeg = FMath::Fmod(MenuOrbitYawDeg + DeltaTime * 11.0f, 360.0f);
				ChaseSpringArm->TargetOffset = FVector(0.0f, 0.0f, 26.0f);
				ChaseSpringArm->SetRelativeRotation(FRotator(-10.5f, MenuOrbitYawDeg, 0.0f));
				ChaseSpringArm->SocketOffset = FVector(0.0f, 0.0f, 18.0f);
				ChaseSpringArm->TargetArmLength = FMath::FInterpTo(ChaseSpringArm->TargetArmLength, 540.0f, DeltaTime, 4.0f);
				ChaseCamera->SetFieldOfView(FMath::FInterpTo(ChaseCamera->FieldOfView, 60.0f, DeltaTime, 4.0f));
				return;
			}
		}
	}

	// Stage 7 Toggleable Real Broadcast / Helmet-Cam Optics (CMOS high-RPM vibration & progressive lens dust!)
	bool bOpticsOn = true;
	if (UVesperaGameInstance* GI = Cast<UVesperaGameInstance>(GetGameInstance()))
	{
		bOpticsOn = GI->bEnableBroadcastOptics;
	}
	const float RpmFrac = FMath::Clamp(CurrentTelemetry.EngineRpm / FMath::Max(1000.0f, CurrentTelemetry.RedlineRpm), 0.0f, 1.0f);
	const float CmosRpmVib = (bOpticsOn && RpmFrac > 0.80f) ? ((RpmFrac - 0.80f) * 2.2f) : 0.0f;

	if (ActiveCameraMode == EVesperaCameraMode::Chase && ChaseCamera && ChaseSpringArm)
	{
		// Heroic GT7 Chase Camera: frames ENTIRE rear diffuser, quad exhausts, wide rear tires, underbody AO & Start Gantry!
		const float TargetYawSwing = FMath::Clamp(-CurrentTelemetry.LateralG * 1.45f, -4.2f, 4.2f);
		const float TargetRollDeg = FMath::Clamp(-CurrentTelemetry.LateralG * 0.55f, -1.5f, 1.5f);
		SmoothedChaseYawSwing = FMath::FInterpTo(SmoothedChaseYawSwing, TargetYawSwing, DeltaTime, 5.5f);
		SmoothedChaseRollDeg = FMath::FInterpTo(SmoothedChaseRollDeg, TargetRollDeg, DeltaTime, 6.0f);

		const float ShakeAmp = SpeedRatio * SpeedRatio * 0.55f
			+ CurrentTelemetry.KerbIntensity * 1.65f
			+ CurrentTelemetry.GravelIntensity * 2.15f
			+ CmosRpmVib * 0.45f;
		const float ShakeZ = FMath::Sin(ChaseVibPhase) * ShakeAmp + CurrentTraumaCameraOffset.Z;
		const float ShakeY = FMath::Cos(ChaseVibPhase * 0.77f) * ShakeAmp * 0.5f + CurrentTraumaCameraOffset.Y;

		const float TargetPitch = -7.0f + FMath::Clamp(CurrentTelemetry.LongitudinalG * 0.45f, -1.2f, 1.1f);
		ChaseSpringArm->TargetOffset = FVector(0.0f, 0.0f, 44.0f);
		ChaseSpringArm->SetRelativeRotation(FMath::RInterpTo(
			ChaseSpringArm->GetRelativeRotation(),
			FRotator(TargetPitch, SmoothedChaseYawSwing, SmoothedChaseRollDeg + VestibularCueRollDeg + CurrentTraumaCameraRollDeg),
			DeltaTime,
			8.0f
		));
		ChaseSpringArm->SocketOffset = FVector(0.0f, ShakeY, 14.0f + ShakeZ);

		// Eased Speed FOV Tween (68.0 deg exact rest -> 84.0 deg visceral 320 km/h speed + shift/ERS overshoot!)
		const float TargetFov = FMath::Lerp(68.0f, 84.0f, EasedSpeed01) + FovBoostTweenDeg + (CurrentTelemetry.bErsDeploying ? 1.5f : 0.0f);
		CurrentDynamicFov = (SpeedRatio <= 0.001f && FovBoostTweenDeg <= 0.0f && FMath::IsNearlyEqual(ChaseCamera->FieldOfView, 68.0f, 0.08f))
			? 68.0f
			: FMath::FInterpTo(ChaseCamera->FieldOfView, TargetFov, RealDt, 7.0f);
		ChaseCamera->SetFieldOfView(CurrentDynamicFov);

		// Longitudinal G-Pull: stretches arm slightly under hard acceleration, tightens under heavy braking!
		const float BaseArm = (RosterSlotId == 2) ? 710.0f : ((RosterSlotId == 3) ? 665.0f : 685.0f);
		const float TargetGOffset = FMath::Clamp(CurrentTelemetry.LongitudinalG * 22.0f, -26.0f, 38.0f);
		SmoothedChaseArmOffset = FMath::FInterpTo(SmoothedChaseArmOffset, TargetGOffset, DeltaTime, 5.0f);
		const float TargetArmLen = BaseArm + EasedSpeed01 * 42.0f + SmoothedChaseArmOffset;
		ChaseSpringArm->TargetArmLength = FMath::FInterpTo(ChaseSpringArm->TargetArmLength, TargetArmLen, DeltaTime, 5.0f);
	}
	else if (ActiveCameraMode == EVesperaCameraMode::Cockpit && CockpitCamera)
	{
		// Immersive Cockpit G-Force Head Sway, Braking Dive, Apex Look-To-Turn & High-Speed Micro-Vibration!
		CockpitVibPhase += DeltaTime * (28.0f + SpeedRatio * 34.0f);
		const float VibAmp = SpeedRatio * SpeedRatio * 0.45f + CurrentTelemetry.KerbIntensity * 1.15f + CurrentTelemetry.GravelIntensity * 1.65f;
		const float VibZ = FMath::Sin(CockpitVibPhase) * VibAmp + CurrentTraumaCameraOffset.Z * 0.35f;
		const float VibY = FMath::Cos(CockpitVibPhase * 0.73f) * VibAmp * 0.4f + CurrentTraumaCameraOffset.Y * 0.35f;

		const FVector TargetOffset(
			FMath::Clamp(-CurrentTelemetry.LongitudinalG * 2.0f, -4.0f, 4.5f),
			FMath::Clamp(-CurrentTelemetry.LateralG * 2.2f, -4.2f, 4.2f) + VibY,
			FMath::Clamp(-FMath::Max(0.0f, -CurrentTelemetry.LongitudinalG) * 0.7f, -1.8f, 1.0f) + VibZ
		);
		const FRotator TargetRot(
			-2.5f + FMath::Clamp(CurrentTelemetry.LongitudinalG * 0.85f, -2.2f, 1.8f),
			FMath::Clamp(FilteredSteerInput * 5.5f, -5.5f, 5.5f),
			FMath::Clamp(-CurrentTelemetry.LateralG * 1.3f + VestibularCueRollDeg * 1.4f + CurrentTraumaCameraRollDeg * 0.65f, -4.2f, 4.2f)
		);

		SmoothedCockpitOffset = FMath::VInterpTo(SmoothedCockpitOffset, TargetOffset, DeltaTime, 10.0f);
		SmoothedCockpitRot = FMath::RInterpTo(SmoothedCockpitRot, TargetRot, DeltaTime, 8.5f);

		CockpitCamera->SetRelativeLocation(CockpitBaseOffset + SmoothedCockpitOffset);
		CockpitCamera->SetRelativeRotation(SmoothedCockpitRot);
		const float TargetCockpitFov = FMath::Lerp(84.0f, 92.0f, EasedSpeed01) + FovBoostTweenDeg * 0.75f;
		CurrentDynamicFov = FMath::FInterpTo(CockpitCamera->FieldOfView, TargetCockpitFov, RealDt, 6.5f);
		CockpitCamera->SetFieldOfView(CurrentDynamicFov);
	}
	else if (ActiveCameraMode == EVesperaCameraMode::BonnetTCam && BonnetCamera)
	{
		const float TargetBonnetFov = FMath::Lerp(82.0f, 92.0f, EasedSpeed01) + FovBoostTweenDeg * 0.75f;
		CurrentDynamicFov = FMath::FInterpTo(BonnetCamera->FieldOfView, TargetBonnetFov, RealDt, 6.5f);
		BonnetCamera->SetFieldOfView(CurrentDynamicFov);
	}
	else if (ActiveCameraMode == EVesperaCameraMode::TVTrackside && TvBroadcastCamera)
	{
		// Auto-cutting F1 TV Trackside Crane Camera with dynamic broadcast telephoto zoom!
		FVector CamWorldPos = GetActorLocation() + GetActorForwardVector() * 1400.0f + GetActorRightVector() * 650.0f + FVector(0.0f, 0.0f, 380.0f);
		if (CachedCircuit.IsValid() && CachedCircuit->IsCircuitLoaded() && CachedCircuit->TvCameras.Num() > 0)
		{
			const FVesperaTvCameraSpec Spec = CachedCircuit->GetBestTvCameraForDistance(CurrentTelemetry.TrackDistanceM);
			CamWorldPos = Spec.LocationCm;
		}
		const FVector LookTarget = GetActorLocation() + FVector(0.0f, 0.0f, 75.0f);
		const FVector DirToCar = (LookTarget - CamWorldPos).GetSafeNormal();
		const float DistCm = FVector::Dist(LookTarget, CamWorldPos);
		const float TeleFov = FMath::GetMappedRangeValueClamped(FVector2D(1200.0f, 16000.0f), FVector2D(46.0f, 22.0f), DistCm);

		TvBroadcastCamera->SetWorldLocation(CamWorldPos);
		TvBroadcastCamera->SetWorldRotation(FRotationMatrix::MakeFromX(DirToCar).Rotator());
		TvBroadcastCamera->SetFieldOfView(FMath::FInterpTo(TvBroadcastCamera->FieldOfView, TeleFov, DeltaTime, 7.5f));
	}
}

void AVesperaRaceVehicle::UpdateThermalGripCoupling(float DeltaTime)
{
	ThermalGripSyncTimer += DeltaTime;
	if (ThermalGripSyncTimer < 0.25f || !DriveAssembly || !AeroThermal)
	{
		return;
	}
	ThermalGripSyncTimer = 0.0f;

	const float WetScale = bWetWeatherActive ? 0.74f : 1.0f;
	const float WearScale = FMath::Lerp(0.86f, 1.0f, FMath::Clamp(TireWearRemaining01, 0.0f, 1.0f));
	float GravelSpillScale = 1.0f;
	if (UWorld* World = GetWorld())
	{
		if (AVesperaRaceGameState* RGS = World->GetGameState<AVesperaRaceGameState>())
		{
			GravelSpillScale = RGS->GetGravelSpillGripMultiplierAt(GetActorLocation());
		}
	}
	TArray<UVehicleAxleAssemblyComponent*> Axles = DriveAssembly->GetAxles();
	float SumGripMult = 0.0f;
	int32 Count = 0;

	for (int32 a = 0; a < FMath::Min(2, Axles.Num()); ++a)
	{
		const bool bFront = (a == 0);
		const float BaseMu = bFront ? FrontFrictionMu : RearFrictionMu;
		UVehicleWheelComponent* WL = nullptr;
		UVehicleWheelComponent* WR = nullptr;
		Axles[a]->GetWheels(WL, WR);
		UVehicleWheelComponent* Pair[2] = { WL, WR };

		for (int32 side = 0; side < 2; ++side)
		{
			UVehicleWheelComponent* W = Pair[side];
			const int32 WIdx = a * 2 + side;
			if (!W || !AeroThermal->TireThermalGripMultiplier.IsValidIndex(WIdx))
			{
				continue;
			}
			const float ThermMult = AeroThermal->TireThermalGripMultiplier[WIdx];
			SumGripMult += ThermMult * WetScale * WearScale * GravelSpillScale;
			++Count;

			const FVehicleTireConfig& TCfg = W->GetTireConfig();
			const float DesiredMu = BaseMu * ThermMult * WetScale * WearScale * GravelSpillScale;
			if (!FMath::IsNearlyEqual(TCfg.FrictionMultiplier, DesiredMu, 0.015f))
			{
				// Fast scalar friction push (ISS-23: zero Pacejka LUT rebuild on the game thread!)
				W->SetTireFrictionMultiplier(DesiredMu);
			}
		}
	}

	if (Count > 0)
	{
		CurrentTelemetry.AverageThermalGripMult = SumGripMult / static_cast<float>(Count);
	}
}

void AVesperaRaceVehicle::UpdateExhaustBackfireVfx(float DeltaTime)
{
	if (ExhaustFlameTimer > 0.0f)
	{
		ExhaustFlameTimer = FMath::Max(0.0f, ExhaustFlameTimer - DeltaTime);
		const float Pulse = FMath::Clamp(ExhaustFlameTimer / 0.095f, 0.0f, 1.0f);
		const float Jit = FMath::FRandRange(0.75f, 1.25f);
		if (ExhaustFlameMeshL)
		{
			ExhaustFlameMeshL->SetVisibility(true);
			ExhaustFlameMeshL->SetRelativeScale3D(FVector(0.12f * Pulse * Jit, 0.12f * Pulse * Jit, 0.62f * Pulse * Jit));
		}
		if (ExhaustFlameMeshR)
		{
			ExhaustFlameMeshR->SetVisibility(true);
			ExhaustFlameMeshR->SetRelativeScale3D(FVector(0.12f * Pulse * Jit, 0.12f * Pulse * Jit, 0.62f * Pulse * Jit));
		}
		if (ExhaustFlashLight)
		{
			ExhaustFlashLight->SetVisibility(true);
			ExhaustFlashLight->SetIntensity(28000.0f * Pulse * Jit);
		}
	}
	else
	{
		if (ExhaustFlameMeshL && ExhaustFlameMeshL->IsVisible()) ExhaustFlameMeshL->SetVisibility(false);
		if (ExhaustFlameMeshR && ExhaustFlameMeshR->IsVisible()) ExhaustFlameMeshR->SetVisibility(false);
		if (ExhaustFlashLight && ExhaustFlashLight->IsVisible())
		{
			ExhaustFlashLight->SetIntensity(0.0f);
			ExhaustFlashLight->SetVisibility(false);
		}
	}
}

void AVesperaRaceVehicle::UpdateNeuroAdrenalineSystem(float DeltaTime, float SpeedKmh, const TArray<float>& SlipRatios)
{
	if (bIsAIControlled)
	{
		return;
	}

	// 1. Trigger A: High-Speed Close Proximity (> 220 km/h within < 1.85m of rival car or edge!)
	float ProxStress = 0.0f;
	if (SpeedKmh > 215.0f && GetWorld())
	{
		const FVector MyLoc = GetActorLocation();
		for (TActorIterator<AVesperaRaceVehicle> It(GetWorld()); It; ++It)
		{
			AVesperaRaceVehicle* Other = *It;
			if (!IsValid(Other) || Other == this) continue;
			const float DistM = FVector::Dist(MyLoc, Other->GetActorLocation()) * 0.01f;
			if (DistM < 6.5f)
			{
				ProxStress = FMath::Max(ProxStress, FMath::GetMappedRangeValueClamped(FVector2D(6.5f, 2.6f), FVector2D(0.0f, 1.0f), DistM));
			}
		}
		if (CachedCircuit.IsValid() && CachedCircuit->IsCircuitLoaded())
		{
			const FVesperaTrackProjection Proj = CachedCircuit->ProjectWorldLocation(MyLoc);
			if (Proj.bValid)
			{
				const float MarginM = FMath::Max(0.0f, Proj.TrackHalfWidthM - FMath::Abs(Proj.LateralOffsetM));
				if (MarginM < 1.5f)
				{
					ProxStress = FMath::Max(ProxStress, FMath::GetMappedRangeValueClamped(FVector2D(1.5f, 0.25f), FVector2D(0.0f, 0.85f), MarginM));
				}
			}
		}
	}

	// 2. Trigger B: Heavy Threshold Braking (> 2.5G decel from > 200 km/h)
	const float BrakeStress = (SpeedKmh > 180.0f && CurrentTelemetry.LongitudinalG < -2.2f)
		? FMath::GetMappedRangeValueClamped(FVector2D(-2.2f, -3.8f), FVector2D(0.0f, 1.0f), CurrentTelemetry.LongitudinalG)
		: 0.0f;

	// 3. Trigger C: High-Speed Oversteer / Drift Angle (> 10 deg above 105 km/h)
	float OversteerStress = 0.0f;
	float RearSlipAvg = 0.0f;
	if (SlipRatios.Num() >= 4)
	{
		RearSlipAvg = 0.5f * (SlipRatios[2] + SlipRatios[3]);
	}
	if (SpeedKmh > 105.0f && ChassisCollider)
	{
		const FVector VelDir = ChassisCollider->GetPhysicsLinearVelocity().GetSafeNormal2D();
		const FVector FwdDir = GetActorForwardVector().GetSafeNormal2D();
		if (!VelDir.IsNearlyZero())
		{
			const float SlipAngleDeg = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FVector::DotProduct(VelDir, FwdDir), -1.0f, 1.0f)));
			if (SlipAngleDeg > 9.5f)
			{
				OversteerStress = FMath::GetMappedRangeValueClamped(FVector2D(9.5f, 20.0f), FVector2D(0.0f, 1.0f), SlipAngleDeg);
			}
		}
	}

	// 4. 30 ms Vestibular Pre-Slip Head-Inertia Cue (instant directional inner-ear micro-roll on rear breakaway!)
	const float SlipRate = (DeltaTime > KINDA_SMALL_NUMBER) ? ((RearSlipAvg - PrevRearSlipRatio) / DeltaTime) : 0.0f;
	PrevRearSlipRatio = RearSlipAvg;
	float TargetVestibularRoll = 0.0f;
	if (SpeedKmh > 65.0f && SlipRate > 1.8f && RearSlipAvg > 0.16f)
	{
		const float SlideSign = (CurrentTelemetry.LateralG >= 0.0f) ? 1.0f : -1.0f;
		TargetVestibularRoll = SlideSign * FMath::Clamp(SlipRate * 0.35f, 0.4f, 1.35f);
	}
	VestibularCueRollDeg = FMath::FInterpTo(VestibularCueRollDeg, TargetVestibularRoll, DeltaTime, 32.0f); // ~30ms ultra-fast inner-ear cue!

	// 5. Smooth Neurophysiological Adrenaline Envelope + Acoustic Release Snap (ZERO slow-mo, ZERO UI popups!)
	const float RawStress = FMath::Clamp(FMath::Max3(ProxStress, BrakeStress, OversteerStress), 0.0f, 1.0f);
	PrevNeuroAdrenaline01 = NeuroAdrenaline01;
	const float InterpSpeed = (RawStress > NeuroAdrenaline01) ? 6.5f : 2.8f;
	NeuroAdrenaline01 = FMath::FInterpTo(NeuroAdrenaline01, RawStress, DeltaTime, InterpSpeed);

	// Detect clean apex/danger release -> trigger 180ms full-spectrum Acoustic Release Snap!
	if (PrevNeuroAdrenaline01 > 0.58f && RawStress < 0.20f && AcousticReleaseSnapTimer <= 0.0f)
	{
		AcousticReleaseSnapTimer = 0.18f;
	}
	if (AcousticReleaseSnapTimer > 0.0f)
	{
		AcousticReleaseSnapTimer = FMath::Max(0.0f, AcousticReleaseSnapTimer - DeltaTime);
	}

	// 6. Subtle Foveal Apex Micro-Contrast on active camera (tasteful focal lock, zero arcade tunnel distortion!)
	UCameraComponent* ActiveCam = (ActiveCameraMode == EVesperaCameraMode::Cockpit) ? CockpitCamera.Get() : ChaseCamera.Get();
	if (ActiveCam)
	{
		ActiveCam->PostProcessBlendWeight = NeuroAdrenaline01 * 0.85f;
		ActiveCam->PostProcessSettings.bOverride_VignetteIntensity = true;
		ActiveCam->PostProcessSettings.VignetteIntensity = FMath::Lerp(0.24f, 0.40f, NeuroAdrenaline01);
		ActiveCam->PostProcessSettings.bOverride_ColorSaturation = true;
		const float SatBoost = FMath::Lerp(1.0f, 1.06f, NeuroAdrenaline01);
		ActiveCam->PostProcessSettings.ColorSaturation = FVector4(SatBoost, SatBoost, SatBoost, 1.0f);
		ActiveCam->PostProcessSettings.bOverride_SceneFringeIntensity = true;
		ActiveCam->PostProcessSettings.SceneFringeIntensity = (NeuroAdrenaline01 > 0.82f) ? ((NeuroAdrenaline01 - 0.82f) * 1.1f) : 0.0f;
	}
}

void AVesperaRaceVehicle::UpdateSkidsAndSmoke(float DeltaTime, const TArray<float>& SlipRatios)
{
	if (!DriveAssembly)
	{
		return;
	}
	if (bIsAIControlled && !bWetWeatherActive && SmokePool.Num() == 0)
	{
		return;
	}

	FVector CamLoc = GetActorLocation() - GetActorForwardVector() * 550.0f + FVector(0.0f, 0.0f, 160.0f);
	if (UWorld* World = GetWorld())
	{
		if (APlayerController* PC = World->GetFirstPlayerController())
		{
			if (PC->PlayerCameraManager)
			{
				CamLoc = PC->PlayerCameraManager->GetCameraLocation();
			}
		}
	}

	// 1. Update active camera-facing volumetric Smoke / Gravel Dust / Wet Roostertail Billboards!
	for (FVesperaSmokePuff& Puff : SmokePool)
	{
		if (!IsValid(Puff.MeshComp))
		{
			continue;
		}
		if (Puff.Age < Puff.Lifetime)
		{
			Puff.Age += DeltaTime;
			const float Frac = FMath::Clamp(Puff.Age / Puff.Lifetime, 0.0f, 1.0f);
			Puff.WorldLocation += Puff.WorldVelocity * DeltaTime;
			Puff.WorldVelocity *= FMath::Clamp(1.0f - DeltaTime * 1.8f, 0.5f, 1.0f);
			Puff.MeshComp->SetWorldLocation(Puff.WorldLocation);
			// Face camera cleanly (Plane normal is +Z, so pitch +90 aligns +Z toward camera!)
			const FVector ToCam = (CamLoc - Puff.WorldLocation).GetSafeNormal();
			const FRotator FaceRot = FRotationMatrix::MakeFromZ(ToCam).Rotator();
			Puff.MeshComp->SetWorldRotation(FaceRot);
			const float Scale = Puff.BaseScale * (1.0f + Frac * 2.8f);
			Puff.MeshComp->SetWorldScale3D(FVector(Scale));
			if (IsValid(Puff.MID))
			{
				const float AlphaCurve = FMath::Sin(Frac * PI) * (1.0f - Frac * 0.45f) * Puff.MaxAlpha;
				Puff.MID->SetScalarParameterValue(TEXT("SmokeAlpha"), FMath::Clamp(AlphaCurve, 0.0f, 0.72f));
			}
			if (Puff.Age >= Puff.Lifetime)
			{
				Puff.MeshComp->SetVisibility(false);
			}
		}
	}

	// 2. Update F1 Titanium Skid-Block Sparks!
	for (FVesperaSmokePuff& Sp : SparkPool)
	{
		if (!IsValid(Sp.MeshComp)) continue;
		if (Sp.Age < Sp.Lifetime)
		{
			Sp.Age += DeltaTime;
			Sp.WorldVelocity.Z -= 980.0f * DeltaTime;
			Sp.WorldLocation += Sp.WorldVelocity * DeltaTime;
			Sp.MeshComp->SetWorldLocation(Sp.WorldLocation);
			const FRotator VelRot = Sp.WorldVelocity.GetSafeNormal().Rotation();
			Sp.MeshComp->SetWorldRotation(VelRot);
			const float Fade = 1.0f - FMath::Clamp(Sp.Age / Sp.Lifetime, 0.0f, 1.0f);
			Sp.MeshComp->SetWorldScale3D(FVector(0.55f * Fade, 0.025f, 0.025f));
			if (Sp.Age >= Sp.Lifetime)
			{
				Sp.MeshComp->SetVisibility(false);
			}
		}
	}

	TArray<UVehicleAxleAssemblyComponent*> Axles = DriveAssembly->GetAxles();
	if (Axles.Num() < 2)
	{
		return;
	}

	UVehicleWheelComponent* Wheels[4] = { nullptr, nullptr, nullptr, nullptr };
	Axles[0]->GetWheels(Wheels[0], Wheels[1]);
	Axles[1]->GetWheels(Wheels[2], Wheels[3]);

	SmokeSpawnTimer += DeltaTime;
	SparkSpawnTimer += DeltaTime;
	const bool bCanSpawnSmoke = (SmokeSpawnTimer >= (bIsAIControlled ? 0.11f : 0.042f));
	const float SpeedKmh = CurrentTelemetry.SpeedKmh;

	// Spawn F1 Titanium Floor Plank Sparks at high speed (> 210 km/h) or hard kerb strike (> 150 km/h)!
	const bool bTriggerSparks = !bIsAIControlled &&
		((RosterSlotId == 2 && SpeedKmh > 210.0f && (CurrentTelemetry.KerbIntensity > 0.1f || FMath::Abs(CurrentTelemetry.LateralG) > 1.8f || FMath::FRand() < 0.25f))
		|| (SpeedKmh > 155.0f && CurrentTelemetry.KerbIntensity > 0.45f));
	if (bTriggerSparks && SparkSpawnTimer >= 0.028f && SparkPool.Num() > 0)
	{
		FVesperaSmokePuff& Sp = SparkPool[NextSparkIndex];
		NextSparkIndex = (NextSparkIndex + 1) % SparkPool.Num();
		if (IsValid(Sp.MeshComp))
		{
			Sp.WorldLocation = GetActorLocation() - GetActorForwardVector() * 145.0f + GetActorRightVector() * FMath::FRandRange(-42.0f, 42.0f) - FVector(0.0f, 0.0f, ChassisCenterHeightCm - 8.0f);
			Sp.WorldVelocity = -GetActorForwardVector() * (SpeedKmh * 18.0f) + GetActorRightVector() * FMath::FRandRange(-160.0f, 160.0f) + FVector(0.0f, 0.0f, FMath::FRandRange(65.0f, 195.0f));
			Sp.Age = 0.0f;
			Sp.Lifetime = FMath::FRandRange(0.16f, 0.28f);
			Sp.MeshComp->SetWorldLocation(Sp.WorldLocation);
			Sp.MeshComp->SetVisibility(true);
			SparkSpawnTimer = 0.0f;
		}
	}

	for (int32 i = 0; i < 4; ++i)
	{
		UVehicleWheelComponent* W = Wheels[i];
		if (!W || !W->GetIsWheelOnGround())
		{
			continue;
		}
		const float Slip = SlipRatios.IsValidIndex(i) ? SlipRatios[i] : 0.0f;
		const FVector ContactPt = W->GetRayCastImpactPoint();

		// Place pooled tarmac skidmark decal strictly on heavy slip (> 0.36) or handbrake lockup (player only)!
		const bool bHeavySkid = (!bIsAIControlled && !bWetWeatherActive) && (Slip > 0.36f || (CachedHandbrakeInput > 0.5f && i >= 2 && SpeedKmh > 12.0f));
		if (bHeavySkid && SkidmarkPool.Num() > 0 && FVector::DistSquared(ContactPt, LastSkidWheelLoc[i]) > (32.0f * 32.0f))
		{
			UDecalComponent* Decal = SkidmarkPool[NextSkidIndex];
			NextSkidIndex = (NextSkidIndex + 1) % SkidmarkPool.Num();
			if (IsValid(Decal))
			{
				Decal->SetWorldLocation(ContactPt + FVector(0.0f, 0.0f, 1.5f));
				Decal->SetWorldRotation(FRotator(-90.0f, GetActorRotation().Yaw, 0.0f));
				Decal->SetVisibility(true);
				LastSkidWheelLoc[i] = ContactPt;
			}
			if (Slip > 0.56f && SpeedKmh > 55.0f && GetWorld())
			{
				if (AVesperaRaceGameState* RGS = GetWorld()->GetGameState<AVesperaRaceGameState>())
				{
					RGS->RecordPersistentWearMark(0, ContactPt, GetActorRotation().Yaw, 1.15f);
				}
			}
		}

		// Spawn Volumetric Tire Smoke (Dry Slip), Gravel Dust Plume (Gravel Trap), or Wet Spray Roostertail (WET > 55 km/h)!
		const bool bSpawnGravelDust = (!bIsAIControlled && CurrentTelemetry.GravelIntensity > 0.12f && SpeedKmh > 15.0f);
		const bool bSpawnWetMist    = (bWetWeatherActive && i >= 2 && SpeedKmh > 55.0f);
		const bool bSpawnDrySmoke   = (!bIsAIControlled && !bWetWeatherActive && !bSpawnGravelDust && Slip > 0.38f && SpeedKmh > 10.0f);
		if (bCanSpawnSmoke && (bSpawnDrySmoke || bSpawnWetMist || bSpawnGravelDust) && SmokePool.Num() > 0)
		{
			FVesperaSmokePuff& Puff = SmokePool[NextSmokeIndex];
			NextSmokeIndex = (NextSmokeIndex + 1) % SmokePool.Num();
			if (IsValid(Puff.MeshComp))
			{
				Puff.WorldLocation = ContactPt + FVector(0.0f, 0.0f, 24.0f);
				Puff.WorldVelocity = -GetActorForwardVector() * (bSpawnWetMist ? 340.0f : (bSpawnGravelDust ? 180.0f : 95.0f))
					+ FVector(FMath::FRandRange(-35.0f, 35.0f), FMath::FRandRange(-35.0f, 35.0f), bSpawnWetMist ? 135.0f : (bSpawnGravelDust ? 95.0f : 72.0f));
				Puff.Age = 0.0f;
				Puff.Lifetime = bSpawnWetMist ? 0.45f : (bSpawnGravelDust ? 0.62f : 0.78f);
				Puff.BaseScale = bSpawnWetMist ? 0.85f : (bSpawnGravelDust ? 0.72f : 0.65f);
				Puff.MaxAlpha = bSpawnWetMist ? 0.46f : (bSpawnGravelDust ? 0.50f : 0.44f);
				if (IsValid(Puff.MID))
				{
					const FLinearColor CloudCol = bSpawnGravelDust
						? FLinearColor(0.76f, 0.68f, 0.54f, 1.0f)
						: (bSpawnWetMist ? FLinearColor(0.84f, 0.89f, 0.95f, 1.0f) : FLinearColor(0.86f, 0.88f, 0.92f, 1.0f));
					Puff.MID->SetVectorParameterValue(TEXT("SmokeColor"), CloudCol);
					Puff.MID->SetScalarParameterValue(TEXT("SmokeAlpha"), 0.05f);
				}
				Puff.MeshComp->SetWorldLocation(Puff.WorldLocation);
				Puff.MeshComp->SetWorldScale3D(FVector(Puff.BaseScale));
				Puff.MeshComp->SetVisibility(true);
				SmokeSpawnTimer = 0.0f;
			}
		}
	}
}

void AVesperaRaceVehicle::UpdatePerformanceBenchmarks(float DeltaTime, float SpeedKmh, float AbsLatG)
{
	// Peak sustained Lateral G tracker (ignore low-speed bumps < 20 km/h)
	if (SpeedKmh > 25.0f && AbsLatG < 5.5f)
	{
		CurrentTelemetry.PeakLateralG = FMath::Max(CurrentTelemetry.PeakLateralG, AbsLatG);
	}

	// 0 -> 100 km/h Launch Acceleration Benchmark
	if (SpeedKmh < 2.0f)
	{
		bZeroToHundredArmed = true;
		bZeroToHundredRunning = false;
		ZeroToHundredElapsed = 0.0f;
	}
	else if (bZeroToHundredArmed && CachedThrottleInput > 0.25f)
	{
		bZeroToHundredArmed = false;
		bZeroToHundredRunning = true;
		ZeroToHundredElapsed = 0.0f;
	}

	if (bZeroToHundredRunning)
	{
		ZeroToHundredElapsed += DeltaTime;
		if (SpeedKmh >= 100.0f)
		{
			CurrentTelemetry.LastZeroToHundredSec = ZeroToHundredElapsed;
			bZeroToHundredRunning = false;
		}
		else if (ZeroToHundredElapsed > 20.0f)
		{
			bZeroToHundredRunning = false;
		}
	}

	// 100 -> 0 km/h Braking Distance Benchmark (Meters!)
	if (SpeedKmh >= 98.0f)
	{
		bHundredToZeroArmed = true;
		bHundredToZeroRunning = false;
		HundredToZeroDistanceM = 0.0f;
	}
	if (bHundredToZeroArmed && CachedBrakeInput > 0.25f && SpeedKmh <= 102.0f)
	{
		bHundredToZeroArmed = false;
		bHundredToZeroRunning = true;
		HundredToZeroDistanceM = 0.0f;
	}
	if (bHundredToZeroRunning)
	{
		HundredToZeroDistanceM += (SpeedKmh / 3.6f) * DeltaTime;
		if (SpeedKmh <= 2.5f)
		{
			CurrentTelemetry.LastHundredToZeroMeters = HundredToZeroDistanceM;
			bHundredToZeroRunning = false;
		}
		else if (CachedBrakeInput < 0.05f && SpeedKmh > 10.0f)
		{
			bHundredToZeroRunning = false;
		}
	}
}

void AVesperaRaceVehicle::PublishAllTelemetry(float DeltaTime)
{
	if (!DriveAssembly || !ChassisCollider)
	{
		return;
	}

	FVector AbsVel, WorldVel, LocalVel;
	float Kph = 0.0f, Mph = 0.0f;
	DriveAssembly->GetVehicleSpeed(AbsVel, WorldVel, LocalVel, Kph, Mph);
	const float SpeedKmh = FMath::Abs(Kph);

	// Collect 4-wheel slip ratios + real surface FIA Kerb & Gravel Trap contact detection!
	TArray<float> SlipRatios;
	SlipRatios.Init(0.0f, 4);
	float MaxSlip = 0.0f;
	int32 WheelsOnKerb = 0;
	int32 WheelsOnGravel = 0;

	TArray<UVehicleAxleAssemblyComponent*> Axles = DriveAssembly->GetAxles();
	for (int32 a = 0; a < FMath::Min(2, Axles.Num()); ++a)
	{
		UVehicleWheelComponent* WL = nullptr;
		UVehicleWheelComponent* WR = nullptr;
		Axles[a]->GetWheels(WL, WR);
		UVehicleWheelComponent* Pair[2] = { WL, WR };

		for (int32 side = 0; side < 2; ++side)
		{
			UVehicleWheelComponent* W = Pair[side];
			if (!W)
			{
				continue;
			}
			const float S = W->GetNormalizedSlip(1.0f, 1.0f);
			SlipRatios[a * 2 + side] = S;
			MaxSlip = FMath::Max(MaxSlip, S);

			if (W->GetIsWheelOnGround())
			{
				if (UPrimitiveComponent* HitComp = W->GetRayCastHitComponent())
				{
					bool bIsKerb = false;
					bool bIsGravel = false;
					if (UPhysicalMaterial* PhysMat = HitComp->BodyInstance.GetSimplePhysicalMaterial())
					{
						const FString PMName = PhysMat->GetName();
						if (PMName.Contains(TEXT("Kerb")))
						{
							bIsKerb = true;
						}
						else if (PMName.Contains(TEXT("Gravel")))
						{
							bIsGravel = true;
						}
					}
					if (!bIsKerb && !bIsGravel && HitComp->GetOwner())
					{
						const FString OwnerName = HitComp->GetOwner()->GetName();
						if (OwnerName.Contains(TEXT("Kerb")) || HitComp->GetOwner()->ActorHasTag(TEXT("FIA_Kerb")))
						{
							bIsKerb = true;
						}
						else if (OwnerName.Contains(TEXT("Gravel")) || HitComp->GetOwner()->ActorHasTag(TEXT("FIA_Gravel")))
						{
							bIsGravel = true;
						}
					}
					if (bIsKerb)
					{
						++WheelsOnKerb;
					}
					if (bIsGravel)
					{
						++WheelsOnGravel;
					}
				}
			}
		}
	}

	// Step real-time aero downforce/drag + tire & brake thermal windows (with live cockpit brake bias!)
	if (AeroThermal)
	{
		AeroThermal->StepAeroAndThermal(ChassisCollider, DeltaTime, CachedBrakeInput, SlipRatios, LiveFrontBrakeBias);
	}

	// Query circuit DRS zone & Pit Box state cleanly
	bool bInDrsZone = false;
	bool bInPitBox = false;
	if (CachedCircuit.IsValid() && CachedCircuit->IsCircuitLoaded())
	{
		bInPitBox = CachedCircuit->IsLocationInPitBox(GetActorLocation());
		bInDrsZone = CachedCircuit->IsDistanceInDrsZone(CurrentTelemetry.TrackDistanceM);
	}

	// Step M3 Car-Specific Systems (F1 ERS/MGU-K, Porsche RWS, Tire Wear, Fuel, Pit Service, Gravel Drag)
	UpdateCarSpecificSystems(DeltaTime, SpeedKmh, bInPitBox, WheelsOnGravel);

	// Compute longitudinal & lateral G-forces cleanly (barrier crash scar now uses real OnComponentHit normal impulse!)
	const FVector AccelMs2 = (DeltaTime > KINDA_SMALL_NUMBER) ? ((WorldVel - PrevWorldVelocityMs) / DeltaTime) : FVector::ZeroVector;
	PrevWorldVelocityMs = WorldVel;
	const float LonG = FMath::Clamp(FVector::DotProduct(AccelMs2, GetActorForwardVector()) / 9.81f, -6.5f, 4.5f);
	const float LatG = FMath::Clamp(FVector::DotProduct(AccelMs2, GetActorRightVector()) / 9.81f, -5.5f, 5.5f);

	UVehicleEngineComponent* Engine = DriveAssembly->GetEngine();

	CurrentTelemetry.SpeedKmh = SpeedKmh;
	CurrentTelemetry.EngineRpm = Engine ? Engine->GetRPM() : 1050.0f;
	CurrentTelemetry.RedlineRpm = Engine ? Engine->GetMaxRPM() : (VehicleSpec ? VehicleSpec->RedlineRpm : 7800.0f);
	CurrentTelemetry.CurrentGear = DriveAssembly->GetCurrentGear();
	CurrentTelemetry.MaxForwardGears = ConfiguredNumGears;

	const float IdleFloorRpm = (VehicleSpec ? VehicleSpec->IdleRpm : 1050.0f) + 300.0f;
	const float RpmOverIdle01 = FMath::Clamp(
		(CurrentTelemetry.EngineRpm - IdleFloorRpm) / FMath::Max(1.0f, CurrentTelemetry.RedlineRpm - IdleFloorRpm),
		0.0f,
		1.0f
	);
	CurrentTelemetry.EngineLoad = (CachedThrottleInput > 0.02f) ? CachedThrottleInput : -RpmOverIdle01;
	CurrentTelemetry.TurboBoostBar = Engine ? Engine->GetTurboPressure() : 0.0f;
	CurrentTelemetry.DrivetrainSpeedKmh = SpeedKmh;
	CurrentTelemetry.MaxTireSlip = MaxSlip;
	CurrentTelemetry.KerbIntensity = (WheelsOnKerb > 0 && SpeedKmh > 8.0f)
		? FMath::Clamp((WheelsOnKerb * 0.45f) * FMath::Clamp(SpeedKmh / 110.0f, 0.25f, 1.0f), 0.0f, 1.0f)
		: 0.0f;
	CurrentTelemetry.GravelIntensity = (WheelsOnGravel > 0 && SpeedKmh > 6.0f)
		? FMath::Clamp((WheelsOnGravel * 0.35f) * FMath::Clamp(SpeedKmh / 85.0f, 0.25f, 1.0f), 0.0f, 1.0f)
		: 0.0f;
	CurrentTelemetry.WetSprayIntensity = bWetWeatherActive
		? FMath::Clamp((SpeedKmh - 18.0f) / 180.0f, 0.0f, 1.0f)
		: 0.0f;
	CurrentTelemetry.LongitudinalG = FMath::FInterpTo(CurrentTelemetry.LongitudinalG, LonG, DeltaTime, 12.0f);
	CurrentTelemetry.LateralG = FMath::FInterpTo(CurrentTelemetry.LateralG, LatG, DeltaTime, 12.0f);
	CurrentTelemetry.bDrsActive = AeroThermal ? AeroThermal->bDrsRequested : false;
	CurrentTelemetry.bDrsZoneAvailable = bInDrsZone;
	CurrentTelemetry.bWetWeather = bWetWeatherActive;
	CurrentTelemetry.ActiveCarSlot = RosterSlotId;
	CurrentTelemetry.CockpitOcclusion = (!bIsAIControlled && bCockpitCameraActive) ? 1.0f : 0.0f;
	CurrentTelemetry.FrontBrakeBiasPct = LiveFrontBrakeBias * 100.0f;
	CurrentTelemetry.TractionControlLevel = LiveTcLevel;
	CurrentTelemetry.Throttle01 = CachedThrottleInput;
	CurrentTelemetry.Brake01 = CachedBrakeInput;
	CurrentTelemetry.SteerMinus1To1 = FilteredSteerInput;

	if (AeroThermal)
	{
		CurrentTelemetry.TireTempC = AeroThermal->TireTempC;
		CurrentTelemetry.BrakeRotorTempC = AeroThermal->BrakeTempC;
	}

	// Pull authoritative FIA Race Director timing & standings into live telemetry (feeds HUD + Rust 120Hz UDP!)
	if (UWorld* World = GetWorld())
	{
		if (AVesperaRaceGameState* RGS = World->GetGameState<AVesperaRaceGameState>())
		{
			if (const FVesperaRacerTiming* Entry = RGS->FindTimingForVehicle(this))
			{
				CurrentTelemetry.TrackDistanceM = Entry->TrackDistanceM;
				CurrentTelemetry.CurrentLap = Entry->CurrentLap;
				CurrentTelemetry.CompletedLaps = Entry->CompletedLaps;
				CurrentTelemetry.CurrentLapTimeSec = Entry->CurrentLapTimeSec;
				CurrentTelemetry.LastCompletedLapTimeSec = Entry->LastLapTimeSec;
				CurrentTelemetry.bLastCompletedLapValid = Entry->bLastCompletedLapValid;
				CurrentTelemetry.BestLapTimeSec = Entry->BestLapTimeSec;
				CurrentTelemetry.LiveDeltaSec = Entry->LiveDeltaSec;
				CurrentTelemetry.RacePosition = Entry->RacePosition;
			}
		}
	}

	if (!bIsAIControlled)
	{
		UpdatePerformanceBenchmarks(DeltaTime, SpeedKmh, FMath::Abs(CurrentTelemetry.LateralG));
		UpdateSkidsAndSmoke(DeltaTime, SlipRatios);
		UpdateNiagaraTireAndExhaustVfx(DeltaTime, MaxSlip, SpeedKmh);
		UpdateNeuroAdrenalineSystem(DeltaTime, SpeedKmh, SlipRatios);

		if (UGameInstance* GI = GetGameInstance())
		{
			if (UVesperaTelemetrySubsystem* TelemetrySub = GI->GetSubsystem<UVesperaTelemetrySubsystem>())
			{
				TelemetrySub->PublishTelemetry(CurrentTelemetry);
			}
		}
	}
	else if (bWetWeatherActive || SmokePool.Num() > 0)
	{
		UpdateSkidsAndSmoke(DeltaTime, SlipRatios);
	}

	if (AudioBridge && !bDynoPullRunning)
	{
		AudioBridge->PushLiveTelemetry(CurrentTelemetry, DeltaTime);
	}
}

void AVesperaRaceVehicle::HandleFmodAudioParams(
	float EngineRpm,
	float EngineLoad,
	float TurboBoostBar,
	float DrivetrainSpeedKmh,
	float MaxTireSlip,
	float CockpitOcclusion,
	float KerbIntensity,
	float WetSprayIntensity,
	float GravelIntensity)
{
	if (EngineFmodAudio && EngineFmodAudio->Event)
	{
		if (!EngineFmodAudio->IsPlaying())
		{
			EngineFmodAudio->Play();
		}

		float MasterVol = 0.85f;
		if (UVesperaGameInstance* GI = Cast<UVesperaGameInstance>(GetGameInstance()))
		{
			MasterVol = FMath::Clamp(GI->MasterAudioVolume, 0.0f, 1.0f);
		}
		// Neurophysiological Auditory Exclusion (-7.5 dB focus ducking at peak high-G stress)
		// followed by crisp 180ms Acoustic Release Snap (+1.8 dB rush) when clearing apex/rival!
		float AdrenalineAudioGain = 1.0f;
		float EffectiveOcclusion = CockpitOcclusion;
		if (!bIsAIControlled)
		{
			if (AcousticReleaseSnapTimer > 0.0f)
			{
				const float SnapFrac = AcousticReleaseSnapTimer / 0.18f;
				AdrenalineAudioGain = FMath::Lerp(1.0f, 1.22f, SnapFrac);
				EffectiveOcclusion = FMath::Max(0.0f, CockpitOcclusion - 0.35f * SnapFrac);
			}
			else if (NeuroAdrenaline01 > 0.05f)
			{
				AdrenalineAudioGain = FMath::Lerp(1.0f, 0.44f, NeuroAdrenaline01);
				EffectiveOcclusion = FMath::Clamp(CockpitOcclusion + NeuroAdrenaline01 * 0.58f, 0.0f, 1.0f);
			}
		}

		EngineFmodAudio->SetVolume(MasterVol * (bIsAIControlled ? 0.42f : AdrenalineAudioGain));

		EngineFmodAudio->SetParameter(TEXT("RPM"), EngineRpm);
		EngineFmodAudio->SetParameter(TEXT("Load"), EngineLoad);
		EngineFmodAudio->SetParameter(TEXT("Boost"), TurboBoostBar);
		EngineFmodAudio->SetParameter(TEXT("GearboxKmh"), DrivetrainSpeedKmh);
		EngineFmodAudio->SetParameter(TEXT("TireSlip"), MaxTireSlip);
		EngineFmodAudio->SetParameter(TEXT("CockpitOcclusion"), EffectiveOcclusion);
		EngineFmodAudio->SetParameter(TEXT("KerbIntensity"), KerbIntensity);
		EngineFmodAudio->SetParameter(TEXT("WetSpray"), WetSprayIntensity);
		EngineFmodAudio->SetParameter(TEXT("GravelIntensity"), GravelIntensity);
		EngineFmodAudio->SetParameter(TEXT("IsAI"), bIsAIControlled ? 1.0f : 0.0f);
	}
}

void AVesperaRaceVehicle::HandleChassisHit(
	UPrimitiveComponent* HitComp,
	AActor* OtherActor,
	UPrimitiveComponent* OtherComp,
	FVector NormalImpulse,
	const FHitResult& Hit)
{
	if (bIsAIControlled || !ChassisCollider)
	{
		return;
	}
	// Only trigger carbon repair scar on genuine horizontal barrier/wall impacts (ignore vertical floor/kerb touchdowns!)
	if (FMath::Abs(Hit.ImpactNormal.Z) > 0.45f)
	{
		return;
	}
	const float MassKg = ComputeEffectiveVehicleMassKg();
	// NormalImpulse in UE5 is kg * cm / s -> divide by (MassKg * 100) to obtain Delta-V in m/s
	const float ImpactDeltaVMs = NormalImpulse.Size() / FMath::Max(1.0f, MassKg * 100.0f);
	if (ImpactDeltaVMs < 2.8f || CurrentTelemetry.SpeedKmh < 25.0f)
	{
		return;
	}

	// game-feel Tiers + unreal-niagara One-Shot Impact Trigger:
	// Medium tier (2.8..6.5 m/s rub): +0.42 trauma, 0.045s hit-stop at 0.15x time dilation
	// Large tier (>= 6.5 m/s heavy barrier crash): +0.85 trauma, 0.095s hit-stop at 0.08x time dilation
	const bool bLargeImpact = (ImpactDeltaVMs >= 6.5f && CurrentTelemetry.SpeedKmh >= 45.0f);
	AddCameraTrauma(bLargeImpact ? 0.85f : 0.42f);
	TriggerCollisionHitStop(bLargeImpact ? 0.095f : 0.045f, bLargeImpact ? 0.08f : 0.15f);
	TriggerNiagaraOneShotImpact(
		CollisionSparkNiagaraSystem,
		Hit.ImpactPoint.IsNearlyZero() ? GetActorLocation() : FVector(Hit.ImpactPoint),
		Hit.ImpactNormal.IsNearlyZero() ? GetActorRotation() : Hit.ImpactNormal.Rotation(),
		bLargeImpact ? 1.0f : 0.55f);

	if (!bLargeImpact)
	{
		return;
	}

	if (UVesperaGameInstance* GI = Cast<UVesperaGameInstance>(GetGameInstance()))
	{
		if (!GI->bHasCarbonRepairScar)
		{
			GI->bHasCarbonRepairScar = true;
			GI->ChassisRepairBallastKg = 18.0f;
			GI->SaveSettingsToDisk();
			ApplyChassisCarbonScarVisual(true);
			if (UWorld* World = GetWorld())
			{
				if (AVesperaRaceGameState* RGS = World->GetGameState<AVesperaRaceGameState>())
				{
					RGS->RecordPersistentWearMark(1, Hit.ImpactPoint, GetActorRotation().Yaw, 1.2f);
					RGS->TriggerPitRadio(TEXT("MARCO"), TEXT("LEAD MECHANIC"),
						TEXT("Heavy barrier impact! Front fender cracked — bolting raw carbon & 18 kg ballast until Bay 01 rebuild."), 6.5f);
				}
			}
		}
	}
}

void AVesperaRaceVehicle::HandleExhaustPop(float Intensity)
{
	if (!bIsAIControlled && ExhaustPopCooldown <= 0.0f)
	{
		if (ExhaustPopFmodAudio && ExhaustPopFmodAudio->Event)
		{
			ExhaustPopFmodAudio->Play();
		}
		// Sync twin incandescent exhaust backfire flames + warm orange asphalt flash + small trauma pop + Niagara burst!
		const float ClampedInt = FMath::Clamp(Intensity, 0.0f, 1.0f);
		ExhaustFlameTimer = FMath::Lerp(0.065f, 0.115f, ClampedInt);
		ExhaustPopCooldown = 0.18f;
		AddCameraTrauma(0.14f * FMath::Max(0.4f, ClampedInt));
		TriggerNiagaraOneShotImpact(
			ExhaustBackfireNiagaraSystem,
			GetActorLocation() - GetActorForwardVector() * 255.0f - FVector(0.0f, 0.0f, 22.0f),
			(-GetActorForwardVector()).Rotation(),
			ClampedInt);
	}
}
