#include "VesperaGameMode.h"
#include "VesperaRaceVehicle.h"
#include "VesperaBroadcastHUD.h"
#include "VesperaRaceGameState.h"
#include "VesperaGameInstance.h"
#include "VesperaCircuitSpline.h"
#include "VesperaAIController.h"
#include "GameFramework/PlayerController.h"
#include "Engine/World.h"
#include "Engine/Engine.h"
#include "UnrealClient.h"
#include "TimerManager.h"
#include "Containers/Ticker.h"
#include "HAL/PlatformMisc.h"
#include "Misc/Paths.h"

AVesperaGameMode::AVesperaGameMode()
{
	DefaultPawnClass = AVesperaRaceVehicle::StaticClass();
	HUDClass = AVesperaBroadcastHUD::StaticClass();
	GameStateClass = AVesperaRaceGameState::StaticClass();
}

TSubclassOf<AVesperaRaceVehicle> AVesperaGameMode::GetVehicleClassForSlot(int32 CarSlot) const
{
	if (CarSlot == 2) return AVesperaApexF1Vehicle::StaticClass();
	if (CarSlot == 3) return AVesperaPorscheGT3RSVehicle::StaticClass();
	return AVesperaRaceVehicle::StaticClass();
}

UClass* AVesperaGameMode::GetDefaultPawnClassForController_Implementation(AController* InController)
{
	if (UVesperaGameInstance* GI = Cast<UVesperaGameInstance>(GetGameInstance()))
	{
		return GetVehicleClassForSlot(GI->SelectedCarSlot);
	}
	return DefaultPawnClass;
}

void AVesperaGameMode::StartPlay()
{
	Super::StartPlay();
	SetupCircuitSession();
}

