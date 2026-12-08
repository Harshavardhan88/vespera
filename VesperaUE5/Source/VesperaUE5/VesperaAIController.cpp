#include "VesperaAIController.h"
#include "VesperaRaceVehicle.h"
#include "VesperaCircuitSpline.h"
#include "VesperaRaceGameState.h"
#include "EngineUtils.h"
#include "VehicleDriveAssemblyComponent.h"
#include "VehicleEngineComponent.h"

AVesperaAIController::AVesperaAIController()
{
	PrimaryActorTick.bCanEverTick = true;
}

void AVesperaAIController::OnPossess(APawn* InPawn)
{
	Super::OnPossess(InPawn);
	ControlledVehicle = Cast<AVesperaRaceVehicle>(InPawn);
	if (AVesperaRaceVehicle* Veh = ControlledVehicle.Get())
	{
		Veh->SetAIControlled(true);
		CachedCircuit = AVesperaCircuitSpline::FindInWorld(GetWorld());
		if (CachedCircuit.IsValid() && CachedCircuit->IsCircuitLoaded())
		{
			BuildSpeedProfileForVehicle(CachedCircuit.Get(), Veh);
		}
	}
}

void AVesperaAIController::BuildSpeedProfileForVehicle(const AVesperaCircuitSpline* Circuit, const AVesperaRaceVehicle* Veh)
{
	const int32 N = Circuit->Samples.Num();
	if (N < 16)
	{
		return;
	}

	// Class-accurate physical lateral grip & braking deceleration envelope (kept slightly conservative for clean zero-spin AI!)
	const int32 Slot = Veh->GetRosterSlotId();
	const float MaxLatAccelMs2 = ((Slot == 2) ? 23.5f : ((Slot == 3) ? 14.8f : 14.2f)) * SkillFactor;
	const float MaxBrakeDecelMs2 = ((Slot == 2) ? 28.0f : 16.5f) * SkillFactor;
	const float MaxTopSpeedMs = ((Slot == 2) ? 98.0f : 86.0f) * SkillFactor;

	BrakingSpeedProfileMs.SetNum(N);
	for (int32 i = 0; i < N; ++i)
	{
		const float AbsK = FMath::Abs(Circuit->Samples[i].Curvature);
		const float CornerV = (AbsK > 1e-4f) ? FMath::Sqrt(MaxLatAccelMs2 / AbsK) : MaxTopSpeedMs;
		BrakingSpeedProfileMs[i] = FMath::Clamp(CornerV, 16.0f, MaxTopSpeedMs);
	}

	// 2 full backward passes around the closed loop to bake exact physical braking zones before every apex!
	const float Ds = FMath::Max(1.0f, Circuit->SampleSpacingM);
	for (int32 Pass = 0; Pass < 2; ++Pass)
	{
		for (int32 i = N - 1; i >= 0; --i)
		{
			const float VNext = BrakingSpeedProfileMs[(i + 1) % N];
			const float VAllowed = FMath::Sqrt(VNext * VNext + 2.0f * MaxBrakeDecelMs2 * Ds);
			BrakingSpeedProfileMs[i] = FMath::Min(BrakingSpeedProfileMs[i], VAllowed);
		}
	}
}

float AVesperaAIController::SampleTargetSpeedMs(float DistanceM, float TotalLengthM) const
{
	const int32 N = BrakingSpeedProfileMs.Num();
	if (N == 0 || TotalLengthM <= 1.0f)
	{
		return 55.0f;
	}
	float ModM = FMath::Fmod(DistanceM, TotalLengthM);
	if (ModM < 0.0f) ModM += TotalLengthM;
	const int32 Idx = FMath::Clamp(FMath::FloorToInt((ModM / TotalLengthM) * N), 0, N - 1);
	return BrakingSpeedProfileMs[Idx];
}

