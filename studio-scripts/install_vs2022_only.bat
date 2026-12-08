@echo off
title Install Visual Studio 2022 C++ into V:\VesperaStudio\VS2022
echo ====================================================================
echo  INSTALLING VISUAL STUDIO 2022 C++ (UE5 WORKLOAD) ONTO V: DRIVE
echo  Install Path : V:\VesperaStudio\VS2022
echo  Cache Path   : V:\VesperaStudio\Cache\VSCache
echo  Shared SDKs  : V:\VesperaStudio\VSShared
echo ====================================================================
"V:\VesperaStudio\Downloads\vs_Community.exe" ^
  --installPath "V:\VesperaStudio\VS2022" ^
  --path cache="V:\VesperaStudio\Cache\VSCache" ^
  --path shared="V:\VesperaStudio\VSShared" ^
  --add Microsoft.VisualStudio.Workload.NativeGame ^
  --add Microsoft.VisualStudio.Component.VC.Tools.x86.x64 ^
  --add Microsoft.VisualStudio.Component.Windows11SDK.22621 ^
  --add Microsoft.NetCore.Component.Runtime.8.0 ^
  --includeRecommended
pause
