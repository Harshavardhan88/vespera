# Project Vespera

**High-fidelity European circuit racing simulator built on Unreal Engine 5.5.4 (C++20), 120 Hz Chaos Asynchronous Physics / 240 Hz KinetiForge Drivetrain, FMOD Studio 2.03.15, a 120 Hz Rust UDP Telemetry & Lap Coach server, and VesperaPad — a custom low-latency Bluetooth LE + Wi-Fi iOS/Android wireless racing controller.**

![Project Vespera — Main Menu Showcase](docs/screenshots/ui_audit_main_menu.png)

---

## Highlights & Visual Showcase

| Full Broadcast HUD & 6-Car Grid | Factory Setup Pad & Axle-Hub Dyno Bay |
| :---: | :---: |
| ![Full Broadcast HUD](docs/screenshots/ui_audit_full_hud_bmw.png) | ![Factory Dyno Bay](docs/screenshots/ui_audit_factory_dyno.png) |

| Hardware Settings & Controls | VesperaPad — Wireless iOS/Android Controller |
| :---: | :---: |
| ![Settings & Controls](docs/screenshots/ui_audit_settings.png) | ![VesperaPad DualSense Minimal UI](docs/screenshots/vesperapad_dualsense_minimal.png) |

| Turn 1 Alpine Circuit (Day) | Wet Storm 3D Optical Rain |
| :---: | :---: |
| ![Turn 1 Alpine](docs/screenshots/m3_turn1_alpine_clean.png) | ![Wet Storm Rain](docs/screenshots/m3_wet_storm_3drain.png) |

| Floodlit Night Racing | Golden Sunset Vista |
| :---: | :---: |
| ![Floodlit Night](docs/screenshots/m3_night_floodlit.png) | ![Golden Sunset](docs/screenshots/phase5_gold_turn1_sunset.png) |

> Browse all **60 development & verification screenshots** in [`docs/screenshots/`](docs/screenshots/) and all **7 technical review & audit reports** in [`docs/reports/`](docs/reports/).

---

## Architecture Overview

This repository is organized as a clean, multi-component monorepo:

| Directory | Stack | Purpose |
| :--- | :--- | :--- |
| **`VesperaUE5/`** | Unreal Engine 5.5.4, C++, DX12/SM6, Chaos Async Physics, KinetiForge (MIT), FMOD Studio 2.03.15, Enhanced Input, Niagara | Core circuit racing game: 4.572 km Vespera GP Circuit, 400 m Proving Ground, 6-car Quick Race AI, Factory Setup & Dyno Bay, Broadcast HUD, Slate Menu Shell, and `97` automated C++ tests. |
| **`vespera-telemetry/`** | Rust (zero-bloat std + minimal crates) | 120 Hz UDP binary telemetry receiver, CSV lap logger, live browser pit-wall dashboard (`http://127.0.0.1:8080`), and corner-by-corner braking/apex AI lap coach (`7` unit tests). |
| **`VesperaPad/`** | Native C++20 (Win32 + C++/WinRT BLE GATT + ViGEmBus Kernel IOCTL), Zero-Dep HTTPS/WSS Proxy, HTML/CSS/JS PWA, SwiftUI (`CoreBluetooth`), Kotlin (`BluetoothGatt`) | Standalone low-latency wireless racing controller for **iOS & Android** supporting Windows **Bluetooth LE GATT** (`WriteWithoutResponse`), **120 Hz Binary WebSocket/UDP** (`< 1 ms` LAN RTT), `±16°` zero-lag Gyroscope steering, and true analog Xbox 360 XInput via ViGEmBus. |
| **`tools/`** | Python, PowerShell, FMOD Studio JS | Asset import, audio foley generation, and automation pipeline scripts. |
| **`docs/screenshots/`** | PNG (`1920×1080` DX12 & `932×430` mobile) | Live visual verification captures across every menu, HUD state, and controller layout. |

---

## Motorsport Roster & Vehicle Dynamics

All three playable vehicles run on the same **120 Hz Chaos Async Physics + 240 Hz KinetiForge Pacejka Combined-Slip & Double-Wishbone Suspension** simulation with per-axle critical damping ratios, Continuous Collision Detection (CCD), and fixed-substep (`1/120 s`) thermal & aero integration:

| Slot | Vehicle | Powertrain | Gearbox | Special Systems |
| :---: | :--- | :--- | :---: | :--- |
| **`[1]`** | **BMW M4 GT3 (G82)** | 3.0L Twin-Turbo S58 I6 (`670 Nm`, `1.55 bar`) | 6-Speed Sequential | Live Brake Bias, 6-Map Bosch TCS, Ground-Effect Aero |
| **`[2]`** | **Apex F1-26 Hybrid** | 1.6L V6 Turbo-Hybrid (`12,800 RPM`, `2.80 bar`) | 8-Speed Seamless | ERS/MGU-K Overtake (`P1MotorTorque`), Active DRS Flap, Titanium Floor Sparks |
| **`[3]`** | **Porsche 911 GT3 RS (992)** | 4.0L NA Flat-6 (`530 Nm`, `9,000 RPM`) | 7-Speed PDK | Speed-Sensitive Rear-Axle Steering (Counter/In-Phase), Rear-Biased `39/61` Corner Weights |