float AVesperaAIController::SelectCleanLateralLane(
	float PreferredOffsetM,
	float MaxSafeOffsetM,
	const TArray<FVector2D>& OccupiedLateralIntervals,
	float TieBreakSideSign)
{
	const float Bound = FMath::Max(1.0f, MaxSafeOffsetM);
	const float ClampedPref = FMath::Clamp(PreferredOffsetM, -Bound, Bound);
	if (OccupiedLateralIntervals.Num() == 0)
	{
		return ClampedPref;
	}

	// Merge overlapping [MinLat, MaxLat] blocked intervals across all nearby cars simultaneously!
	TArray<FVector2D> Sorted = OccupiedLateralIntervals;
	Sorted.Sort([](const FVector2D& A, const FVector2D& B) { return A.X < B.X; });

	TArray<FVector2D> Merged;
	for (const FVector2D& Iv : Sorted)
	{
		const float Lo = FMath::Clamp(Iv.X, -Bound - 2.0f, Bound + 2.0f);
		const float Hi = FMath::Clamp(Iv.Y, -Bound - 2.0f, Bound + 2.0f);
		if (Merged.Num() == 0 || Lo > Merged.Last().Y)
		{
			Merged.Add(FVector2D(Lo, Hi));
		}
		else
		{
			Merged.Last().Y = FMath::Max(Merged.Last().Y, Hi);
		}
	}

	// Check if preferred lane itself is already completely clear
	bool bPrefBlocked = false;
	for (const FVector2D& B : Merged)
	{
		if (ClampedPref >= B.X && ClampedPref <= B.Y)
		{
			bPrefBlocked = true;
			break;
		}
	}
	if (!bPrefBlocked)
	{
		return ClampedPref;
	}

	// Build all open corridor gaps inside [-Bound, +Bound] and choose the widest safe gap (tie-broken toward Preferred/Inside)
	TArray<FVector2D> OpenGaps;
	float Cursor = -Bound;
	for (const FVector2D& B : Merged)
	{
		if (B.X > Cursor + 0.1f)
		{
			OpenGaps.Add(FVector2D(Cursor, FMath::Min(Bound, B.X)));
		}
		Cursor = FMath::Max(Cursor, B.Y);
	}
	if (Cursor < Bound - 0.1f)
	{
		OpenGaps.Add(FVector2D(Cursor, Bound));
	}

	if (OpenGaps.Num() == 0)
	{
		return ClampedPref;
	}

	float BestLane = ClampedPref;
	float BestScore = -1e9f;
	for (const FVector2D& Gap : OpenGaps)
	{
		const float Width = Gap.Y - Gap.X;
		const float Center = 0.5f * (Gap.X + Gap.Y);
		// Prioritize wider clearance strongly, then proximity to preferred line & corner inside
		const float Score = Width * 3.0f - FMath::Abs(Center - ClampedPref) * 0.35f + Center * TieBreakSideSign * 0.25f;
		if (Score > BestScore)
		{
			BestScore = Score;
			BestLane = Center;
		}
	}
	return FMath::Clamp(BestLane, -Bound, Bound);
}

bool AVesperaAIController::ShouldAllowDivebomb(
	int32 CurrentLap,
	float SelfDistM,
	float InsideGapM,
	float Aggression,
	bool bRivalBrakingEarly)
{
	// Suppress aggressive Lap 1 Turn 1 divebombs (first 650m of standing start) so 6-car starts stay clean!
	if (CurrentLap <= 1 && SelfDistM < 650.0f)
	{
		return false;
	}
	return bRivalBrakingEarly && InsideGapM >= 3.2f && Aggression > 0.45f;
}

