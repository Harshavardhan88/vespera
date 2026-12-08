#if WITH_DEV_AUTOMATION_TESTS

#include "CoreMinimal.h"
#include "Misc/AutomationTest.h"
#include "Misc/ScopeExit.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "HAL/FileManager.h"
#include "Engine/World.h"
#include "VesperaCircuitSpline.h"
#include "VesperaRaceGameState.h"
#include "VesperaRaceVehicle.h"

namespace VesperaM1TestUtils
{
	struct FScopedTestWorld
	{
		UWorld* World = nullptr;

		explicit FScopedTestWorld(const FName WorldName)
		{
			World = UWorld::CreateWorld(EWorldType::Game, false, WorldName, nullptr, true);
			if (World)
			{
				FWorldContext& Ctx = GEngine->CreateNewWorldContext(EWorldType::Game);
				Ctx.SetCurrentWorld(World);
				World->InitializeActorsForPlay(FURL());
				World->BeginPlay();
			}
		}

		~FScopedTestWorld()
		{
			if (World)
			{
				if (GEngine)
				{
					GEngine->DestroyWorldContext(World);
				}
				World->DestroyWorld(false);
			}
		}
	};
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FVesperaM1RaceIntegrityTest,
	"VesperaUE5.M1.RaceRulesAndBestLapIntegrity",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FVesperaM1RaceIntegrityTest::RunTest(const FString& Parameters)
{
	// 1. Partial-bin / legacy unversioned BestLap_Slot*.json must be rejected & archived non-destructively (ISS-07)
	{
		constexpr int32 TestSlotId = 99;
		const FString RecordsDir = FPaths::ProjectSavedDir() / TEXT("VesperaRecords");
		const FString LegacyPath = RecordsDir / FString::Printf(TEXT("BestLap_Slot%d.json"), TestSlotId);
		const FString ArchiveDir = RecordsDir / TEXT("LegacyUnverified");

		ON_SCOPE_EXIT
		{
			IFileManager::Get().Delete(*LegacyPath, false, true, true);
			TArray<FString> ArchivedTestFiles;
			IFileManager::Get().FindFiles(ArchivedTestFiles, *(ArchiveDir / TEXT("*Slot99*")), true, false);
			for (const FString& F : ArchivedTestFiles)
			{
				IFileManager::Get().Delete(*(ArchiveDir / F), false, true, true);
			}
		};

		TArray<FString> BinStrs;
		BinStrs.Reserve(256);
		for (int32 i = 0; i < 256; ++i)
		{
			// Simulate corrupted out-lap / mid-lap reset bins (-1.0f in early bins) with no SchemaVersion=2
			const float Val = (i < 64) ? -1.0f : (25.0f + i * 0.25f);
			BinStrs.Add(FString::Printf(TEXT("%.3f"), Val));
		}
		const FString CorruptedJson = FString::Printf(
			TEXT("{\"CarSlotId\":%d,\"BestLapTimeSec\":88.450,\"DeltaBins\":[%s]}"),
			TestSlotId,
			*FString::Join(BinStrs, TEXT(",")));
		FFileHelper::SaveStringToFile(CorruptedJson, *LegacyPath);

		AVesperaRaceGameState* TempRGS = NewObject<AVesperaRaceGameState>();
		FVesperaRacerTiming TestEntry;
		TestEntry.CarSlotId = TestSlotId;
		TestEntry.BestLapDistTimeBins.Init(-1.0f, 256);
		TempRGS->LoadPlayerBestLapFromDisk(TestEntry);

		TestEqual(TEXT("Legacy partial-bin BestLap JSON is rejected (BestLapTimeSec remains 0)"), TestEntry.BestLapTimeSec, 0.0f);
	}

	// 2. S1->S2->S3 Monotonic Checkpoint Bitmask + Session State Guards (ISS-06, ISS-11)
	VesperaM1TestUtils::FScopedTestWorld ScopedWorld(TEXT("VesperaM1IntegrityWorld"));
	UWorld* World = ScopedWorld.World;
	if (!TestNotNull(TEXT("M1 test world created"), World))
	{
		return false;
	}

	FActorSpawnParameters SpawnParams;
	SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

	AVesperaCircuitSpline* Spline = World->SpawnActor<AVesperaCircuitSpline>(AVesperaCircuitSpline::StaticClass(), FTransform::Identity, SpawnParams);
	AVesperaRaceGameState* RGS = World->SpawnActor<AVesperaRaceGameState>(AVesperaRaceGameState::StaticClass(), FTransform::Identity, SpawnParams);
	World->SetGameState(RGS);
	AVesperaRaceVehicle* Car = World->SpawnActor<AVesperaRaceVehicle>(AVesperaRaceVehicle::StaticClass(), FTransform(FVector(0.0f, 0.0f, 100.0f)), SpawnParams);

	if (!TestNotNull(TEXT("CircuitSpline spawned"), Spline) ||
		!TestNotNull(TEXT("RaceGameState spawned"), RGS) ||
		!TestNotNull(TEXT("RaceVehicle spawned"), Car))
	{
		return false;
	}

	TestTrue(TEXT("GP Circuit spline loaded from JSON"), Spline->LoadCircuitFromJson());
	RGS->ActiveCircuit = Spline;
	RGS->SessionMode = EVesperaSessionMode::QuickRace;
	RGS->TotalRaceLaps = 3;

	// Restored sandbox freedom: EnterFactoryGarage + RollOutToPitLane cleanly transition phases on demand
	RGS->SetPhaseImmediate(EVesperaRacePhase::Racing);
	Car->EnterFactoryGarage(true);
	TestEqual(TEXT("EnterFactoryGarage enters FactoryGarage phase"), RGS->RacePhase, EVesperaRacePhase::FactoryGarage);
	Car->RollOutToPitLane();
	TestEqual(TEXT("RollOutToPitLane returns cleanly to Racing phase"), RGS->RacePhase, EVesperaRacePhase::Racing);

	// ISS-06: Reverse-then-forward crossing across Start/Finish without S1->S2->S3 must NOT count a lap
	const FVesperaTrackSample GridSample = Spline->SampleAtDistanceM(Spline->TotalLengthM - 30.0f);
	Car->TeleportToTrackTransform(FTransform(GridSample.Forward.Rotation(), GridSample.LocationCm + FVector(0.0f, 0.0f, 60.0f)));
	RGS->RegisterVehicle(Car, TEXT("EXPLOIT_TEST"), false); // false avoids writing player PB files during test
	RGS->SetPhaseImmediate(EVesperaRacePhase::Racing);

	// Cross S/F forward on initial grid launch -> starts Lap 1
	const FVesperaTrackSample AfterLine = Spline->SampleAtDistanceM(35.0f);
	Car->TeleportToTrackTransform(FTransform(AfterLine.Forward.Rotation(), AfterLine.LocationCm + FVector(0.0f, 0.0f, 60.0f)));
	RGS->Tick(0.1f);

	// Drive a complete legitimate Lap 1 across S1 -> S2 -> S3 -> S/F in smooth 100m steps (~100s lap)
	const int32 NumSteps = FMath::CeilToInt(Spline->TotalLengthM / 100.0f);
	for (int32 Step = 1; Step <= NumSteps; ++Step)
	{
		const float DistM = FMath::Fmod(35.0f + Step * 100.0f, Spline->TotalLengthM);
		const FVesperaTrackSample Sample = Spline->SampleAtDistanceM(DistM);
		Car->TeleportToTrackTransform(FTransform(Sample.Forward.Rotation(), Sample.LocationCm + FVector(0.0f, 0.0f, 60.0f)));
		RGS->Tick(2.1f);
	}

	const FVesperaRacerTiming* AfterLap1 = RGS->FindTimingForVehicle(Car);
	if (!TestNotNull(TEXT("Racer timing entry exists after Lap 1"), AfterLap1))
	{
		return false;
	}
	TestEqual(TEXT("Full monotonic S1->S2->S3 Lap 1 increments CompletedLaps to 1"), AfterLap1->CompletedLaps, 1);
	const float LegitLap1Best = AfterLap1->BestLapTimeSec;
	TestTrue(TEXT("Full monotonic Lap 1 records a valid ~95-105s BestLapTimeSec"), LegitLap1Best > 80.0f);

	// Now on Lap 2: wait > 26s past anti-cheat minimum time, reverse behind S/F, then cross forward WITHOUT S2/S3!
	RGS->Tick(15.0f);
	RGS->Tick(15.0f);
	Car->TeleportToTrackTransform(FTransform(GridSample.Forward.Rotation(), GridSample.LocationCm + FVector(0.0f, 0.0f, 60.0f)));
	RGS->Tick(0.1f);
	Car->TeleportToTrackTransform(FTransform(AfterLine.Forward.Rotation(), AfterLine.LocationCm + FVector(0.0f, 0.0f, 60.0f)));
	RGS->Tick(0.1f);

	const FVesperaRacerTiming* Timing = RGS->FindTimingForVehicle(Car);
	if (TestNotNull(TEXT("Racer timing entry exists after Lap 2 exploit attempt"), Timing))
	{
		TestEqual(TEXT("Reverse-then-forward S/F exploit on Lap 2 does NOT increment CompletedLaps"), Timing->CompletedLaps, 1);
		TestEqual(TEXT("Reverse-then-forward S/F exploit does NOT overwrite legitimate BestLapTimeSec"), Timing->BestLapTimeSec, LegitLap1Best);
	}

	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
