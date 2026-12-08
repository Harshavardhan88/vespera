#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "VesperaGameMode.generated.h"

class AVesperaRaceVehicle;

/**
 * Project Vespera Production Motorsport GameMode.
 * Spawns the player's selected hero car + 5 physics-driven AI opponents on the FIA starting grid
 * in Quick Race mode, wires AVesperaRaceGameState & AVesperaBroadcastHUD, and manages Main Menu flow.
 */
UCLASS()
class VESPERAUE5_API AVesperaGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AVesperaGameMode();

	virtual UClass* GetDefaultPawnClassForController_Implementation(AController* InController) override;
	virtual void StartPlay() override;

private:
	TSubclassOf<AVesperaRaceVehicle> GetVehicleClassForSlot(int32 CarSlot) const;
	void SetupCircuitSession();
};
