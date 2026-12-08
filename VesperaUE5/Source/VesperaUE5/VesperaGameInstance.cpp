#include "VesperaGameInstance.h"
#include "GameFramework/GameUserSettings.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Dom/JsonObject.h"
#include "HAL/IConsoleManager.h"
#include "Scalability.h"
#include "UObject/UObjectGlobals.h"

namespace
{
	constexpr int32 GVesperaSettingsSchemaVersion = 3;
}

void UVesperaGameInstance::Init()
{
	Super::Init();
	LoadSettingsFromDisk();
	ApplyUserSettings();

	PostLoadMapHandle = FCoreUObjectDelegates::PostLoadMapWithWorld.AddUObject(
		this,
		&UVesperaGameInstance::OnPostLoadMapWithWorld);
}

void UVesperaGameInstance::Shutdown()
{
	if (PostLoadMapHandle.IsValid())
	{
		FCoreUObjectDelegates::PostLoadMapWithWorld.Remove(PostLoadMapHandle);
		PostLoadMapHandle.Reset();
	}
	Super::Shutdown();
}

void UVesperaGameInstance::OnPostLoadMapWithWorld(UWorld* /*LoadedWorld*/)
{
	// Re-apply scalability and streaming pool budgets after map load so constructor Epic defaults never persist on cold boot
	ApplyUserSettings();
}

void UVesperaGameInstance::ApplyUserSettings()
{
	const int32 Q = FMath::Clamp(GraphicsQualityPreset, 0, 2);
	const int32 RequestedScale = FMath::Clamp(ResolutionScalePct, 65, 100);
	const int32 EffectiveScale = RequestedScale;
	const int32 TargetPoolMb = (Q == 0) ? 1400 : ((Q == 1) ? 1800 : 2200);

	Scalability::FQualityLevels Levels = Scalability::GetQualityLevels();
	Levels.ResolutionQuality = static_cast<float>(EffectiveScale);
	Levels.ViewDistanceQuality = Q;
	Levels.AntiAliasingQuality = FMath::Max(1, Q);
	Levels.ShadowQuality = Q;
	Levels.GlobalIlluminationQuality = Q; // 0=Off, 1=SkyLight+SSAO (60fps default), 2=True Lumen GI
	Levels.ReflectionQuality = Q;         // 0=Off, 1=SSR (60fps default), 2=True Lumen Reflections
	Levels.PostProcessQuality = (Q == 0) ? 0 : 2;
	Levels.TextureQuality = Q;            // 0=1200MB, 1=1600MB, 2=1800MB
	Levels.EffectsQuality = Q;
	Levels.FoliageQuality = Q;
	Levels.ShadingQuality = Q;

	if (UGameUserSettings* Settings = GEngine ? GEngine->GetGameUserSettings() : nullptr)
	{
		Settings->ScalabilityQuality = Levels;
		Settings->SetFrameRateLimit(static_cast<float>(FMath::Max(0, FrameRateLimit)));
		Settings->ApplyNonResolutionSettings();
	}

	Scalability::SetQualityLevels(Levels, true);

	if (IConsoleVariable* PoolCVar = IConsoleManager::Get().FindConsoleVariable(TEXT("r.Streaming.PoolSize")))
	{
		PoolCVar->Set(TargetPoolMb, ECVF_SetByScalability);
	}
	if (IConsoleVariable* ScreenPctCVar = IConsoleManager::Get().FindConsoleVariable(TEXT("r.ScreenPercentage")))
	{
		ScreenPctCVar->Set(static_cast<float>(EffectiveScale), ECVF_SetByScalability);
	}
	if (IConsoleVariable* TaauCVar = IConsoleManager::Get().FindConsoleVariable(TEXT("r.TemporalAA.Upsampling")))
	{
		TaauCVar->Set(EffectiveScale < 100 ? 1 : 0, ECVF_SetByScalability);
	}
	if (IConsoleVariable* MaxFps = IConsoleManager::Get().FindConsoleVariable(TEXT("t.MaxFPS")))
	{
		MaxFps->Set(FMath::Max(0, FrameRateLimit), ECVF_SetByGameSetting);
	}
}

void UVesperaGameInstance::SaveSettingsToDisk() const
{
	TSharedRef<FJsonObject> Root = MakeShared<FJsonObject>();
	Root->SetNumberField(TEXT("SettingsSchemaVersion"), GVesperaSettingsSchemaVersion);
	Root->SetNumberField(TEXT("GraphicsQualityPreset"), GraphicsQualityPreset);
	Root->SetNumberField(TEXT("ResolutionScalePct"), ResolutionScalePct);
	Root->SetNumberField(TEXT("FrameRateLimit"), FrameRateLimit);
	Root->SetNumberField(TEXT("SteeringSensitivity"), SteeringSensitivity);
	Root->SetNumberField(TEXT("MasterAudioVolume"), MasterAudioVolume);
	Root->SetBoolField(TEXT("bEnableUdpTelemetry"), bEnableUdpTelemetry);
	Root->SetBoolField(TEXT("bEnableBroadcastOptics"), bEnableBroadcastOptics);
	Root->SetBoolField(TEXT("bAutoGearbox"), bAutoGearbox);
	Root->SetBoolField(TEXT("bEnableDevLabRoster"), bEnableDevLabRoster);
	Root->SetBoolField(TEXT("bCompactRaceHud"), bCompactRaceHud);
	Root->SetBoolField(TEXT("bHasCarbonRepairScar"), bHasCarbonRepairScar);
	Root->SetNumberField(TEXT("ChassisRepairBallastKg"), ChassisRepairBallastKg);
	Root->SetNumberField(TEXT("CurrentWeekendDay"), static_cast<int32>(CurrentWeekendDay));
	Root->SetNumberField(TEXT("QualifyingGridSlot"), QualifyingGridSlot);
	Root->SetNumberField(TEXT("QualifyingBestLapSec"), QualifyingBestLapSec);
	Root->SetNumberField(TEXT("SelectedCarSlot"), SelectedCarSlot);
	Root->SetNumberField(TEXT("SelectedRaceLaps"), SelectedRaceLaps);

	FString OutJson;
	TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&OutJson);
	if (FJsonSerializer::Serialize(Root, Writer))
	{
		const FString Path = FPaths::ProjectSavedDir() / TEXT("VesperaRecords/VesperaSettings.json");
		FFileHelper::SaveStringToFile(OutJson, *Path);
	}
}

