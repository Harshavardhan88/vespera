#include "VesperaSlateMenu.h"
#include "VesperaBroadcastHUD.h"
#include "VesperaGameInstance.h"
#include "VesperaRaceGameState.h"
#include "VesperaRaceVehicle.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScaleBox.h"
#include "Widgets/Layout/SDPIScaler.h"
#include "Widgets/Layout/SSpacer.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"
#include "Widgets/Input/SButton.h"
#include "Framework/Application/SlateApplication.h"
#include "Styling/CoreStyle.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Kismet/GameplayStatics.h"
#include "Engine/World.h"
#include "Engine/GameViewportClient.h"
#include "InputCoreTypes.h"

static FSlateFontInfo MakeVesperaFont(int32 Size, bool bBold = false)
{
	return bBold
		? FCoreStyle::GetDefaultFontStyle("Bold", Size)
		: FCoreStyle::GetDefaultFontStyle("Regular", Size);
}

float SVesperaMenuOverlay::ComputeReferenceUiScale(const FVector2D& ViewportSize)
{
	if (ViewportSize.X <= 1.0f || ViewportSize.Y <= 1.0f)
	{
		return 1.0f;
	}
	// game-ui-ux Pattern #2: 1920x1080 reference resolution with expand/fit scaling that never clips vertically or horizontally
	const float ScaleX = ViewportSize.X / 1920.0f;
	const float ScaleY = ViewportSize.Y / 1080.0f;
	return FMath::Clamp(FMath::Min(ScaleX, ScaleY), 0.55f, 2.0f);
}

void SVesperaMenuOverlay::Construct(const FArguments& InArgs)
{
	OwnerHUD = InArgs._OwnerHUD;
	CurrentScreen = InArgs._InitialScreen;

	// game-ui-ux Workflow #2-#4: Safe-area inset margin + SScaleBox (ScaleToFit DownOnly) so menus never clip on 720p, 150% DPI, ultrawide 21:9, or 4K!
	ChildSlot
	[
		SAssignNew(BackdropHost, SBorder)
		.BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
		.BorderBackgroundColor(FLinearColor(0.02f, 0.03f, 0.05f, 0.72f))
		.Padding(FMargin(36.0f, 24.0f))
		.HAlign(HAlign_Center)
		.VAlign(VAlign_Center)
		[
			SNew(SScaleBox)
			.Stretch(EStretch::ScaleToFit)
			.StretchDirection(EStretchDirection::DownOnly)
			[
				SAssignNew(ContentHost, SBorder)
				.BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
				.BorderBackgroundColor(FLinearColor(0.045f, 0.055f, 0.075f, 0.96f))
				.Padding(FMargin(32.0f, 26.0f))
			]
		]
	];

	RebuildContent();
}

void SVesperaMenuOverlay::Tick(const FGeometry& AllottedGeometry, const double InCurrentTime, const float InDeltaTime)
{
	SCompoundWidget::Tick(AllottedGeometry, InCurrentTime, InDeltaTime);
	if (CurrentScreen == EVesperaMenuScreen::FactorySetupDyno && OwnerHUD.IsValid())
	{
		if (AVesperaRaceVehicle* Veh = Cast<AVesperaRaceVehicle>(OwnerHUD->GetOwningPawn()))
		{
			if (Veh->bDynoPullRunning)
			{
				DynoUiRefreshAccum += InDeltaTime;
				if (DynoUiRefreshAccum >= 0.12f)
				{
					DynoUiRefreshAccum = 0.0f;
					RebuildContent();
				}
			}
		}
	}
}

void SVesperaMenuOverlay::SetActiveScreen(EVesperaMenuScreen NewScreen)
{
	CurrentScreen = NewScreen;
	RebuildContent();
}

TSharedPtr<SButton> SVesperaMenuOverlay::GetCurrentlyFocusedButton() const
{
	return FocusableButtons.IsValidIndex(FocusedButtonIndex) ? FocusableButtons[FocusedButtonIndex] : DefaultFocusButton;
}

void SVesperaMenuOverlay::ApplyInitialFocusForScreen()
{
	if (FocusableButtons.Num() == 0)
	{
		DefaultFocusButton.Reset();
		FocusedButtonIndex = 0;
		return;
	}
	if (!DefaultFocusButton.IsValid())
	{
		DefaultFocusButton = FocusableButtons[0];
		FocusedButtonIndex = 0;
	}
	else
	{
		const int32 FoundIdx = FocusableButtons.IndexOfByKey(DefaultFocusButton);
		FocusedButtonIndex = (FoundIdx != INDEX_NONE) ? FoundIdx : 0;
	}
	// game-ui-ux Pattern #4 ("Focus on open"): ensure a gamepad/keyboard player always has a valid focused control immediately!
	if (FSlateApplication::IsInitialized() && DefaultFocusButton.IsValid())
	{
		FSlateApplication::Get().SetKeyboardFocus(DefaultFocusButton, EFocusCause::SetDirectly);
	}
}

void SVesperaMenuOverlay::MoveGamepadFocus(int32 DeltaSteps)
{
	if (FocusableButtons.Num() == 0)
	{
		return;
	}
	const int32 Num = FocusableButtons.Num();
	FocusedButtonIndex = ((FocusedButtonIndex + DeltaSteps) % Num + Num) % Num;
	TSharedPtr<SButton> TargetBtn = FocusableButtons[FocusedButtonIndex];
	if (FSlateApplication::IsInitialized() && TargetBtn.IsValid())
	{
		FSlateApplication::Get().SetKeyboardFocus(TargetBtn, EFocusCause::Navigation);
	}
}

bool SVesperaMenuOverlay::TriggerFocusedButton()
{
	if (FocusableCallbacks.IsValidIndex(FocusedButtonIndex) && FocusableCallbacks[FocusedButtonIndex])
	{
		FocusableCallbacks[FocusedButtonIndex]();
		return true;
	}
	return false;
}

bool SVesperaMenuOverlay::NavigateBackStack()
{
	// game-ui-ux Workflow #6 ("Model screens as a stack. Push for overlays, pop for back")
	if (CurrentScreen == EVesperaMenuScreen::Settings)
	{
		SetActiveScreen(ReturnScreenFromSettings);
		return true;
	}
	if (CurrentScreen == EVesperaMenuScreen::Credits)
	{
		SetActiveScreen(EVesperaMenuScreen::MainMenu);
		return true;
	}
	if (CurrentScreen == EVesperaMenuScreen::PauseMenu)
	{
		if (OwnerHUD.IsValid())
		{
			OwnerHUD->CloseMenuOverlay();
		}
		return true;
	}
	if (CurrentScreen == EVesperaMenuScreen::FactorySetupDyno)
	{
		if (OwnerHUD.IsValid())
		{
			if (AVesperaRaceVehicle* Veh = Cast<AVesperaRaceVehicle>(OwnerHUD->GetOwningPawn()))
			{
				Veh->RollOutToPitLane();
				return true;
			}
		}
	}
	return false;
}

