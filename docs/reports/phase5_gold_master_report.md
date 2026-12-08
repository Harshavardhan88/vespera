# Project Vespera — Phase 5 Gold Master Report

**Build:** Win64 Shipping Standalone (`UE 5.5.4` + `KinetiForge 240Hz` + `FMOD Studio 2.03.15` + `Rust 120Hz UDP Telemetry Coach`)  
**Archive:** [VesperaUE5.exe](file:///V:/VesperaStudio/Builds/Windows/VesperaUE5.exe) · [vespera-telemetry.exe](file:///V:/VesperaStudio/Builds/Windows/Telemetry/vespera-telemetry.exe)  
**Creative Direction:** 100% grounded European motorsport realism — zero XP/reward popups, zero sci-fi tropes, zero slow-motion aids.

---

## Visual Verification (RTX 4050 DX12 · Native 100% Resolution)

````carousel
![Pit Straight Starting Grid & Stage 7 Frosted-Glass Broadcast HUD](C:/Users/harsh/.gemini/antigravity/brain/d9d4f042-a1eb-4900-b2d8-aed99f647b4e/phase5_gold_pitstraight_hud.png)
<!-- slide -->
![Wet Storm Rain — Overcast Sky, Optical Falling Rain, Rippling Puddles & Auto-On Laser Headlights](C:/Users/harsh/.gemini/antigravity/brain/d9d4f042-a1eb-4900-b2d8-aed99f647b4e/phase5_premium_wet_storm_rain.png)
<!-- slide -->
![Floodlit Night — Boosted Alpine Moonlight, 440k Trackside Floodlights & 680k 195m Laser Headlights](C:/Users/harsh/.gemini/antigravity/brain/d9d4f042-a1eb-4900-b2d8-aed99f647b4e/phase5_premium_night_headlights.png)
<!-- slide -->
![Pit Bay 0 Interactive 3D Factory Setup Pad, Optical Alignment Lasers & Axle-Hub Dynamometer](C:/Users/harsh/.gemini/antigravity/brain/d9d4f042-a1eb-4900-b2d8-aed99f647b4e/phase5_gold_factory_dyno_bay.png)
<!-- slide -->
![Turn 1 Golden Sunset Vista — Class-A BMW M4 GT3 Rear 3/4, OLED Blades & Rubber Groove](C:/Users/harsh/.gemini/antigravity/brain/d9d4f042-a1eb-4900-b2d8-aed99f647b4e/phase5_gold_turn1_sunset.png)
<!-- slide -->
![Lived-In FIA Paddock Bays, Pit-Wall Telemetry Monitors & Painted Service Boxes](C:/Users/harsh/.gemini/antigravity/brain/d9d4f042-a1eb-4900-b2d8-aed99f647b4e/phase5_stage3_paddock_bays.png)
````

---

## Completed Phase 5 Stages

| Stage | Scope Delivered | Verification |
| :--- | :--- | :--- |
| **1. Hero Car Studio Finish & Camera** | Welded `SK_BMW_M4_GT3` (`564,793 → 170,998` verts, Class-A `44°` creases), split CSL yellow DRL + crimson OLED taillights behind Fresnel smoked lenses, recessed `3.8 Hz` FIA rain light, `550–900°C` glowing ceramic rotors, live aero-flex `RearWing` bone, soft Gaussian underbody contact AO, hero chase framing (`66°→84°` speed FOV, G-pull, kerb shake), `RAW PRO` (`F8`). | Verified on DX12 GPU (`phase5_gold_pitstraight_hud.png`, `phase5_gold_turn1_sunset.png`). |
| **2. Cinema Lighting & Alpine Horizon** | Smooth `15,360`-tri 360° Alpine range (`M_Alpine_HorizonRange`), continuous ideal-line glossy rubber groove (`SM_VesperaGP_RubberGroove`), `21,400` Nanite photogrammetry foliage/rock instances, centerline-seamed `M_GP_Asphalt_2K`, volumetric `SecondFogData` valley mist, `17.5°` late-afternoon sun + `LocalExposure`. | Verified on DX12 GPU (`phase5_stage3_turn1_alpine_clean.png`). |
| **3. Lived-In FIA Paddock & Persistent Wear** | 8-bay pit complex (`SM_VesperaGP_PaddockDetails`: shutters, illuminated bay headers, slick racks, tool chests, overhead air booms, pit-wall telemetry monitors, painted pit boxes, `P1–P8` grid stencils, crowd tiers, 6 marshal towers), 14 live dynamic FIA LED flag panels (`GREEN/YELLOW/BLUE/RED`), and cross-session `VesperaTrackWear.json` lockup skids, barrier scrapes & `-22%` grip gravel spills. | Verified on DX12 GPU (`phase5_stage3_paddock_bays.png`). |
| **4. Dynamic VFX, Rain & Neuro-Adrenaline** | 32 camera-facing volumetric tire smoke / gravel dust / wet roostertail cards, 14 F1 titanium floor sparks, twin exhaust backfire flame cones + warm asphalt flash light, live `WET` rain veil, and pure neurophysiological Adrenaline response (FMOD auditory exclusion `-7.5 dB` + `180 ms` acoustic release snap + `30 ms` vestibular pre-slip cue — zero slow-mo, zero popups). | Compiled cleanly & wired into `VesperaRaceVehicle`. |
| **5. 3D Factory Setup Pad & Axle-Hub Dyno** | Pit Bay 0 sealed epoxy slab, 4 CNC billet load-cell scales (`LF/RF/LR/RR kg + Cross%`), blazing red optical alignment lasers, twin crimson direct-mount axle-hub dynamometer pods, live 3D ride-height / camber / wing / spring / ECU tuning, `4.6s` loaded dyno pull with live HP/Nm peak readout, and seamless Pit Lane rollout. | Verified on DX12 GPU (`phase5_gold_factory_dyno_bay.png`). |
| **6. Grounded 72H Weekend, AI & Rust Coach** | *"The Last 72 Hours of Vespera"* (`Friday Damp Shakedown → Saturday Qualifying → Sunday Feature`), 3 telemetry-reactive Pit-Radio voices (**Heinrich, Nadia, Marco**), persistent physical carbon repair scar (`+18 kg` ballast until rebuilt in Bay 01), physics-verified Racecraft AI (legal divebombs on early brakers, inside defense, switchbacks, tire overheat errors), and dual-path Rust 120Hz UDP Coach (`coach.rs`). | Compiled cleanly; Rust Coach dual-write verified (`269,824` bytes). |
| **7. Frosted-Glass Broadcast HUD & Optics** | Multi-layered smoked frosted-glass HUD: 42-segment curved arc tachometer, overhead car-silhouette 4-corner tire/brake thermals, 2D G-force circle plot, animated diverging live delta bar, FIA `GRID/GREEN/YELLOW/BLUE/RED` flag pill, Pit-Radio comms bar with live waveform, and toggleable real Broadcast/Helmet-Cam Optics (`O`). | Verified on DX12 GPU (`phase5_gold_pitstraight_hud.png`). |

---

## Controls & Launch Flags

| Input | Action | Input | Action |
| :--- | :--- | :--- | :--- |
| `W / S` | Throttle / Progressive Trail-Brake | `G` | Enter / Exit Pit Bay 0 Factory Setup & Dyno Bay |
| `A / D` | Speed-Sensitive Motorsport Steering | `H` | Toggle Clean Zero-HUD Mode |
| `Q / E` | Sequential Downshift / Upshift | `F8` | Toggle `RAW PRO` (TC/ABS/Assists/HUD Off) |
| `C` | Cycle Camera (`Chase / Cockpit / Hood-TCam / TV`) | `O` | Toggle Real Broadcast / Helmet-Cam Optics |
| `T` | Toggle Live `DRY / WET` Track & Rain | `[ / ]` | Live Brake Bias Forward / Rearward |
| `L` | Cycle Time of Day (`Day / Sunset / Night`) | `; / '` | Live Traction Control Map Down / Up |
| `B` | F1 ERS / MGU-K Overtake Deploy (Hold) | `F` | Toggle Rear Wing DRS |
| `1 / 2 / 3` | Quick Switch (`BMW M4 GT3 / Apex F1-26 / 911 GT3 RS`) | `ESC` | Pause / FIA Session & Settings Menu |

- **CLI Flag:** Launch with `-Garage` (`VesperaUE5.exe -Garage`) to boot directly into Pit Bay 0's 3D Factory Setup Pad & Axle-Hub Dynamometer.

---

## Build, Performance & Storage Metrics

| Metric | Verified Result |
| :--- | :--- |
| **Shipping Package (`RunUAT BuildCookRun`)** | `ExitCode = 0` in `150.19 s` · `837` cooked packages · `540.4 MB` total Paks |
| **Bootstrap Launcher** | `V:\VesperaStudio\Builds\Windows\VesperaUE5.exe` (`168,448` bytes) |
| **Win64 Shipping Executable** | `V:\VesperaStudio\Builds\Windows\VesperaUE5\Binaries\Win64\VesperaUE5-Win64-Shipping.exe` (`147,943,424` bytes) |
| **Rust 120Hz Telemetry Coach** | `V:\VesperaStudio\Builds\Windows\Telemetry\vespera-telemetry.exe` (`269,824` bytes, dual-path JSON output) |
| **Shipping 45s Smoke-Boot Test** | Passed (`EXITED_EARLY_45S = False`, `ALIVE_AFTER_45S = True`, `0` new crash folders, verified writes on `V:`) |
| **1080p CSV Profile (Editor `-game`, 6-Car P6 Grid)** | **`57.67 FPS`** avg (`17.340 ms`) · **`39.60 FPS`** 1%-low (`25.254 ms`) · `GPUTime = 15.991 ms` (`62.5 FPS` GPU-side) · `GameThread = 6.627 ms` · `RenderThread = 17.042 ms` · `RHIThread = 9.466 ms` (`750` frames analyzed after 150-frame warmup at `1920×1080`, `r.ScreenPercentage 100`) |
| **Packaged Save Directory Junction** | `C:\Users\harsh\AppData\Local\VesperaUE5` → Junction to `V:\VesperaStudio\UserData\VesperaUE5` |
| **C: Drive Footprint (`UnrealEngine` / Build Tools)** | `AppData\Local\UnrealEngine`: `10.17 MB` · `UAT Logs`: `7.05 MB` · `UnrealBuildTool`: `2.89 MB` |
| **V: Drive Remaining Free Space** | `186.13 GB` free |

---

## How to Run

1. **Launch the Game:** Double-click [VesperaUE5.exe](file:///V:/VesperaStudio/Builds/Windows/VesperaUE5.exe). All saves, lap records, settings, and persistent track wear route through the junction onto `V:\VesperaStudio\UserData\VesperaUE5`.
2. **Start Live Telemetry & Corner Coach (Optional):** Run [vespera-telemetry.exe](file:///V:/VesperaStudio/Builds/Windows/Telemetry/vespera-telemetry.exe) before or during driving.
   - Live browser dashboard: `http://127.0.0.1:20778/`
   - JSON Coach API: `http://127.0.0.1:20778/api/coach`
   - After completing a flying lap, corner-by-corner braking/apex callouts automatically appear inside Pit Bay 0's Factory Garage Debrief (`G`).

---

## Known Limits

- **FPS Benchmark Scope:** The `57.67 FPS` avg (`15.991 ms` GPU / `17.042 ms` RenderThread) CSV measurement was captured on the heaviest 6-car P6 starting-grid view inside Development `UnrealEditor.exe -game -RenderOffScreen` (which includes Development RenderThread overhead, CSV profiling, and offscreen readback not present in `VesperaUE5-Win64-Shipping.exe`). Shipping frame rate was not separately instrumented with an external frame-time hook.
- **Residual `C:` System Files:** UE build tool logs (`7.05 MB` UAT logs, `2.89 MB` UBT, `10.17 MB` `AppData\Local\UnrealEngine`) and the OS-managed NVIDIA driver shader cache remain on `C:`. All Project Vespera assets, DDC, cooked Paks, builds, Rust toolchain, and game saves live on `V:`.
- **Post-Phase 5 Backlog:** **Blackout Elimination** mode remains deferred to post-Phase 5 as locked in the specification.
