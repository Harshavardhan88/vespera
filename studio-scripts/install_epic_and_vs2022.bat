@echo off
title Project Vespera - Studio Installer (V:\VesperaStudio)
echo ====================================================================
echo  PROJECT VESPERA - UNREAL ENGINE 5 STUDIO INSTALLER (V: DRIVE ONLY)
echo ====================================================================
echo.
echo [1/2] Installing Epic Games Launcher into V:\VesperaStudio\EpicGames ...
echo       (Please click YES on the Windows UAC prompt if asked)
msiexec /i "V:\VesperaStudio\Downloads\EpicGamesLauncherInstaller.msi" INSTALLDIR="V:\VesperaStudio\EpicGames" /passive /norestart
echo.
echo [2/2] Launching Visual Studio 2022 Community Installer targeting V:\VesperaStudio\VS2022 ...
echo       Install Path : V:\VesperaStudio\VS2022
echo       Cache Path   : V:\VesperaStudio\Cache\VSCache
echo       Shared SDKs  : V:\VesperaStudio\VSShared
echo       Workloads    : Game Development with C++ + Unreal Engine Installer + Windows 11 SDK + .NET 8
echo.
"V:\VesperaStudio\Downloads\vs_Community.exe" ^
  --installPath "V:\VesperaStudio\VS2022" ^
  --path cache="V:\VesperaStudio\Cache\VSCache" ^
  --path shared="V:\VesperaStudio\VSShared" ^
  --add Microsoft.VisualStudio.Workload.NativeGame ^
  --add Microsoft.VisualStudio.Workload.ManagedDesktop ^
  --add Microsoft.VisualStudio.Component.VC.Tools.x86.x64 ^
  --add Microsoft.VisualStudio.Component.Windows11SDK.22621 ^
  --add Microsoft.NetCore.Component.Runtime.8.0 ^
  --includeRecommended ^
  --passive --norestart
echo.
echo ====================================================================
echo  NEXT STEPS INSIDE EPIC GAMES LAUNCHER:
echo  1. Sign in to Epic Games Launcher (installed in V:\VesperaStudio\EpicGames)
echo  2. Settings -> Edit Vault Cache Location -> set to: V:\VesperaStudio\Cache\VaultCache
echo  3. Unreal Engine -> Library -> + Engine Version -> select UE 5.5 (or 5.6)
echo  4. Click Install -> CHANGE Install Location to: V:\VesperaStudio\UE_5.5
echo  5. Once installed, come back to chat and say "UE5 installed" so I
echo     bootstrap V:\VesperaStudio\Project\VesperaUE5 with KinetiForge + FMOD!
echo ====================================================================
pause
