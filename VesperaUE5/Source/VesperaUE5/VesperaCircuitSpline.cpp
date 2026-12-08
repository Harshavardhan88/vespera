#include "VesperaCircuitSpline.h"
#include "Components/SplineComponent.h"
#include "EngineUtils.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Dom/JsonObject.h"

AVesperaCircuitSpline::AVesperaCircuitSpline()
{
	PrimaryActorTick.bCanEverTick = false;
	USceneComponent* RootScene = CreateDefaultSubobject<USceneComponent>(TEXT("CircuitRoot"));
	RootComponent = RootScene;

	CenterSpline = CreateDefaultSubobject<USplineComponent>(TEXT("CenterSpline"));
	CenterSpline->SetupAttachment(RootScene);
	CenterSpline->bDrawDebug = false;
}

void AVesperaCircuitSpline::BeginPlay()
{
	Super::BeginPlay();
	LoadCircuitFromJson();
}

AVesperaCircuitSpline* AVesperaCircuitSpline::FindInWorld(UWorld* World)
{
	if (!World)
	{
		return nullptr;
	}
	for (TActorIterator<AVesperaCircuitSpline> It(World); It; ++It)
	{
		if (IsValid(*It))
		{
			return *It;
		}
	}
	return nullptr;
}

bool AVesperaCircuitSpline::LoadCircuitFromJson()
{
	const FString FullPath = FPaths::ProjectContentDir() / CircuitJsonRelativePath;
	FString JsonStr;
	if (!FFileHelper::LoadFileToString(JsonStr, *FullPath))
	{
		UE_LOG(LogTemp, Warning, TEXT("[VesperaCircuitSpline] Circuit JSON not found at %s"), *FullPath);
		return false;
	}

	TSharedPtr<FJsonObject> Root;
	TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(JsonStr);
	if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid())
	{
		UE_LOG(LogTemp, Error, TEXT("[VesperaCircuitSpline] Failed to parse JSON at %s"), *FullPath);
		return false;
	}

	Samples.Reset();
	DrsZones.Reset();
	GridSlotTransforms.Reset();
	TvCameras.Reset();
	FloodlightLocationsCm.Reset();
	MinimapNormalizedPoints.Reset();

	Root->TryGetStringField(TEXT("display_name"), CircuitDisplayName);
	double DVal = 0.0;
	if (Root->TryGetNumberField(TEXT("total_length_m"), DVal)) TotalLengthM = static_cast<float>(DVal);
	if (Root->TryGetNumberField(TEXT("sample_spacing_m"), DVal)) SampleSpacingM = static_cast<float>(DVal);
	if (Root->TryGetNumberField(TEXT("sector_1_end_m"), DVal)) Sector1EndM = static_cast<float>(DVal);
	if (Root->TryGetNumberField(TEXT("sector_2_end_m"), DVal)) Sector2EndM = static_cast<float>(DVal);

	const TSharedPtr<FJsonObject>* PitObj = nullptr;
	if (Root->TryGetObjectField(TEXT("pit_box_bounds_ue_cm"), PitObj) && PitObj && PitObj->IsValid())
	{
		const float MinX = static_cast<float>((*PitObj)->GetNumberField(TEXT("min_x")));
		const float MaxX = static_cast<float>((*PitObj)->GetNumberField(TEXT("max_x")));
		const float MinY = static_cast<float>((*PitObj)->GetNumberField(TEXT("min_y")));
		const float MaxY = static_cast<float>((*PitObj)->GetNumberField(TEXT("max_y")));
		PitBoxBoundsCm = FBox2D(FVector2D(MinX, MinY), FVector2D(MaxX, MaxY));
	}

	const TArray<TSharedPtr<FJsonValue>>* DrsArr = nullptr;
	if (Root->TryGetArrayField(TEXT("drs_zones"), DrsArr) && DrsArr)
	{
		for (const TSharedPtr<FJsonValue>& Val : *DrsArr)
		{
			const TSharedPtr<FJsonObject> Obj = Val->AsObject();
			if (!Obj.IsValid()) continue;
			FVesperaDrsZone Z;
			Z.Name = Obj->GetStringField(TEXT("name"));
			Z.StartDistanceM = static_cast<float>(Obj->GetNumberField(TEXT("start_s_m")));
			Z.EndDistanceM = static_cast<float>(Obj->GetNumberField(TEXT("end_s_m")));
			DrsZones.Add(Z);
		}
	}

	const TArray<TSharedPtr<FJsonValue>>* GridArr = nullptr;
	if (Root->TryGetArrayField(TEXT("grid_slots"), GridArr) && GridArr)
	{
		for (const TSharedPtr<FJsonValue>& Val : *GridArr)
		{
			const TSharedPtr<FJsonObject> Obj = Val->AsObject();
			if (!Obj.IsValid()) continue;
			const TArray<TSharedPtr<FJsonValue>>& Loc = Obj->GetArrayField(TEXT("location_cm"));
			if (Loc.Num() >= 3)
			{
				const FVector Pos(Loc[0]->AsNumber(), Loc[1]->AsNumber(), Loc[2]->AsNumber());
				const float Yaw = static_cast<float>(Obj->GetNumberField(TEXT("yaw_deg")));
				GridSlotTransforms.Add(FTransform(FRotator(0.0f, Yaw, 0.0f), Pos));
			}
		}
	}

	const TArray<TSharedPtr<FJsonValue>>* CamArr = nullptr;
	if (Root->TryGetArrayField(TEXT("tv_cameras"), CamArr) && CamArr)
	{
		for (const TSharedPtr<FJsonValue>& Val : *CamArr)
		{
			const TSharedPtr<FJsonObject> Obj = Val->AsObject();
			if (!Obj.IsValid()) continue;
			const TArray<TSharedPtr<FJsonValue>>& Loc = Obj->GetArrayField(TEXT("location_cm"));
			if (Loc.Num() >= 3)
			{
				FVesperaTvCameraSpec Cam;
				Cam.CameraId = static_cast<int32>(Obj->GetNumberField(TEXT("id")));
				Cam.TriggerDistanceM = static_cast<float>(Obj->GetNumberField(TEXT("trigger_s_m")));
				Cam.LocationCm = FVector(Loc[0]->AsNumber(), Loc[1]->AsNumber(), Loc[2]->AsNumber());
				Cam.BaseFov = static_cast<float>(Obj->GetNumberField(TEXT("base_fov")));
				TvCameras.Add(Cam);
			}
		}
	}

	const TArray<TSharedPtr<FJsonValue>>* FloodArr = nullptr;
	if (Root->TryGetArrayField(TEXT("floodlights_cm"), FloodArr) && FloodArr)
	{
		for (const TSharedPtr<FJsonValue>& Val : *FloodArr)
		{
			const TArray<TSharedPtr<FJsonValue>>& Loc = Val->AsArray();
			if (Loc.Num() >= 3)
			{
				FloodlightLocationsCm.Add(FVector(Loc[0]->AsNumber(), Loc[1]->AsNumber(), Loc[2]->AsNumber()));
			}
		}
	}

	const TArray<TSharedPtr<FJsonValue>>* PtsArr = nullptr;
	if (Root->TryGetArrayField(TEXT("points"), PtsArr) && PtsArr)
	{
		Samples.Reserve(PtsArr->Num());
		BoundsMinCm = FVector2D(BIG_NUMBER, BIG_NUMBER);
		BoundsMaxCm = FVector2D(-BIG_NUMBER, -BIG_NUMBER);

		if (CenterSpline)
		{
			CenterSpline->ClearSplinePoints(false);
		}

		int32 Idx = 0;
		for (const TSharedPtr<FJsonValue>& Val : *PtsArr)
		{
			const TSharedPtr<FJsonObject> Obj = Val->AsObject();
			if (!Obj.IsValid()) continue;
			FVesperaTrackSample S;
			S.DistanceM = static_cast<float>(Obj->GetNumberField(TEXT("s")));
			S.LocationCm = FVector(Obj->GetNumberField(TEXT("x")), Obj->GetNumberField(TEXT("y")), Obj->GetNumberField(TEXT("z")));
			S.Forward = FVector(Obj->GetNumberField(TEXT("fx")), Obj->GetNumberField(TEXT("fy")), Obj->GetNumberField(TEXT("fz"))).GetSafeNormal();
			S.Right = FVector(Obj->GetNumberField(TEXT("rx")), Obj->GetNumberField(TEXT("ry")), Obj->GetNumberField(TEXT("rz"))).GetSafeNormal();
			S.HalfWidthM = static_cast<float>(Obj->GetNumberField(TEXT("hw")));
			S.Curvature = static_cast<float>(Obj->GetNumberField(TEXT("k")));
			S.BaseSafeSpeedMs = static_cast<float>(Obj->GetNumberField(TEXT("v")));
			Samples.Add(S);

			BoundsMinCm.X = FMath::Min(BoundsMinCm.X, S.LocationCm.X);
			BoundsMinCm.Y = FMath::Min(BoundsMinCm.Y, S.LocationCm.Y);
			BoundsMaxCm.X = FMath::Max(BoundsMaxCm.X, S.LocationCm.X);
			BoundsMaxCm.Y = FMath::Max(BoundsMaxCm.Y, S.LocationCm.Y);

			if (CenterSpline && (Idx % 6 == 0))
			{
				CenterSpline->AddSplinePoint(S.LocationCm, ESplineCoordinateSpace::World, false);
			}
			++Idx;
		}
		if (CenterSpline)
		{
			CenterSpline->SetClosedLoop(true, true);
		}
	}

	// Build normalized 2D minimap polyline (subsampled cleanly to ~160 points)
	if (Samples.Num() > 16)
	{
		const int32 Step = FMath::Max(1, Samples.Num() / 160);
		for (int32 i = 0; i < Samples.Num(); i += Step)
		{
			MinimapNormalizedPoints.Add(WorldToMinimapNormalized(Samples[i].LocationCm));
		}
	}

	UE_LOG(LogTemp, Log, TEXT("[VesperaCircuitSpline] Loaded '%s' (%.1fm, %d samples, %d grids, %d TV cams)"),
		*CircuitDisplayName, TotalLengthM, Samples.Num(), GridSlotTransforms.Num(), TvCameras.Num());
	return IsCircuitLoaded();
}

