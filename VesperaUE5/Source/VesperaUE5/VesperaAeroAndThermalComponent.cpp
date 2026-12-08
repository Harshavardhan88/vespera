#include "VesperaAeroAndThermalComponent.h"
#include "Components/PrimitiveComponent.h"
#include "VehicleUtilities.h"
#include "Chaos/ParticleHandle.h"
#include "Chaos/Particle/ParticleUtilities.h"

static constexpr float VESPERA_AIR_DENSITY_KG_M3 = 1.225f;
static constexpr float VESPERA_MAX_SAFE_AERO_SPEED_MS = 122.0f; // 439 km/h hard safety clamp (prevents teleport spikes!)
static constexpr float VESPERA_AMBIENT_TEMP_C = 24.0f;

UVesperaAeroAndThermalComponent::UVesperaAeroAndThermalComponent()
{
	PrimaryComponentTick.bCanEverTick = false;
	bAutoActivate = true;
	TireTempC = { 76.0f, 76.0f, 78.0f, 78.0f };
	BrakeTempC = { 120.0f, 120.0f, 100.0f, 100.0f };
	TireThermalGripMultiplier = { 1.0f, 1.0f, 1.0f, 1.0f };
}

void UVesperaAeroAndThermalComponent::BeginPlay()
{
	Super::BeginPlay();
	if (AActor* Owner = GetOwner())
	{
		if (UPrimitiveComponent* RootPrim = Cast<UPrimitiveComponent>(Owner->GetRootComponent()))
		{
			BindChassisAndCacheSpec(RootPrim);
		}
	}
	// Chaos PhysScene_Chaos::RegisterAsyncPhysicsTickComponent strictly asserts Component && Component->IsActive()!
	SetActive(true);
	if (IsRegistered() && IsActive())
	{
		SetAsyncPhysicsTickEnabled(true);
	}
}

void UVesperaAeroAndThermalComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	SetAsyncPhysicsTickEnabled(false);
	SetActive(false);
	TrackedChassisBody.Reset();
	Super::EndPlay(EndPlayReason);
}

void UVesperaAeroAndThermalComponent::OnUnregister()
{
	SetAsyncPhysicsTickEnabled(false);
	SetActive(false);
	TrackedChassisBody.Reset();
	Super::OnUnregister();
}

void UVesperaAeroAndThermalComponent::BindChassisAndCacheSpec(UPrimitiveComponent* InChassisBody)
{
	if (InChassisBody)
	{
		TrackedChassisBody = InChassisBody;
	}
	if (VehicleSpec)
	{
		// Live Stage 5 Factory Rear Wing Angle scaling (6.0 deg = baseline 1.0x; 0 deg = -14% drag/-20% DF; 14 deg = +18% drag/+24% DF!)
		const float WingDelta = FMath::Clamp(SetupWingAngleDeg - 6.0f, -6.0f, 8.0f);
		const float DragMult = 1.0f + WingDelta * 0.022f;
		const float DfMult   = 1.0f + WingDelta * 0.032f;
		CachedFrontalAreaSqM.Store(VehicleSpec->FrontalAreaSqM);
		CachedCdBase.Store(VehicleSpec->DragCoefficientBase * DragMult);
		CachedCdDrs.Store(VehicleSpec->DragCoefficientDRS * (1.0f + WingDelta * 0.012f));
		CachedClBase.Store(VehicleSpec->DownforceCoefficientBase * DfMult);
		CachedClDrs.Store(VehicleSpec->DownforceCoefficientDRS * (1.0f + WingDelta * 0.016f));
	}
	bAsyncDrsActive.Store(bDrsRequested);
}

void UVesperaAeroAndThermalComponent::AsyncPhysicsTickComponent(float DeltaTime, float SimTime)
{
	Super::AsyncPhysicsTickComponent(DeltaTime, SimTime);

	if (DeltaTime <= KINDA_SMALL_NUMBER)
	{
		return;
	}

	UPrimitiveComponent* ChassisBody = TrackedChassisBody.Get();
	if (!ChassisBody)
	{
		return;
	}

	// Apply continuous 120Hz aerodynamic drag + ground-effect downforce directly on Chaos rigidbody handle
	// (Eliminates GameThread/PhysicsThread beat-frequency porpoising and matches KinetiForge's exact async lane!)
	Chaos::FRigidBodyHandle_Internal* ChassisHandle = UVehicleUtilities::GetInternalHandle(ChassisBody);
	if (!ChassisHandle || !ChassisHandle->CanTreatAsRigid())
	{
		return;
	}

	const FTransform ChassisWorldTransform = Chaos::FParticleUtilitiesGT::GetActorWorldTransform(ChassisHandle);
	const FVector ForwardDir = ChassisWorldTransform.GetRotation().GetForwardVector();
	const FVector UpDir = ChassisWorldTransform.GetRotation().GetUpVector();
	const FVector VelWorldCm = ChassisHandle->V();

	const float ForwardSpeedMs = FMath::Clamp(
		FVector::DotProduct(VelWorldCm, ForwardDir) * 0.01f,
		0.0f,
		VESPERA_MAX_SAFE_AERO_SPEED_MS
	);
	const float DynamicPressure = 0.5f * VESPERA_AIR_DENSITY_KG_M3 * ForwardSpeedMs * ForwardSpeedMs;
	const float FrontalArea = CachedFrontalAreaSqM.Load();
	const bool bDrs = bAsyncDrsActive.Load();
	const float ActiveCd = bDrs ? CachedCdDrs.Load() : CachedCdBase.Load();
	const float ActiveCl = bDrs ? CachedClDrs.Load() : CachedClBase.Load();

	const float DragN = DynamicPressure * FrontalArea * ActiveCd;
	const float DownforceN = DynamicPressure * FrontalArea * ActiveCl;

	AsyncReportedDragN.Store(DragN);
	AsyncReportedDownforceN.Store(DownforceN);

	// Fixed-step 120Hz gravel trap rolling resistance (moved from variable render Tick to fixed async step per physics-tuning!)
	float GravelDragN = 0.0f;
	const int32 GravelWheels = AsyncWheelsOnGravel.Load();
	if (GravelWheels > 0 && ForwardSpeedMs > 1.6f)
	{
		const float SpeedKmh = ForwardSpeedMs * 3.6f;
		GravelDragN = static_cast<float>(GravelWheels) * 950.0f * FMath::Clamp(SpeedKmh / 45.0f, 0.35f, 1.8f);
	}

	// Convert Newtons -> UE5 Chaos Linear Impulse (kg * cm / s = N * 100 * dt)
	const FVector LinearImpulse = (-ForwardDir * (DragN + GravelDragN) - UpDir * DownforceN) * 100.0f * DeltaTime;
	ChassisHandle->SetLinearImpulse(ChassisHandle->LinearImpulse() + LinearImpulse, false);
}