float AVesperaAIController::ComputeRacecraftLaneAndPace(
	const AVesperaRaceVehicle* SelfVeh,
	const AVesperaCircuitSpline* Circuit,
	float SelfDistM,
	float SelfLatM,
	float SelfSpeedMs,
	float& OutBrakeScale,
	bool& OutDivebombActive) const
{
	OutBrakeScale = 1.0f;
	OutDivebombActive = false;

	UWorld* World = GetWorld();
	if (!World || !SelfVeh || !Circuit)
	{
		return PreferredLaneOffsetM;
	}

	const FVector SelfLoc = SelfVeh->GetActorLocation();
	const FVector SelfFwd = SelfVeh->GetActorForwardVector();
	const FVector SelfRight = SelfVeh->GetActorRightVector();

	const FVesperaTrackSample AheadCorner = Circuit->SampleAtDistanceM(SelfDistM + 48.0f);
	const float CornerSign = (AheadCorner.Curvature > 0.0028f) ? 1.0f : ((AheadCorner.Curvature < -0.0028f) ? -1.0f : 0.0f);
	const bool bApproachingCorner = (CornerSign != 0.0f);
	const int32 SelfLap = FMath::Max(1, SelfVeh->CurrentTelemetry.CurrentLap);

	// 1. Gather ALL nearby cars in [-6m, +26m] into occupied lateral clearance intervals (+/- 1.45m half-width + safety margin)
	TArray<FVector2D> OccupiedIntervals;
	float CandidateLane = PreferredLaneOffsetM;
	bool bWantsDivebomb = false;
	float DivebombLane = PreferredLaneOffsetM;

	for (TActorIterator<AVesperaRaceVehicle> It(World); It; ++It)
	{
		AVesperaRaceVehicle* Other = *It;
		if (!IsValid(Other) || Other == SelfVeh)
		{
			continue;
		}
		const FVector Delta = (Other->GetActorLocation() - SelfLoc) * 0.01f; // meters
		const float FwdM = FVector::DotProduct(Delta, SelfFwd);
		const float LatM = FVector::DotProduct(Delta, SelfRight);
		const float OtherSpeedMs = Other->GetForwardSpeedKmh() / 3.6f;
		const float OtherLatOnTrack = SelfLatM + LatM;

		if (FwdM >= -6.0f && FwdM <= 26.0f)
		{
			OccupiedIntervals.Add(FVector2D(OtherLatOnTrack - 1.45f, OtherLatOnTrack + 1.45f));
		}

		// Deliberate divebomb on early brakers (suppressed during Lap 1 Turn 1 start window < 650m!)
		if (bApproachingCorner && FwdM > 4.5f && FwdM < 25.0f)
		{
			const float TargetHere = SampleTargetSpeedMs(SelfDistM + FwdM, Circuit->TotalLengthM);
			const bool bRivalBrakingEarly = (Other->CurrentTelemetry.Brake01 > 0.30f && OtherSpeedMs < TargetHere - 4.0f);
			const float InsideEdgeM = CornerSign * 5.2f;
			const float InsideGapM = (CornerSign > 0.0f) ? (InsideEdgeM - OtherLatOnTrack) : (OtherLatOnTrack - InsideEdgeM);

			if (ShouldAllowDivebomb(SelfLap, SelfDistM, InsideGapM, RacecraftAggression, bRivalBrakingEarly))
			{
				bWantsDivebomb = true;
				DivebombLane = CornerSign * 4.4f;
			}
		}

		// Over-under switchback when rival runs wide outside
		if (!bWantsDivebomb && bApproachingCorner && FwdM > 2.0f && FwdM < 18.0f)
		{
			if (OtherLatOnTrack * CornerSign < -2.2f)
			{
				CandidateLane = CornerSign * 3.8f;
			}
		}

		// Single-move inside defense against faster trailing car
		if (!bWantsDivebomb && bApproachingCorner && FwdM < -3.0f && FwdM > -18.0f && OtherSpeedMs > SelfSpeedMs + 1.5f)
		{
			CandidateLane = CornerSign * 3.4f;
		}
	}

	if (bWantsDivebomb)
	{
		// Verify the inside divebomb corridor is actually unobstructed by any third car!
		bool bInsideBlocked = false;
		for (const FVector2D& Iv : OccupiedIntervals)
		{
			if (DivebombLane >= Iv.X && DivebombLane <= Iv.Y)
			{
				bInsideBlocked = true;
				break;
			}
		}
		if (!bInsideBlocked)
		{
			OutBrakeScale = 1.07f;
			OutDivebombActive = true;
			return FMath::Clamp(DivebombLane, -5.2f, 5.2f);
		}
	}

	return SelectCleanLateralLane(CandidateLane, 5.2f, OccupiedIntervals, CornerSign);
}

