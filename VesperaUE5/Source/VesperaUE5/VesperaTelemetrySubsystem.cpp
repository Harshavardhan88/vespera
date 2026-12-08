#include "VesperaTelemetrySubsystem.h"
#include "VesperaGameInstance.h"
#include "Sockets.h"
#include "SocketSubsystem.h"
#include "Common/UdpSocketBuilder.h"
#include "HAL/PlatformTime.h"

#pragma pack(push, 1)
struct FVesperaUdpTelemetryPacketV2
{
	char Magic[4];                 // "VSP2"
	uint32 Sequence;               // Monotonic frame counter
	double TimestampSec;           // Wall/sim timestamp
	int32 CarSlot;                 // 1=BMW, 2=F1, 3=Porsche
	int32 Gear;                    // -1, 0, 1..8
	int32 MaxGears;                // 6, 7, 8
	int32 CurrentLap;              // 1..N
	int32 RacePosition;            // 1..6
	uint32 Flags;                  // bit0=DRS, bit1=ERS, bit2=WET, bit3=PIT
	float SpeedKmh;
	float EngineRpm;
	float RedlineRpm;
	float Throttle01;
	float Brake01;
	float Steer;
	float LongitudinalG;
	float LateralG;
	float ErsBattery01;
	float TireWear01;
	float FuelKg;
	float TrackDistanceM;
	float CurrentLapTimeSec;
	float BestLapTimeSec;
	float LiveDeltaSec;
	float AvgTireTempC;
	float MaxBrakeTempC;
	uint32 SessionId;              // Bumped per session/map load so Rust Coach resets cleanly
	float LastCompletedLapTimeSec; // Actual completed lap duration (independent of BestLapTimeSec)
	uint32 LastCompletedLapValid;  // 1 if monotonic S1->S2->S3 & track limits respected, else 0
	int32 CompletedLaps;           // Authoritative completed lap counter
};
#pragma pack(pop)
static_assert(sizeof(FVesperaUdpTelemetryPacketV2) == 124, "Vespera UDP Packet V2 must remain strictly 124 bytes for Rust FFI parity!");

namespace
{
	float SanitizeFinite(float Value, float Fallback = 0.0f)
	{
		return FMath::IsFinite(Value) ? Value : Fallback;
	}
}

void UVesperaTelemetrySubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	ActiveSessionId = static_cast<uint32>(FPlatformTime::Cycles() | 1u);
	InitUdpSocket();
}

void UVesperaTelemetrySubsystem::Deinitialize()
{
	ShutdownUdpSocket();
	Super::Deinitialize();
}

void UVesperaTelemetrySubsystem::BumpSessionId()
{
	++ActiveSessionId;
	if (ActiveSessionId == 0)
	{
		ActiveSessionId = 1;
	}
}

void UVesperaTelemetrySubsystem::InitUdpSocket()
{
	if (UdpSocket)
	{
		return;
	}
	ISocketSubsystem* SocketSub = ISocketSubsystem::Get(PLATFORM_SOCKETSUBSYSTEM);
	if (!SocketSub)
	{
		return;
	}
	UdpSocket = FUdpSocketBuilder(TEXT("VesperaTelemetryUDP"))
		.AsNonBlocking()
		.AsReusable()
		.WithSendBufferSize(65536)
		.Build();

	if (UdpSocket)
	{
		UdpTargetAddr = SocketSub->CreateInternetAddr();
		bool bValidIp = false;
		UdpTargetAddr->SetIp(TEXT("127.0.0.1"), bValidIp);
		UdpTargetAddr->SetPort(20777);
	}
}

void UVesperaTelemetrySubsystem::ShutdownUdpSocket()
{
	if (UdpSocket)
	{
		UdpSocket->Close();
		if (ISocketSubsystem* SocketSub = ISocketSubsystem::Get(PLATFORM_SOCKETSUBSYSTEM))
		{
			SocketSub->DestroySocket(UdpSocket);
		}
		UdpSocket = nullptr;
	}
	UdpTargetAddr.Reset();
}

