#pragma once

#include "CoreMinimal.h"
#include "AIController.h"
#include "VesperaAIController.generated.h"

class AVesperaRaceVehicle;
class AVesperaCircuitSpline;

/**
 * Physics-Driven Motorsport AI Controller.
 * Drives genuine KinetiForge 240Hz AVesperaRaceVehicle pawns (no rails / no teleporting!)
 * using backward-pass curvature braking speed profiles, speed-adaptive pure-pursuit steering,
 * lateral overtaking lane planning, DRS activation, and graceful stuck recovery.
 */
UCLASS()
class VESPERAUE5_API AVesperaAIController : public AAIController
{
	GENERATED_BODY()

public:
	AVesperaAIController();

	virtual void OnPossess(APawn* InPawn) override;
	virtual void Tick(float DeltaTime) override;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Vespera|AI")
	float SkillFactor = 0.94f; // 0.86 .. 1.00 varied cleanly per AI driver for realistic pack racing!

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Vespera|AI")
	float PreferredLaneOffsetM = 0.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Vespera|AI")
	float RacecraftAggression = 0.72f; // Controls legal divebomb commitment & inside defense!

	/** Multi-car lateral occupancy lane planner (M3.3 / ISS-21): selects widest collision-free lane given all nearby cars. */
	static float SelectCleanLateralLane(
		float PreferredOffsetM,
		float MaxSafeOffsetM,
		const TArray<FVector2D>& OccupiedLateralIntervals,
		float TieBreakSideSign = 0.0f);

	/** Lap 1 Turn 1 divebomb suppression gate (M3.3 / ISS-21): disables aggressive divebombs during first 650m of Lap 1. */
	static bool ShouldAllowDivebomb(
		int32 CurrentLap,
		float SelfDistM,
		float InsideGapM,
		float Aggression,
		bool bRivalBrakingEarly);

private:
	void BuildSpeedProfileForVehicle(const AVesperaCircuitSpline* Circuit, const AVesperaRaceVehicle* Veh);
	float SampleTargetSpeedMs(float DistanceM, float TotalLengthM) const;
	float ComputeRacecraftLaneAndPace(
		const AVesperaRaceVehicle* SelfVeh,
		const AVesperaCircuitSpline* Circuit,
		float SelfDistM,
		float SelfLatM,
		float SelfSpeedMs,
		float& OutBrakeScale,
		bool& OutDivebombActive) const;

	TWeakObjectPtr<AVesperaRaceVehicle> ControlledVehicle;
	TWeakObjectPtr<AVesperaCircuitSpline> CachedCircuit;
	TArray<float> BrakingSpeedProfileMs;

	int32 SplineHintIdx = -1;
	float DynamicLaneOffsetM = 0.0f;
	float ShiftCooldown = 0.0f;
	float StuckTimer = 0.0f;
	float SmoothedSteer = 0.0f;
	float TireMistakeCooldown = 0.0f;
	float TireMistakeOffsetM = 0.0f;
};