FReply SVesperaMenuOverlay::OnKeyDown(const FGeometry& MyGeometry, const FKeyEvent& InKeyEvent)
{
	const FKey Key = InKeyEvent.GetKey();
	if (Key == EKeys::Gamepad_DPad_Down || Key == EKeys::Gamepad_DPad_Right ||
		Key == EKeys::Down || Key == EKeys::Right || Key == EKeys::Tab)
	{
		MoveGamepadFocus(+1);
		return FReply::Handled();
	}
	if (Key == EKeys::Gamepad_DPad_Up || Key == EKeys::Gamepad_DPad_Left ||
		Key == EKeys::Up || Key == EKeys::Left)
	{
		MoveGamepadFocus(-1);
		return FReply::Handled();
	}
	if (Key == EKeys::Gamepad_FaceButton_Bottom || Key == EKeys::Enter || Key == EKeys::Virtual_Accept)
	{
		if (TriggerFocusedButton())
		{
			return FReply::Handled();
		}
	}
	if (Key == EKeys::Gamepad_FaceButton_Right || Key == EKeys::Escape || Key == EKeys::Virtual_Back)
	{
		if (NavigateBackStack())
		{
			return FReply::Handled();
		}
	}
	return SCompoundWidget::OnKeyDown(MyGeometry, InKeyEvent);
}

void SVesperaMenuOverlay::RebuildContent()
{
	if (!ContentHost.IsValid())
	{
		return;
	}
	FocusableButtons.Reset();
	FocusableCallbacks.Reset();
	DefaultFocusButton.Reset();
	FocusedButtonIndex = 0;

	if (BackdropHost.IsValid())
	{
		const bool bGarageDocked = (CurrentScreen == EVesperaMenuScreen::FactorySetupDyno);
		BackdropHost->SetBorderBackgroundColor(bGarageDocked
			? FLinearColor(0.0f, 0.0f, 0.0f, 0.0f)
			: FLinearColor(0.02f, 0.03f, 0.05f, 0.68f));
		BackdropHost->SetHAlign(bGarageDocked ? HAlign_Right : HAlign_Center);
		BackdropHost->SetVAlign(VAlign_Center);
		BackdropHost->SetPadding(bGarageDocked ? FMargin(24.0f, 24.0f, 28.0f, 24.0f) : FMargin(36.0f, 24.0f));
		ContentHost->SetBorderBackgroundColor(bGarageDocked
			? FLinearColor(0.025f, 0.035f, 0.052f, 0.88f)
			: FLinearColor(0.04f, 0.05f, 0.072f, 0.94f));
		ContentHost->SetPadding(bGarageDocked ? FMargin(22.0f, 18.0f) : FMargin(32.0f, 26.0f));
	}
	switch (CurrentScreen)
	{
	case EVesperaMenuScreen::MainMenu:
		ContentHost->SetContent(BuildMainMenu());
		break;
	case EVesperaMenuScreen::Settings:
		ContentHost->SetContent(BuildSettingsMenu());
		break;
	case EVesperaMenuScreen::PauseMenu:
		ContentHost->SetContent(BuildPauseMenu());
		break;
	case EVesperaMenuScreen::RaceFinished:
		ContentHost->SetContent(BuildRaceFinishedMenu());
		break;
	case EVesperaMenuScreen::FactorySetupDyno:
		ContentHost->SetContent(BuildFactorySetupDynoMenu());
		break;
	case EVesperaMenuScreen::Credits:
		ContentHost->SetContent(BuildCreditsMenu());
		break;
	default:
		ContentHost->SetContent(SNullWidget::NullWidget);
		break;
	}
	ApplyInitialFocusForScreen();
}

TSharedRef<SWidget> SVesperaMenuOverlay::MakeSectionHeader(const FString& Title)
{
	return SNew(STextBlock)
		.Text(FText::FromString(Title))
		.Font(MakeVesperaFont(11, true))
		.ColorAndOpacity(FLinearColor(0.88f, 0.16f, 0.18f, 1.0f));
}

static const FButtonStyle& GetVesperaButtonStyle(bool bAccent)
{
	static bool bInit = false;
	static FButtonStyle AccentStyle;
	static FButtonStyle NeutralStyle;
	if (!bInit)
	{
		bInit = true;
		const FSlateBrush* White = FCoreStyle::Get().GetBrush("WhiteBrush");

		AccentStyle = FCoreStyle::Get().GetWidgetStyle<FButtonStyle>("Button");
		AccentStyle.SetNormal(*White).SetNormalForeground(FLinearColor::White);
		AccentStyle.Normal.TintColor = FSlateColor(FLinearColor(0.84f, 0.13f, 0.16f, 1.0f));
		AccentStyle.SetHovered(*White).SetHoveredForeground(FLinearColor::White);
		AccentStyle.Hovered.TintColor = FSlateColor(FLinearColor(0.96f, 0.20f, 0.22f, 1.0f));
		AccentStyle.SetPressed(*White).SetPressedForeground(FLinearColor::White);
		AccentStyle.Pressed.TintColor = FSlateColor(FLinearColor(0.64f, 0.09f, 0.11f, 1.0f));
		AccentStyle.SetNormalPadding(FMargin(10.0f, 7.0f));
		AccentStyle.SetPressedPadding(FMargin(10.0f, 8.0f, 10.0f, 6.0f));

		NeutralStyle = FCoreStyle::Get().GetWidgetStyle<FButtonStyle>("Button");
		NeutralStyle.SetNormal(*White).SetNormalForeground(FLinearColor::White);
		NeutralStyle.Normal.TintColor = FSlateColor(FLinearColor(0.11f, 0.14f, 0.20f, 1.0f));
		NeutralStyle.SetHovered(*White).SetHoveredForeground(FLinearColor::White);
		NeutralStyle.Hovered.TintColor = FSlateColor(FLinearColor(0.18f, 0.22f, 0.31f, 1.0f));
		NeutralStyle.SetPressed(*White).SetPressedForeground(FLinearColor::White);
		NeutralStyle.Pressed.TintColor = FSlateColor(FLinearColor(0.08f, 0.10f, 0.15f, 1.0f));
		NeutralStyle.SetNormalPadding(FMargin(10.0f, 7.0f));
		NeutralStyle.SetPressedPadding(FMargin(10.0f, 8.0f, 10.0f, 6.0f));
	}
	return bAccent ? AccentStyle : NeutralStyle;
}

TSharedRef<SWidget> SVesperaMenuOverlay::MakeChoiceButton(const FString& Label, bool bSelected, TFunction<void()> OnClicked)
{
	const int32 BtnIndex = FocusableButtons.Num();
	TSharedPtr<SButton> Btn;
	SAssignNew(Btn, SButton)
		.ButtonStyle(&GetVesperaButtonStyle(bSelected))
		.IsFocusable(true)
		.ContentPadding(FMargin(10.0f, 7.0f))
		.HAlign(HAlign_Center)
		.VAlign(VAlign_Center)
		.OnClicked_Lambda([this, BtnIndex, OnClicked]()
		{
			FocusedButtonIndex = BtnIndex;
			if (OnClicked) OnClicked();
			return FReply::Handled();
		})
		[
			SNew(STextBlock)
			.Text(FText::FromString(Label))
			.Font(MakeVesperaFont(10, bSelected))
			.ColorAndOpacity(bSelected ? FLinearColor::White : FLinearColor(0.86f, 0.90f, 0.96f, 1.0f))
			.Justification(ETextJustify::Center)
		];
	FocusableButtons.Add(Btn);
	FocusableCallbacks.Add(OnClicked);
	return Btn.ToSharedRef();
}