FVector2D AVesperaCircuitSpline::WorldToMinimapNormalized(const FVector& WorldLocCm) const
{
	const float SpanX = FMath::Max(1000.0f, BoundsMaxCm.X - BoundsMinCm.X);
	const float SpanY = FMath::Max(1000.0f, BoundsMaxCm.Y - BoundsMinCm.Y);
	const float MaxSpan = FMath::Max(SpanX, SpanY);
	const float PadX = (MaxSpan - SpanX) * 0.5f;
	const float PadY = (MaxSpan - SpanY) * 0.5f;
	const float Nx = FMath::Clamp((WorldLocCm.X - BoundsMinCm.X + PadX) / MaxSpan, 0.0f, 1.0f);
	const float Ny = FMath::Clamp((WorldLocCm.Y - BoundsMinCm.Y + PadY) / MaxSpan, 0.0f, 1.0f);
	return FVector2D(Nx, Ny);
}

FVesperaTrackProjection AVesperaCircuitSpline::ProjectWorldLocation(const FVector& WorldLocCm, int32 HintIndex) const
{
	FVesperaTrackProjection Out;
	const int32 N = Samples.Num();
	if (N < 8 || TotalLengthM <= 1.0f)
	{
		return Out;
	}

	int32 BestIdx = 0;
	double BestDistSq = BIG_NUMBER;

	auto CheckIdx = [&](int32 Idx)
	{
		const FVector& P = Samples[Idx].LocationCm;
		const double Dx = WorldLocCm.X - P.X;
		const double Dy = WorldLocCm.Y - P.Y;
		const double D2 = Dx * Dx + Dy * Dy;
		if (D2 < BestDistSq)
		{
			BestDistSq = D2;
			BestIdx = Idx;
		}
	};

	if (HintIndex >= 0 && HintIndex < N)
	{
		// Fast local search window (+/- 35 samples = +/- 140m)
		for (int32 Off = -35; Off <= 35; ++Off)
		{
			CheckIdx((HintIndex + Off + N) % N);
		}
		// Fallback full scan if vehicle teleported / reset far from previous hint
		if (BestDistSq > (4500.0 * 4500.0))
		{
			for (int32 i = 0; i < N; ++i)
			{
				CheckIdx(i);
			}
		}
	}
	else
	{
		for (int32 i = 0; i < N; ++i)
		{
			CheckIdx(i);
		}
	}

	const FVesperaTrackSample& S = Samples[BestIdx];
	const FVector DeltaCm = WorldLocCm - S.LocationCm;
	const float AlongM = FVector::DotProduct(DeltaCm, S.Forward) * 0.01f;
	const float LatM = FVector::DotProduct(DeltaCm, S.Right) * 0.01f;

	float DistM = FMath::Fmod(S.DistanceM + AlongM + TotalLengthM, TotalLengthM);
	if (DistM < 0.0f) DistM += TotalLengthM;

	Out.bValid = true;
	Out.SampleIndex = BestIdx;
	Out.TrackDistanceM = DistM;
	Out.LateralOffsetM = LatM;
	Out.TrackHalfWidthM = S.HalfWidthM;
	Out.bInPitBox = IsLocationInPitBox(WorldLocCm);
	// 4 wheels off white line = > HalfWidth + 1.35m (exempt inside Pit Lane!)
	Out.bOffTrack = (!Out.bInPitBox) && (FMath::Abs(LatM) > (S.HalfWidthM + 1.35f));
	Out.bInDrsZone = IsDistanceInDrsZone(DistM);
	Out.ClosestPointCm = S.LocationCm + S.Forward * (AlongM * 100.0f);
	Out.TrackForward = S.Forward;
	Out.TrackRight = S.Right;
	Out.Curvature = S.Curvature;
	Out.BaseSafeSpeedMs = S.BaseSafeSpeedMs;
	return Out;
}

