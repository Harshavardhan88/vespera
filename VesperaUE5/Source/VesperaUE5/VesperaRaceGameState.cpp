#include "VesperaRaceGameState.h"
#include "VesperaCircuitSpline.h"
#include "VesperaRaceVehicle.h"
#include "VesperaTelemetrySubsystem.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformMisc.h"
#include "Engine/DirectionalLight.h"
#include "Components/DirectionalLightComponent.h"
#include "Engine/SkyLight.h"
#include "Components/SkyLightComponent.h"
#include "Engine/ExponentialHeightFog.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Engine/PointLight.h"
#include "Components/PointLightComponent.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Components/DecalComponent.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureCube.h"
#include "Materials/Material.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "MaterialShared.h"
#include "EngineUtils.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Dom/JsonObject.h"

AVesperaRaceGameState::AVesperaRaceGameState()
{
	PrimaryActorTick.bCanEverTick = true;
}

void AVesperaRaceGameState::BeginPlay()
{
	Super::BeginPlay();

	if (UGameInstance* RawGI = GetGameInstance())
	{
		if (UVesperaTelemetrySubsystem* Sub = RawGI->GetSubsystem<UVesperaTelemetrySubsystem>())
		{
			Sub->BumpSessionId();
		}
	}

	ActiveCircuit = AVesperaCircuitSpline::FindInWorld(GetWorld());
	bSearchedCircuitOnce = true;
	if (ActiveCircuit && !ActiveCircuit->IsCircuitLoaded())
	{
		ActiveCircuit->LoadCircuitFromJson();
	}

	// Pre-warm shader completion on all placed level static meshes so Floodlit Night / Wet Storm never drop to WorldGridMaterial
	if (UWorld* World = GetWorld())
	{
		for (TActorIterator<AStaticMeshActor> It(World); It; ++It)
		{
			if (UStaticMeshComponent* SMC = (*It) ? (*It)->GetStaticMeshComponent() : nullptr)
			{
				for (int32 m = 0; m < SMC->GetNumMaterials(); ++m)
				{
					if (UMaterialInterface* Mat = SMC->GetMaterial(m))
					{
						Mat->EnsureIsComplete();
					}
				}
			}
		}
	}

	if (UVesperaGameInstance* GI = Cast<UVesperaGameInstance>(GetGameInstance()))
	{
		SessionMode = GI->SelectedSessionMode;
		TotalRaceLaps = FMath::Max(1, GI->SelectedRaceLaps);
		ActiveTimeOfDay = GI->SelectedTimeOfDay;
		ApplyTimeOfDayPreset(ActiveTimeOfDay);
	}

	SpawnInstancedCircuitForest();
	LoadAndSpawnTrackWearFromDisk();

	float RequestedPerfSec = 0.0f;
	if (FParse::Value(FCommandLine::Get(), TEXT("PerfLogSeconds="), RequestedPerfSec) && RequestedPerfSec >= 5.0f)
	{
		bPerfLogActive = true;
		PerfLogDurationSec = FMath::Clamp(RequestedPerfSec, 5.0f, 120.0f);
		PerfLogElapsedSec = 0.0f;
		PerfWarmFrameMs.Reserve(static_cast<int32>(PerfLogDurationSec * 120.0f));
	}
}

void AVesperaRaceGameState::RegisterVehicle(AVesperaRaceVehicle* Vehicle, const FString& DriverName, bool bIsPlayer)
{
	if (!IsValid(Vehicle))
	{
		return;
	}
	for (FVesperaRacerTiming& Entry : Racers)
	{
		if (Entry.Vehicle.Get() == Vehicle)
		{
			return;
		}
	}

	FVesperaRacerTiming Entry;
	Entry.Vehicle = Vehicle;
	Entry.DriverName = DriverName;
	Entry.CarSlotId = Vehicle->GetRosterSlotId();
	Entry.CarShortCode = (Entry.CarSlotId == 2) ? TEXT("F1-26") : ((Entry.CarSlotId == 3) ? TEXT("GT3RS") : TEXT("M4GT3"));
	Entry.bIsPlayer = bIsPlayer;
	Entry.CurrentLap = 1;
	Entry.CompletedLaps = 0;
	Entry.CurrentSector = 1;
	Entry.bCurrentLapValid = true;
	Entry.CurrentLapDistTimeBins.Init(-1.0f, DeltaBinCount);
	Entry.BestLapDistTimeBins.Init(-1.0f, DeltaBinCount);

	if (ActiveCircuit && ActiveCircuit->IsCircuitLoaded())
	{
		const FVesperaTrackProjection Proj = ActiveCircuit->ProjectWorldLocation(Vehicle->GetActorLocation(), -1);
		if (Proj.bValid)
		{
			Entry.TrackDistanceM = Proj.TrackDistanceM;
			Entry.PrevTrackDistanceM = Proj.TrackDistanceM;
			Entry.LastSplineHintIdx = Proj.SampleIndex;
			// Cars spawned on grid just behind Start/Finish (e.g. s = 4550m) start at negative progress until crossing S/F!
			Entry.TotalProgressM = (Proj.TrackDistanceM > ActiveCircuit->TotalLengthM * 0.85f)
				? (Proj.TrackDistanceM - ActiveCircuit->TotalLengthM)
				: Proj.TrackDistanceM;
		}
	}

	if (bIsPlayer)
	{
		LoadPlayerBestLapFromDisk(Entry);
	}

	Racers.Add(MoveTemp(Entry));
	SortStandingsAndGaps();
}

void AVesperaRaceGameState::UnregisterVehicle(AVesperaRaceVehicle* Vehicle)
{
	Racers.RemoveAll([Vehicle](const FVesperaRacerTiming& E)
	{
		return !E.Vehicle.IsValid() || E.Vehicle.Get() == Vehicle;
	});
	SortStandingsAndGaps();
}

void AVesperaRaceGameState::NotifyVehicleReset(AVesperaRaceVehicle* Vehicle)
{
	if (!Vehicle)
	{
		return;
	}
	for (FVesperaRacerTiming& E : Racers)
	{
		if (E.Vehicle.Get() == Vehicle)
		{
			E.bCurrentLapValid = false;
			E.PassedSectorMask = 0;
			break;
		}
	}
}

void AVesperaRaceGameState::BeginRaceCountdown(int32 NumLaps)
{
	TotalRaceLaps = FMath::Max(1, NumLaps);
	RacePhase = EVesperaRacePhase::Countdown;
	StartLightsLit = 0;
	CountdownTimer = 0.0f;
	// Authentic FIA unpredictable standing-start hold (0.45s .. 2.20s after 5th red light!)
	LightsOutHoldSec = FMath::FRandRange(0.45f, 2.20f);
	bWaitingForLightsOut = false;
	LightsOutBannerTimer = 0.0f;
	SessionElapsedSec = 0.0f;
	PlayerJumpStartPenaltySec = 0.0f;
	TriggerPitRadio(TEXT("MARCO"), TEXT("LEAD MECHANIC"),
		TEXT("Five reds coming on. Hold steady revs near 5,200 RPM — wait for lights out, do not creep."), 4.8f);
}

void AVesperaRaceGameState::SetPhaseImmediate(EVesperaRacePhase NewPhase)
{
	RacePhase = NewPhase;
	StartLightsLit = 0;
	bWaitingForLightsOut = false;
}