TSharedRef<SWidget> SVesperaMenuOverlay::MakeActionButton(const FString& Label, bool bPrimary, TFunction<void()> OnClicked)
{
	const int32 BtnIndex = FocusableButtons.Num();
	TSharedPtr<SButton> Btn;
	SAssignNew(Btn, SButton)
		.ButtonStyle(&GetVesperaButtonStyle(bPrimary))
		.IsFocusable(true)
		.ContentPadding(FMargin(16.0f, 10.0f))
		.HAlign(HAlign_Center)
		.VAlign(VAlign_Center)
		.OnClicked_Lambda([this, BtnIndex, OnClicked]()
		{
			FocusedButtonIndex = BtnIndex;
			if (OnClicked) OnClicked();
			return FReply::Handled();
		})
		[
			SNew(STextBlock)
			.Text(FText::FromString(Label))
			.Font(MakeVesperaFont(11, true))
			.ColorAndOpacity(FLinearColor::White)
			.Justification(ETextJustify::Center)
		];
	FocusableButtons.Add(Btn);
	FocusableCallbacks.Add(OnClicked);
	if (bPrimary && !DefaultFocusButton.IsValid())
	{
		DefaultFocusButton = Btn;
		FocusedButtonIndex = BtnIndex;
	}
	return Btn.ToSharedRef();
}

TSharedRef<SWidget> SVesperaMenuOverlay::BuildMainMenu()
{
	UVesperaGameInstance* GI = OwnerHUD.IsValid() ? Cast<UVesperaGameInstance>(OwnerHUD->GetGameInstance()) : nullptr;
	AVesperaRaceGameState* RGS = (OwnerHUD.IsValid() && OwnerHUD->GetWorld())
		? OwnerHUD->GetWorld()->GetGameState<AVesperaRaceGameState>()
		: nullptr;
	const EVesperaSessionMode Mode = GI ? GI->SelectedSessionMode : EVesperaSessionMode::QuickRace;
	const int32 CarSlot = GI ? FMath::Clamp(GI->SelectedCarSlot, 1, 3) : 1;
	const int32 Laps = GI ? GI->SelectedRaceLaps : 3;
	const bool bWet = GI ? GI->bSelectedWetWeather : false;
	const EVesperaTimeOfDay Tod = GI ? GI->SelectedTimeOfDay : EVesperaTimeOfDay::BroadcastDay;

	auto SelectCarLive = [this, GI](int32 NewSlot)
	{
		if (!GI) return;
		GI->SelectedCarSlot = NewSlot;
		GI->SaveSettingsToDisk();
		if (OwnerHUD.IsValid())
		{
			if (AVesperaRaceVehicle* Veh = Cast<AVesperaRaceVehicle>(OwnerHUD->GetOwningPawn()))
			{
				if (NewSlot == 1) Veh->SelectCarBMW();
				else if (NewSlot == 2) Veh->SelectCarF1();
				else Veh->SelectCarPorsche();
			}
		}
		RebuildContent();
	};

	auto SetWeatherLive = [this, GI, RGS](bool bInWet)
	{
		if (GI) { GI->bSelectedWetWeather = bInWet; }
		if (RGS) { RGS->SetSessionWeather(bInWet); }
		RebuildContent();
	};

	auto SetTodLive = [this, GI, RGS](EVesperaTimeOfDay NewTod)
	{
		if (GI) { GI->SelectedTimeOfDay = NewTod; }
		if (RGS) { RGS->ApplyTimeOfDayPreset(NewTod); }
		RebuildContent();
	};

	return SNew(SBox)
		.WidthOverride(780.0f)
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)
			[
				SNew(STextBlock)
				.Text(FText::FromString(TEXT("PROJECT VESPERA")))
				.Font(MakeVesperaFont(28, true))
				.ColorAndOpacity(FLinearColor::White)
			]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 16)
			[
				SNew(STextBlock)
				.Text(FText::FromString(TEXT("EUROPEAN CIRCUIT RACING  |  120HZ CHAOS / 240HZ DRIVETRAIN  |  FMOD STUDIO  |  LIVE UDP TELEMETRY")))
				.Font(MakeVesperaFont(10, false))
				.ColorAndOpacity(FLinearColor(0.62f, 0.67f, 0.75f, 1.0f))
			]

			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
			[ MakeSectionHeader(TEXT("SESSION & CIRCUIT")) ]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 12)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 8, 0)
				[ MakeChoiceButton(TEXT("QUICK RACE (6 CARS)"), Mode == EVesperaSessionMode::QuickRace, [this, GI]() { if (GI) { GI->bWeekendStoryMode = false; GI->SelectedSessionMode = EVesperaSessionMode::QuickRace; RebuildContent(); } }) ]
				+ SHorizontalBox::Slot().FillWidth(0.75f).Padding(0, 0, 8, 0)
				[ MakeChoiceButton(TEXT("HOTLAP"), Mode == EVesperaSessionMode::Hotlap, [this, GI]() { if (GI) { GI->bWeekendStoryMode = false; GI->SelectedSessionMode = EVesperaSessionMode::Hotlap; RebuildContent(); } }) ]
				+ SHorizontalBox::Slot().FillWidth(0.8f).Padding(0, 0, 8, 0)
				[ MakeChoiceButton(TEXT("PRACTICE"), Mode == EVesperaSessionMode::FreePractice, [this, GI]() { if (GI) { GI->bWeekendStoryMode = false; GI->SelectedSessionMode = EVesperaSessionMode::FreePractice; RebuildContent(); } }) ]
				+ SHorizontalBox::Slot().FillWidth(1.1f)
				[ MakeChoiceButton(TEXT("400M PROVING GROUND"), Mode == EVesperaSessionMode::ProvingGround, [this, GI]() { if (GI) { GI->bWeekendStoryMode = false; GI->SelectedSessionMode = EVesperaSessionMode::ProvingGround; RebuildContent(); } }) ]
			]

			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
			[ MakeSectionHeader(TEXT("THE LAST 72 HOURS OF VESPERA (RACE WEEKEND)")) ]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 12)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 8, 0)
				[ MakeChoiceButton(TEXT("FRI: DAMP SHAKEDOWN"), GI && GI->bWeekendStoryMode && GI->CurrentWeekendDay == EVesperaWeekendDay::FridayShakedown, [this, GI, RGS]() {
					if (GI) { GI->bWeekendStoryMode = true; GI->CurrentWeekendDay = EVesperaWeekendDay::FridayShakedown; GI->SelectedSessionMode = EVesperaSessionMode::FreePractice; GI->bSelectedWetWeather = true; GI->SelectedTimeOfDay = EVesperaTimeOfDay::BroadcastDay; }
					if (RGS) { RGS->ApplyTimeOfDayPreset(EVesperaTimeOfDay::BroadcastDay); RGS->SetSessionWeather(true); }
					RebuildContent();
				}) ]
				+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 8, 0)
				[ MakeChoiceButton(TEXT("SAT: QUALIFYING"), GI && GI->bWeekendStoryMode && GI->CurrentWeekendDay == EVesperaWeekendDay::SaturdayQualifying, [this, GI, RGS]() {
					if (GI) { GI->bWeekendStoryMode = true; GI->CurrentWeekendDay = EVesperaWeekendDay::SaturdayQualifying; GI->SelectedSessionMode = EVesperaSessionMode::Hotlap; GI->bSelectedWetWeather = false; GI->SelectedTimeOfDay = EVesperaTimeOfDay::BroadcastDay; }
					if (RGS) { RGS->ApplyTimeOfDayPreset(EVesperaTimeOfDay::BroadcastDay); RGS->SetSessionWeather(false); }
					RebuildContent();
				}) ]
				+ SHorizontalBox::Slot().FillWidth(1.0f)
				[ MakeChoiceButton(GI && GI->QualifyingBestLapSec > 0.0f ? FString::Printf(TEXT("SUN: FEATURE [GRID P%d]"), GI->QualifyingGridSlot) : TEXT("SUN: FEATURE RACE"),
					GI && GI->bWeekendStoryMode && GI->CurrentWeekendDay == EVesperaWeekendDay::SundayFeature, [this, GI, RGS]() {
					if (GI) { GI->bWeekendStoryMode = true; GI->CurrentWeekendDay = EVesperaWeekendDay::SundayFeature; GI->SelectedSessionMode = EVesperaSessionMode::QuickRace; GI->bSelectedWetWeather = false; GI->SelectedTimeOfDay = EVesperaTimeOfDay::GoldenSunset; GI->SelectedRaceLaps = 3; }
					if (RGS) { RGS->ApplyTimeOfDayPreset(EVesperaTimeOfDay::GoldenSunset); RGS->SetSessionWeather(false); }
					RebuildContent();
				}) ]
			]

			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
			[ MakeSectionHeader(TEXT("MOTORSPORT ROSTER (KEYS 1 / 2 / 3)")) ]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 12)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 8, 0)
				[ MakeChoiceButton(TEXT("[1] BMW M4 GT3 (G82)"), CarSlot == 1, [SelectCarLive]() { SelectCarLive(1); }) ]
				+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 8, 0)
				[ MakeChoiceButton(TEXT("[2] APEX F1-26 HYBRID"), CarSlot == 2, [SelectCarLive]() { SelectCarLive(2); }) ]
				+ SHorizontalBox::Slot().FillWidth(1.0f)
				[ MakeChoiceButton(TEXT("[3] PORSCHE 911 GT3 RS"), CarSlot == 3, [SelectCarLive]() { SelectCarLive(3); }) ]
			]

			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
			[ MakeSectionHeader(TEXT("TRACK CONDITIONS & RACE DISTANCE")) ]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 18)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(0.8f).Padding(0, 0, 6, 0)
				[ MakeChoiceButton(TEXT("DRY"), !bWet, [SetWeatherLive]() { SetWeatherLive(false); }) ]
				+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 16, 0)
				[ MakeChoiceButton(TEXT("WET RAIN"), bWet, [SetWeatherLive]() { SetWeatherLive(true); }) ]

				+ SHorizontalBox::Slot().FillWidth(0.8f).Padding(0, 0, 6, 0)
				[ MakeChoiceButton(TEXT("DAY"), Tod == EVesperaTimeOfDay::BroadcastDay, [SetTodLive]() { SetTodLive(EVesperaTimeOfDay::BroadcastDay); }) ]
				+ SHorizontalBox::Slot().FillWidth(0.9f).Padding(0, 0, 6, 0)
				[ MakeChoiceButton(TEXT("SUNSET"), Tod == EVesperaTimeOfDay::GoldenSunset, [SetTodLive]() { SetTodLive(EVesperaTimeOfDay::GoldenSunset); }) ]
				+ SHorizontalBox::Slot().FillWidth(0.85f).Padding(0, 0, 16, 0)
				[ MakeChoiceButton(TEXT("NIGHT"), Tod == EVesperaTimeOfDay::FloodlitNight, [SetTodLive]() { SetTodLive(EVesperaTimeOfDay::FloodlitNight); }) ]

				+ SHorizontalBox::Slot().FillWidth(0.85f).Padding(0, 0, 6, 0)
				[ MakeChoiceButton(TEXT("3 LAPS"), Laps == 3, [this, GI]() { if (GI) { GI->SelectedRaceLaps = 3; RebuildContent(); } }) ]
				+ SHorizontalBox::Slot().FillWidth(0.85f)
				[ MakeChoiceButton(TEXT("5 LAPS"), Laps == 5, [this, GI]() { if (GI) { GI->SelectedRaceLaps = 5; RebuildContent(); } }) ]
			]

			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(1.55f).Padding(0, 0, 8, 0)
				[
					MakeActionButton(TEXT("START SESSION"), true, [this, GI]()
					{
						if (OwnerHUD.IsValid() && GI)
						{
							GI->bLaunchIntoFactoryGarage = false;
							GI->LaunchSelectedSession(OwnerHUD->GetWorld());
						}
					})
				]
				+ SHorizontalBox::Slot().FillWidth(1.0f)
				[
					MakeActionButton(TEXT("FACTORY DYNO BAY [G]"), false, [this, GI]()
					{
						if (OwnerHUD.IsValid() && GI)
						{
							GI->SelectedSessionMode = EVesperaSessionMode::FreePractice;
							GI->bLaunchIntoFactoryGarage = true;
							GI->LaunchSelectedSession(OwnerHUD->GetWorld());
						}
					})
				]
			]

			+ SVerticalBox::Slot().AutoHeight()
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 8, 0)
				[
					MakeActionButton(TEXT("SETTINGS & CONTROLS"), false, [this]()
					{
						ReturnScreenFromSettings = EVesperaMenuScreen::MainMenu;
						SetActiveScreen(EVesperaMenuScreen::Settings);
					})
				]
				+ SHorizontalBox::Slot().FillWidth(0.8f).Padding(0, 0, 8, 0)
				[
					MakeActionButton(TEXT("CREDITS"), false, [this]()
					{
						SetActiveScreen(EVesperaMenuScreen::Credits);
					})
				]
				+ SHorizontalBox::Slot().FillWidth(0.8f)
				[
					MakeActionButton(TEXT("QUIT"), false, [this]()
					{
						if (OwnerHUD.IsValid())
						{
							UKismetSystemLibrary::QuitGame(OwnerHUD->GetWorld(), OwnerHUD->GetOwningPlayerController(), EQuitPreference::Quit, false);
						}
					})
				]
			]
		];
}