void UVesperaGameInstance::LoadSettingsFromDisk()
{
	const FString Path = FPaths::ProjectSavedDir() / TEXT("VesperaRecords/VesperaSettings.json");
	FString InJson;
	if (!FFileHelper::LoadFileToString(InJson, *Path))
	{
		return;
	}
	TSharedPtr<FJsonObject> Root;
	TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(InJson);
	if (FJsonSerializer::Deserialize(Reader, Root) && Root.IsValid())
	{
		int32 SchemaVer = 1;
		Root->TryGetNumberField(TEXT("SettingsSchemaVersion"), SchemaVer);

		int32 IntVal = 0;
		double DblVal = 0.0;
		bool BoolVal = false;
		if (SchemaVer >= GVesperaSettingsSchemaVersion)
		{
			if (Root->TryGetNumberField(TEXT("GraphicsQualityPreset"), IntVal)) GraphicsQualityPreset = FMath::Clamp(IntVal, 0, 2);
			if (Root->TryGetBoolField(TEXT("bAutoGearbox"), BoolVal)) bAutoGearbox = BoolVal;
			if (Root->TryGetBoolField(TEXT("bEnableDevLabRoster"), BoolVal)) bEnableDevLabRoster = BoolVal;
			if (Root->TryGetBoolField(TEXT("bCompactRaceHud"), BoolVal)) bCompactRaceHud = BoolVal;
		}
		if (Root->TryGetNumberField(TEXT("ResolutionScalePct"), IntVal)) ResolutionScalePct = FMath::Clamp(IntVal, 65, 100);
		if (Root->TryGetNumberField(TEXT("FrameRateLimit"), IntVal)) FrameRateLimit = FMath::Clamp(IntVal, 0, 240);
		if (Root->TryGetNumberField(TEXT("SteeringSensitivity"), DblVal)) SteeringSensitivity = FMath::Clamp(static_cast<float>(DblVal), 0.7f, 1.4f);
		if (Root->TryGetNumberField(TEXT("MasterAudioVolume"), DblVal)) MasterAudioVolume = FMath::Clamp(static_cast<float>(DblVal), 0.0f, 1.0f);
		if (Root->TryGetBoolField(TEXT("bEnableUdpTelemetry"), BoolVal)) bEnableUdpTelemetry = BoolVal;
		if (Root->TryGetBoolField(TEXT("bEnableBroadcastOptics"), BoolVal)) bEnableBroadcastOptics = BoolVal;

		if (SchemaVer >= GVesperaSettingsSchemaVersion)
		{
			if (Root->TryGetBoolField(TEXT("bHasCarbonRepairScar"), BoolVal)) bHasCarbonRepairScar = BoolVal;
			if (Root->TryGetNumberField(TEXT("ChassisRepairBallastKg"), DblVal)) ChassisRepairBallastKg = FMath::Clamp(static_cast<float>(DblVal), 0.0f, 35.0f);
		}
		else
		{
			bHasCarbonRepairScar = false;
			ChassisRepairBallastKg = 0.0f;
		}

		if (Root->TryGetNumberField(TEXT("CurrentWeekendDay"), IntVal)) CurrentWeekendDay = static_cast<EVesperaWeekendDay>(FMath::Clamp(IntVal, 0, 2));
		if (Root->TryGetNumberField(TEXT("QualifyingGridSlot"), IntVal)) QualifyingGridSlot = FMath::Clamp(IntVal, 1, 6);
		if (Root->TryGetNumberField(TEXT("QualifyingBestLapSec"), DblVal)) QualifyingBestLapSec = FMath::Max(0.0f, static_cast<float>(DblVal));
		if (Root->TryGetNumberField(TEXT("SelectedCarSlot"), IntVal)) SelectedCarSlot = FMath::Clamp(IntVal, 1, 3);
		if (Root->TryGetNumberField(TEXT("SelectedRaceLaps"), IntVal)) SelectedRaceLaps = FMath::Clamp(IntVal, 1, 10);
	}
}

void UVesperaGameInstance::LaunchSelectedSession(UWorld* CurrentWorld)
{
	if (!CurrentWorld)
	{
		return;
	}
	bShowMainMenuOnLoad = false;
	SaveSettingsToDisk();

	const FName TargetMap = (SelectedSessionMode == EVesperaSessionMode::ProvingGround)
		? FName(TEXT("/Game/Maps/L_VesperaProvingGround"))
		: FName(TEXT("/Game/Maps/L_VesperaGP_Circuit"));

	UGameplayStatics::OpenLevel(CurrentWorld, TargetMap);
}