void AVesperaRaceGameState::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	if (bPerfLogActive)
	{
		PerfLogElapsedSec += DeltaTime;
		if (PerfLogElapsedSec >= 4.0f)
		{
			PerfWarmFrameMs.Add(DeltaTime * 1000.0f);
		}
		if (PerfLogElapsedSec >= PerfLogDurationSec)
		{
			bPerfLogActive = false;
			TArray<float> Sorted = PerfWarmFrameMs;
			Sorted.Sort();
			const int32 N = Sorted.Num();
			const float MedianMs = (N > 0) ? Sorted[N / 2] : 0.0f;
			const float P95Ms = (N > 0) ? Sorted[FMath::Clamp(static_cast<int32>(N * 0.95f), 0, N - 1)] : 0.0f;
			const float P99Ms = (N > 0) ? Sorted[FMath::Clamp(static_cast<int32>(N * 0.99f), 0, N - 1)] : 0.0f;
			int32 WarmHitches = 0;
			for (const float Ms : PerfWarmFrameMs)
			{
				if (Ms > 33.333f) { ++WarmHitches; }
			}
			FString Csv = FString::Printf(
				TEXT("# WarmFrames=%d MedianMs=%.3f P95Ms=%.3f P99Ms=%.3f WarmHitchesOver33ms=%d\nFrameIdx,DeltaMs\n"),
				N, MedianMs, P95Ms, P99Ms, WarmHitches);
			for (int32 i = 0; i < PerfWarmFrameMs.Num(); ++i)
			{
				Csv += FString::Printf(TEXT("%d,%.3f\n"), i, PerfWarmFrameMs[i]);
			}
			FFileHelper::SaveStringToFile(Csv, *(FPaths::ProjectSavedDir() / TEXT("VesperaPerfLog.csv")));
			FPlatformMisc::RequestExit(false);
		}
	}

	if (!ActiveCircuit && !bSearchedCircuitOnce)
	{
		ActiveCircuit = AVesperaCircuitSpline::FindInWorld(GetWorld());
		bSearchedCircuitOnce = true;
	}

	// Ensure Real-Time SkyAtmosphere + VolumetricCloud SkyLight captures cleanly once frame 1 LUT is ready
	if (!bDeferredSkyRecaptureDone && GetWorld())
	{
		bDeferredSkyRecaptureDone = true;
		for (TActorIterator<ASkyLight> It(GetWorld()); It; ++It)
		{
			if (USkyLightComponent* SL = It->GetLightComponent())
			{
				SL->SetRealTimeCapture(true);
				SL->MarkRenderStateDirty();
				SL->RecaptureSky();
			}
		}
	}

	if (LightsOutBannerTimer > 0.0f)
	{
		LightsOutBannerTimer = FMath::Max(0.0f, LightsOutBannerTimer - DeltaTime);
	}

	UpdateLiveFiaFlagPanels(DeltaTime);
	UpdateTelemetryPitRadio(DeltaTime);

	if (WearSaveDirtyTimer > 0.0f)
	{
		WearSaveDirtyTimer -= DeltaTime;
		if (WearSaveDirtyTimer <= 0.0f)
		{
			SaveTrackWearToDisk();
		}
	}

	if (RacePhase == EVesperaRacePhase::Countdown)
	{
		UpdateCountdown(DeltaTime);
	}
	else if (RacePhase == EVesperaRacePhase::Racing)
	{
		SessionElapsedSec += DeltaTime;
		UpdateAllRacerTiming(DeltaTime);
		SortStandingsAndGaps();
	}
	else if (RacePhase == EVesperaRacePhase::Finished && PostFinishSimTimerSec < 45.0f)
	{
		bool bAnyUnfinished = false;
		for (const FVesperaRacerTiming& E : Racers)
		{
			if (!E.bFinished)
			{
				bAnyUnfinished = true;
				break;
			}
		}
		if (bAnyUnfinished)
		{
			PostFinishSimTimerSec += DeltaTime;
			SessionElapsedSec += DeltaTime;
			UpdateAllRacerTiming(DeltaTime);
			SortStandingsAndGaps();
		}
	}
}

void AVesperaRaceGameState::UpdateCountdown(float DeltaTime)
{
	CountdownTimer += DeltaTime;
	if (!bWaitingForLightsOut)
	{
		const int32 DesiredLights = FMath::Clamp(FMath::FloorToInt(CountdownTimer / 0.85f), 0, 5);
		StartLightsLit = DesiredLights;
		if (StartLightsLit >= 5)
		{
			bWaitingForLightsOut = true;
			CountdownTimer = 0.0f;
		}
	}
	else if (CountdownTimer >= LightsOutHoldSec)
	{
		StartLightsLit = 0;
		bWaitingForLightsOut = false;
		LightsOutBannerTimer = 2.2f;
		RacePhase = EVesperaRacePhase::Racing;
		SessionElapsedSec = 0.0f;
		for (FVesperaRacerTiming& E : Racers)
		{
			E.CurrentLapTimeSec = 0.0f;
			E.CurrentSectorStartTimeSec = 0.0f;
			E.TotalRaceTimeSec = 0.0f;
		}
	}
}

