#if WITH_DEV_AUTOMATION_TESTS

#include "CoreMinimal.h"
#include "Misc/AutomationTest.h"
#include "VesperaAIController.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FVesperaM3AIRacecraftTest,
	"VesperaUE5.M3.MultiCarLaneOccupancyAndStartSafety",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FVesperaM3AIRacecraftTest::RunTest(const FString& Parameters)
{
	// 1. 3-wide multi-car lateral occupancy: two rivals block center & right -> AI must pick open left lane!
	{
		TArray<FVector2D> Occupied;
		Occupied.Add(FVector2D(-1.6f, 1.3f));  // Car A on center
		Occupied.Add(FVector2D(1.5f, 4.4f));   // Car B on right
		const float Chosen = AVesperaAIController::SelectCleanLateralLane(0.0f, 5.2f, Occupied, 0.0f);
		TestTrue(TEXT("AI avoids BOTH occupied cars in 3-wide traffic and selects open left corridor (< -1.6m)"),
			Chosen < -1.6f && Chosen >= -5.2f);
	}

	// 2. Two rivals block left & right -> AI threads cleanly through wide center gap!
	{
		TArray<FVector2D> Occupied;
		Occupied.Add(FVector2D(-5.0f, -2.1f));
		Occupied.Add(FVector2D(2.1f, 5.0f));
		const float Chosen = AVesperaAIController::SelectCleanLateralLane(0.0f, 5.2f, Occupied, 0.0f);
		TestTrue(TEXT("AI holds clear center corridor when left and right lanes are occupied"),
			Chosen > -2.1f && Chosen < 2.1f);
	}

	// 3. Lap 1 Turn 1 divebomb suppression (< 650m on Lap 1 blocked; allowed on Lap 2!)
	{
		const bool bLap1T1 = AVesperaAIController::ShouldAllowDivebomb(1, 340.0f, 4.0f, 0.85f, true);
		const bool bLap2T1 = AVesperaAIController::ShouldAllowDivebomb(2, 340.0f, 4.0f, 0.85f, true);
		TestFalse(TEXT("Divebomb is suppressed on Lap 1 approaching Turn 1 (< 650m)"), bLap1T1);
		TestTrue(TEXT("Divebomb is permitted on Lap 2 when rival brakes early with >= 3.2m inside room"), bLap2T1);
	}

	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
