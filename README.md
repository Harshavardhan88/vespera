# Project Vespera

**High-fidelity European circuit racing simulator built on Unreal Engine 5.5.4 (C++20), 120 Hz Chaos Asynchronous Physics / 240 Hz KinetiForge Drivetrain, FMOD Studio 2.03.15, a 120 Hz Rust UDP Telemetry & AI Lap Coach server, and VesperaPad — a custom low-latency Bluetooth LE + Wi-Fi iOS/Android wireless racing controller.**

> **Want to play immediately without installing Unreal Engine?**
> Download **`Vespera-Win64-Shipping-v1.0.0.zip`** from [**GitHub Releases (`v1.0.0`)**](https://github.com/Harshavardhan88/vespera/releases/tag/v1.0.0), unzip it, and run `VesperaUE5.exe`!

![Project Vespera — Main Menu Showcase](docs/screenshots/ui_audit_main_menu.png)

---

## Visual Showcase (`1920×1080` DX12 & `932×430` Mobile)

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

## Complete Repository Map (Everything Included)

| Path | Contents |
| :--- | :--- |
| **`VesperaUE5/`** | Complete Unreal Engine 5.5.4 project (`VesperaUE5.uproject`, `Config/`, `Source/VesperaUE5/` C++20 gameplay & 97 automated tests, `Plugins/KinetiForge/` MIT 240 Hz drivetrain source, and all `423` `<100 MB` `Content/` maps, vehicle data assets, materials, textures, and FMOD banks). |
| **`restore_heavy_assets.ps1`** | 1-command script that downloads & restores the single `>100 MB` skeletal mesh (`SK_Porsche_911_GT3RS.uasset`, `115.7 MB`) from GitHub Release `v1.0.0` into `VesperaUE5/Content/Vehicles/Porsche_911_GT3RS/`. |
| **`FMODProjects/`** | Complete FMOD Studio `2.03.15` authoring project (`.fspro`, event XML metadata, multi-RPM dyno loops & EngineSim-IR foley). |
| **`vespera-telemetry/`** | Rust `120 Hz` UDP binary telemetry receiver, CSV lap logger, live browser pit-wall dashboard (`http://127.0.0.1:8080`), and corner-by-corner AI braking/apex coach (`7` unit tests). |
| **`VesperaPad/`** | Standalone wireless racing controller for **iPhone (iOS) & Android**: native C++20 Windows host (WinRT **BLE GATT Server** + `120 Hz` `TCP_NODELAY` Binary WebSocket/UDP + direct **ViGEmBus** Kernel Xbox 360 driver), local HTTPS/WSS Gyro proxy, DualSense White & Graphite minimal web PWA, plus native iOS SwiftUI (`CoreBluetooth`) & Android Kotlin (`BluetoothGatt`) clients. |
| **`tools/` & `studio-scripts/`** | Python/PowerShell/JS Blender-to-UE5 import pipelines, FMOD bank rebuilders, unit tests (`tools/tests/`), and studio `.bat` launchers. |
| **`docs/`** | `docs/screenshots/` (all 60 PNG captures) and `docs/reports/` (all 7 technical director, UI audit, 4-pillar review, and certification reports). |

---

## Clear-Cut Step-by-Step Instructions

### Path 1 — Play Immediately on Windows 10/11 (No Unreal Engine Required, ~2 Minutes)
1. Go to [**Releases → `v1.0.0`**](https://github.com/Harshavardhan88/vespera/releases/tag/v1.0.0) and download **`Vespera-Win64-Shipping-v1.0.0.zip`**.
2. Extract the zip anywhere (e.g., `C:\Games\Vespera\`).
3. *(Optional — Live Pit-Wall Telemetry)* Run `Telemetry\vespera-telemetry.exe` and open `http://127.0.0.1:8080` in your browser.
4. Double-click **`VesperaUE5.exe`** to launch into the live 3D Main Menu showcase!
   - Choose **Quick Race (6 Cars)**, **Hotlap**, **Practice**, **400m Proving Ground**, or **The Last 72 Hours of Vespera** race weekend.
   - Pick **`[1] BMW M4 GT3 (G82)`**, **`[2] Apex F1-26 Hybrid`**, or **`[3] Porsche 911 GT3 RS (992)`**, set **Dry / Wet Rain** and **Day / Sunset / Night**, and click **START SESSION** (or **FACTORY DYNO BAY `[G]`**).

---

### Path 2 — Use Your iPhone or Android as a Wireless Racing Controller (`VesperaPad`, ~2 Minutes)
1. **Install True Analog Xbox 360 Driver (One-Time, 15 Seconds):**
   Open PowerShell inside the repo (or inside the extracted `VesperaPad` folder) and run:
   ```powershell
   & ".\VesperaPad\install_vigembus.ps1"
   ```
   Click **Yes → Next → Install → Finish** on the official Nefarius **ViGEmBus 1.22.0** installer. This gives Windows a real kernel-level Xbox 360 controller (`16-bit` proportional Gyro/thumb steering + `8-bit` progressive analog Brake/Throttle pedals). *(Even without ViGEmBus, `vespera-pad.exe` works immediately via Direct Keyboard Fallback!)*
2. **Start the VesperaPad Host on Your PC:**
   ```powershell
   & ".\VesperaPad\start_vespera_pad.ps1"
   ```
   - Compiles `vespera-pad.exe` automatically if not built yet (requires Visual Studio 2022 C++ Build Tools; prebuilt `vespera-pad.exe` is also included inside the Release `v1.0.0` zip).
   - Generates a local self-signed HTTPS certificate once (`VesperaPad\certs\vesperapad.pfx`) so iOS Safari and Android Chrome unlock Gyroscope & WebBluetooth.
   - If Windows Firewall prompts for `vespera-pad.exe` or `node.exe`, check **Private networks** and click **Allow**.
3. **Connect Your Phone (Same Wi-Fi / iPhone Hotspot OR Direct Bluetooth LE):**
   - **iPhone or Android (1–3 ms Wi-Fi + Instant `±16°` Gyro):**
     1. Look at the console output for your LAN URL, e.g. **`https://192.168.1.7:4748`**.
     2. Open **`https://<YOUR-PC-IP>:4748`** in **Safari (iOS)** or **Chrome (Android)**.
     3. Tap **Advanced → Visit This Website / Proceed** once to trust your local LAN certificate.
     4. Rotate your phone to **Landscape**, tap **`GYRO`** (tap **Allow** on Motion & Orientation Access), hold your phone comfortably, and tap **`ZERO`** to center steering (`16° / 12° / 22°` cycles steering sensitivity live!).
     5. *(Tip)* On iPhone Safari, tap **Share → Add to Home Screen** for true edge-to-edge fullscreen without browser bars.
   - **Direct Bluetooth LE Mode (Zero Wi-Fi Router Needed):**
     - **Android:** Open the controller in **Chrome** and tap **`BT`** → pair with your PC's live Windows BLE GATT Server (`76657370-6572-6170-6164-000000000001`).
     - **iPhone:** Open the controller URL in **Bluefy** (free iOS WebBLE browser) and tap **`BT`**, or build `VesperaPad/mobile-ios/VesperaPadIOS/BLEGamepadClient.swift` in Xcode *(Apple blocks WebBluetooth in standard iOS Safari)*.

---

### Path 3 — Run Live 120 Hz Rust Telemetry & Corner-by-Corner AI Coach
1. Ensure **UDP: ON** is enabled in the game's **Settings & Controls** menu (enabled by default on port `20777`).
2. Start the telemetry server:
   ```powershell
   cd vespera-telemetry
   cargo test
   cargo run --release
   ```
3. Open **`http://127.0.0.1:8080`** on a second monitor, tablet, or browser tab to view live `120 Hz` speed, RPM, gear, G-forces, 4-corner tire/brake temperatures, and 3 actionable corner-by-corner braking & apex coaching tips after each completed lap (also synced directly into the in-game **Factory Dyno Bay `[G]`**!).

---

### Path 4 — Build, Edit & Package from Source (Unreal Engine 5.5.4)

#### Prerequisites
- **Windows 10/11 (64-bit)** with DirectX 12 (`SM6`) GPU (`6 GB+` VRAM recommended; tuned & profiled on RTX 4050 Laptop `6 GB`).
- **Unreal Engine `5.5.4`** (installed via Epic Games Launcher).
- **Visual Studio 2022** with *Game development with C++* workload (`MSVC v143` + Windows 10/11 SDK `10.0.22621.0+`).
- **FMOD Studio for Unreal Engine `2.03.15` (UE 5.5 Win64)** extracted into `VesperaUE5/Plugins/FMODStudio` (and `FMODStudioNiagara`).

#### Step-by-Step Build & Test Commands
1. **Clone the Repository & Restore the 115.7 MB Porsche Skeletal Mesh:**
   ```powershell
   git clone https://github.com/Harshavardhan88/vespera.git
   cd vespera
   .\restore_heavy_assets.ps1
   ```
2. **Compile the C++ Editor Target from Terminal:**
   ```powershell
   $UE = "C:\Program Files\Epic Games\UE_5.5\Engine"   # Adjust to your UE 5.5.4 path
   & "$UE\Build\BatchFiles\Build.bat" VesperaUE5Editor Win64 Development `
     -Project="$PWD\VesperaUE5\VesperaUE5.uproject" -WaitMutex -NoHotReloadFromIDE
   ```
3. **Run All 97 Automated C++ & Physics Verification Tests (Headless):**
   ```powershell
   & "$UE\Binaries\Win64\UnrealEditor-Cmd.exe" "$PWD\VesperaUE5\VesperaUE5.uproject" `
     -ExecCmds="Automation RunTests VesperaUE5.M0+VesperaUE5.M1+VesperaUE5.M2+VesperaUE5.M3+VesperaUE5.UI+KinetiForge; Quit" `
     -unattended -nop4 -nosplash -nullrhi -NoSound
   ```
4. **Package a Standalone `Win64 Shipping` Build:**
   ```powershell
   & "$UE\Build\BatchFiles\RunUAT.bat" BuildCookRun `
     -project="$PWD\VesperaUE5\VesperaUE5.uproject" `
     -noP4 -platform=Win64 -clientconfig=Shipping `
     -build -cook -stage -pak -iostore -compressed -nodebuginfo -archive `
     -archivedirectory="$PWD\Builds"
   ```

---

## Motorsport Roster & Technical Specs

| Slot | Vehicle | Powertrain | Gearbox | Special Systems |
| :---: | :--- | :--- | :---: | :--- |
| **`[1]`** | **BMW M4 GT3 (G82)** | 3.0L Twin-Turbo S58 I6 (`670 Nm`, `1.55 bar`) | 6-Speed Sequential | Live Brake Bias, 6-Map Bosch TCS, Ground-Effect Aero |
| **`[2]`** | **Apex F1-26 Hybrid** | 1.6L V6 Turbo-Hybrid (`12,800 RPM`, `2.80 bar`) | 8-Speed Seamless | ERS/MGU-K Overtake (`P1MotorTorque`), Active DRS Flap, Titanium Floor Sparks |
| **`[3]`** | **Porsche 911 GT3 RS (992)** | 4.0L NA Flat-6 (`530 Nm`, `9,000 RPM`) | 7-Speed PDK | Speed-Sensitive Rear-Axle Steering, Rear-Biased `39/61` Corner Weights |

---

## Complete Controls Reference (Keyboard, Gamepad & VesperaPad)

| Action | Keyboard | Gamepad / VesperaPad |
| :--- | :--- | :--- |
| **Throttle / Brake** | `W` / `S` (`Up` / `Down`) | `RT` / `LT` (Analog Pedals) |
| **Steer** | `A` / `D` (`Left` / `Right`) | Left Stick / `±16°` Gyro |
| **Shift Down / Up** | `Q` / `E` | `LB` / `RB` Paddles |
| **Handbrake / DRS / ERS** | `Space` / `F` / `B` | `A` (HBK) / `X` (DRS) / `B` (ERS) |
| **Cycle Camera (`Chase / Cockpit / Hood / TV`)** | `C` | `Y` (CAM) |
| **HUD (`Compact/Full` / `Hide` / `Raw Pro`)** | `V` / `H` / `F8` | — |
| **Live Car Swap (`BMW / F1 / Porsche`)** | `1` / `2` / `3` | — |
| **Factory Setup Pad & Axle-Hub Dyno Bay** | `G` (`ESC` rolls out to Pit Lane) | — |
| **Live Dry/Wet Storm & Time-of-Day Cycle** | `T` / `L` | — |
| **Live Front Brake Bias / Bosch TC Map** | `[` `]` / `;` `'` (`-` `=`) | — |
| **Pause Menu / Menu Confirm / Track Reset** | `ESC` (`P`) / `Enter` / `R` | `ESC` / `OK` / `RST` + D-Pad |

---

## Automated Verification Summary

- **UE5 + KinetiForge + Timestep/Damping + UI/GameFeel Tests:** `97/97` passed (`0` failures)
- **Rust 120 Hz Telemetry & Coach Tests (`cargo test`):** `7/7` passed (`0` failures)
- **VesperaPad Protocol & End-to-End HTTPS/UDP Suite:** `4/4` protocol unit tests + `18/18` HTTPS controls + `13/13` button packets verified (`0.680 ms` avg UDP RTT)
- **Win64 Shipping Build (`DX12/SM6`):** Packaged (`861` cooked packages) & live smoke-verified (`ExitCode=0`)

---

## Licenses & Attributions

See [LICENSES.txt](LICENSES.txt) for third-party license texts (Unreal Engine 5.5.4, KinetiForge MIT License, FMOD Studio 2.03.15, PolyHaven CC0). Vehicle 3D geometry and FMOD example dyno recordings are included strictly for non-commercial personal/educational evaluation; commercial distribution requires commercially licensed vehicle models and engine audio packs.