void AVesperaRaceGameState::UpdateAllRacerTiming(float DeltaTime)
{
	if (!ActiveCircuit || !ActiveCircuit->IsCircuitLoaded())
	{
		return;
	}
	const float TrackLen = ActiveCircuit->TotalLengthM;

	for (FVesperaRacerTiming& E : Racers)
	{
		AVesperaRaceVehicle* Veh = E.Vehicle.Get();
		if (!IsValid(Veh) || E.bFinished)
		{
			continue;
		}

		E.CurrentLapTimeSec += DeltaTime;
		E.TotalRaceTimeSec += DeltaTime;

		const FVesperaTrackProjection Proj = ActiveCircuit->ProjectWorldLocation(Veh->GetActorLocation(), E.LastSplineHintIdx);
		if (!Proj.bValid)
		{
			continue;
		}

		const float PrevS = E.TrackDistanceM;
		const float CurrS = Proj.TrackDistanceM;
		E.PrevTrackDistanceM = PrevS;
		E.TrackDistanceM = CurrS;
		E.LastSplineHintIdx = Proj.SampleIndex;
		E.bOffTrackNow = Proj.bOffTrack;
		E.SmoothedSpeedMs = FMath::FInterpTo(E.SmoothedSpeedMs, FMath::Max(28.0f, Veh->GetForwardSpeedKmh() / 3.6f), DeltaTime, 3.5f);

		float DeltaS = CurrS - PrevS;
		if (DeltaS < -TrackLen * 0.5f)
		{
			DeltaS += TrackLen;
		}
		else if (DeltaS > TrackLen * 0.5f)
		{
			DeltaS -= TrackLen;
		}
		if (FMath::Abs(DeltaS) > 450.0f)
		{
			// Discontinuous mid-lap teleport / track cut invalidates the lap
			E.bCurrentLapValid = false;
		}
		else
		{
			E.ForwardProgressAccumM += DeltaS;
		}

		// FIA 4-wheels-off track limit check: invalidates lap for BestLap / leaderboard eligibility across ALL modes!
		if (Proj.bOffTrack && Veh->GetForwardSpeedKmh() > 35.0f)
		{
			E.bCurrentLapValid = false;
		}

		// Record distance-time bin for live +/- 0.000s delta bar
		const int32 Bin = FMath::Clamp(FMath::FloorToInt((CurrS / TrackLen) * DeltaBinCount), 0, DeltaBinCount - 1);
		if (E.CurrentLapDistTimeBins.IsValidIndex(Bin) && E.CurrentLapDistTimeBins[Bin] < 0.0f)
		{
			E.CurrentLapDistTimeBins[Bin] = E.CurrentLapTimeSec;
		}
		if (E.BestLapTimeSec > 1.0f && E.BestLapDistTimeBins.IsValidIndex(Bin) && E.BestLapDistTimeBins[Bin] >= 0.0f)
		{
			E.LiveDeltaSec = E.CurrentLapTimeSec - E.BestLapDistTimeBins[Bin];
		}

		// Detect forward Start/Finish crossing (PrevS near end -> CurrS near 0)
		const bool bCrossedStartFinishForward = (PrevS > TrackLen * 0.78f) && (CurrS < TrackLen * 0.22f);
		const bool bCrossedStartFinishReverse = (PrevS < TrackLen * 0.22f) && (CurrS > TrackLen * 0.78f);

		if (bCrossedStartFinishReverse)
		{
			// Driving backward across Start/Finish clears checkpoint mask and invalidates lap
			E.PassedSectorMask = 0;
			E.bCurrentLapValid = false;
		}
		else if (bCrossedStartFinishForward)
		{
			// Distinguish initial rolling start from grid slot (-18m..-78m behind line) vs a completed full lap!
			const bool bWasGridLaunch = (E.CompletedLaps == 0 && E.TotalProgressM < TrackLen * 0.35f && E.ForwardProgressAccumM < TrackLen * 0.50f);
			const bool bCompletedAllSectors = (E.PassedSectorMask == 0x07) && (E.ForwardProgressAccumM >= TrackLen * 0.88f);
			if (bWasGridLaunch)
			{
				// Clean flying lap clock reset as car crosses Start/Finish on Lap 1
				E.CurrentLap = 1;
				E.CurrentSector = 1;
				E.PassedSectorMask = 0x01;
				E.ForwardProgressAccumM = CurrS;
				E.CurrentLapTimeSec = 0.0f;
				E.CurrentSectorStartTimeSec = 0.0f;
				E.bCurrentLapValid = true;
				E.CurrentLapDistTimeBins.Init(-1.0f, DeltaBinCount);
				E.CurrentLapDistTimeBins[0] = 0.0f;
			}
			else if (bCompletedAllSectors && E.CurrentLapTimeSec > 25.0f) // Requires monotonic S1->S2->S3 + full forward distance!
			{
				// Record Sector 3 completion
				const float S3Time = E.CurrentLapTimeSec - E.CurrentSectorStartTimeSec;
				E.SectorTimesSec[2] = S3Time;
				if (E.bCurrentLapValid && S3Time > 3.0f)
				{
					if (E.BestSectorTimesSec[2] <= 0.0f || S3Time < E.BestSectorTimesSec[2]) E.BestSectorTimesSec[2] = S3Time;
					if (SessionBestSectorSec[2] <= 0.0f || S3Time < SessionBestSectorSec[2]) SessionBestSectorSec[2] = S3Time;
				}

				E.LastLapTimeSec = E.CurrentLapTimeSec;
				E.bLastCompletedLapValid = E.bCurrentLapValid;

				// Interpolate any single skipped high-speed delta bins ONLY if >= 75% of bins were genuinely sampled monotonically
				int32 ValidBinCount = 0;
				for (float V : E.CurrentLapDistTimeBins)
				{
					if (V >= 0.0f) ++ValidBinCount;
				}
				TArray<float> FilledBins = E.CurrentLapDistTimeBins;
				const bool bBinsCompleteEnough = (ValidBinCount >= 64);
				if (bBinsCompleteEnough)
				{
					if (FilledBins[0] < 0.0f) FilledBins[0] = 0.0f;
					if (FilledBins[DeltaBinCount - 1] < 0.0f) FilledBins[DeltaBinCount - 1] = E.LastLapTimeSec;
					for (int32 b = 1; b < DeltaBinCount; ++b)
					{
						if (FilledBins[b] < 0.0f)
						{
							int32 NextIdx = b + 1;
							while (NextIdx < DeltaBinCount && FilledBins[NextIdx] < 0.0f) ++NextIdx;
							const float LeftVal = FilledBins[b - 1];
							const float RightVal = (NextIdx < DeltaBinCount) ? FilledBins[NextIdx] : E.LastLapTimeSec;
							const float Alpha = 1.0f / static_cast<float>(FMath::Max(1, NextIdx - (b - 1)));
							FilledBins[b] = FMath::Lerp(LeftVal, RightVal, Alpha);
						}
					}
				}

				if (E.bCurrentLapValid)
				{
					if (E.BestLapTimeSec <= 0.0f || E.LastLapTimeSec < E.BestLapTimeSec)
					{
						E.BestLapTimeSec = E.LastLapTimeSec;
						if (bBinsCompleteEnough)
						{
							E.BestLapDistTimeBins = FilledBins;
							if (E.bIsPlayer)
							{
								SavePlayerBestLapToDisk(E);
							}
						}
					}
					if (SessionBestLapSec <= 0.0f || E.LastLapTimeSec < SessionBestLapSec)
					{
						SessionBestLapSec = E.LastLapTimeSec;
					}

					// Weekend Story Mode: Saturday Qualifying seeds Sunday Feature starting grid position (P1..P6)!
					if (E.bIsPlayer)
					{
						if (UVesperaGameInstance* GI = Cast<UVesperaGameInstance>(GetGameInstance()))
						{
							if (GI->bWeekendStoryMode && GI->CurrentWeekendDay == EVesperaWeekendDay::SaturdayQualifying)
							{
								const float WetFactor = bWetAtmosphereActive ? 1.12f : 1.0f;
								const float AiQualiBenchmarks[5] = {
									96.8f * WetFactor, 98.4f * WetFactor, 100.2f * WetFactor, 102.1f * WetFactor, 104.5f * WetFactor
								};
								if (GI->QualifyingBestLapSec <= 0.0f || E.LastLapTimeSec < GI->QualifyingBestLapSec)
								{
									GI->QualifyingBestLapSec = E.LastLapTimeSec;
									int32 EarnedSlot = 6;
									for (int32 q = 0; q < 5; ++q)
									{
										if (GI->QualifyingBestLapSec <= AiQualiBenchmarks[q])
										{
											EarnedSlot = q + 1;
											break;
										}
									}
									GI->QualifyingGridSlot = EarnedSlot;
									GI->SaveSettingsToDisk();
									TriggerPitRadio(TEXT("NADIA"), TEXT("QUALIFYING CLASSIFICATION"),
										FString::Printf(TEXT("Clean flying lap: %s — provisionally P%d on tomorrow's Sunday Feature grid!"),
											*FormatLapTime(GI->QualifyingBestLapSec), EarnedSlot), 6.0f);
								}
							}
						}
					}
				}

				E.CompletedLaps++;
				if (SessionMode == EVesperaSessionMode::QuickRace && E.CompletedLaps >= TotalRaceLaps)
				{
					E.bFinished = true;
					if (E.bIsPlayer && RacePhase != EVesperaRacePhase::Finished)
					{
						PostFinishSimTimerSec = 0.0f;
						RacePhase = EVesperaRacePhase::Finished;
					}
				}
				else
				{
					E.CurrentLap = E.CompletedLaps + 1;
					E.CurrentSector = 1;
					E.PassedSectorMask = 0x01;
					E.ForwardProgressAccumM = CurrS;
					E.CurrentLapTimeSec = 0.0f;
					E.CurrentSectorStartTimeSec = 0.0f;
					E.bCurrentLapValid = true;
					E.CurrentLapDistTimeBins.Init(-1.0f, DeltaBinCount);
					E.CurrentLapDistTimeBins[0] = 0.0f;
				}
			}
			else
			{
				// Crossed S/F forward after reversing or cutting sectors -> restart clean attempt from S1 without counting a lap!
				E.CurrentSector = 1;
				E.PassedSectorMask = 0x01;
				E.ForwardProgressAccumM = CurrS;
				E.CurrentLapTimeSec = 0.0f;
				E.CurrentSectorStartTimeSec = 0.0f;
				E.bCurrentLapValid = true;
				E.CurrentLapDistTimeBins.Init(-1.0f, DeltaBinCount);
				E.CurrentLapDistTimeBins[0] = 0.0f;
			}
		}
		else
		{
			// Strict monotonic Sector 1 -> Sector 2 -> Sector 3 checkpoint progression
			const int32 NewSector = ActiveCircuit->GetSectorForDistance(CurrS);
			if (NewSector == 1 && E.PassedSectorMask == 0)
			{
				E.PassedSectorMask = 0x01;
				E.CurrentSector = 1;
			}
			else if (NewSector == 2 && E.CurrentSector == 1 && (E.PassedSectorMask & 0x01) != 0)
			{
				const float S1Time = E.CurrentLapTimeSec - E.CurrentSectorStartTimeSec;
				E.SectorTimesSec[0] = S1Time;
				E.CurrentSectorStartTimeSec = E.CurrentLapTimeSec;
				E.CurrentSector = 2;
				E.PassedSectorMask |= 0x02;
				if (E.bCurrentLapValid && S1Time > 3.0f)
				{
					if (E.BestSectorTimesSec[0] <= 0.0f || S1Time < E.BestSectorTimesSec[0]) E.BestSectorTimesSec[0] = S1Time;
					if (SessionBestSectorSec[0] <= 0.0f || S1Time < SessionBestSectorSec[0]) SessionBestSectorSec[0] = S1Time;
				}
			}
			else if (NewSector == 3 && E.CurrentSector == 2 && (E.PassedSectorMask & 0x03) == 0x03)
			{
				const float S2Time = E.CurrentLapTimeSec - E.CurrentSectorStartTimeSec;
				E.SectorTimesSec[1] = S2Time;
				E.CurrentSectorStartTimeSec = E.CurrentLapTimeSec;
				E.CurrentSector = 3;
				E.PassedSectorMask |= 0x04;
				if (E.bCurrentLapValid && S2Time > 3.0f)
				{
					if (E.BestSectorTimesSec[1] <= 0.0f || S2Time < E.BestSectorTimesSec[1]) E.BestSectorTimesSec[1] = S2Time;
					if (SessionBestSectorSec[1] <= 0.0f || S2Time < SessionBestSectorSec[1]) SessionBestSectorSec[1] = S2Time;
				}
			}
		}

		// Continuous monotonic race progress metric (meters)
		const float EffectiveDist = (E.CompletedLaps == 0 && CurrS > TrackLen * 0.85f && E.TotalProgressM < TrackLen * 0.35f)
			? (CurrS - TrackLen)
			: CurrS;
		E.TotalProgressM = static_cast<float>(E.CompletedLaps) * TrackLen + EffectiveDist;
	}
}

void AVesperaRaceGameState::SortStandingsAndGaps()
{
	Racers.Sort([](const FVesperaRacerTiming& A, const FVesperaRacerTiming& B)
	{
		if (A.bFinished && B.bFinished)
		{
			return A.TotalRaceTimeSec < B.TotalRaceTimeSec;
		}
		if (A.bFinished != B.bFinished)
		{
			return A.bFinished;
		}
		return A.TotalProgressM > B.TotalProgressM;
	});

	if (Racers.Num() == 0)
	{
		return;
	}
	const float LeaderProg = Racers[0].TotalProgressM;
	for (int32 i = 0; i < Racers.Num(); ++i)
	{
		Racers[i].RacePosition = i + 1;
		if (i == 0)
		{
			Racers[i].GapToLeaderSec = 0.0f;
		}
		else if (Racers[0].bFinished && Racers[i].bFinished)
		{
			Racers[i].GapToLeaderSec = FMath::Max(0.0f, Racers[i].TotalRaceTimeSec - Racers[0].TotalRaceTimeSec);
		}
		else
		{
			const float DistGapM = FMath::Max(0.0f, LeaderProg - Racers[i].TotalProgressM);
			const float RefSpeedMs = FMath::Clamp(0.5f * (Racers[0].SmoothedSpeedMs + Racers[i].SmoothedSpeedMs), 38.0f, 82.0f);
			Racers[i].GapToLeaderSec = DistGapM / RefSpeedMs;
		}
	}
}

