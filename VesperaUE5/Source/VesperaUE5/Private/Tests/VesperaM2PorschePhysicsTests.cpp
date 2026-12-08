#if WITH_DEV_AUTOMATION_TESTS

#include "CoreMinimal.h"
#include "Misc/AutomationTest.h"
#include "HAL/FileManager.h"
#include "Misc/Paths.h"
#include "Engine/World.h"
#include "Engine/SkeletalMesh.h"
#include "Components/BoxComponent.h"
#include "VesperaRaceVehicle.h"
#include "VesperaAeroAndThermalComponent.h"
#include "VesperaVehicleSpecData.h"
#include "VehicleDriveAssemblyComponent.h"
#include "VehicleWheelComponent.h"

namespace VesperaM2TestUtils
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
	FVesperaM2PorscheCalibrationTest,
	"VesperaUE5.M2.Porsche992CalibrationAndThermals",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FVesperaM2PorscheCalibrationTest::RunTest(const FString& Parameters)
{
	// 1. Verify Master.bank exists and is non-empty
	{
		const FString BankPath = FPaths::ProjectContentDir() / TEXT("FMOD/Desktop/Master.bank");
		TestTrue(TEXT("FMOD Master.bank exists and is populated"), IFileManager::Get().FileSize(*BankPath) > 50000);
	}

	// 2. Verify SK_Porsche_911_GT3RS restored textured skeletal mesh loads with all materials bound
	{
		USkeletalMesh* PorscheMesh = Cast<USkeletalMesh>(StaticLoadObject(
			USkeletalMesh::StaticClass(),
			nullptr,
			TEXT("/Game/Vehicles/Porsche_911_GT3RS/SK_Porsche_911_GT3RS.SK_Porsche_911_GT3RS")));
		if (TestNotNull(TEXT("SK_Porsche_911_GT3RS asset loaded"), PorscheMesh))
		{
			TestTrue(TEXT("SK_Porsche_911_GT3RS has bound textured materials"), PorscheMesh->GetMaterials().Num() >= 12);
			int32 NullMats = 0;
			for (const FSkeletalMaterial& Slot : PorscheMesh->GetMaterials())
			{
				if (!Slot.MaterialInterface) { ++NullMats; }
			}
			TestEqual(TEXT("SK_Porsche_911_GT3RS has zero unbound null material slots"), NullMats, 0);
		}
	}

	// 3. Restored snappy Porsche 992 GT3 RS spec, corner weights & live brake bias thermals
	VesperaM2TestUtils::FScopedWorld ScopedWorld(TEXT("VesperaM2PorscheTestWorld"));
	UWorld* World = ScopedWorld.World;
	if (!TestNotNull(TEXT("M2 test world created"), World))
	{
		return false;
	}

	FActorSpawnParameters SpawnParams;
	SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AVesperaPorscheGT3RSVehicle* Porsche = World->SpawnActor<AVesperaPorscheGT3RSVehicle>(
		AVesperaPorscheGT3RSVehicle::StaticClass(),
		FTransform(FVector(0.0f, 0.0f, 100.0f)),
		SpawnParams);
	if (!TestNotNull(TEXT("AVesperaPorscheGT3RSVehicle spawned"), Porsche))
	{
		return false;
	}
	if (!Porsche->HasActorBegunPlay())
	{
		Porsche->DispatchBeginPlay();
	}

	if (TestNotNull(TEXT("Porsche VehicleSpec assigned"), Porsche->VehicleSpec.Get()))
	{
		const UVesperaVehicleSpecData* Spec = Porsche->VehicleSpec.Get();
		TestTrue(TEXT("Porsche PeakTorqueNm restored to snappy 530 Nm (+/- 10 Nm)"),
			FMath::IsNearlyEqual(Spec->PeakTorqueNm, 530.0f, 10.0f));
		TestEqual(TEXT("Porsche RedlineRpm is 9,000 RPM"), FMath::RoundToInt(Spec->RedlineRpm), 9000);
		TestEqual(TEXT("Porsche has 7 forward PDK ratios"), Spec->ForwardGearRatios.Num(), 7);
		TestTrue(TEXT("Porsche high-downforce Cl >= 1.80"), Spec->DownforceCoefficientBase >= 1.80f);
	}

	// Rear-engine 911 GT3 RS corner weights must reflect balanced rear-biased weight distribution (~41/59)
	float LF = 0.0f, RF = 0.0f, LR = 0.0f, RR = 0.0f, CrossPct = 0.0f;
	Porsche->GetCornerWeightsKg(LF, RF, LR, RR, CrossPct);
	const float TotalCornerKg = LF + RF + LR + RR;
	const float FrontWeightFrac = (LF + RF) / FMath::Max(1.0f, TotalCornerKg);
	TestTrue(TEXT("Porsche corner weights reflect rear-biased distribution (0.37..0.44)"),
		FrontWeightFrac >= 0.37f && FrontWeightFrac <= 0.44f);

	// Live cockpit brake bias must shift front/rear brake rotor heating by > 25%
	if (Porsche->AeroThermal && Porsche->ChassisCollider)
	{
		const TArray<float> ZeroSlip = { 0.0f, 0.0f, 0.0f, 0.0f };
		Porsche->ChassisCollider->SetPhysicsLinearVelocity(Porsche->GetActorForwardVector() * 6500.0f); // 65 m/s

		// Case A: 50% rearward bias
		for (int32 k = 0; k < 20; ++k) Porsche->AdjustBrakeBiasDown();
		Porsche->AeroThermal->BrakeTempC = { 120.0f, 120.0f, 120.0f, 120.0f };
		Porsche->ApplyBrake(1.0f);
		Porsche->Tick(0.5f);
		const float DeltaFront50 = Porsche->AeroThermal->BrakeTempC[0] - 120.0f;
		const float DeltaRear50  = Porsche->AeroThermal->BrakeTempC[2] - 120.0f;
		const float Ratio50 = DeltaFront50 / FMath::Max(1.0f, DeltaRear50);

		// Case B: 68% forward bias
		for (int32 k = 0; k < 20; ++k) Porsche->AdjustBrakeBiasUp();
		Porsche->AeroThermal->BrakeTempC = { 120.0f, 120.0f, 120.0f, 120.0f };
		Porsche->ChassisCollider->SetPhysicsLinearVelocity(Porsche->GetActorForwardVector() * 6500.0f);
		Porsche->ApplyBrake(1.0f);
		Porsche->Tick(0.5f);
		const float DeltaFront68 = Porsche->AeroThermal->BrakeTempC[0] - 120.0f;
		const float DeltaRear68  = Porsche->AeroThermal->BrakeTempC[2] - 120.0f;
		const float Ratio68 = DeltaFront68 / FMath::Max(1.0f, DeltaRear68);

		TestTrue(TEXT("Adjusting live cockpit brake bias (50% -> 68%) shifts front/rear rotor heating ratio by > 25%"),
			Ratio68 > Ratio50 * 1.25f);
	}

	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
	FVesperaM2TimestepAndDampingTest,
	"VesperaUE5.M2.TimestepStabilityAndSuspensionDamping",
	EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FVesperaM2TimestepAndDampingTest::RunTest(const FString& Parameters)
{
	VesperaM2TestUtils::FScopedWorld ScopedWorld(TEXT("VesperaM2TimestepWorld"));
	UWorld* World = ScopedWorld.World;
	if (!TestNotNull(TEXT("Timestep test world created"), World))
	{
		return false;
	}

	FActorSpawnParameters SP;
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AVesperaRaceVehicle* Bmw = World->SpawnActor<AVesperaRaceVehicle>(AVesperaRaceVehicle::StaticClass(), FTransform(FVector(0, 0, 100)), SP);
	AVesperaApexF1Vehicle* F1 = World->SpawnActor<AVesperaApexF1Vehicle>(AVesperaApexF1Vehicle::StaticClass(), FTransform(FVector(600, 0, 100)), SP);
	AVesperaPorscheGT3RSVehicle* Porsche = World->SpawnActor<AVesperaPorscheGT3RSVehicle>(AVesperaPorscheGT3RSVehicle::StaticClass(), FTransform(FVector(1200, 0, 100)), SP);

	if (!TestNotNull(TEXT("BMW spawned"), Bmw) || !TestNotNull(TEXT("F1 spawned"), F1) || !TestNotNull(TEXT("Porsche spawned"), Porsche))
	{
		return false;
	}
	if (!Bmw->HasActorBegunPlay()) { Bmw->DispatchBeginPlay(); }
	if (!F1->HasActorBegunPlay()) { F1->DispatchBeginPlay(); }
	if (!Porsche->HasActorBegunPlay()) { Porsche->DispatchBeginPlay(); }

	// 1. physics-tuning Pattern #2 & #3: Verify CCD anti-tunneling is enabled on all 3 chassis and per-car suspension damping is tuned
	TestTrue(TEXT("BMW ChassisCollider CCD enabled"), Bmw->ChassisCollider && Bmw->ChassisCollider->BodyInstance.bUseCCD);
	TestTrue(TEXT("F1 ChassisCollider CCD enabled"), F1->ChassisCollider && F1->ChassisCollider->BodyInstance.bUseCCD);
	TestTrue(TEXT("Porsche ChassisCollider CCD enabled"), Porsche->ChassisCollider && Porsche->ChassisCollider->BodyInstance.bUseCCD);

	// F1 ground-effect suspension has highest critical damping; Rear-engine Porsche has firmer rear damping than front!
	TestTrue(TEXT("F1 front compression damping > BMW front compression damping"),
		F1->GetFrontCompressionDamping() > Bmw->GetFrontCompressionDamping());
	TestTrue(TEXT("Rear-engine Porsche rear compression damping > front compression damping"),
		Porsche->GetRearCompressionDamping() > Porsche->GetFrontCompressionDamping());
	TestTrue(TEXT("Rear-engine Porsche rear rebound damping > front rebound damping"),
		Porsche->GetRearReboundDamping() > Porsche->GetFrontReboundDamping());

	// 2. Verify live FactorySetup.SpringStiffnessMult scales wheel suspension damping ratio by sqrt(k)
	if (Porsche->DriveAssembly && Porsche->DriveAssembly->GetWheels().Num() >= 4)
	{
		Porsche->FactorySetup.SpringStiffnessMult = 1.0f;
		Porsche->ApplyFactorySetupLive();
		const float BaseRearComp = Porsche->DriveAssembly->GetWheels()[2]->GetSuspensionSpringConfig().CompressionDamping;

		Porsche->FactorySetup.SpringStiffnessMult = 1.25f;
		Porsche->ApplyFactorySetupLive();
		const float StiffRearComp = Porsche->DriveAssembly->GetWheels()[2]->GetSuspensionSpringConfig().CompressionDamping;
		TestTrue(TEXT("Stiffening springs by 1.25x scales rear compression damping by sqrt(1.25)"),
			FMath::IsNearlyEqual(StiffRearComp, BaseRearComp * FMath::Sqrt(1.25f), 0.01f));
	}

	// 3. physics-tuning Pattern #6: Frame-Rate Independence Rate Probe (30 FPS vs 144 FPS over 2.0s simulated time!)
	if (Bmw->AeroThermal && Bmw->ChassisCollider)
	{
		const TArray<float> Slip = { 0.18f, 0.18f, 0.24f, 0.24f };
		Bmw->ChassisCollider->SetPhysicsLinearVelocity(Bmw->GetActorForwardVector() * 5500.0f); // 55 m/s

		// Run A: 30 FPS for 2.0 seconds (60 frames of 1/30s)
		Bmw->AeroThermal->BrakeTempC = { 120.0f, 120.0f, 120.0f, 120.0f };
		Bmw->AeroThermal->TireTempC  = { 76.0f, 76.0f, 78.0f, 78.0f };
		for (int32 i = 0; i < 60; ++i)
		{
			Bmw->AeroThermal->StepAeroAndThermal(Bmw->ChassisCollider, 1.0f / 30.0f, 0.85f, Slip, 0.60f);
		}
		const float BrakeTemp30Fps = Bmw->AeroThermal->BrakeTempC[0];
		const float TireTemp30Fps  = Bmw->AeroThermal->TireTempC[2];

		// Run B: 144 FPS for 2.0 seconds (288 frames of 1/144s)
		Bmw->AeroThermal->BrakeTempC = { 120.0f, 120.0f, 120.0f, 120.0f };
		Bmw->AeroThermal->TireTempC  = { 76.0f, 76.0f, 78.0f, 78.0f };
		for (int32 i = 0; i < 288; ++i)
		{
			Bmw->AeroThermal->StepAeroAndThermal(Bmw->ChassisCollider, 1.0f / 144.0f, 0.85f, Slip, 0.60f);
		}
		const float BrakeTemp144Fps = Bmw->AeroThermal->BrakeTempC[0];
		const float TireTemp144Fps  = Bmw->AeroThermal->TireTempC[2];

		TestTrue(TEXT("Rate probe: 30 FPS vs 144 FPS brake temperature after 2.0s matches within 0.2 C"),
			FMath::IsNearlyEqual(BrakeTemp30Fps, BrakeTemp144Fps, 0.2f));
		TestTrue(TEXT("Rate probe: 30 FPS vs 144 FPS tire temperature after 2.0s matches within 0.05 C"),
			FMath::IsNearlyEqual(TireTemp30Fps, TireTemp144Fps, 0.05f));
	}

	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