TSharedRef<SWidget> SVesperaMenuOverlay::BuildSettingsMenu()
{
	UVesperaGameInstance* GI = OwnerHUD.IsValid() ? Cast<UVesperaGameInstance>(OwnerHUD->GetGameInstance()) : nullptr;
	const int32 Q = GI ? GI->GraphicsQualityPreset : 2;
	const int32 Scale = GI ? GI->ResolutionScalePct : 100;
	const int32 Fps = GI ? GI->FrameRateLimit : 60;
	const float Steer = GI ? GI->SteeringSensitivity : 1.0f;
	const float AudioVol = GI ? GI->MasterAudioVolume : 0.85f;
	const bool bUdp = GI ? GI->bEnableUdpTelemetry : true;
	const bool bOptics = GI ? GI->bEnableBroadcastOptics : true;
	const bool bAutoGear = GI ? GI->bAutoGearbox : false;
	const bool bCompactHud = GI ? GI->bCompactRaceHud : false;

	return SNew(SBox)
		.WidthOverride(780.0f)
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 14)
			[
				SNew(STextBlock)
				.Text(FText::FromString(TEXT("HARDWARE, DRIVING & CONTROLS")))
				.Font(MakeVesperaFont(20, true))
				.ColorAndOpacity(FLinearColor::White)
			]

			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
			[ MakeSectionHeader(TEXT("GRAPHICS PRESET (NVIDIA RTX 4050 6GB)")) ]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 8, 0)
				[ MakeChoiceButton(TEXT("LOW (1400MB)"), Q == 0, [this, GI]() { if (GI) { GI->GraphicsQualityPreset = 0; GI->ApplyUserSettings(); RebuildContent(); } }) ]
				+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 8, 0)
				[ MakeChoiceButton(TEXT("MEDIUM 60FPS (1800MB)"), Q == 1, [this, GI]() { if (GI) { GI->GraphicsQualityPreset = 1; GI->ApplyUserSettings(); RebuildContent(); } }) ]
				+ SHorizontalBox::Slot().FillWidth(1.0f)
				[ MakeChoiceButton(TEXT("HIGH LUMEN (2200MB)"), Q == 2, [this, GI]() { if (GI) { GI->GraphicsQualityPreset = 2; GI->ApplyUserSettings(); RebuildContent(); } }) ]
			]

			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
			[ MakeSectionHeader(TEXT("RESOLUTION SCALE & FPS LIMIT")) ]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(0.8f).Padding(0, 0, 6, 0)
				[ MakeChoiceButton(TEXT("75%"), Scale == 75, [this, GI]() { if (GI) { GI->ResolutionScalePct = 75; GI->ApplyUserSettings(); RebuildContent(); } }) ]
				+ SHorizontalBox::Slot().FillWidth(0.8f).Padding(0, 0, 6, 0)
				[ MakeChoiceButton(TEXT("85%"), Scale == 85, [this, GI]() { if (GI) { GI->ResolutionScalePct = 85; GI->ApplyUserSettings(); RebuildContent(); } }) ]
				+ SHorizontalBox::Slot().FillWidth(0.9f).Padding(0, 0, 18, 0)
				[ MakeChoiceButton(TEXT("100%"), Scale == 100, [this, GI]() { if (GI) { GI->ResolutionScalePct = 100; GI->ApplyUserSettings(); RebuildContent(); } }) ]

				+ SHorizontalBox::Slot().FillWidth(0.9f).Padding(0, 0, 6, 0)
				[ MakeChoiceButton(TEXT("60 FPS"), Fps == 60, [this, GI]() { if (GI) { GI->FrameRateLimit = 60; GI->ApplyUserSettings(); RebuildContent(); } }) ]
				+ SHorizontalBox::Slot().FillWidth(0.9f).Padding(0, 0, 6, 0)
				[ MakeChoiceButton(TEXT("90 FPS"), Fps == 90, [this, GI]() { if (GI) { GI->FrameRateLimit = 90; GI->ApplyUserSettings(); RebuildContent(); } }) ]
				+ SHorizontalBox::Slot().FillWidth(1.1f)
				[ MakeChoiceButton(TEXT("UNLIMITED"), Fps == 0, [this, GI]() { if (GI) { GI->FrameRateLimit = 0; GI->ApplyUserSettings(); RebuildContent(); } }) ]
			]

			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
			[ MakeSectionHeader(TEXT("GEARBOX, HUD & STEERING SENSITIVITY")) ]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(1.5f).Padding(0, 0, 8, 0)
				[ MakeChoiceButton(bAutoGear ? TEXT("GEARBOX: AUTO PDK") : TEXT("GEARBOX: MANUAL [Q/E]"), bAutoGear, [this, GI]() { if (GI) { GI->bAutoGearbox = !GI->bAutoGearbox; RebuildContent(); } }) ]
				+ SHorizontalBox::Slot().FillWidth(1.3f).Padding(0, 0, 14, 0)
				[ MakeChoiceButton(bCompactHud ? TEXT("HUD: COMPACT [V]") : TEXT("HUD: FULL [V]"), !bCompactHud, [this, GI]() { if (GI) { GI->bCompactRaceHud = !GI->bCompactRaceHud; RebuildContent(); } }) ]
				+ SHorizontalBox::Slot().FillWidth(0.65f).Padding(0, 0, 6, 0)
				[ MakeChoiceButton(TEXT("0.8x"), FMath::IsNearlyEqual(Steer, 0.8f, 0.05f), [this, GI]() { if (GI) { GI->SteeringSensitivity = 0.8f; RebuildContent(); } }) ]
				+ SHorizontalBox::Slot().FillWidth(0.65f).Padding(0, 0, 6, 0)
				[ MakeChoiceButton(TEXT("1.0x"), FMath::IsNearlyEqual(Steer, 1.0f, 0.05f), [this, GI]() { if (GI) { GI->SteeringSensitivity = 1.0f; RebuildContent(); } }) ]
				+ SHorizontalBox::Slot().FillWidth(0.65f)
				[ MakeChoiceButton(TEXT("1.2x"), FMath::IsNearlyEqual(Steer, 1.2f, 0.05f), [this, GI]() { if (GI) { GI->SteeringSensitivity = 1.2f; RebuildContent(); } }) ]
			]

			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
			[ MakeSectionHeader(TEXT("MASTER AUDIO, LIVE UDP & CAMERA OPTICS")) ]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 12)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(0.8f).Padding(0, 0, 6, 0)
				[ MakeChoiceButton(TEXT("VOL 50%"), FMath::IsNearlyEqual(AudioVol, 0.50f, 0.06f), [this, GI]() { if (GI) { GI->MasterAudioVolume = 0.50f; RebuildContent(); } }) ]
				+ SHorizontalBox::Slot().FillWidth(0.8f).Padding(0, 0, 6, 0)
				[ MakeChoiceButton(TEXT("VOL 85%"), FMath::IsNearlyEqual(AudioVol, 0.85f, 0.06f), [this, GI]() { if (GI) { GI->MasterAudioVolume = 0.85f; RebuildContent(); } }) ]
				+ SHorizontalBox::Slot().FillWidth(0.85f).Padding(0, 0, 14, 0)
				[ MakeChoiceButton(TEXT("VOL 100%"), FMath::IsNearlyEqual(AudioVol, 1.00f, 0.06f), [this, GI]() { if (GI) { GI->MasterAudioVolume = 1.00f; RebuildContent(); } }) ]
				+ SHorizontalBox::Slot().FillWidth(1.05f).Padding(0, 0, 8, 0)
				[ MakeChoiceButton(bUdp ? TEXT("UDP: ON") : TEXT("UDP: OFF"), bUdp, [this, GI]() { if (GI) { GI->bEnableUdpTelemetry = !GI->bEnableUdpTelemetry; RebuildContent(); } }) ]
				+ SHorizontalBox::Slot().FillWidth(1.25f)
				[ MakeChoiceButton(bOptics ? TEXT("OPTICS: CINEMA") : TEXT("OPTICS: FLAT"), bOptics, [this, GI]() { if (GI) { GI->bEnableBroadcastOptics = !GI->bEnableBroadcastOptics; RebuildContent(); } }) ]
			]

			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)
			[ MakeSectionHeader(TEXT("CONTROLS REFERENCE (KEYBOARD & GAMEPAD)")) ]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 14)
			[
				SNew(STextBlock)
				.Text(FText::FromString(
					TEXT("THROTTLE / BRAKE: W / S (RT / LT)   |   STEER: A / D (Left Stick)   |   HANDBRAKE: SPACE\n")
					TEXT("SHIFT DOWN / UP: Q / E (LB / RB)   |   DRS: F   |   F1 ERS: B   |   TRACK RESET: R\n")
					TEXT("CARS: 1 BMW / 2 F1 / 3 PORSCHE   |   FACTORY DYNO BAY: G   |   WET/DRY: T   |   TIME OF DAY: L\n")
					TEXT("CAMERA: C   |   HUD: V (Compact/Full) / H (Hide) / F8 (Raw Pro)   |   BIAS: [ / ]   |   TC: ; / ' (- / =)   |   PAUSE: ESC")))
				.Font(MakeVesperaFont(9, false))
				.ColorAndOpacity(FLinearColor(0.76f, 0.82f, 0.90f, 1.0f))
				.AutoWrapText(true)
			]

			+ SVerticalBox::Slot().AutoHeight()
			[
				MakeActionButton(TEXT("SAVE & BACK"), true, [this, GI]()
				{
					if (GI) { GI->ApplyUserSettings(); GI->SaveSettingsToDisk(); }
					SetActiveScreen(ReturnScreenFromSettings);
				})
			]
		];
}