FVesperaTrackSample AVesperaCircuitSpline::SampleAtDistanceM(float DistanceM) const
{
	const int32 N = Samples.Num();
	if (N == 0 || TotalLengthM <= 1.0f)
	{
		return FVesperaTrackSample();
	}
	float ModM = FMath::Fmod(DistanceM, TotalLengthM);
	if (ModM < 0.0f) ModM += TotalLengthM;

	const float FloatIdx = (ModM / TotalLengthM) * static_cast<float>(N);
	const int32 Idx0 = static_cast<int32>(FMath::FloorToInt(FloatIdx)) % N;
	const int32 Idx1 = (Idx0 + 1) % N;
	const float Alpha = FloatIdx - FMath::FloorToFloat(FloatIdx);

	const FVesperaTrackSample& A = Samples[Idx0];
	const FVesperaTrackSample& B = Samples[Idx1];

	FVesperaTrackSample Out;
	Out.DistanceM = ModM;
	Out.LocationCm = FMath::Lerp(A.LocationCm, B.LocationCm, Alpha);
	Out.Forward = FMath::Lerp(A.Forward, B.Forward, Alpha).GetSafeNormal();
	Out.Right = FMath::Lerp(A.Right, B.Right, Alpha).GetSafeNormal();
	Out.HalfWidthM = FMath::Lerp(A.HalfWidthM, B.HalfWidthM, Alpha);
	Out.Curvature = FMath::Lerp(A.Curvature, B.Curvature, Alpha);
	Out.BaseSafeSpeedMs = FMath::Lerp(A.BaseSafeSpeedMs, B.BaseSafeSpeedMs, Alpha);
	return Out;
}