void UVesperaTelemetrySubsystem::PublishTelemetry(const FVesperaLiveTelemetry& NewData)
{
	if (NewData.CurrentGear != LiveTelemetry.CurrentGear && NewData.CurrentGear > 0 && LiveTelemetry.CurrentGear > 0)
	{
		OnGearShift.Broadcast(NewData.CurrentGear);
		const bool bUpshiftHot = (NewData.CurrentGear > LiveTelemetry.CurrentGear) && (NewData.EngineRpm > NewData.RedlineRpm * 0.68f);
		const bool bDownshiftHot = (NewData.CurrentGear < LiveTelemetry.CurrentGear) && (NewData.EngineRpm > NewData.RedlineRpm * 0.45f);
		if (bUpshiftHot || bDownshiftHot)
		{
			OnBackfireEvent.Broadcast(FMath::Clamp(NewData.EngineRpm / FMath::Max(1.0f, NewData.RedlineRpm), 0.35f, 1.0f));
		}
	}
	LiveTelemetry = NewData;
	LiveTelemetry.SessionId = ActiveSessionId;
	StreamUdpPacket(LiveTelemetry);
}

void UVesperaTelemetrySubsystem::StreamUdpPacket(const FVesperaLiveTelemetry& Data)
{
	if (!UdpSocket || !UdpTargetAddr.IsValid())
	{
		return;
	}
	if (UVesperaGameInstance* GI = Cast<UVesperaGameInstance>(GetGameInstance()))
	{
		if (!GI->bEnableUdpTelemetry)
		{
			return;
		}
	}

	FVesperaUdpTelemetryPacketV2 Pkt{};
	Pkt.Magic[0] = 'V'; Pkt.Magic[1] = 'S'; Pkt.Magic[2] = 'P'; Pkt.Magic[3] = '2';
	Pkt.Sequence = ++UdpPacketSeq;
	Pkt.TimestampSec = FPlatformTime::Seconds();
	Pkt.CarSlot = Data.ActiveCarSlot;
	Pkt.Gear = Data.CurrentGear;
	Pkt.MaxGears = Data.MaxForwardGears;
	Pkt.CurrentLap = Data.CurrentLap;
	Pkt.RacePosition = Data.RacePosition;
	Pkt.Flags =
		(Data.bDrsActive ? 1u : 0u) |
		(Data.bErsDeploying ? 2u : 0u) |
		(Data.bWetWeather ? 4u : 0u) |
		(Data.bInPitService ? 8u : 0u);
	Pkt.SpeedKmh = SanitizeFinite(Data.SpeedKmh);
	Pkt.EngineRpm = SanitizeFinite(Data.EngineRpm, 1000.0f);
	Pkt.RedlineRpm = SanitizeFinite(Data.RedlineRpm, 8000.0f);
	Pkt.Throttle01 = SanitizeFinite(Data.Throttle01);
	Pkt.Brake01 = SanitizeFinite(Data.Brake01);
	Pkt.Steer = SanitizeFinite(Data.SteerMinus1To1);
	Pkt.LongitudinalG = SanitizeFinite(Data.LongitudinalG);
	Pkt.LateralG = SanitizeFinite(Data.LateralG);
	Pkt.ErsBattery01 = SanitizeFinite(Data.ErsBattery01, 1.0f);
	Pkt.TireWear01 = SanitizeFinite(Data.TireWearRemaining01, 1.0f);
	Pkt.FuelKg = SanitizeFinite(Data.FuelRemainingKg, 40.0f);
	Pkt.TrackDistanceM = SanitizeFinite(Data.TrackDistanceM);
	Pkt.CurrentLapTimeSec = SanitizeFinite(Data.CurrentLapTimeSec);
	Pkt.BestLapTimeSec = SanitizeFinite(Data.BestLapTimeSec);
	Pkt.LiveDeltaSec = SanitizeFinite(Data.LiveDeltaSec);

	float AvgT = 80.0f;
	if (Data.TireTempC.Num() > 0)
	{
		float Sum = 0.0f;
		for (float T : Data.TireTempC) Sum += SanitizeFinite(T, 80.0f);
		AvgT = Sum / Data.TireTempC.Num();
	}
	float MaxB = 120.0f;
	for (float B : Data.BrakeRotorTempC) MaxB = FMath::Max(MaxB, SanitizeFinite(B, 120.0f));
	Pkt.AvgTireTempC = AvgT;
	Pkt.MaxBrakeTempC = MaxB;
	Pkt.SessionId = Data.SessionId != 0 ? Data.SessionId : ActiveSessionId;
	Pkt.LastCompletedLapTimeSec = SanitizeFinite(Data.LastCompletedLapTimeSec);
	Pkt.LastCompletedLapValid = Data.bLastCompletedLapValid ? 1u : 0u;
	Pkt.CompletedLaps = Data.CompletedLaps;

	int32 BytesSent = 0;
	UdpSocket->SendTo(reinterpret_cast<const uint8*>(&Pkt), sizeof(Pkt), BytesSent, *UdpTargetAddr);
}