const FVesperaRacerTiming* AVesperaRaceGameState::FindTimingForVehicle(const AVesperaRaceVehicle* Vehicle) const
{
	for (const FVesperaRacerTiming& E : Racers)
	{
		if (E.Vehicle.Get() == Vehicle)
		{
			return &E;
		}
	}
	return nullptr;
}

const FVesperaRacerTiming* AVesperaRaceGameState::GetPlayerTiming() const
{
	for (const FVesperaRacerTiming& E : Racers)
	{
		if (E.bIsPlayer)
		{
			return &E;
		}
	}
	return nullptr;
}

void AVesperaRaceGameState::CycleTimeOfDay()
{
	if (ActiveTimeOfDay == EVesperaTimeOfDay::BroadcastDay) ActiveTimeOfDay = EVesperaTimeOfDay::GoldenSunset;
	else if (ActiveTimeOfDay == EVesperaTimeOfDay::GoldenSunset) ActiveTimeOfDay = EVesperaTimeOfDay::FloodlitNight;
	else ActiveTimeOfDay = EVesperaTimeOfDay::BroadcastDay;

	ApplyTimeOfDayPreset(ActiveTimeOfDay);
	if (UVesperaGameInstance* GI = Cast<UVesperaGameInstance>(GetGameInstance()))
	{
		GI->SelectedTimeOfDay = ActiveTimeOfDay;
	}
}

void AVesperaRaceGameState::ApplyTimeOfDayPreset(EVesperaTimeOfDay NewPreset)
{
	ActiveTimeOfDay = NewPreset;
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}

	const bool bNight = (NewPreset == EVesperaTimeOfDay::FloodlitNight);
	const bool bSunset = (NewPreset == EVesperaTimeOfDay::GoldenSunset);

	for (TActorIterator<ADirectionalLight> It(World); It; ++It)
	{
		if (UDirectionalLightComponent* DL = Cast<UDirectionalLightComponent>(It->GetLightComponent()))
		{
			// Principal graphics shadow quality: zero CSM shadow acne on pit walls & crisp wheel contact shadows
			DL->ShadowBias = 0.65f;
			DL->ShadowSlopeBias = 1.25f;
			DL->ShadowSharpen = 0.25f;
			DL->DynamicShadowCascades = 4;
			DL->CascadeDistributionExponent = 3.2f;
			DL->DynamicShadowDistanceMovableLight = 22000.0f;
			DL->ContactShadowLength = 0.03f;
			DL->bCastCloudShadows = true;
			DL->CloudShadowStrength = 0.65f;
			DL->bEnableLightShaftOcclusion = !bNight;
			DL->OcclusionMaskDarkness = 0.22f;
			DL->bEnableLightShaftBloom = !bNight;
			DL->BloomScale = bSunset ? 0.26f : 0.16f;
			DL->BloomThreshold = bSunset ? 1.8f : 2.2f;

			if (bNight)
			{
				It->SetActorRotation(FRotator(-24.0f, -62.0f, 0.0f));
				DL->SetIntensity(bWetAtmosphereActive ? 0.95f : 1.35f);
				DL->SetLightColor(FLinearColor(0.55f, 0.72f, 1.0f));
			}
			else if (bSunset)
			{
				It->SetActorRotation(FRotator(-8.5f, -24.0f, 0.0f));
				DL->SetIntensity(bWetAtmosphereActive ? 2.4f : 8.4f);
				DL->SetLightColor(bWetAtmosphereActive ? FLinearColor(0.62f, 0.68f, 0.78f) : FLinearColor(1.0f, 0.58f, 0.28f));
			}
			else
			{
				// Sculptural 17.5-deg Golden Late-Afternoon Alpine Sun (or moody overcast storm light in WET mode!)
				It->SetActorRotation(FRotator(-17.5f, -36.0f, 0.0f));
				DL->SetIntensity(bWetAtmosphereActive ? 2.6f : 11.2f);
				DL->SetLightColor(bWetAtmosphereActive ? FLinearColor(0.68f, 0.76f, 0.88f) : FLinearColor(1.0f, 0.91f, 0.78f));
			}
			DL->MarkRenderStateDirty();
		}
	}

	UpdateSkyDomeTimeOfDay(NewPreset);

	// Use UE5's native physically-normalized Real-Time SkyAtmosphere + VolumetricCloud SkyLight Capture!
	for (TActorIterator<ASkyLight> It(World); It; ++It)
	{
		if (USkyLightComponent* SL = It->GetLightComponent())
		{
			SL->SourceType = ESkyLightSourceType::SLS_CapturedScene;
			SL->SetCubemap(nullptr);
			SL->bLowerHemisphereIsBlack = true;
			SL->SetLowerHemisphereColor(bNight
				? FLinearColor(0.065f, 0.090f, 0.155f, 1.0f)
				: (bWetAtmosphereActive ? FLinearColor(0.14f, 0.16f, 0.20f, 1.0f)
					: (bSunset ? FLinearColor(0.28f, 0.17f, 0.10f, 1.0f) : FLinearColor(0.22f, 0.25f, 0.20f, 1.0f))));
			SL->SetIntensity(bNight ? 1.10f : (bWetAtmosphereActive ? 1.45f : (bSunset ? 1.18f : 1.30f)));
			SL->SetLightColor(bNight
				? FLinearColor(0.62f, 0.76f, 1.0f)
				: (bWetAtmosphereActive ? FLinearColor(0.74f, 0.82f, 0.94f)
					: (bSunset ? FLinearColor(1.0f, 0.86f, 0.72f) : FLinearColor(0.95f, 0.98f, 1.0f))));
			SL->SetRealTimeCapture(true);
			SL->MarkRenderStateDirty();
			SL->RecaptureSky();
		}
	}
	bDeferredSkyRecaptureDone = false;

	for (TActorIterator<AExponentialHeightFog> It(World); It; ++It)
	{
		if (UExponentialHeightFogComponent* Fog = It->GetComponent())
		{
			Fog->SetStartDistance(bWetAtmosphereActive ? 2800.0f : 11500.0f);
			Fog->SetFogDensity(bWetAtmosphereActive ? 0.0022f : (bNight ? 0.0016f : (bSunset ? 0.0012f : 0.00050f)));
			Fog->SetFogInscatteringColor(bWetAtmosphereActive
				? FLinearColor(0.28f, 0.34f, 0.42f)
				: (bNight ? FLinearColor(0.04f, 0.068f, 0.135f)
					: (bSunset ? FLinearColor(0.86f, 0.44f, 0.22f) : FLinearColor(0.52f, 0.68f, 0.90f))));
		}
	}

	EnsureNightFloodlights(bNight || bSunset || bWetAtmosphereActive);

	// Toggle high-output laser headlights on all active vehicles cleanly (Night, Sunset & Storm Rain!)
	for (TActorIterator<AVesperaRaceVehicle> It(World); It; ++It)
	{
		if (IsValid(*It))
		{
			It->SetHeadlightsEnabled(bNight || bSunset || bWetAtmosphereActive);
		}
	}
}

void AVesperaRaceGameState::SetWetWeatherAtmosphere(bool bInWet)
{
	if (bWetAtmosphereActive != bInWet)
	{
		bWetAtmosphereActive = bInWet;
		ApplyTimeOfDayPreset(ActiveTimeOfDay);
	}
}

void AVesperaRaceGameState::SetSessionWeather(bool bInWet)
{
	bWetAtmosphereActive = bInWet;
	ApplyTimeOfDayPreset(ActiveTimeOfDay);
	if (UWorld* World = GetWorld())
	{
		for (TActorIterator<AVesperaRaceVehicle> It(World); It; ++It)
		{
			if (IsValid(*It))
			{
				(*It)->SetWeatherFromDirector(bInWet);
			}
		}
	}
}

