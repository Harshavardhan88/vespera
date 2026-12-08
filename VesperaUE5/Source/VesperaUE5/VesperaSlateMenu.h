#pragma once

#include "CoreMinimal.h"
#include "Widgets/SCompoundWidget.h"

class AVesperaBroadcastHUD;

UENUM()
enum class EVesperaMenuScreen : uint8
{
	None,
	MainMenu,
	Settings,
	PauseMenu,
	RaceFinished,
	FactorySetupDyno,
	Credits
};

/**
 * Pure C++ UE5 Slate Motorsport Production Game Shell.
 * Drives Main Menu (Mode/Car/Weather/Time), Hardware Settings (RTX 4050 Presets/FPS/Scale/Audio/UDP),
 * ESC Pause Menu, and Post-Race FIA Classification Results with zero Blueprint fragility.
 */
class SVesperaMenuOverlay : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SVesperaMenuOverlay) {}
		SLATE_ARGUMENT(TWeakObjectPtr<AVesperaBroadcastHUD>, OwnerHUD)
		SLATE_ARGUMENT(EVesperaMenuScreen, InitialScreen)
	SLATE_END_ARGS()

	void Construct(const FArguments& InArgs);
	virtual void Tick(const FGeometry& AllottedGeometry, const double InCurrentTime, const float InDeltaTime) override;
	virtual bool SupportsKeyboardFocus() const override { return true; }
	virtual FReply OnKeyDown(const FGeometry& MyGeometry, const FKeyEvent& InKeyEvent) override;

	void SetActiveScreen(EVesperaMenuScreen NewScreen);
	EVesperaMenuScreen GetActiveScreen() const { return CurrentScreen; }

	// Game UI/UX Aspect-Ratio Scaling (1920x1080 reference) & Gamepad Focus Navigation API
	static float ComputeReferenceUiScale(const FVector2D& ViewportSize);
	TSharedPtr<class SButton> GetDefaultFocusButton() const { return DefaultFocusButton; }
	TSharedPtr<class SButton> GetCurrentlyFocusedButton() const;
	int32 GetFocusableButtonCount() const { return FocusableButtons.Num(); }
	int32 GetFocusedButtonIndex() const { return FocusedButtonIndex; }
	void MoveGamepadFocus(int32 DeltaSteps);
	bool TriggerFocusedButton();
	bool NavigateBackStack();

private:
	void RebuildContent();
	void ApplyInitialFocusForScreen();
	TSharedRef<SWidget> BuildMainMenu();
	TSharedRef<SWidget> BuildSettingsMenu();
	TSharedRef<SWidget> BuildPauseMenu();
	TSharedRef<SWidget> BuildRaceFinishedMenu();
	TSharedRef<SWidget> BuildFactorySetupDynoMenu();
	TSharedRef<SWidget> BuildCreditsMenu();

	TSharedRef<SWidget> MakeSectionHeader(const FString& Title);
	TSharedRef<SWidget> MakeChoiceButton(const FString& Label, bool bSelected, TFunction<void()> OnClicked);
	TSharedRef<SWidget> MakeActionButton(const FString& Label, bool bPrimary, TFunction<void()> OnClicked);

	TWeakObjectPtr<AVesperaBroadcastHUD> OwnerHUD;
	EVesperaMenuScreen CurrentScreen = EVesperaMenuScreen::MainMenu;
	EVesperaMenuScreen ReturnScreenFromSettings = EVesperaMenuScreen::MainMenu;
	TSharedPtr<class SBorder> BackdropHost;
	TSharedPtr<class SBorder> ContentHost;
	TArray<TSharedPtr<class SButton>> FocusableButtons;
	TArray<TFunction<void()>> FocusableCallbacks;
	TSharedPtr<class SButton> DefaultFocusButton;
	int32 FocusedButtonIndex = 0;
	float DynoUiRefreshAccum = 0.0f;
};
