@echo off
title Project Vespera - Unreal Engine 5.5 Studio
set "UE-LocalDataCachePath=V:\VesperaStudio\Cache\DDC"
echo Launching Project Vespera in Unreal Engine 5.5 (DDC Cache -> V:\VesperaStudio\Cache\DDC)...
start "" "V:\VesperaStudio\UE_5.5\Engine\Binaries\Win64\UnrealEditor.exe" "V:\VesperaStudio\Project\VesperaUE5\VesperaUE5.uproject"