TSharedRef<SWidget> SVesperaMenuOverlay::BuildPauseMenu()
{
	TSharedRef<SVerticalBox> Box = SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 16)
		[
			SNew(STextBlock)
			.Text(FText::FromString(TEXT("SESSION PAUSED")))
			.Font(MakeVesperaFont(22, true))
			.ColorAndOpacity(FLinearColor::White)
			.Justification(ETextJustify::Center)
		]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10)
		[ MakeActionButton(TEXT("RESUME [ESC]"), true, [this]() { if (OwnerHUD.IsValid()) OwnerHUD->CloseMenuOverlay(); }) ]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10)
		[
			MakeActionButton(TEXT("FACTORY SETUP PAD & DYNO [G]"), false, [this]()
			{
				if (OwnerHUD.IsValid())
				{
					OwnerHUD->CloseMenuOverlay();
					if (AVesperaRaceVehicle* Veh = Cast<AVesperaRaceVehicle>(OwnerHUD->GetOwningPawn()))
					{
						Veh->EnterFactoryGarage(false);
					}
				}
			})
		]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10)
		[
			MakeActionButton(TEXT("RESTART SESSION"), false, [this]()
			{
				if (OwnerHUD.IsValid())
				{
					if (UVesperaGameInstance* GI = Cast<UVesperaGameInstance>(OwnerHUD->GetGameInstance()))
					{
						OwnerHUD->CloseMenuOverlay();
						GI->LaunchSelectedSession(OwnerHUD->GetWorld());
					}
				}
			})
		]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10)
		[
			MakeActionButton(TEXT("SETTINGS & CONTROLS"), false, [this]()
			{
				ReturnScreenFromSettings = EVesperaMenuScreen::PauseMenu;
				SetActiveScreen(EVesperaMenuScreen::Settings);
			})
		]
		+ SVerticalBox::Slot().AutoHeight()
		[
			MakeActionButton(TEXT("RETURN TO MAIN MENU"), false, [this]()
			{
				if (OwnerHUD.IsValid())
				{
					if (UVesperaGameInstance* GI = Cast<UVesperaGameInstance>(OwnerHUD->GetGameInstance()))
					{
						GI->bShowMainMenuOnLoad = true;
						OwnerHUD->CloseMenuOverlay();
						UGameplayStatics::OpenLevel(OwnerHUD->GetWorld(), FName(TEXT("/Game/Maps/L_VesperaGP_Circuit")));
					}
				}
			})
		];

	return SNew(SBox)
		.WidthOverride(440.0f)
		[ Box ];
}