void AVesperaRaceGameState::EnsureNightFloodlights(bool bEnableLights)
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}

	if (bEnableLights && SpawnedFloodlights.Num() == 0 && ActiveCircuit && ActiveCircuit->FloodlightLocationsCm.Num() > 0)
	{
		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		for (const FVector& Loc : ActiveCircuit->FloodlightLocationsCm)
		{
			if (APointLight* PL = World->SpawnActor<APointLight>(Loc, FRotator::ZeroRotator, Params))
			{
				if (UPointLightComponent* Comp = PL->PointLightComponent)
				{
					Comp->SetMobility(EComponentMobility::Movable);
					Comp->SetIntensity(440000.0f);
					Comp->SetAttenuationRadius(15500.0f); // 155m crisp FIA Le Mans stadium throw!
					Comp->SetLightColor(FLinearColor(0.94f, 0.97f, 1.0f));
					Comp->SetCastShadows(false); // Zero shadow-map overhead -> keeps RTX 4050 locked 60+ FPS!
				}
				SpawnedFloodlights.Add(PL);
			}
		}
	}

	for (APointLight* PL : SpawnedFloodlights)
	{
		if (IsValid(PL) && PL->PointLightComponent)
		{
			PL->PointLightComponent->SetVisibility(bEnableLights);
		}
	}
}

void AVesperaRaceGameState::UpdateSkyDomeTimeOfDay(EVesperaTimeOfDay Preset)
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	if (!IsValid(SkyDomeMID))
	{
		for (TActorIterator<AStaticMeshActor> It(World); It; ++It)
		{
			AStaticMeshActor* SMA = *It;
			if (SMA && (SMA->ActorHasTag(TEXT("Vespera_SkyDome")) || SMA->GetName().Contains(TEXT("SkyDome"))))
			{
				if (UStaticMeshComponent* SMC = SMA->GetStaticMeshComponent())
				{
					SkyDomeMID = SMC->CreateAndSetMaterialInstanceDynamic(0);
					break;
				}
			}
		}
	}
	if (IsValid(SkyDomeMID))
	{
		const float ModeIdx = (Preset == EVesperaTimeOfDay::FloodlitNight) ? 2.0f : ((Preset == EVesperaTimeOfDay::GoldenSunset) ? 1.0f : 0.0f);
		SkyDomeMID->SetScalarParameterValue(TEXT("TimeOfDayIndex"), ModeIdx);
		SkyDomeMID->SetScalarParameterValue(TEXT("StormWetness"), bWetAtmosphereActive ? 1.0f : 0.0f);
	}
}

void AVesperaRaceGameState::SpawnInstancedCircuitForest()
{
	UWorld* World = GetWorld();
	if (!World || !World->GetMapName().Contains(TEXT("VesperaGP_Circuit")))
	{
		return;
	}
	if (EcosystemHISMs.Num() > 0)
	{
		return;
	}

	const FString ScatterPath = FPaths::ProjectContentDir() / TEXT("Data/Track/VesperaGP_PhotogrammetryScatter.json");
	FString JsonStr;
	if (!FFileHelper::LoadFileToString(JsonStr, *ScatterPath))
	{
		return;
	}
	TSharedPtr<FJsonObject> Root;
	TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(JsonStr);
	if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid())
	{
		return;
	}

	struct FPgLayerSpec
	{
		const TCHAR* Key;
		const TCHAR* MeshPath;
		int32 StartCullCm;
		int32 EndCullCm;
		bool bCastShadow;
	};

	// CRITICAL: AGameStateBase inherits from AInfo which sets bHidden=true!
	// Always host rendered Nanite HISM ecosystem components on a dedicated VISIBLE AActor with a registered RootComponent!
	FActorSpawnParameters HostParams;
	HostParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	EcosystemHostActor = World->SpawnActor<AActor>(AActor::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, HostParams);
	if (!EcosystemHostActor)
	{
		return;
	}
	EcosystemHostActor->SetActorHiddenInGame(false);
	USceneComponent* HostRoot = NewObject<USceneComponent>(EcosystemHostActor, TEXT("EcosystemRoot"));
	HostRoot->SetMobility(EComponentMobility::Static);
	EcosystemHostActor->SetRootComponent(HostRoot);
	HostRoot->RegisterComponent();

	const FPgLayerSpec EcosystemLayers[] = {
		{ TEXT("fir_trees"),       TEXT("/Game/Photogrammetry/SM_PG_FirTree.SM_PG_FirTree"),             175000, 260000, true  },
		{ TEXT("pine_trees"),      TEXT("/Game/Photogrammetry/SM_PG_PineTree.SM_PG_PineTree"),           175000, 260000, true  },
		{ TEXT("broadleaf_trees"), TEXT("/Game/Photogrammetry/SM_PG_BroadleafTree.SM_PG_BroadleafTree"), 155000, 230000, true  },
		{ TEXT("shrubs"),          TEXT("/Game/Photogrammetry/SM_PG_Shrub.SM_PG_Shrub"),                  36000,  58000, true  },
		{ TEXT("ferns"),           TEXT("/Game/Photogrammetry/SM_PG_Fern.SM_PG_Fern"),                    18000,  30000, false },
		{ TEXT("grass_a"),         TEXT("/Game/Photogrammetry/SM_PG_GrassA.SM_PG_GrassA"),                18000,  28000, false },
		{ TEXT("grass_b"),         TEXT("/Game/Photogrammetry/SM_PG_GrassB.SM_PG_GrassB"),                18000,  28000, false },
		{ TEXT("boulders"),        TEXT("/Game/Photogrammetry/SM_PG_Boulder.SM_PG_Boulder"),              85000, 150000, true  },
		{ TEXT("rock_moss"),       TEXT("/Game/Photogrammetry/SM_PG_RockMoss.SM_PG_RockMoss"),            35000,  55000, true  },
		{ TEXT("cliffs"),          TEXT("/Game/Photogrammetry/SM_PG_Cliff.SM_PG_Cliff"),                 195000, 300000, true  },
		{ TEXT("tyre_stacks"),     TEXT("/Game/Photogrammetry/SM_PG_TyreStack.SM_PG_TyreStack"),          55000,  85000, true  },
	};

	int32 TotalSpawnedInstances = 0;
	for (const FPgLayerSpec& Spec : EcosystemLayers)
	{
		const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
		if (!Root->TryGetArrayField(Spec.Key, Arr) || !Arr || Arr->Num() == 0)
		{
			continue;
		}
		UStaticMesh* Mesh = Cast<UStaticMesh>(StaticLoadObject(UStaticMesh::StaticClass(), nullptr, Spec.MeshPath));
		if (!Mesh)
		{
			UE_LOG(LogTemp, Warning, TEXT("[VESPERA][ECOSYSTEM] Missing StaticMesh: %s"), Spec.MeshPath);
			continue;
		}

		UHierarchicalInstancedStaticMeshComponent* HISM = NewObject<UHierarchicalInstancedStaticMeshComponent>(EcosystemHostActor);
		if (!HISM)
		{
			continue;
		}
		HISM->SetMobility(EComponentMobility::Static);
		HISM->SetupAttachment(HostRoot);
		HISM->SetStaticMesh(Mesh);

		// Force synchronous shader completion & explicit slot binding on every Nanite+ISM photogrammetry material
		// so Frame 0 NEVER falls back to DefaultMaterial grey while shaders finish loading from DDC!
		const TArray<FStaticMaterial>& StaticMats = Mesh->GetStaticMaterials();
		for (int32 m = 0; m < StaticMats.Num(); ++m)
		{
			if (UMaterialInterface* MI = StaticMats[m].MaterialInterface)
			{
				MI->EnsureIsComplete();
				HISM->SetMaterial(m, MI);
				const FMaterial* MatRes = MI->GetMaterialResource(ERHIFeatureLevel::SM6);
				const int32 HasShaderMap = (MatRes && MatRes->GetGameThreadShaderMap() != nullptr) ? 1 : 0;
				const int32 IsDef = (MI->GetMaterial() && MI->GetMaterial()->IsDefaultMaterial()) ? 1 : 0;
				UE_LOG(LogTemp, Display, TEXT("[VESPERA][PG_MAT] %s[%d]=%s HasShaderMap=%d IsDefault=%d"),
					Spec.Key, m, *MI->GetName(), HasShaderMap, IsDef);
			}
		}

		HISM->SetHiddenInGame(false);
		HISM->SetVisibility(true);
		HISM->bDisableCollision = true;
		HISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		HISM->SetCastShadow(Spec.bCastShadow);
		HISM->bCastFarShadow = false;
		HISM->SetCullDistances(Spec.StartCullCm, Spec.EndCullCm);
		HISM->RegisterComponent();

		TArray<FTransform> Transforms;
		Transforms.Reserve(Arr->Num());
		for (const TSharedPtr<FJsonValue>& Val : *Arr)
		{
			const TArray<TSharedPtr<FJsonValue>>& Entry = Val->AsArray();
			if (Entry.Num() >= 5)
			{
				const FVector Loc(Entry[0]->AsNumber(), Entry[1]->AsNumber(), Entry[2]->AsNumber());
				const FRotator Rot(0.0f, static_cast<float>(Entry[3]->AsNumber()), 0.0f);
				const float S = static_cast<float>(Entry[4]->AsNumber());
				Transforms.Add(FTransform(Rot, Loc, FVector(S, S, S)));
			}
		}
		HISM->AddInstances(Transforms, false, true);
		HISM->BuildTreeIfOutdated(true, true);
		HISM->MarkRenderStateDirty();
		EcosystemHISMs.Add(HISM);
		TotalSpawnedInstances += Transforms.Num();
		UE_LOG(LogTemp, Display, TEXT("[VESPERA][ECOSYSTEM] Spawned visible Nanite HISM '%s': %d instances"), Spec.Key, Transforms.Num());
	}
	UE_LOG(LogTemp, Display, TEXT("[VESPERA][ECOSYSTEM] TOTAL VISIBLE PHOTOGRAMMETRY INSTANCES = %d across %d layers!"), TotalSpawnedInstances, EcosystemHISMs.Num());
}