void AVesperaAIController::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	AVesperaRaceVehicle* Veh = ControlledVehicle.Get();
	if (!IsValid(Veh))
	{
		return;
	}

	if (!CachedCircuit.IsValid())
	{
		CachedCircuit = AVesperaCircuitSpline::FindInWorld(GetWorld());
	}
	AVesperaCircuitSpline* Circuit = CachedCircuit.Get();
	if (!Circuit || !Circuit->IsCircuitLoaded())
	{
		return;
	}
	if (BrakingSpeedProfileMs.Num() != Circuit->Samples.Num())
	{
		BuildSpeedProfileForVehicle(Circuit, Veh);
	}

	AVesperaRaceGameState* RGS = GetWorld() ? GetWorld()->GetGameState<AVesperaRaceGameState>() : nullptr;
	if (RGS && RGS->IsStartHoldActive())
	{
		// Hold firmly on the starting grid with slight launch revs during the 5-red-light sequence!
		Veh->ApplyAIControlInputs(0.28f, 1.0f, 0.0f, false, false);
		return;
	}

	const FVector VehLoc = Veh->GetActorLocation();
	const FVesperaTrackProjection Proj = Circuit->ProjectWorldLocation(VehLoc, SplineHintIdx);
	if (!Proj.bValid)
	{
		return;
	}
	SplineHintIdx = Proj.SampleIndex;

	const float SpeedMs = FMath::Max(0.0f, Veh->GetForwardSpeedKmh() / 3.6f);

	// 1. Behavioral Racecraft Lane Offset (Deliberate Divebombs, Inside Defense, Switchbacks & Tire-Overheat Mistakes!)
	float RacecraftBrakeScale = 1.0f;
	bool bDivebombNow = false;
	float TargetLaneM = ComputeRacecraftLaneAndPace(Veh, Circuit, Proj.TrackDistanceM, Proj.LateralOffsetM, SpeedMs, RacecraftBrakeScale, bDivebombNow);

	// Authentic tire-overheat micro-mistake when pushing hot tires > 110C in traffic
	TireMistakeCooldown = FMath::Max(0.0f, TireMistakeCooldown - DeltaTime);
	float MaxFrontTemp = 80.0f;
	if (Veh->CurrentTelemetry.TireTempC.Num() >= 2)
	{
		MaxFrontTemp = FMath::Max(Veh->CurrentTelemetry.TireTempC[0], Veh->CurrentTelemetry.TireTempC[1]);
	}
	if (MaxFrontTemp > 110.0f && TireMistakeCooldown <= 0.0f && FMath::Abs(Proj.Curvature) > 0.004f)
	{
		TireMistakeOffsetM = (Proj.Curvature > 0.0f ? -1.0f : 1.0f) * FMath::FRandRange(0.9f, 1.5f);
		TireMistakeCooldown = 7.5f;
	}
	else if (TireMistakeCooldown < 5.5f)
	{
		TireMistakeOffsetM = FMath::FInterpTo(TireMistakeOffsetM, 0.0f, DeltaTime, 1.8f);
	}
	TargetLaneM = FMath::Clamp(TargetLaneM + TireMistakeOffsetM, -5.4f, 5.4f);
	DynamicLaneOffsetM = FMath::FInterpTo(DynamicLaneOffsetM, TargetLaneM, DeltaTime, bDivebombNow ? 3.8f : 2.3f);

	// 2. Speed-Adaptive Pure-Pursuit Lookahead Steering
	const float LookaheadM = FMath::Clamp(14.0f + SpeedMs * 0.42f, 14.0f, 54.0f);
	const FVesperaTrackSample AimSample = Circuit->SampleAtDistanceM(Proj.TrackDistanceM + LookaheadM);
	const FVector AimWorldCm = AimSample.LocationCm + AimSample.Right * (DynamicLaneOffsetM * 100.0f);

	const FVector ToAim = (AimWorldCm - VehLoc).GetSafeNormal();
	const FVector CarFwd = Veh->GetActorForwardVector();
	const FVector CarRight = Veh->GetActorRightVector();

	const float CrossDot = FVector::DotProduct(ToAim, CarRight);
	const float FwdDot = FVector::DotProduct(ToAim, CarFwd);
	const float HeadingErrRad = FMath::Atan2(CrossDot, FMath::Max(0.05f, FwdDot));

	const float RawSteer = FMath::Clamp(HeadingErrRad * 2.15f, -1.0f, 1.0f);
	SmoothedSteer = FMath::FInterpTo(SmoothedSteer, RawSteer, DeltaTime, 11.0f);

	// 3. Curvature-Aware Longitudinal Throttle & Braking Control (with legal late-braking divebomb boost!)
	const float TargetSpeedNow = SampleTargetSpeedMs(Proj.TrackDistanceM + 6.0f, Circuit->TotalLengthM);
	const float TargetSpeedMid = SampleTargetSpeedMs(Proj.TrackDistanceM + FMath::Clamp(SpeedMs * 0.55f, 12.0f, 55.0f), Circuit->TotalLengthM);
	float DesiredSpeedMs = FMath::Min(TargetSpeedNow, TargetSpeedMid) * RacecraftBrakeScale;

	// Reduce target speed slightly in Wet Rain conditions for authentic grip adaptation
	if (Veh->bWetWeatherActive)
	{
		DesiredSpeedMs *= 0.87f;
	}
	// If wide off-track, ease throttle smoothly to rejoin safely
	if (Proj.bOffTrack)
	{
		DesiredSpeedMs = FMath::Min(DesiredSpeedMs, 26.0f);
	}

	float ThrottleCmd = 0.0f;
	float BrakeCmd = 0.0f;
	const float SpeedErr = DesiredSpeedMs - SpeedMs;
	if (SpeedErr >= 1.5f)
	{
		ThrottleCmd = FMath::Clamp(0.45f + SpeedErr * 0.14f, 0.0f, 1.0f);
		// Trim throttle slightly under high steering lock to eliminate corner-exit spins
		ThrottleCmd *= FMath::Lerp(1.0f, 0.58f, FMath::Abs(SmoothedSteer));
	}
	else if (SpeedErr < -1.2f)
	{
		BrakeCmd = FMath::Clamp((-SpeedErr - 1.0f) * 0.16f, 0.0f, 0.96f);
	}
	else
	{
		ThrottleCmd = 0.35f;
	}

	// 4. Automatic Motorsport Shifting for AI Vehicles (Player remains 100% pure manual!)
	ShiftCooldown = FMath::Max(0.0f, ShiftCooldown - DeltaTime);
	if (ShiftCooldown <= 0.0f && Veh->DriveAssembly)
	{
		if (UVehicleEngineComponent* Eng = Veh->DriveAssembly->GetEngine())
		{
			const float Rpm = Eng->GetRPM();
			const float Redline = FMath::Max(1000.0f, Eng->GetMaxRPM());
			const int32 Gear = Veh->DriveAssembly->GetCurrentGear();
			if (Gear < 1)
			{
				Veh->DriveAssembly->ShiftToTargetGear(1, 0.0f, true);
				ShiftCooldown = 0.25f;
			}
			else if (Rpm > Redline * 0.93f && Gear < Veh->GetMaxForwardGears())
			{
				Veh->ShiftUp();
				ShiftCooldown = 0.22f;
			}
			else if (Rpm < Redline * 0.54f && Gear > 1 && BrakeCmd > 0.15f)
			{
				Veh->ShiftDown();
				ShiftCooldown = 0.24f;
			}
			else if (Rpm < Redline * 0.42f && Gear > 1)
			{
				Veh->ShiftDown();
				ShiftCooldown = 0.24f;
			}
		}
	}

	// 5. DRS Activation inside official FIA DRS zones (when straight & full throttle)
	const bool bUseDrs = Proj.bInDrsZone && ThrottleCmd > 0.85f && FMath::Abs(SmoothedSteer) < 0.14f && BrakeCmd < 0.05f;
	const bool bUseErs = (Veh->GetRosterSlotId() == 2) && Proj.bInDrsZone && ThrottleCmd > 0.90f;

	Veh->ApplyAIControlInputs(ThrottleCmd, BrakeCmd, SmoothedSteer, bUseDrs, bUseErs);

	// 6. Clean Stuck Recovery (if AI gets wedged against a barrier for > 4.5s, restore smoothly to centerline!)
	if (SpeedMs < 2.2f && (!RGS || RGS->RacePhase == EVesperaRacePhase::Racing))
	{
		StuckTimer += DeltaTime;
		if (StuckTimer > 4.5f)
		{
			StuckTimer = 0.0f;
			const FVesperaTrackSample Safe = Circuit->SampleAtDistanceM(Proj.TrackDistanceM + 6.0f);
			const FRotator SafeRot = Safe.Forward.Rotation();
			Veh->TeleportToTrackTransform(FTransform(FRotator(0.0f, SafeRot.Yaw, 0.0f), Safe.LocationCm + FVector(0.0f, 0.0f, 70.0f)));
		}
	}
	else
	{
		StuckTimer = 0.0f;
	}
}