### Core Gameplay & Engineering Features
- **Real-Time Aero & Thermal Physics:** 120 Hz async ground-effect downforce & drag (`VesperaAeroAndThermalComponent`), 4-corner carbon-ceramic brake rotor thermal glow (`520 °C → 920 °C`), Gaussian Pacejka tire thermal grip windows, tire wear, fuel burn, and 120 Hz gravel-trap drag.
- **Game Feel & Feedback:** Quadratic decaying `trauma^2` camera shake (incommensurate summed sines, real-time unscaled decay), Cubic Ease-Out speed FOV tweening with upshift/ERS overshoot, overlap-safe real-time collision hit-stop (`ActiveHitStopId`), and pooled Niagara particle triggers (`ENCPoolMethod::AutoRelease`).
- **Factory Setup Pad & Axle-Hub Dyno Bay (`G`):** Live 3D ride-height, front/rear camber, rear wing angle, $\sqrt{k}$-coupled spring/damper tuning, 4-corner electronic weight scales, full-load axle-hub dyno pull, and live Rust Coach corner callouts.
- **Production Slate UI & Broadcast HUD:** Aspect-ratio safe (`SScaleBox`), full gamepad/keyboard focus navigation & back-stack, DPI-safe Pit Radio comms bar, 42-segment curved arc tachometer, live FIA sector deltas, and `0–100 km/h` / `100–0 m` benchmarks.
- **Race Weekend & Conditions:** Quick Race (6 cars), Hotlap, Practice, 400 m Proving Ground, *The Last 72 Hours of Vespera* weekend flow, live Dry/Wet Rain (`T`) with 3D optical rain & wet tarmac puddles, and Day/Sunset/Night (`L`) presets.

---

## Quick Start & Build Instructions

### 1. Unreal Engine 5.5.4 Game (`VesperaUE5/`)
- **Prerequisites:** Unreal Engine `5.5.4`, Visual Studio 2022 (`MSVC 14.38+`, Windows 10/11 SDK), FMOD Studio 2.03.15 UE5 plugin, and project binary `Content/` assets (binary `.uasset`/`.umap`/`.bank` packs are excluded from Git to stay under GitHub's 100 MB file limit).
- **Compile Editor Target:**
  ```powershell
  & "<UE_5.5>\Engine\Build\BatchFiles\Build.bat" VesperaUE5Editor Win64 Development -Project="<repo>\VesperaUE5\VesperaUE5.uproject" -WaitMutex
  ```
- **Run All 97 Automated Tests (Headless):**
  ```powershell
  & "<UE_5.5>\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "<repo>\VesperaUE5\VesperaUE5.uproject" `
    -ExecCmds="Automation RunTests VesperaUE5.M0+VesperaUE5.M1+VesperaUE5.M2+VesperaUE5.M3+VesperaUE5.UI+KinetiForge; Quit" `
    -unattended -nop4 -nosplash -nullrhi -NoSound
  ```

### 2. Rust 120 Hz Telemetry & Lap Coach (`vespera-telemetry/`)
```powershell
cd vespera-telemetry
cargo test
cargo run --release
# Open http://127.0.0.1:8080 for live telemetry & corner-by-corner coaching
```

### 3. VesperaPad Wireless Controller (`VesperaPad/`)
```powershell
# Optional (recommended): install ViGEmBus 1.22.0 once for true analog Xbox 360 XInput
& ".\VesperaPad\install_vigembus.ps1"

# Build & launch native C++20 host (Windows BLE GATT + 120Hz Binary WS/UDP + HTTPS/WSS proxy)
& ".\VesperaPad\build.ps1"
& ".\VesperaPad\start_vespera_pad.ps1"
# Open https://<YOUR-LAN-IP>:4748 on iPhone or Android (accept local cert once for Gyro & BT LE)
```

---

## Controls Reference (Keyboard, Gamepad & VesperaPad)

| Action | Keyboard | Gamepad / VesperaPad |
| :--- | :--- | :--- |
| **Throttle / Brake** | `W` / `S` (`Up` / `Down`) | `RT` / `LT` (Analog Pedals) |
| **Steer** | `A` / `D` (`Left` / `Right`) | Left Stick / `±16°` Gyro |
| **Shift Down / Up** | `Q` / `E` | `LB` / `RB` Paddles |
| **Handbrake / DRS / ERS** | `Space` / `F` / `B` | `A` (HBK) / `X` (DRS) / `B` (ERS) |
| **Camera / HUD / Raw Pro** | `C` / `V` & `H` / `F8` | `Y` (CAM) |
| **Cars (`1/2/3`) / Dyno / Weather / Time** | `1` `2` `3` / `G` / `T` / `L` | — |
| **Brake Bias / Traction Control** | `[` `]` / `;` `'` (`-` `=`) | — |
| **Pause / Menu Confirm / Reset** | `ESC` (`P`) / `Enter` / `R` | `ESC` / `OK` / `RST` + D-Pad |

---

## Automated Verification Status

- **UE5 + KinetiForge + Physics + UI/GameFeel Automation:** `97/97` passed (`0` failures)
- **Rust Telemetry Server (`cargo test`):** `7/7` passed (`0` failures)
- **VesperaPad Protocol & End-to-End HTTPS/UDP Suite:** `4/4` protocol unit tests + `18/18` HTTPS controls + `13/13` button packets verified (`0.680 ms` avg UDP RTT)
- **Win64 Shipping Build (`DX12/SM6`):** Packaged (`861` cooked packages) & live smoke-verified (`ExitCode=0`)

---

## Licenses & Attributions

See [LICENSES.txt](LICENSES.txt) for full third-party license notices (Unreal Engine 5.5.4, KinetiForge MIT License, FMOD Studio 2.03.15, PolyHaven CC0). Vehicle 3D geometry and FMOD example dyno recordings used during local development are excluded from this repository and are non-commercial evaluation assets only.