void AVesperaRaceGameState::SavePlayerBestLapToDisk(const FVesperaRacerTiming& PlayerEntry) const
{
	if (PlayerEntry.BestLapTimeSec <= 25.0f || PlayerEntry.BestLapDistTimeBins.Num() != DeltaBinCount)
	{
		return;
	}
	for (float V : PlayerEntry.BestLapDistTimeBins)
	{
		if (!FMath::IsFinite(V) || V < 0.0f)
		{
			return;
		}
	}

	TSharedRef<FJsonObject> Root = MakeShared<FJsonObject>();
	Root->SetNumberField(TEXT("SchemaVersion"), 2);
	Root->SetStringField(TEXT("TrackId"), TEXT("VesperaGP_Circuit_v1"));
	Root->SetNumberField(TEXT("CarSlotId"), PlayerEntry.CarSlotId);
	Root->SetBoolField(TEXT("bWetWeather"), bWetAtmosphereActive);
	Root->SetNumberField(TEXT("BestLapTimeSec"), PlayerEntry.BestLapTimeSec);
	TArray<TSharedPtr<FJsonValue>> Bins;
	Bins.Reserve(PlayerEntry.BestLapDistTimeBins.Num());
	for (float V : PlayerEntry.BestLapDistTimeBins)
	{
		Bins.Add(MakeShared<FJsonValueNumber>(V));
	}
	Root->SetArrayField(TEXT("DeltaBins"), Bins);

	FString OutJson;
	TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&OutJson);
	if (FJsonSerializer::Serialize(Root, Writer))
	{
		const FString Path = FPaths::ProjectSavedDir() / FString::Printf(TEXT("VesperaRecords/BestLap_Slot%d.json"), PlayerEntry.CarSlotId);
		const FString TmpPath = Path + TEXT(".tmp");
		if (FFileHelper::SaveStringToFile(OutJson, *TmpPath))
		{
			IFileManager::Get().Move(*Path, *TmpPath, true, true);
		}
	}
}

void AVesperaRaceGameState::LoadPlayerBestLapFromDisk(FVesperaRacerTiming& PlayerEntry) const
{
	const FString RecordsDir = FPaths::ProjectSavedDir() / TEXT("VesperaRecords");
	const FString Path = RecordsDir / FString::Printf(TEXT("BestLap_Slot%d.json"), PlayerEntry.CarSlotId);
	FString InJson;
	if (!FFileHelper::LoadFileToString(InJson, *Path))
	{
		return;
	}

	auto ArchiveInvalidBestLap = [&]()
	{
		const FString ArchiveDir = RecordsDir / TEXT("LegacyUnverified");
		IFileManager::Get().MakeDirectory(*ArchiveDir, true);
		const FString Stamp = FDateTime::UtcNow().ToString(TEXT("%Y%m%d_%H%M%S"));
		const FString ArchivePath = ArchiveDir / FString::Printf(TEXT("BestLap_Slot%d_legacy_%s.json"), PlayerEntry.CarSlotId, *Stamp);
		IFileManager::Get().Move(*ArchivePath, *Path, true, true);
	};

	TSharedPtr<FJsonObject> Root;
	TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(InJson);
	if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid())
	{
		ArchiveInvalidBestLap();
		return;
	}

	int32 SchemaVersion = 0;
	FString TrackId;
	double BestLap = 0.0;
	const TArray<TSharedPtr<FJsonValue>>* Bins = nullptr;
	if (!Root->TryGetNumberField(TEXT("SchemaVersion"), SchemaVersion) || SchemaVersion != 2 ||
		!Root->TryGetStringField(TEXT("TrackId"), TrackId) || TrackId != TEXT("VesperaGP_Circuit_v1") ||
		!Root->TryGetNumberField(TEXT("BestLapTimeSec"), BestLap) || !FMath::IsFinite(BestLap) || BestLap <= 25.0 || BestLap > 600.0 ||
		!Root->TryGetArrayField(TEXT("DeltaBins"), Bins) || !Bins || Bins->Num() != DeltaBinCount)
	{
		ArchiveInvalidBestLap();
		return;
	}

	TArray<float> ParsedBins;
	ParsedBins.SetNum(DeltaBinCount);
	for (int32 i = 0; i < DeltaBinCount; ++i)
	{
		const double RawV = (*Bins)[i].IsValid() ? (*Bins)[i]->AsNumber() : -1.0;
		if (!FMath::IsFinite(RawV) || RawV < 0.0 || RawV > BestLap + 5.0)
		{
			ArchiveInvalidBestLap();
			return;
		}
		ParsedBins[i] = static_cast<float>(RawV);
	}

	PlayerEntry.BestLapTimeSec = static_cast<float>(BestLap);
	PlayerEntry.BestLapDistTimeBins = MoveTemp(ParsedBins);
}

FString AVesperaRaceGameState::FormatLapTime(float TimeSec)
{
	if (TimeSec <= 0.001f)
	{
		return TEXT("--:--.---");
	}
	const int32 TotalMs = FMath::RoundToInt(TimeSec * 1000.0f);
	const int32 Mins = TotalMs / 60000;
	const int32 Secs = (TotalMs % 60000) / 1000;
	const int32 Ms = TotalMs % 1000;
	return FString::Printf(TEXT("%02d:%02d.%03d"), Mins, Secs, Ms);
}

void AVesperaRaceGameState::UpdateLiveFiaFlagPanels(float DeltaTime)
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	if (!IsValid(FlagPanelsMID) && !bSearchedFlagPanelsOnce)
	{
		bSearchedFlagPanelsOnce = true;
		for (TActorIterator<AStaticMeshActor> It(World); It; ++It)
		{
			AStaticMeshActor* SMA = *It;
			if (SMA && (SMA->ActorHasTag(TEXT("Vespera_FIAFlags")) || SMA->GetName().Contains(TEXT("FlagPanels"))))
			{
				if (UStaticMeshComponent* SMC = SMA->GetStaticMeshComponent())
				{
					if (SMC->GetNumMaterials() > 1)
					{
						FlagPanelsMID = SMC->CreateAndSetMaterialInstanceDynamic(1);
						break;
					}
				}
			}
		}
	}

	// Determine live FIA Track Flag State from real vehicle physics!
	EVesperaFlagState DesiredFlag = EVesperaFlagState::Green;
	if (RacePhase == EVesperaRacePhase::Countdown)
	{
		DesiredFlag = EVesperaFlagState::Red;
	}
	else if (RacePhase == EVesperaRacePhase::Racing)
	{
		bool bAnyHazard = false;
		for (const FVesperaRacerTiming& E : Racers)
		{
			if (E.bOffTrackNow)
			{
				bAnyHazard = true;
				break;
			}
			if (AVesperaRaceVehicle* V = E.Vehicle.Get())
			{
				if (SessionElapsedSec > 8.0f && V->GetForwardSpeedKmh() < 15.0f)
				{
					bAnyHazard = true;
					break;
				}
			}
		}
		if (bAnyHazard)
		{
			DesiredFlag = EVesperaFlagState::Yellow;
		}
	}
	ActiveFlagState = DesiredFlag;

	if (IsValid(FlagPanelsMID))
	{
		FlagPulsePhase += DeltaTime * 3.2f * TWO_PI;
		const float Flash01 = (FMath::Sin(FlagPulsePhase) > 0.0f) ? 1.0f : 0.25f;
		FLinearColor Col(0.05f, 0.96f, 0.24f, 1.0f);
		float IntVal = 9.0f;
		if (ActiveFlagState == EVesperaFlagState::Yellow)
		{
			Col = FLinearColor(1.0f, 0.72f, 0.02f, 1.0f);
			IntVal = 14.0f * Flash01;
		}
		else if (ActiveFlagState == EVesperaFlagState::Red)
		{
			Col = FLinearColor(1.0f, 0.04f, 0.02f, 1.0f);
			IntVal = 13.0f;
		}
		else if (ActiveFlagState == EVesperaFlagState::Blue)
		{
			Col = FLinearColor(0.04f, 0.42f, 1.0f, 1.0f);
			IntVal = 13.0f * Flash01;
		}
		FlagPanelsMID->SetVectorParameterValue(TEXT("FlagColor"), Col);
		FlagPanelsMID->SetScalarParameterValue(TEXT("FlagIntensity"), IntVal);
	}
}