void AVesperaGameMode::SetupCircuitSession()
{
	UWorld* World = GetWorld();
	UVesperaGameInstance* GI = Cast<UVesperaGameInstance>(GetGameInstance());
	AVesperaRaceGameState* RGS = GetGameState<AVesperaRaceGameState>();
	if (!World || !RGS)
	{
		return;
	}

	AVesperaCircuitSpline* Circuit = AVesperaCircuitSpline::FindInWorld(World);
	if (!Circuit && World->GetMapName().Contains(TEXT("VesperaGP_Circuit")))
	{
		FActorSpawnParameters SplineSpawn;
		SplineSpawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		Circuit = World->SpawnActor<AVesperaCircuitSpline>(AVesperaCircuitSpline::StaticClass(), FTransform::Identity, SplineSpawn);
	}
	if (Circuit && !Circuit->IsCircuitLoaded())
	{
		Circuit->LoadCircuitFromJson();
	}
	RGS->ActiveCircuit = Circuit;

	const EVesperaSessionMode Mode = GI ? GI->SelectedSessionMode : EVesperaSessionMode::FreePractice;
	const bool bWetCli = FParse::Param(FCommandLine::Get(), TEXT("Wet"));
	const bool bNightCli = FParse::Param(FCommandLine::Get(), TEXT("Night"));
	const bool bWet = bWetCli || (GI ? GI->bSelectedWetWeather : false);
	const bool bNoMenuCli = FParse::Param(FCommandLine::Get(), TEXT("NoMenu"));
	const bool bGarageCli = FParse::Param(FCommandLine::Get(), TEXT("Garage"));
	const bool bLaunchGarage = bGarageCli || (GI ? GI->bLaunchIntoFactoryGarage : false);
	if (GI)
	{
		GI->bLaunchIntoFactoryGarage = false;
	}
	const bool bMainMenu = (!bNoMenuCli && !bLaunchGarage) && (GI ? GI->bShowMainMenuOnLoad : false);
	const int32 RaceLaps = GI ? GI->SelectedRaceLaps : 3;
	const bool bOnCircuit = (Circuit != nullptr && Circuit->IsCircuitLoaded());

	RGS->SessionMode = Mode;
	RGS->TotalRaceLaps = RaceLaps;

	APlayerController* PC = World->GetFirstPlayerController();
	AVesperaRaceVehicle* PlayerCar = PC ? Cast<AVesperaRaceVehicle>(PC->GetPawn()) : nullptr;

	// Determine FIA Grid Slot (Sunday Feature uses earned Saturday Qualifying slot P1..P6; standard QuickRace uses P6!)
	int32 PlayerGridSlot = 0;
	if (Mode == EVesperaSessionMode::QuickRace && !bMainMenu)
	{
		if (GI && GI->bWeekendStoryMode && GI->CurrentWeekendDay == EVesperaWeekendDay::SundayFeature)
		{
			PlayerGridSlot = FMath::Clamp(GI->QualifyingGridSlot - 1, 0, 5);
		}
		else
		{
			PlayerGridSlot = 5;
		}
	}

	// Place Player Car cleanly on the FIA Grid when on the GP Circuit and wire active circuit reference!
	if (PlayerCar)
	{
		PlayerCar->SetActiveCircuit(Circuit);
		PlayerCar->SetGridLiveryIndex(0);
		PlayerCar->SetInitialWeatherAndCamera(bWet, false);
		if (bOnCircuit)
		{
			FTransform SpawnTf = Circuit->GetGridSlotTransform(PlayerGridSlot);
#if !UE_BUILD_SHIPPING
			float OverrideSpawnM = -1.0f;
			if (FParse::Value(FCommandLine::Get(), TEXT("SpawnAtM="), OverrideSpawnM) && OverrideSpawnM >= 0.0f)
			{
				const FVesperaTrackSample S = Circuit->SampleAtDistanceM(OverrideSpawnM);
				const FRotator Rot = S.Forward.Rotation();
				SpawnTf = FTransform(Rot, S.LocationCm + FVector(0.0f, 0.0f, 38.0f), FVector::OneVector);
			}
#endif
			PlayerCar->TeleportToTrackTransform(SpawnTf);
		}
		RGS->RegisterVehicle(PlayerCar, TEXT("YOU"), true);
	}

#if !UE_BUILD_SHIPPING
	if (FParse::Param(FCommandLine::Get(), TEXT("AutoShot")))
	{
		float AutoShotDelaySec = 4.5f;
		FParse::Value(FCommandLine::Get(), TEXT("AutoShotDelay="), AutoShotDelaySec);
		AutoShotDelaySec = FMath::Clamp(AutoShotDelaySec, 1.0f, 30.0f);

		FString RequestedMenu;
		FParse::Value(FCommandLine::Get(), TEXT("AutoShotMenu="), RequestedMenu);

		// Use FTSTicker::GetCoreTicker() so pause screens (SetGamePaused=true) STILL capture and exit cleanly!
		TWeakObjectPtr<UWorld> WeakWorld(World);
		struct FAutoShotState { float Elapsed = 0.0f; bool bOpenedMenu = false; bool bShot = false; };
		TSharedRef<FAutoShotState> State = MakeShared<FAutoShotState>();
		FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([WeakWorld, RequestedMenu, AutoShotDelaySec, State](float DeltaTime) -> bool
		{
			State->Elapsed += DeltaTime;
			if (!State->bOpenedMenu && !RequestedMenu.IsEmpty() && State->Elapsed >= FMath::Max(0.8f, AutoShotDelaySec - 2.0f))
			{
				State->bOpenedMenu = true;
				if (UWorld* W = WeakWorld.Get())
				{
					if (APlayerController* LocalPC = W->GetFirstPlayerController())
					{
						if (AVesperaBroadcastHUD* VHud = Cast<AVesperaBroadcastHUD>(LocalPC->GetHUD()))
						{
							if (RequestedMenu.Equals(TEXT("MainMenu"), ESearchCase::IgnoreCase)) VHud->ShowMenuScreen(EVesperaMenuScreen::MainMenu);
							else if (RequestedMenu.Equals(TEXT("Settings"), ESearchCase::IgnoreCase)) VHud->ShowMenuScreen(EVesperaMenuScreen::Settings);
							else if (RequestedMenu.Equals(TEXT("Credits"), ESearchCase::IgnoreCase)) VHud->ShowMenuScreen(EVesperaMenuScreen::Credits);
							else if (RequestedMenu.Equals(TEXT("PauseMenu"), ESearchCase::IgnoreCase)) VHud->ShowMenuScreen(EVesperaMenuScreen::PauseMenu);
							else if (RequestedMenu.Equals(TEXT("FactorySetupDyno"), ESearchCase::IgnoreCase))
							{
								if (AVesperaRaceVehicle* V = Cast<AVesperaRaceVehicle>(LocalPC->GetPawn())) { V->EnterFactoryGarage(false); }
								else { VHud->ShowMenuScreen(EVesperaMenuScreen::FactorySetupDyno); }
							}
							else if (RequestedMenu.Equals(TEXT("RaceFinished"), ESearchCase::IgnoreCase)) VHud->ShowMenuScreen(EVesperaMenuScreen::RaceFinished);
						}
					}
				}
			}
			if (!State->bShot && State->Elapsed >= AutoShotDelaySec)
			{
				State->bShot = true;
				const FString ShotPath = FPaths::ProjectSavedDir() / TEXT("Screenshots/WindowsEditor/AutoShot.png");
				FScreenshotRequest::RequestScreenshot(ShotPath, true, false);
			}
			if (State->Elapsed >= AutoShotDelaySec + 1.8f)
			{
				FPlatformMisc::RequestExit(false);
				return false;
			}
			return true;
		}));
	}
