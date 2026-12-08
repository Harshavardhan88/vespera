#if WITH_DEV_AUTOMATION_TESTS

#include "CoreMinimal.h"
#include "Misc/AutomationTest.h"
#include "Misc/ScopeExit.h"
#include "Scalability.h"
#include "HAL/IConsoleManager.h"
#include "VesperaGameInstance.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FVesperaM0ScalabilityPresetsTest,
	"VesperaUE5.M0.ScalabilityPresetsAndVRAMCap",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FVesperaM0ScalabilityPresetsTest::RunTest(const FString& Parameters)
{
	const Scalability::FQualityLevels SavedLevels = Scalability::GetQualityLevels();
	IConsoleVariable* PoolCVar = IConsoleManager::Get().FindConsoleVariable(TEXT("r.Streaming.PoolSize"));
	IConsoleVariable* ScreenPctCVar = IConsoleManager::Get().FindConsoleVariable(TEXT("r.ScreenPercentage"));
	const int32 SavedPool = PoolCVar ? PoolCVar->GetInt() : 1600;
	const float SavedScreenPct = ScreenPctCVar ? ScreenPctCVar->GetFloat() : 100.0f;

	ON_SCOPE_EXIT
	{
		Scalability::SetQualityLevels(SavedLevels, true);
		if (PoolCVar)
		{
			PoolCVar->Set(SavedPool, ECVF_SetByScalability);
		}
		if (ScreenPctCVar)
		{
			ScreenPctCVar->Set(SavedScreenPct, ECVF_SetByScalability);
		}
	};

	UVesperaGameInstance* GI = NewObject<UVesperaGameInstance>();
	if (!TestNotNull(TEXT("Transient UVesperaGameInstance created"), GI))
	{
		return false;
	}

	// Simulate UE5 constructor Epic state (sg.* = 3, 3200 MB pool) prior to cold-boot override
	Scalability::FQualityLevels SimulatedConstructorEpic;
	SimulatedConstructorEpic.SetFromSingleQualityLevel(3);
	Scalability::SetQualityLevels(SimulatedConstructorEpic, true);
	if (PoolCVar)
	{
		PoolCVar->Set(3200, ECVF_SetByConstructor);
	}

	// 1. LOW (Preset 0): GI=0, Reflections=0, PoolSize <= 1400 MB
	GI->GraphicsQualityPreset = 0;
	GI->ResolutionScalePct = 75;
	GI->ApplyUserSettings();
	{
		const Scalability::FQualityLevels Q0 = Scalability::GetQualityLevels();
		TestEqual(TEXT("LOW sets GlobalIlluminationQuality = 0"), Q0.GlobalIlluminationQuality, 0);
		TestEqual(TEXT("LOW sets ReflectionQuality = 0"), Q0.ReflectionQuality, 0);
		TestEqual(TEXT("LOW sets ShadowQuality = 0"), Q0.ShadowQuality, 0);
		if (PoolCVar)
		{
			TestTrue(TEXT("LOW caps r.Streaming.PoolSize <= 1400 MB"), PoolCVar->GetInt() <= 1400 && PoolCVar->GetInt() >= 1000);
		}
	}

	// 2. MEDIUM 60FPS (Preset 1): GI=1, SSR=1, PoolSize == 1800 MB
	GI->GraphicsQualityPreset = 1;
	GI->ResolutionScalePct = 100;
	GI->ApplyUserSettings();
	{
		const Scalability::FQualityLevels Q1 = Scalability::GetQualityLevels();
		TestEqual(TEXT("MEDIUM sets GlobalIlluminationQuality = 1 (SkyLight+SSAO)"), Q1.GlobalIlluminationQuality, 1);
		TestEqual(TEXT("MEDIUM sets ReflectionQuality = 1 (SSR)"), Q1.ReflectionQuality, 1);
		TestEqual(TEXT("MEDIUM sets ShadowQuality = 1"), Q1.ShadowQuality, 1);
		if (PoolCVar)
		{
			TestEqual(TEXT("MEDIUM sets r.Streaming.PoolSize = 1800 MB"), PoolCVar->GetInt(), 1800);
		}
	}

	// 3. HIGH LUMEN (Preset 2 — Default): True Lumen GI=2 & Lumen Reflections=2, PoolSize == 2200 MB, Full 100% Native Scale
	GI->GraphicsQualityPreset = 2;
	GI->ResolutionScalePct = 100;
	GI->ApplyUserSettings();
	{
		const Scalability::FQualityLevels Q2 = Scalability::GetQualityLevels();
		TestEqual(TEXT("HIGH enables Lumen GlobalIlluminationQuality = 2"), Q2.GlobalIlluminationQuality, 2);
		TestEqual(TEXT("HIGH enables Lumen ReflectionQuality = 2"), Q2.ReflectionQuality, 2);
		TestEqual(TEXT("HIGH sets ShadowQuality = 2"), Q2.ShadowQuality, 2);
		if (PoolCVar)
		{
			TestEqual(TEXT("HIGH sets r.Streaming.PoolSize = 2200 MB"), PoolCVar->GetInt(), 2200);
		}
		if (ScreenPctCVar)
		{
			TestEqual(TEXT("HIGH Lumen preserves 100% native ScreenPercentage"), FMath::RoundToInt(ScreenPctCVar->GetFloat()), 100);
		}
	}

	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
