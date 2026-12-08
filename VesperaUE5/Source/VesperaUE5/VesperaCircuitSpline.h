#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "VesperaCircuitSpline.generated.h"

class USplineComponent;

USTRUCT(BlueprintType)
struct FVesperaTrackSample
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly)
	float DistanceM = 0.0f;

	UPROPERTY(BlueprintReadOnly)
	FVector LocationCm = FVector::ZeroVector;

	UPROPERTY(BlueprintReadOnly)
	FVector Forward = FVector::ForwardVector;

	UPROPERTY(BlueprintReadOnly)
	FVector Right = FVector::RightVector;

	UPROPERTY(BlueprintReadOnly)
	float HalfWidthM = 8.2f;

	UPROPERTY(BlueprintReadOnly)
	float Curvature = 0.0f;

	UPROPERTY(BlueprintReadOnly)
	float BaseSafeSpeedMs = 90.0f;
};

USTRUCT(BlueprintType)
struct FVesperaDrsZone
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly)
	FString Name;

	UPROPERTY(BlueprintReadOnly)
	float StartDistanceM = 0.0f;

	UPROPERTY(BlueprintReadOnly)
	float EndDistanceM = 0.0f;
};

USTRUCT(BlueprintType)
struct FVesperaTvCameraSpec
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly)
	int32 CameraId = 0;

	UPROPERTY(BlueprintReadOnly)
	float TriggerDistanceM = 0.0f;

	UPROPERTY(BlueprintReadOnly)
	FVector LocationCm = FVector::ZeroVector;

	UPROPERTY(BlueprintReadOnly)
	float BaseFov = 42.0f;
};

USTRUCT(BlueprintType)
struct FVesperaTrackProjection
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly)
	bool bValid = false;

	UPROPERTY(BlueprintReadOnly)
	int32 SampleIndex = 0;

	UPROPERTY(BlueprintReadOnly)
	float TrackDistanceM = 0.0f;

	UPROPERTY(BlueprintReadOnly)
	float LateralOffsetM = 0.0f;

	UPROPERTY(BlueprintReadOnly)
	float TrackHalfWidthM = 8.2f;

	UPROPERTY(BlueprintReadOnly)
	bool bOffTrack = false;

	UPROPERTY(BlueprintReadOnly)
	bool bInDrsZone = false;

	UPROPERTY(BlueprintReadOnly)
	bool bInPitBox = false;

	UPROPERTY(BlueprintReadOnly)
	FVector ClosestPointCm = FVector::ZeroVector;

	UPROPERTY(BlueprintReadOnly)
	FVector TrackForward = FVector::ForwardVector;

	UPROPERTY(BlueprintReadOnly)
	FVector TrackRight = FVector::RightVector;

	UPROPERTY(BlueprintReadOnly)
	float Curvature = 0.0f;

	UPROPERTY(BlueprintReadOnly)
	float BaseSafeSpeedMs = 90.0f;
};

/**
 * Authoritative Closed Motorsport Circuit Spline Backbone.
 * Loads Content/Data/Track/VesperaGP_CircuitData.json (identical geometry to Blender-lofted FBX circuit)
 * and serves FIA Timing, Track Limits, DRS Zones, AI Speed Profiles, Minimap, Grid Slots & TV Cameras.
 */
UCLASS(BlueprintType, Blueprintable)
class VESPERAUE5_API AVesperaCircuitSpline : public AActor
{
	GENERATED_BODY()

public:
	AVesperaCircuitSpline();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Vespera|Track")
	TObjectPtr<USplineComponent> CenterSpline;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Vespera|Track")
	FString CircuitJsonRelativePath = TEXT("Data/Track/VesperaGP_CircuitData.json");

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Track")
	FString CircuitDisplayName = TEXT("Vespera Grand Prix Circuit");

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Track")
	float TotalLengthM = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Track")
	float SampleSpacingM = 4.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Track")
	float Sector1EndM = 1500.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Track")
	float Sector2EndM = 3000.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Track")
	TArray<FVesperaTrackSample> Samples;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Track")
	TArray<FVesperaDrsZone> DrsZones;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Track")
	TArray<FTransform> GridSlotTransforms;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Track")
	TArray<FVesperaTvCameraSpec> TvCameras;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Track")
	TArray<FVector> FloodlightLocationsCm;

	UPROPERTY(BlueprintReadOnly, Category = "Vespera|Track")
	TArray<FVector2D> MinimapNormalizedPoints;

	bool LoadCircuitFromJson();
	bool IsCircuitLoaded() const { return Samples.Num() > 16 && TotalLengthM > 100.0f; }

	FVesperaTrackProjection ProjectWorldLocation(const FVector& WorldLocCm, int32 HintIndex = -1) const;
	FVesperaTrackSample SampleAtDistanceM(float DistanceM) const;
	FTransform GetGridSlotTransform(int32 ZeroBasedSlot) const;
	FVesperaTvCameraSpec GetBestTvCameraForDistance(float DistanceM) const;
	FVector2D WorldToMinimapNormalized(const FVector& WorldLocCm) const;
	bool IsDistanceInDrsZone(float DistanceM) const;
	bool IsLocationInPitBox(const FVector& WorldLocCm) const;
	int32 GetSectorForDistance(float DistanceM) const;

	static AVesperaCircuitSpline* FindInWorld(UWorld* World);

protected:
	virtual void BeginPlay() override;

private:
	FVector2D BoundsMinCm = FVector2D(-120000.0f, -30000.0f);
	FVector2D BoundsMaxCm = FVector2D(90000.0f, 85000.0f);
	FBox2D PitBoxBoundsCm = FBox2D(FVector2D(-11000.0f, 1150.0f), FVector2D(15000.0f, 2650.0f));
};