void AVesperaRaceGameState::SpawnDecalForWearMark(const FVesperaTrackWearMark& Mark)
{
	UWorld* World = GetWorld();
	if (!World || !EcosystemHostActor)
	{
		return;
	}
	if (!WearSkidMat)
	{
		WearSkidMat = Cast<UMaterialInterface>(StaticLoadObject(UMaterialInterface::StaticClass(), nullptr, TEXT("/Game/Materials/M_VesperaSkidmark.M_VesperaSkidmark")));
	}
	if (!WearScrapeMat)
	{
		WearScrapeMat = Cast<UMaterialInterface>(StaticLoadObject(UMaterialInterface::StaticClass(), nullptr, TEXT("/Game/Materials/M_Vespera_BarrierScrape.M_Vespera_BarrierScrape")));
	}
	if (!WearGravelMat)
	{
		WearGravelMat = Cast<UMaterialInterface>(StaticLoadObject(UMaterialInterface::StaticClass(), nullptr, TEXT("/Game/Materials/M_Vespera_GravelSpill.M_Vespera_GravelSpill")));
	}

	UMaterialInterface* ChosenMat = (Mark.MarkType == 2) ? WearGravelMat.Get() : ((Mark.MarkType == 1) ? WearScrapeMat.Get() : WearSkidMat.Get());
	if (!ChosenMat)
	{
		return;
	}

	UDecalComponent* Decal = NewObject<UDecalComponent>(EcosystemHostActor);
	if (!Decal)
	{
		return;
	}
	Decal->RegisterComponentWithWorld(World);
	Decal->SetDecalMaterial(ChosenMat);
	if (Mark.MarkType == 2)
	{
		// Dragged gravel spill patch on asphalt (~2.4m x 1.8m)
		Decal->DecalSize = FVector(16.0f, 110.0f * Mark.Scale, 145.0f * Mark.Scale);
		Decal->SetWorldRotation(FRotator(-90.0f, Mark.YawDeg, 0.0f));
	}
	else if (Mark.MarkType == 1)
	{
		// Barrier paint/rubber scrape
		Decal->DecalSize = FVector(30.0f, 55.0f * Mark.Scale, 140.0f * Mark.Scale);
		Decal->SetWorldRotation(FRotator(0.0f, Mark.YawDeg, 0.0f));
	}
	else
	{
		// Permanent heavy brake lockup skidmark
		Decal->DecalSize = FVector(12.0f, 22.0f * Mark.Scale, 46.0f * Mark.Scale);
		Decal->SetWorldRotation(FRotator(-90.0f, Mark.YawDeg, 0.0f));
	}
	Decal->SetWorldLocation(Mark.LocationCm + FVector(0.0f, 0.0f, 2.0f));
	Decal->SetVisibility(true);
	PersistentWearDecals.Add(Decal);
}

void AVesperaRaceGameState::RecordPersistentWearMark(int32 MarkType, const FVector& WorldLocCm, float YawDeg, float Scale)
{
	// Cap total persistent scars cleanly at 160 so GPU decal budget stays ultra-fast!
	const float MinDistSq = (MarkType == 2) ? (220.0f * 220.0f) : (75.0f * 75.0f);
	for (const FVesperaTrackWearMark& Existing : PersistentWearMarks)
	{
		if (Existing.MarkType == MarkType && FVector::DistSquared(Existing.LocationCm, WorldLocCm) < MinDistSq)
		{
			return;
		}
	}
	if (PersistentWearMarks.Num() >= 160)
	{
		PersistentWearMarks.RemoveAt(0);
		if (PersistentWearDecals.Num() > 0)
		{
			if (IsValid(PersistentWearDecals[0]))
			{
				PersistentWearDecals[0]->DestroyComponent();
			}
			PersistentWearDecals.RemoveAt(0);
		}
	}
	FVesperaTrackWearMark Mark;
	Mark.MarkType = MarkType;
	Mark.LocationCm = WorldLocCm;
	Mark.YawDeg = YawDeg;
	Mark.Scale = Scale;
	PersistentWearMarks.Add(Mark);
	SpawnDecalForWearMark(Mark);
	WearSaveDirtyTimer = 2.5f;
}

float AVesperaRaceGameState::GetGravelSpillGripMultiplierAt(const FVector& WorldLocCm) const
{
	for (const FVesperaTrackWearMark& M : PersistentWearMarks)
	{
		if (M.MarkType == 2)
		{
			const float Rad = 155.0f * M.Scale;
			if (FVector::DistSquaredXY(M.LocationCm, WorldLocCm) < Rad * Rad)
			{
				return 0.78f; // Real physical -22% grip loss over dragged gravel stones on asphalt!
			}
		}
	}
	return 1.0f;
}

void AVesperaRaceGameState::SaveTrackWearToDisk() const
{
	TSharedRef<FJsonObject> Root = MakeShared<FJsonObject>();
	TArray<TSharedPtr<FJsonValue>> Arr;
	Arr.Reserve(PersistentWearMarks.Num());
	for (const FVesperaTrackWearMark& M : PersistentWearMarks)
	{
		TSharedRef<FJsonObject> Obj = MakeShared<FJsonObject>();
		Obj->SetNumberField(TEXT("t"), M.MarkType);
		Obj->SetNumberField(TEXT("x"), M.LocationCm.X);
		Obj->SetNumberField(TEXT("y"), M.LocationCm.Y);
		Obj->SetNumberField(TEXT("z"), M.LocationCm.Z);
		Obj->SetNumberField(TEXT("yaw"), M.YawDeg);
		Obj->SetNumberField(TEXT("s"), M.Scale);
		Arr.Add(MakeShared<FJsonValueObject>(Obj));
	}
	Root->SetArrayField(TEXT("marks"), Arr);
	FString OutJson;
	TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&OutJson);
	if (FJsonSerializer::Serialize(Root, Writer))
	{
		const FString Path = FPaths::ProjectSavedDir() / TEXT("VesperaRecords/VesperaTrackWear.json");
		FFileHelper::SaveStringToFile(OutJson, *Path);
	}
}

void AVesperaRaceGameState::LoadAndSpawnTrackWearFromDisk()
{
	const FString Path = FPaths::ProjectSavedDir() / TEXT("VesperaRecords/VesperaTrackWear.json");
	FString InJson;
	if (!FFileHelper::LoadFileToString(InJson, *Path))
	{
		return;
	}
	TSharedPtr<FJsonObject> Root;
	TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(InJson);
	if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid())
	{
		return;
	}
	const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
	if (!Root->TryGetArrayField(TEXT("marks"), Arr) || !Arr)
	{
		return;
	}
	PersistentWearMarks.Empty();
	const int32 MaxMarksToLoad = FMath::Min(Arr->Num(), 160);
	for (int32 i = Arr->Num() - MaxMarksToLoad; i < Arr->Num(); ++i)
	{
		const TSharedPtr<FJsonValue>& V = (*Arr)[i];
		const TSharedPtr<FJsonObject>* Obj = nullptr;
		if (V.IsValid() && V->TryGetObject(Obj) && Obj && (*Obj).IsValid())
		{
			const double RawX = (*Obj)->GetNumberField(TEXT("x"));
			const double RawY = (*Obj)->GetNumberField(TEXT("y"));
			const double RawZ = (*Obj)->GetNumberField(TEXT("z"));
			const double RawYaw = (*Obj)->GetNumberField(TEXT("yaw"));
			const double RawScale = (*Obj)->GetNumberField(TEXT("s"));
			if (!FMath::IsFinite(RawX) || !FMath::IsFinite(RawY) || !FMath::IsFinite(RawZ) || !FMath::IsFinite(RawYaw) || !FMath::IsFinite(RawScale))
			{
				continue;
			}
			FVesperaTrackWearMark M;
			M.MarkType = FMath::Clamp(static_cast<int32>((*Obj)->GetNumberField(TEXT("t"))), 0, 2);
			M.LocationCm = FVector(
				FMath::Clamp(static_cast<float>(RawX), -250000.0f, 250000.0f),
				FMath::Clamp(static_cast<float>(RawY), -250000.0f, 250000.0f),
				FMath::Clamp(static_cast<float>(RawZ), -25000.0f, 50000.0f));
			M.YawDeg = FMath::Fmod(static_cast<float>(RawYaw), 360.0f);
			M.Scale = FMath::Clamp(static_cast<float>(RawScale), 0.5f, 2.5f);
			PersistentWearMarks.Add(M);
			SpawnDecalForWearMark(M);
		}
	}
}