TSharedRef<SWidget> SVesperaMenuOverlay::BuildRaceFinishedMenu()
{
	TSharedRef<SVerticalBox> Rows = SNew(SVerticalBox);
	FString WeekendOutcomeLine;
	if (OwnerHUD.IsValid() && OwnerHUD->GetWorld())
	{
		if (AVesperaRaceGameState* RGS = OwnerHUD->GetWorld()->GetGameState<AVesperaRaceGameState>())
		{
			for (const FVesperaRacerTiming& R : RGS->Racers)
			{
				if (R.bIsPlayer)
				{
					WeekendOutcomeLine = RGS->GetGroundedWeekendOutcomeSummary(R.RacePosition);
				}
				const FString Line = FString::Printf(
					TEXT("P%d   %-12s  [%s]   BEST: %s   LAPS: %d"),
					R.RacePosition,
					*R.DriverName,
					*R.CarShortCode,
					*AVesperaRaceGameState::FormatLapTime(R.BestLapTimeSec),
					R.CompletedLaps
				);
				Rows->AddSlot().AutoHeight().Padding(0, 3)
				[
					SNew(STextBlock)
					.Text(FText::FromString(Line))
					.Font(MakeVesperaFont(12, R.bIsPlayer))
					.ColorAndOpacity(R.bIsPlayer ? FLinearColor(0.98f, 0.78f, 0.14f, 1.0f) : FLinearColor::White)
				];
			}
		}
	}
	if (!WeekendOutcomeLine.IsEmpty())
	{
		Rows->AddSlot().AutoHeight().Padding(0, 12, 0, 0)
		[
			SNew(STextBlock)
			.Text(FText::FromString(WeekendOutcomeLine))
			.Font(MakeVesperaFont(10, true))
			.ColorAndOpacity(FLinearColor(0.78f, 0.84f, 0.92f, 1.0f))
			.AutoWrapText(true)
		];
	}

	return SNew(SBox)
		.WidthOverride(580.0f)
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 14)
			[
				SNew(STextBlock)
				.Text(FText::FromString(TEXT("CHECKERED FLAG — FIA CLASSIFICATION")))
				.Font(MakeVesperaFont(20, true))
				.ColorAndOpacity(FLinearColor::White)
			]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 20)
			[ Rows ]
			+ SVerticalBox::Slot().AutoHeight()
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 10, 0)
				[
					MakeActionButton(TEXT("RACE AGAIN"), true, [this]()
					{
						if (OwnerHUD.IsValid())
						{
							if (UVesperaGameInstance* GI = Cast<UVesperaGameInstance>(OwnerHUD->GetGameInstance()))
							{
								OwnerHUD->CloseMenuOverlay();
								GI->LaunchSelectedSession(OwnerHUD->GetWorld());
							}
						}
					})
				]
				+ SHorizontalBox::Slot().FillWidth(1.0f)
				[
					MakeActionButton(TEXT("MAIN MENU"), false, [this]()
					{
						if (OwnerHUD.IsValid())
						{
							if (UVesperaGameInstance* GI = Cast<UVesperaGameInstance>(OwnerHUD->GetGameInstance()))
							{
								GI->bShowMainMenuOnLoad = true;
								OwnerHUD->CloseMenuOverlay();
								UGameplayStatics::OpenLevel(OwnerHUD->GetWorld(), FName(TEXT("/Game/Maps/L_VesperaGP_Circuit")));
							}
						}
					})
				]
			]
		];
}