#endif

	const EVesperaTimeOfDay DesiredTod = bNightCli
		? EVesperaTimeOfDay::FloodlitNight
		: (GI ? GI->SelectedTimeOfDay : EVesperaTimeOfDay::BroadcastDay);

	// Launch directly inside Pit Bay 0 Interactive 3D Factory Setup Pad & Axle-Hub Dynamometer!
	if (bOnCircuit && bLaunchGarage && PlayerCar)
	{
		RGS->SetPhaseImmediate(EVesperaRacePhase::FactoryGarage);
		PlayerCar->EnterFactoryGarage(bGarageCli);
		RGS->ApplyTimeOfDayPreset(DesiredTod);
		RGS->SetSessionWeather(bWet);
		return;
	}

	// Open Main Menu overlay on initial launch (pauses cars on pit straight with live orbiting showcase camera!)
	if (bMainMenu)
	{
		RGS->SetPhaseImmediate(EVesperaRacePhase::MainMenuOrbit);
		RGS->ApplyTimeOfDayPreset(DesiredTod);
		RGS->SetSessionWeather(bWet);
		if (PC)
		{
			if (AVesperaBroadcastHUD* VHud = Cast<AVesperaBroadcastHUD>(PC->GetHUD()))
			{
				VHud->ShowMenuScreen(EVesperaMenuScreen::MainMenu);
			}
		}
		return;
	}

	// In Quick Race on GP Circuit: spawn 5 real physics-driven AI opponents in the remaining 5 FIA Grid Slots!
	if (bOnCircuit && Mode == EVesperaSessionMode::QuickRace)
	{
		struct FAiGridSpec
		{
			const TCHAR* Name;
			int32 CarSlot;
			float Skill;
			float Lane;
		};
		const int32 PlayerSlot = GI ? GI->SelectedCarSlot : 1;
		const bool bIsF1Race = (PlayerSlot == 2);
		const FAiGridSpec AiField[5] = {
			{ TEXT("K. SCHMIDT"),  bIsF1Race ? 2 : 1, 0.96f, -1.2f },
			{ TEXT("L. WEBER"),    bIsF1Race ? 2 : 3, 0.94f,  1.2f },
			{ TEXT("M. VOGEL"),    bIsF1Race ? 2 : 1, 0.92f, -0.6f },
			{ TEXT("A. RICHTER"),  bIsF1Race ? 2 : 3, 0.90f,  0.8f },
			{ TEXT("T. BERGER"),   bIsF1Race ? 2 : 1, 0.88f,  0.0f }
		};

		TArray<int32, TInlineAllocator<5>> AvailableSlots;
		for (int32 s = 0; s < 6; ++s)
		{
			if (s != PlayerGridSlot)
			{
				AvailableSlots.Add(s);
			}
		}

		for (int32 i = 0; i < 5; ++i)
		{
			const int32 GridSlotIdx = AvailableSlots.IsValidIndex(i) ? AvailableSlots[i] : i;
			const FTransform GridTf = Circuit->GetGridSlotTransform(GridSlotIdx);
			TSubclassOf<AVesperaRaceVehicle> AiClass = GetVehicleClassForSlot(AiField[i].CarSlot);
			AVesperaRaceVehicle* AiCar = World->SpawnActorDeferred<AVesperaRaceVehicle>(
				AiClass, GridTf, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn);
			if (AiCar)
			{
				AiCar->SetAIControlled(true);
				AiCar->SetActiveCircuit(Circuit);
				AiCar->SetGridLiveryIndex(i + 1);
				AiCar->SetInitialWeatherAndCamera(bWet, false);
				AiCar->FinishSpawning(GridTf);

				FActorSpawnParameters CtrlParams;
				CtrlParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
				if (AVesperaAIController* AiCtrl = World->SpawnActor<AVesperaAIController>(AVesperaAIController::StaticClass(), GridTf, CtrlParams))
				{
					AiCtrl->SkillFactor = AiField[i].Skill;
					AiCtrl->PreferredLaneOffsetM = AiField[i].Lane;
					AiCtrl->Possess(AiCar);
				}
				RGS->RegisterVehicle(AiCar, AiField[i].Name, false);
			}
		}

		// Launch authentic 5-Red-Light FIA Standing Start!
		RGS->BeginRaceCountdown(RaceLaps);
	}
	else
	{
		RGS->SetPhaseImmediate(EVesperaRacePhase::Racing);
	}

	// Authoritative Frame-1 Lighting + Weather Synchronization across Sky, Tarmac & all 6 Vehicles!
	RGS->ApplyTimeOfDayPreset(DesiredTod);
	RGS->SetSessionWeather(bWet);
}
