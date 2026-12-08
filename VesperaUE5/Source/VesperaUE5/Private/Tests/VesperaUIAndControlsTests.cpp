#if WITH_DEV_AUTOMATION_TESTS

#include "CoreMinimal.h"
#include "Misc/AutomationTest.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Widgets/Input/SButton.h"
#include "VesperaGameInstance.h"
#include "VesperaBroadcastHUD.h"
#include "VesperaSlateMenu.h"
#include "VesperaRaceGameState.h"
#include "VesperaRaceVehicle.h"
#include "VesperaCircuitSpline.h"

namespace VesperaUITestUtils
{
	struct FScopedWorld
	{
		UWorld* World = nullptr;
		explicit FScopedWorld(const FName Name)
		{
			World = UWorld::CreateWorld(EWorldType::Game, false, Name, nullptr, true);
			if (World)
			{
				FWorldContext& Ctx = GEngine->CreateNewWorldContext(EWorldType::Game);
				Ctx.SetCurrentWorld(World);
				World->InitializeActorsForPlay(FURL());
				World->BeginPlay();
			}
		}
		~FScopedWorld()
		{
			if (World)
			{
				if (GEngine) { GEngine->DestroyWorldContext(World); }
				World->DestroyWorld(false);
			}
		}
	};
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FVesperaUIAndControlsTest,
	"VesperaUE5.UI.AllMenusButtonsAndFunctions",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FVesperaUIAndControlsTest::RunTest(const FString& Parameters)
{
	// 1. Verify GameInstance restored gameplay defaults (Full 3-car roster, BMW default, High Lumen, Manual PDK, Full HUD)
	{
		UVesperaGameInstance* GI = NewObject<UVesperaGameInstance>();
		TestEqual(TEXT("Default SelectedCarSlot = 1 (BMW M4 GT3)"), GI->SelectedCarSlot, 1);
		TestEqual(TEXT("Default GraphicsQualityPreset = 2 (HIGH LUMEN)"), GI->GraphicsQualityPreset, 2);
		TestEqual(TEXT("Default ResolutionScalePct = 100"), GI->ResolutionScalePct, 100);
		TestTrue(TEXT("Default bEnableDevLabRoster = true (all 3 cars unlocked)"), GI->bEnableDevLabRoster);
		TestFalse(TEXT("Default bAutoGearbox = false (manual shifting)"), GI->bAutoGearbox);
		TestFalse(TEXT("Default bCompactRaceHud = false (full telemetry HUD)"), GI->bCompactRaceHud);
	}

	// 2. Verify all 6 Slate menu screens construct cleanly without null widgets or crashes + HUD screen state machine
	VesperaUITestUtils::FScopedWorld ScopedWorld(TEXT("VesperaUITestWorld"));
	UWorld* World = ScopedWorld.World;
	if (!TestNotNull(TEXT("UI test world created"), World)) { return false; }

	FActorSpawnParameters SP;
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AVesperaRaceGameState* RGS = World->SpawnActor<AVesperaRaceGameState>(AVesperaRaceGameState::StaticClass(), FTransform::Identity, SP);
	World->SetGameState(RGS);
	AVesperaBroadcastHUD* Hud = World->SpawnActor<AVesperaBroadcastHUD>(AVesperaBroadcastHUD::StaticClass(), FTransform::Identity, SP);
	AVesperaRaceVehicle* Bmw = World->SpawnActor<AVesperaRaceVehicle>(AVesperaRaceVehicle::StaticClass(), FTransform(FVector(0, 0, 100)), SP);
	AVesperaApexF1Vehicle* F1 = World->SpawnActor<AVesperaApexF1Vehicle>(AVesperaApexF1Vehicle::StaticClass(), FTransform(FVector(500, 0, 100)), SP);
	AVesperaPorscheGT3RSVehicle* Porsche = World->SpawnActor<AVesperaPorscheGT3RSVehicle>(AVesperaPorscheGT3RSVehicle::StaticClass(), FTransform(FVector(1000, 0, 100)), SP);

	if (!TestNotNull(TEXT("RGS spawned"), RGS) ||
		!TestNotNull(TEXT("HUD spawned"), Hud) ||
		!TestNotNull(TEXT("BMW spawned"), Bmw) ||
		!TestNotNull(TEXT("F1 spawned"), F1) ||
		!TestNotNull(TEXT("Porsche spawned"), Porsche))
	{
		return false;
	}

	// Verify all 3 roster classes carry distinct slots & valid specs
	TestEqual(TEXT("BMW RosterSlotId = 1"), Bmw->GetRosterSlotId(), 1);
	TestEqual(TEXT("F1 RosterSlotId = 2"), F1->GetRosterSlotId(), 2);
	TestEqual(TEXT("Porsche RosterSlotId = 3"), Porsche->GetRosterSlotId(), 3);

	// Verify Slate widget builds all 6 screens cleanly AND game-ui-ux focus-on-open is never null!
	TSharedRef<SVesperaMenuOverlay> Overlay = SNew(SVesperaMenuOverlay)
		.OwnerHUD(Hud)
		.InitialScreen(EVesperaMenuScreen::MainMenu);
	const EVesperaMenuScreen AllScreens[6] = {
		EVesperaMenuScreen::MainMenu,
		EVesperaMenuScreen::Settings,
		EVesperaMenuScreen::PauseMenu,
		EVesperaMenuScreen::RaceFinished,
		EVesperaMenuScreen::FactorySetupDyno,
		EVesperaMenuScreen::Credits
	};
	for (EVesperaMenuScreen Screen : AllScreens)
	{
		Overlay->SetActiveScreen(Screen);
		TestEqual(TEXT("Slate screen switched cleanly"), Overlay->GetActiveScreen(), Screen);
		TestTrue(TEXT("game-ui-ux: Screen has non-null DefaultFocusButton on open"), Overlay->GetDefaultFocusButton().IsValid());
		TestTrue(TEXT("game-ui-ux: Screen has focusable buttons registered"), Overlay->GetFocusableButtonCount() > 0);
	}

	// Verify game-ui-ux D-Pad focus cycling & Screen-Stack Back navigation
	Overlay->SetActiveScreen(EVesperaMenuScreen::PauseMenu);
	const int32 InitialFocusIdx = Overlay->GetFocusedButtonIndex();
	Overlay->MoveGamepadFocus(+1);
	TestEqual(TEXT("game-ui-ux: MoveGamepadFocus(+1) advances focus index"),
		Overlay->GetFocusedButtonIndex(), (InitialFocusIdx + 1) % Overlay->GetFocusableButtonCount());
	Overlay->MoveGamepadFocus(-1);
	TestEqual(TEXT("game-ui-ux: MoveGamepadFocus(-1) returns focus index"),
		Overlay->GetFocusedButtonIndex(), InitialFocusIdx);

	Overlay->SetActiveScreen(EVesperaMenuScreen::Credits);
	TestTrue(TEXT("game-ui-ux: NavigateBackStack pops Credits -> MainMenu"), Overlay->NavigateBackStack());
	TestEqual(TEXT("game-ui-ux: ActiveScreen is MainMenu after popping Credits"), Overlay->GetActiveScreen(), EVesperaMenuScreen::MainMenu);

	// Verify game-ui-ux Reference 1920x1080 Aspect-Ratio Scaling across 720p, 1080p, 2560x1080 Ultrawide, and 4K
	TestTrue(TEXT("game-ui-ux: 1280x720 scales down to 0.667"),
		FMath::IsNearlyEqual(SVesperaMenuOverlay::ComputeReferenceUiScale(FVector2D(1280.0f, 720.0f)), 720.0f / 1080.0f, 0.01f));
	TestTrue(TEXT("game-ui-ux: 1920x1080 reference scale is 1.0"),
		FMath::IsNearlyEqual(SVesperaMenuOverlay::ComputeReferenceUiScale(FVector2D(1920.0f, 1080.0f)), 1.0f, 0.01f));
	TestTrue(TEXT("game-ui-ux: 2560x1080 ultrawide preserves 1.0 vertical fit without clipping"),
		FMath::IsNearlyEqual(SVesperaMenuOverlay::ComputeReferenceUiScale(FVector2D(2560.0f, 1080.0f)), 1.0f, 0.01f));
	TestTrue(TEXT("game-ui-ux: 3840x2160 4K scales cleanly to 2.0"),
		FMath::IsNearlyEqual(SVesperaMenuOverlay::ComputeReferenceUiScale(FVector2D(3840.0f, 2160.0f)), 2.0f, 0.01f));

	// Verify HUD Hide / Pause toggle / Settings-back / Weather / TOD / Factory Setup functions
	TestFalse(TEXT("HUD initially visible"), Hud->IsHudHidden());
	Hud->ToggleHideHud();
	TestTrue(TEXT("HUD hidden after ToggleHideHud"), Hud->IsHudHidden());
	Hud->ToggleHideHud();
	TestFalse(TEXT("HUD restored after second ToggleHideHud"), Hud->IsHudHidden());

	RGS->SetSessionWeather(true);
	TestTrue(TEXT("SetSessionWeather(true) enables wet atmosphere"), RGS->bWetAtmosphereActive);
	RGS->SetSessionWeather(false);
	TestFalse(TEXT("SetSessionWeather(false) restores dry atmosphere"), RGS->bWetAtmosphereActive);

	RGS->ApplyTimeOfDayPreset(EVesperaTimeOfDay::BroadcastDay);
	RGS->CycleTimeOfDay();
	TestEqual(TEXT("CycleTimeOfDay BroadcastDay -> GoldenSunset"), RGS->ActiveTimeOfDay, EVesperaTimeOfDay::GoldenSunset);
	RGS->CycleTimeOfDay();
	TestEqual(TEXT("CycleTimeOfDay GoldenSunset -> FloodlitNight"), RGS->ActiveTimeOfDay, EVesperaTimeOfDay::FloodlitNight);
	RGS->CycleTimeOfDay();
	TestEqual(TEXT("CycleTimeOfDay FloodlitNight -> BroadcastDay"), RGS->ActiveTimeOfDay, EVesperaTimeOfDay::BroadcastDay);

	// Verify Factory Garage Setup sliders, lasers, dyno pods, and dyno pull trigger cleanly
	Bmw->FactorySetup.RideHeightOffsetMm = -15.0f;
	Bmw->FactorySetup.RearWingAngleDeg = 12.0f;
	Bmw->ApplyFactorySetupLive();
	TestEqual(TEXT("RideHeight clamped & applied"), Bmw->FactorySetup.RideHeightOffsetMm, -15.0f);
	TestEqual(TEXT("RearWingAngle applied"), Bmw->FactorySetup.RearWingAngleDeg, 12.0f);
	Bmw->ToggleLaserStands();
	Bmw->ToggleAxleDynoPods();
	Bmw->StartAxleDynoPull();
	TestTrue(TEXT("StartAxleDynoPull auto-couples pods & runs pull"), Bmw->bDynoPullRunning && Bmw->bAxleDynoPodsActive);
	Bmw->bDynoPullRunning = false;

	// Verify game-feel: Trauma^2 Camera Shake, Real-Time Decay to Zero Rest, Overlapping Hit-Stop (30ms apart), and FOV Rest
	if (!Bmw->HasActorBegunPlay()) { Bmw->DispatchBeginPlay(); }
	Bmw->AddCameraTrauma(0.50f);
	TestTrue(TEXT("game-feel: AddCameraTrauma(0.50) sets trauma to 0.50"), FMath::IsNearlyEqual(Bmw->GetCameraTrauma(), 0.50f, 0.01f));
	Bmw->AddCameraTrauma(0.75f);
	TestTrue(TEXT("game-feel: AddCameraTrauma clamps accumulated trauma at 1.0"), FMath::IsNearlyEqual(Bmw->GetCameraTrauma(), 1.0f, 0.01f));

	// Overlapping Hit-Stop Check (game-feel Workflow #7: fire twice 30ms apart; first timer must NOT restore early; time scale = 1.0 after longer stop)
	Bmw->TriggerCollisionHitStop(0.06f, 0.10f);
	const int32 FirstHitId = Bmw->GetActiveHitStopId();
	Bmw->StepHitStopRealTime(0.03f); // 30 ms real time later
	TestTrue(TEXT("game-feel: Hit-stop still active after 30ms"), Bmw->IsHitStopActive());
	Bmw->TriggerCollisionHitStop(0.09f, 0.08f); // Second overlapping hit!
	const int32 SecondHitId = Bmw->GetActiveHitStopId();
	TestTrue(TEXT("game-feel: Second overlapping hit increments ActiveHitStopId"), SecondHitId > FirstHitId);
	Bmw->StepHitStopRealTime(0.04f); // 40ms into second hit (70ms total > first hit's 60ms duration!)
	TestTrue(TEXT("game-feel: First hit timer did NOT cancel second overlapping hit-stop at 70ms"), Bmw->IsHitStopActive());
	Bmw->StepHitStopRealTime(0.06f); // Past second hit's 90ms duration
	TestFalse(TEXT("game-feel: Hit-stop cleanly finished after second duration"), Bmw->IsHitStopActive());
	TestTrue(TEXT("game-feel: GlobalTimeDilation restored to 1.0 after overlapping hit-stop"),
		FMath::IsNearlyEqual(UGameplayStatics::GetGlobalTimeDilation(World), 1.0f, 0.001f));

	// Trauma must decay to exact 0.0 within 1 / decay seconds (~0.8s) and snap camera shake offset & roll to exact 0 rest
	for (int32 Step = 0; Step < 20; ++Step)
	{
		Bmw->Tick(0.05f);
	}
	TestTrue(TEXT("game-feel: Trauma reaches 0.0 within 1/decay seconds"), FMath::IsNearlyZero(Bmw->GetCameraTrauma(), 0.001f));
	TestTrue(TEXT("game-feel: Trauma camera offset snaps back to exact zero rest"), Bmw->GetCurrentTraumaCameraOffset().IsNearlyZero());
	TestTrue(TEXT("game-feel: Trauma camera roll snaps back to exact zero rest"), FMath::IsNearlyZero(Bmw->GetCurrentTraumaCameraRollDeg(), 0.001f));
	TestTrue(TEXT("game-feel: Dynamic FOV settles to exact 68.0 deg rest at zero speed"), FMath::IsNearlyEqual(Bmw->GetCurrentDynamicFov(), 68.0f, 0.1f));

	// Verify unreal-enhanced-input: DefaultDrivingMappingContext and all IA_* actions are initialized with valid key mappings
	Bmw->EnsureEnhancedInputActionsInitialized();
	TestNotNull(TEXT("unreal-enhanced-input: DefaultDrivingMappingContext created"), Bmw->DefaultDrivingMappingContext.Get());
	TestNotNull(TEXT("unreal-enhanced-input: IA_Throttle created"), Bmw->IA_Throttle.Get());
	TestNotNull(TEXT("unreal-enhanced-input: IA_Brake created"), Bmw->IA_Brake.Get());
	TestNotNull(TEXT("unreal-enhanced-input: IA_Steer created"), Bmw->IA_Steer.Get());
	TestNotNull(TEXT("unreal-enhanced-input: IA_ShiftUp created"), Bmw->IA_ShiftUp.Get());
	TestNotNull(TEXT("unreal-enhanced-input: IA_PauseMenu created"), Bmw->IA_PauseMenu.Get());

	// Verify unreal-niagara: One-shot backfire & collision impact triggers increment counters cleanly without crashing when asset is null or valid
	const int32 PrevImpactCount = Bmw->GetNiagaraImpactTriggerCount();
	Bmw->TriggerNiagaraOneShotImpact(Bmw->CollisionSparkNiagaraSystem, Bmw->GetActorLocation(), Bmw->GetActorRotation(), 0.85f);
	TestEqual(TEXT("unreal-niagara: TriggerNiagaraOneShotImpact increments impact trigger counter"),
		Bmw->GetNiagaraImpactTriggerCount(), PrevImpactCount + 1);

	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