FTransform AVesperaCircuitSpline::GetGridSlotTransform(int32 ZeroBasedSlot) const
{
	if (GridSlotTransforms.IsValidIndex(ZeroBasedSlot))
	{
		return GridSlotTransforms[ZeroBasedSlot];
	}
	// Graceful fallback along Pit Straight if slot index exceeds JSON array
	const float BackX = -1800.0f - ZeroBasedSlot * 850.0f;
	const float SideY = (ZeroBasedSlot % 2 == 0) ? -310.0f : 310.0f;
	return FTransform(FRotator::ZeroRotator, FVector(BackX, SideY, 68.0f));
}

FVesperaTvCameraSpec AVesperaCircuitSpline::GetBestTvCameraForDistance(float DistanceM) const
{
	if (TvCameras.Num() == 0)
	{
		FVesperaTvCameraSpec Fallback;
		Fallback.LocationCm = FVector(1500.0f, -2200.0f, 650.0f);
		return Fallback;
	}
	float ModM = FMath::Fmod(DistanceM, FMath::Max(1.0f, TotalLengthM));
	if (ModM < 0.0f) ModM += TotalLengthM;

	int32 BestIdx = 0;
	float BestDelta = BIG_NUMBER;
	for (int32 i = 0; i < TvCameras.Num(); ++i)
	{
		float Delta = FMath::Abs(TvCameras[i].TriggerDistanceM - ModM);
		Delta = FMath::Min(Delta, TotalLengthM - Delta);
		if (Delta < BestDelta)
		{
			BestDelta = Delta;
			BestIdx = i;
		}
	}
	return TvCameras[BestIdx];
}

bool AVesperaCircuitSpline::IsDistanceInDrsZone(float DistanceM) const
{
	for (const FVesperaDrsZone& Z : DrsZones)
	{
		if (DistanceM >= Z.StartDistanceM && DistanceM <= Z.EndDistanceM)
		{
			return true;
		}
	}
	return false;
}

bool AVesperaCircuitSpline::IsLocationInPitBox(const FVector& WorldLocCm) const
{
	return PitBoxBoundsCm.IsInside(FVector2D(WorldLocCm.X, WorldLocCm.Y));
}

int32 AVesperaCircuitSpline::GetSectorForDistance(float DistanceM) const
{
	if (DistanceM < Sector1EndM) return 1;
	if (DistanceM < Sector2EndM) return 2;
	return 3;
}