TSharedRef<SWidget> SVesperaMenuOverlay::BuildFactorySetupDynoMenu()
{
	AVesperaRaceVehicle* Veh = OwnerHUD.IsValid() ? Cast<AVesperaRaceVehicle>(OwnerHUD->GetOwningPawn()) : nullptr;
	UVesperaGameInstance* GI = OwnerHUD.IsValid() ? Cast<UVesperaGameInstance>(OwnerHUD->GetGameInstance()) : nullptr;

	float LF = 340.0f, RF = 340.0f, LR = 340.0f, RR = 340.0f, CrossPct = 50.0f;
	if (Veh)
	{
		Veh->GetCornerWeightsKg(LF, RF, LR, RR, CrossPct);
	}

	auto MakeStepRow = [this](const FString& Label, const FString& ValText, TFunction<void()> OnMinus, TFunction<void()> OnPlus) -> TSharedRef<SWidget>
	{
		return SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().FillWidth(1.0f).VAlign(VAlign_Center)
			[
				SNew(STextBlock)
				.Text(FText::FromString(Label))
				.Font(MakeVesperaFont(10, true))
				.ColorAndOpacity(FLinearColor(0.76f, 0.80f, 0.86f, 1.0f))
			]
			+ SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 6, 0)
			[ MakeChoiceButton(TEXT("-"), false, OnMinus) ]
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(4, 0)
			[
				SNew(SBox).WidthOverride(74.0f)
				[
					SNew(STextBlock)
					.Text(FText::FromString(ValText))
					.Font(MakeVesperaFont(10, true))
					.ColorAndOpacity(FLinearColor::White)
					.Justification(ETextJustify::Center)
				]
			]
			+ SHorizontalBox::Slot().AutoWidth().Padding(6, 0, 0, 0)
			[ MakeChoiceButton(TEXT("+"), false, OnPlus) ];
	};

	TSharedRef<SVerticalBox> CoachBox = SNew(SVerticalBox);
	TArray<FString> CoachNotes;
	if (AVesperaRaceGameState::LoadLatestRustCoachCallouts(CoachNotes))
	{
		for (const FString& Note : CoachNotes)
		{
			CoachBox->AddSlot().AutoHeight().Padding(0, 2)
			[
				SNew(STextBlock)
				.Text(FText::FromString(Note))
				.Font(MakeVesperaFont(9, false))
				.ColorAndOpacity(FLinearColor(0.84f, 0.90f, 0.96f, 1.0f))
				.AutoWrapText(true)
			];
		}
	}
	else
	{
		CoachBox->AddSlot().AutoHeight()
		[
			SNew(STextBlock)
			.Text(FText::FromString(TEXT("Run 1 flying lap with vespera-telemetry.exe active for 3 corner-by-corner braking & apex callouts.")))
			.Font(MakeVesperaFont(9, false))
			.ColorAndOpacity(FLinearColor(0.58f, 0.64f, 0.72f, 1.0f))
			.AutoWrapText(true)
		];
	}

	const FString DynoReadout = Veh
		? (Veh->bDynoPullRunning
			? FString::Printf(TEXT("PULLING %.0f RPM  |  %.0f Nm  |  %.0f HP"), Veh->DynoLiveRpm, Veh->DynoLiveTorqueNm, Veh->DynoLivePowerHp)
			: (Veh->DynoPeakPowerHp > 10.0f
				? FString::Printf(TEXT("LAST PULL PEAK: %.0f HP  /  %.0f Nm"), Veh->DynoPeakPowerHp, Veh->DynoPeakTorqueNm)
				: TEXT("DIRECT-MOUNT AXLE-HUB DYNO READY (2,000 -> REDLINE)")))
		: TEXT("DYNO STANDBY");

	TSharedRef<SVerticalBox> MainBox = SNew(SVerticalBox)
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 2)
		[
			SNew(STextBlock)
			.Text(FText::FromString(TEXT("VESPERA FACTORY BAY 01")))
			.Font(MakeVesperaFont(18, true))
			.ColorAndOpacity(FLinearColor::White)
		]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10)
		[
			SNew(STextBlock)
			.Text(FText::FromString(TEXT("4-CORNER SCALES  //  OPTICAL LASER ALIGNMENT  //  AXLE-HUB DYNO")))
			.Font(MakeVesperaFont(9, false))
			.ColorAndOpacity(FLinearColor(0.88f, 0.16f, 0.18f, 1.0f))
		]

		+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)
		[ MakeSectionHeader(TEXT("4-CORNER ELECTRONIC WEIGHT SCALES")) ]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10)
		[
			SNew(STextBlock)
			.Text(FText::FromString(FString::Printf(TEXT("FRONT: LF %.0f kg / RF %.0f kg  |  REAR: LR %.0f kg / RR %.0f kg\nCROSS WEIGHT: %.1f%%"), LF, RF, LR, RR, CrossPct)))
			.Font(MakeVesperaFont(10, true))
			.ColorAndOpacity(FLinearColor(0.24f, 0.88f, 0.56f, 1.0f))
			.AutoWrapText(true)
		]

		+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)
		[ MakeSectionHeader(TEXT("LIVE 3D MECHANICAL SETUP (240HZ PHYSICS)")) ]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 2)
		[ MakeStepRow(TEXT("RIDE HEIGHT"), FString::Printf(TEXT("%+.0f mm"), Veh ? Veh->FactorySetup.RideHeightOffsetMm : 0.0f),
			[this, Veh]() { if (Veh) { Veh->FactorySetup.RideHeightOffsetMm -= 5.0f; Veh->ApplyFactorySetupLive(); RebuildContent(); } },
			[this, Veh]() { if (Veh) { Veh->FactorySetup.RideHeightOffsetMm += 5.0f; Veh->ApplyFactorySetupLive(); RebuildContent(); } }) ]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 2)
		[ MakeStepRow(TEXT("FRONT CAMBER"), FString::Printf(TEXT("%.1f deg"), Veh ? Veh->FactorySetup.FrontCamberDeg : -2.4f),
			[this, Veh]() { if (Veh) { Veh->FactorySetup.FrontCamberDeg -= 0.4f; Veh->ApplyFactorySetupLive(); RebuildContent(); } },
			[this, Veh]() { if (Veh) { Veh->FactorySetup.FrontCamberDeg += 0.4f; Veh->ApplyFactorySetupLive(); RebuildContent(); } }) ]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 2)
		[ MakeStepRow(TEXT("REAR CAMBER"), FString::Printf(TEXT("%.1f deg"), Veh ? Veh->FactorySetup.RearCamberDeg : -1.8f),
			[this, Veh]() { if (Veh) { Veh->FactorySetup.RearCamberDeg -= 0.4f; Veh->ApplyFactorySetupLive(); RebuildContent(); } },
			[this, Veh]() { if (Veh) { Veh->FactorySetup.RearCamberDeg += 0.4f; Veh->ApplyFactorySetupLive(); RebuildContent(); } }) ]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 2)
		[ MakeStepRow(TEXT("REAR WING"), FString::Printf(TEXT("%.0f deg"), Veh ? Veh->FactorySetup.RearWingAngleDeg : 6.0f),
			[this, Veh]() { if (Veh) { Veh->FactorySetup.RearWingAngleDeg -= 2.0f; Veh->ApplyFactorySetupLive(); RebuildContent(); } },
			[this, Veh]() { if (Veh) { Veh->FactorySetup.RearWingAngleDeg += 2.0f; Veh->ApplyFactorySetupLive(); RebuildContent(); } }) ]
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 2)
		[ MakeStepRow(TEXT("SPRING RATE"), FString::Printf(TEXT("%.0f%%"), Veh ? Veh->FactorySetup.SpringStiffnessMult * 100.0f : 100.0f),
			[this, Veh]() { if (Veh) { Veh->FactorySetup.SpringStiffnessMult -= 0.05f; Veh->ApplyFactorySetupLive(); RebuildContent(); } },
			[this, Veh]() { if (Veh) { Veh->FactorySetup.SpringStiffnessMult += 0.05f; Veh->ApplyFactorySetupLive(); RebuildContent(); } }) ];

	if (!Veh || !Veh->IsNaturallyAspirated())
	{
		MainBox->AddSlot().AutoHeight().Padding(0, 2, 0, 10)
		[ MakeStepRow(TEXT("ECU BOOST MAP"), FString::Printf(TEXT("%.0f%%"), Veh ? Veh->FactorySetup.EcuBoostScale * 100.0f : 100.0f),
			[this, Veh]() { if (Veh) { Veh->FactorySetup.EcuBoostScale -= 0.02f; Veh->ApplyFactorySetupLive(); RebuildContent(); } },
			[this, Veh]() { if (Veh) { Veh->FactorySetup.EcuBoostScale += 0.02f; Veh->ApplyFactorySetupLive(); RebuildContent(); } }) ];
	}
	else
	{
		MainBox->AddSlot().AutoHeight().Padding(0, 2, 0, 10)
		[
			SNew(STextBlock)
			.Text(FText::FromString(TEXT("INDUCTION: 4.0L NATURALLY ASPIRATED 6-ITB (FIXED 9,000 RPM CALIBRATION)")))
			.Font(MakeVesperaFont(9, true))
			.ColorAndOpacity(FLinearColor(0.58f, 0.64f, 0.72f, 1.0f))
		];
	}

	MainBox->AddSlot().AutoHeight().Padding(0, 0, 0, 4)
		[ MakeSectionHeader(TEXT("RIG & AXLE-HUB DYNAMOMETER")) ];
	MainBox->AddSlot().AutoHeight().Padding(0, 0, 0, 6)
		[
			SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 6, 0)
			[ MakeChoiceButton((Veh && Veh->bLaserStandsActive) ? TEXT("OPTICAL LASERS: ON") : TEXT("OPTICAL LASERS: OFF"), Veh && Veh->bLaserStandsActive, [this, Veh]() { if (Veh) { Veh->ToggleLaserStands(); RebuildContent(); } }) ]
			+ SHorizontalBox::Slot().FillWidth(1.0f)
			[ MakeChoiceButton((Veh && Veh->bAxleDynoPodsActive) ? TEXT("DYNO PODS: COUPLED") : TEXT("DYNO PODS: DETACHED"), Veh && Veh->bAxleDynoPodsActive, [this, Veh]() { if (Veh) { Veh->ToggleAxleDynoPods(); RebuildContent(); } }) ]
		];
	MainBox->AddSlot().AutoHeight().Padding(0, 0, 0, 6)
		[
			MakeActionButton(Veh && Veh->bDynoPullRunning ? TEXT("DYNO PULL IN PROGRESS...") : TEXT("RUN FULL AXLE-HUB DYNO PULL"), false, [this, Veh]()
			{
				if (Veh && !Veh->bDynoPullRunning) { Veh->StartAxleDynoPull(); RebuildContent(); }
			})
		];
	MainBox->AddSlot().AutoHeight().Padding(0, 0, 0, 10)
		[
			SNew(STextBlock)
			.Text(FText::FromString(DynoReadout))
			.Font(MakeVesperaFont(10, true))
			.ColorAndOpacity(FLinearColor(0.98f, 0.72f, 0.16f, 1.0f))
		];

	MainBox->AddSlot().AutoHeight().Padding(0, 0, 0, 4)
		[ MakeSectionHeader(TEXT("RUST 120HZ TELEMETRY COACH")) ];
	MainBox->AddSlot().AutoHeight().Padding(0, 0, 0, 10)
		[ CoachBox ];

	if (GI && GI->bHasCarbonRepairScar && Veh)
	{
		MainBox->AddSlot().AutoHeight().Padding(0, 0, 0, 8)
		[
			MakeActionButton(TEXT("REPAIR CARBON FENDER (-18 KG BALLAST)"), false, [this, Veh]()
			{
				Veh->RepairChassisCarbonScar();
				RebuildContent();
			})
		];
	}

	MainBox->AddSlot().AutoHeight()
	[
		MakeActionButton(TEXT("ROLL OUT TO PIT LANE ->"), true, [this, Veh]()
		{
			if (Veh) { Veh->RollOutToPitLane(); }
		})
	];

	return SNew(SBox).WidthOverride(470.0f)[ MainBox ];
}