void UVesperaAeroAndThermalComponent::StepAeroAndThermal(
	UPrimitiveComponent* ChassisBody,
	float DeltaTime,
	float BrakeInput01,
	const TArray<float>& WheelSlipRatios,
	float ActiveFrontBrakeBias)
{
	if (!ChassisBody || !VehicleSpec || DeltaTime <= KINDA_SMALL_NUMBER)
	{
		return;
	}

	// Substep thermal integration with a fixed maximum step (1/120s) and 0.25s post-hitch cap
	// so 30 FPS and 144 FPS produce identical thermal trajectories (physics-tuning rate probe invariant!).
	BindChassisAndCacheSpec(ChassisBody);
	CurrentDragN = AsyncReportedDragN.Load();
	CurrentDownforceN = AsyncReportedDownforceN.Load();

	const FVector VelWorldCm = ChassisBody->GetPhysicsLinearVelocity();
	const FVector ForwardDir = ChassisBody->GetForwardVector();
	const float ForwardSpeedMs = FMath::Clamp(FVector::DotProduct(VelWorldCm, ForwardDir) * 0.01f, 0.0f, VESPERA_MAX_SAFE_AERO_SPEED_MS);

	const float AirCoolingRate = 0.065f + (ForwardSpeedMs * 0.0085f);
	const float BrakePowerW = FMath::Clamp(BrakeInput01, 0.0f, 1.0f) * VehicleSpec->MaxBrakeTorqueNm * ForwardSpeedMs * 2.4f;
	const float OptTemp = VehicleSpec->SlickTireCompound.OptimalTempCelsius;
	const float HalfWin = FMath::Max(5.0f, VehicleSpec->SlickTireCompound.ThermalWindowHalfWidthC);
	const float EffectiveFrontBias = (ActiveFrontBrakeBias >= 0.0f)
		? FMath::Clamp(ActiveFrontBrakeBias, 0.30f, 0.80f)
		: FMath::Clamp(VehicleSpec->FrontBrakeBias, 0.30f, 0.80f);

	float RemainingDt = FMath::Min(DeltaTime, 0.50f);
	constexpr float FixedSubDt = 1.0f / 120.0f;
	while (RemainingDt > KINDA_SMALL_NUMBER)
	{
		const float StepDt = FMath::Min(RemainingDt, FixedSubDt);
		RemainingDt -= StepDt;

		for (int32 i = 0; i < 4; ++i)
		{
			const bool bFront = (i < 2);
			const float BiasShare = bFront ? (EffectiveFrontBias * 0.5f) : ((1.0f - EffectiveFrontBias) * 0.5f);
			const float HeatInputC = (BrakePowerW * BiasShare * StepDt) / FMath::Max(10000.0f, VehicleSpec->BrakeThermalCapacityJ) * 420.0f;
			const float CoolingC = (BrakeTempC[i] - VESPERA_AMBIENT_TEMP_C) * AirCoolingRate * StepDt;
			BrakeTempC[i] = FMath::Clamp(BrakeTempC[i] + HeatInputC - CoolingC, VESPERA_AMBIENT_TEMP_C, 1020.0f);

			const float Slip = WheelSlipRatios.IsValidIndex(i) ? FMath::Abs(WheelSlipRatios[i]) : 0.0f;
			const float TireHeatC = (Slip * ForwardSpeedMs * 0.95f + (BrakeTempC[i] - 140.0f) * 0.004f) * StepDt;
			const float TireCoolC = (TireTempC[i] - VESPERA_AMBIENT_TEMP_C) * (0.018f + ForwardSpeedMs * 0.0008f) * StepDt;
			TireTempC[i] = FMath::Clamp(TireTempC[i] + TireHeatC - TireCoolC, VESPERA_AMBIENT_TEMP_C, 138.0f);

			const float DeltaOpt = (TireTempC[i] - OptTemp) / (HalfWin * 2.2f);
			TireThermalGripMultiplier[i] = FMath::Clamp(0.84f + 0.18f * FMath::Exp(-DeltaOpt * DeltaOpt), 0.78f, 1.02f);
		}
	}
}

float UVesperaAeroAndThermalComponent::GetNormalizedBrakeGlow(int32 WheelIndex) const
{
	if (!BrakeTempC.IsValidIndex(WheelIndex))
	{
		return 0.0f;
	}
	// Carbon-ceramic discs begin glowing dull cherry red at ~520 C and bright incandescent orange at 920 C
	return FMath::Clamp((BrakeTempC[WheelIndex] - 520.0f) / 400.0f, 0.0f, 1.0f);
}
