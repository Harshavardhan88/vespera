@echo off
title Project Vespera — Rust 120Hz Telemetry & MoTeC Lap Logger
set VESPERA_UDP_ADDR=127.0.0.1:20777
set VESPERA_HTTP_ADDR=127.0.0.1:20778
set VESPERA_LOG_DIR=V:\VesperaStudio\TelemetryLogs
echo Starting Project Vespera Rust Telemetry Service...
echo Open http://127.0.0.1:20778/ in any browser while racing!
"V:\VesperaStudio\Rust\vespera-telemetry\target\release\vespera-telemetry.exe"
pause