TSharedRef<SWidget> SVesperaMenuOverlay::BuildCreditsMenu()
{
	return SNew(SBox)
		.WidthOverride(680.0f)
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 12)
			[
				SNew(STextBlock)
				.Text(FText::FromString(TEXT("CREDITS, LICENSES & AUDIO/ASSET PROVENANCE")))
				.Font(MakeVesperaFont(18, true))
				.ColorAndOpacity(FLinearColor::White)
			]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
			[ MakeSectionHeader(TEXT("ENGINE & VEHICLE DYNAMICS")) ]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 12)
			[
				SNew(STextBlock)
				.Text(FText::FromString(
					TEXT("- Built with Unreal Engine 5.5.4 (Epic Games, Inc.).\n")
					TEXT("- KinetiForge Async 240Hz Drivetrain & Suspension Plugin - Copyright (c) 2026 Zhengyi Miao (MIT License).\n")
					TEXT("- Live UDP Telemetry & Corner-by-Corner Lap Coach - First-Party Vespera Rust Telemetry Server.")))
				.Font(MakeVesperaFont(9, false))
				.ColorAndOpacity(FLinearColor(0.82f, 0.86f, 0.92f, 1.0f))
				.AutoWrapText(true)
			]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
			[ MakeSectionHeader(TEXT("AUDIO ENGINE & SOUND DESIGN")) ]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 12)
			[
				SNew(STextBlock)
				.Text(FText::FromString(
					TEXT("- Audio Engine: FMOD Studio by Firelight Technologies Pty Ltd. (FMOD Studio 2.03.15).\n")
					TEXT("- Powertrain & Motorsport Foley: Multi-RPM dyno audio banks + physical EngineSim exhaust IR foley\n")
					TEXT("  (Internal development/evaluation build; commercial redistribution requires licensed audio pack).")))
				.Font(MakeVesperaFont(9, false))
				.ColorAndOpacity(FLinearColor(0.82f, 0.86f, 0.92f, 1.0f))
				.AutoWrapText(true)
			]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
			[ MakeSectionHeader(TEXT("ENVIRONMENT & VEHICLE MODELS")) ]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 16)
			[
				SNew(STextBlock)
				.Text(FText::FromString(
					TEXT("- Vespera Grand Prix Circuit (4.572 km), Paddock & Alpine Range - First-Party Procedural / Blender 4.4 Geometry.\n")
					TEXT("- Environment PBR Surfaces & Botanical Scans - PolyHaven (CC0 1.0 Public Domain).\n")
					TEXT("- Vehicle Geometry - Internal non-commercial prototype asset evaluation.\n")
					TEXT("  See LICENSES.txt in the installation folder for full third-party license texts.")))
				.Font(MakeVesperaFont(9, false))
				.ColorAndOpacity(FLinearColor(0.82f, 0.86f, 0.92f, 1.0f))
				.AutoWrapText(true)
			]
			+ SVerticalBox::Slot().AutoHeight()
			[
				MakeActionButton(TEXT("BACK TO MAIN MENU"), true, [this]()
				{
					SetActiveScreen(EVesperaMenuScreen::MainMenu);
				})
			]
		];
}