void AVesperaRaceGameState::TriggerPitRadio(const FString& Speaker, const FString& RoleTag, const FString& Message, float DurationSec)
{
	ActiveRadio.SpeakerName = Speaker;
	ActiveRadio.RoleTag = RoleTag;
	ActiveRadio.Message = Message;
	ActiveRadio.TimeRemainingSec = FMath::Max(2.5f, DurationSec);
	if (Speaker.Equals(TEXT("HEINRICH"), ESearchCase::IgnoreCase))
	{
		ActiveRadio.AccentColor = FLinearColor(0.22f, 0.72f, 0.98f, 1.0f);
	}
	else if (Speaker.Equals(TEXT("NADIA"), ESearchCase::IgnoreCase))
	{
		ActiveRadio.AccentColor = FLinearColor(0.95f, 0.72f, 0.16f, 1.0f);
	}
	else
	{
		ActiveRadio.AccentColor = FLinearColor(0.90f, 0.20f, 0.22f, 1.0f);
	}
}

void AVesperaRaceGameState::UpdateTelemetryPitRadio(float DeltaTime)
{
	if (ActiveRadio.TimeRemainingSec > 0.0f)
	{
		ActiveRadio.TimeRemainingSec = FMath::Max(0.0f, ActiveRadio.TimeRemainingSec - DeltaTime);
	}
	RadioCooldownSec = FMath::Max(0.0f, RadioCooldownSec - DeltaTime);

	// Grounded Weekend Story Briefing ("The Last 72 Hours of Vespera" — zero sci-fi, zero fake rewards!)
	if (!bSentSessionBriefingRadio && RacePhase == EVesperaRacePhase::Racing && SessionElapsedSec > 1.2f)
	{
		bSentSessionBriefingRadio = true;
		if (UVesperaGameInstance* GI = Cast<UVesperaGameInstance>(GetGameInstance()))
		{
			if (GI->bWeekendStoryMode)
			{
				if (GI->CurrentWeekendDay == EVesperaWeekendDay::FridayShakedown)
				{
					TriggerPitRadio(TEXT("HEINRICH"), TEXT("CHIEF ENGINEER"),
						TEXT("Friday damp shakedown. Foreclosure court meets Monday morning — keep the chassis straight and find baseline grip."), 7.0f);
				}
				else if (GI->CurrentWeekendDay == EVesperaWeekendDay::SaturdayQualifying)
				{
					TriggerPitRadio(TEXT("NADIA"), TEXT("RACE STRATEGIST"),
						TEXT("Saturday Qualifying. Track is dry and rubbered in — two clean laps put us on the front row for tomorrow's Feature."), 7.0f);
				}
				else
				{
					TriggerPitRadio(TEXT("NADIA"), TEXT("RACE STRATEGIST"),
						TEXT("Sunday Feature. Creditors are in the paddock — bring this chassis home on the podium and Vespera stays open."), 7.0f);
				}
				RadioCooldownSec = 10.0f;
			}
		}
	}

	if (RacePhase != EVesperaRacePhase::Racing || RadioCooldownSec > 0.0f)
	{
		return;
	}

	const FVesperaRacerTiming* PT = GetPlayerTiming();
	AVesperaRaceVehicle* PlayerCar = PT ? PT->Vehicle.Get() : nullptr;
	if (!IsValid(PlayerCar))
	{
		return;
	}

	// Telemetry-reactive real motorsport engineering callouts!
	float MaxTireT = 80.0f;
	for (float T : PlayerCar->CurrentTelemetry.TireTempC) MaxTireT = FMath::Max(MaxTireT, T);
	float MaxBrakeT = 120.0f;
	for (float B : PlayerCar->CurrentTelemetry.BrakeRotorTempC) MaxBrakeT = FMath::Max(MaxBrakeT, B);

	if (!bWarnedHotTires && MaxTireT > 109.0f)
	{
		bWarnedHotTires = true;
		RadioCooldownSec = 18.0f;
		TriggerPitRadio(TEXT("HEINRICH"), TEXT("CHIEF ENGINEER"),
			FString::Printf(TEXT("Front surface peaked at %.0f C — open the wheel 4 degrees mid-corner to cool the carcass."), MaxTireT), 6.0f);
	}
	else if (!bWarnedHotBrakes && MaxBrakeT > 745.0f)
	{
		bWarnedHotBrakes = true;
		RadioCooldownSec = 18.0f;
		TriggerPitRadio(TEXT("HEINRICH"), TEXT("CHIEF ENGINEER"),
			FString::Printf(TEXT("Carbon rotors hitting %.0f C — shift brake bias 1%% rearward ([ key) before Turn 8."), MaxBrakeT), 6.0f);
	}
	else if (!bWarnedLowWear && PlayerCar->CurrentTelemetry.TireWearRemaining01 < 0.44f)
	{
		bWarnedLowWear = true;
		RadioCooldownSec = 20.0f;
		TriggerPitRadio(TEXT("MARCO"), TEXT("LEAD MECHANIC"),
			TEXT("Front-right tread down under 44% — expect mild right pull under heavy threshold braking. Box this lap if needed."), 6.5f);
	}
}

void AVesperaRaceGameState::SetFactoryGarageEquipmentVisible(bool bLaserOn, bool bDynoOn)
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	for (TActorIterator<AStaticMeshActor> It(World); It; ++It)
	{
		AStaticMeshActor* SMA = *It;
		if (!SMA) continue;
		const bool bIsPad   = SMA->ActorHasTag(TEXT("Vespera_FactoryPad")) || SMA->GetName().Contains(TEXT("FactorySetupPad"));
		const bool bIsLaser = SMA->ActorHasTag(TEXT("Vespera_LaserRig"))   || SMA->GetName().Contains(TEXT("FactoryLaserRig"));
		const bool bIsDyno  = SMA->ActorHasTag(TEXT("Vespera_AxleDyno"))   || SMA->GetName().Contains(TEXT("FactoryAxleDyno"));
		if (bIsLaser) SMA->SetActorHiddenInGame(!bLaserOn);
		if (bIsDyno)  SMA->SetActorHiddenInGame(!bDynoOn);
		if (bIsPad || bIsLaser || bIsDyno)
		{
			if (UStaticMeshComponent* SMC = SMA->GetStaticMeshComponent())
			{
				for (int32 m = 0; m < SMC->GetNumMaterials(); ++m)
				{
					if (UMaterialInterface* Mat = SMC->GetMaterial(m))
					{
						Mat->EnsureIsComplete();
					}
				}
			}
		}
	}
}

bool AVesperaRaceGameState::LoadLatestRustCoachCallouts(TArray<FString>& OutCallouts)
{
	OutCallouts.Empty();
	const FString Path = FPaths::ProjectSavedDir() / TEXT("VesperaRecords/LatestCoachReport.json");
	FString InJson;
	if (!FFileHelper::LoadFileToString(InJson, *Path))
	{
		return false;
	}
	TSharedPtr<FJsonObject> Root;
	TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(InJson);
	if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid())
	{
		return false;
	}
	const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
	if (!Root->TryGetArrayField(TEXT("callouts"), Arr) || !Arr)
	{
		return false;
	}
	for (const TSharedPtr<FJsonValue>& V : *Arr)
	{
		const TSharedPtr<FJsonObject>* Obj = nullptr;
		if (V->TryGetObject(Obj) && Obj && (*Obj).IsValid())
		{
			const FString Adv = (*Obj)->GetStringField(TEXT("advice"));
			const double Gain = (*Obj)->GetNumberField(TEXT("est_gain_sec"));
			if (!Adv.IsEmpty())
			{
				OutCallouts.Add(Gain > 0.01 ? FString::Printf(TEXT("[-%.2fs] %s"), Gain, *Adv) : Adv);
			}
		}
	}
	return OutCallouts.Num() > 0;
}

FString AVesperaRaceGameState::GetGroundedWeekendOutcomeSummary(int32 FinalPos) const
{
	if (FinalPos <= 3)
	{
		return TEXT("OUTCOME: PODIUM SECURED — COURT FORECLOSURE STAYED. VESPERA ENGINEERING KEEPS ITS FACTORY DOORS OPEN.");
	}
	if (FinalPos <= 4)
	{
		return TEXT("OUTCOME: PRIVATEER CONSORTIUM SIGNED — STUTTGART BACKERS RE-CHARTER THE TEAM FOR NEXT SEASON.");
	}
	return TEXT("OUTCOME: LONG NIGHT IN BAY 01 — MARCO & HEINRICH STRIP THE CHASSIS FOR ONE FINAL INDEPENDENT ENTRY.");
}
