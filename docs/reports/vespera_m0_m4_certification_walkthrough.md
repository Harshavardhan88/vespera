# Project Vespera — Milestones M0–M4 Certification Walkthrough

**Packaged Shipping Build:** [VesperaUE5.exe](file:///V:/VesperaStudio/Builds/Windows/VesperaUE5.exe) (`UE 5.5.4` · `Win64 Shipping` · `IoStore Compressed` · `532.40 MiB`)  
**Companion Telemetry Server:** [vespera-telemetry.exe](file:///V:/VesperaStudio/Builds/Windows/Telemetry/vespera-telemetry.exe) (`Rust Release` · `VSP2/VSP1`)  
**Attribution & License Manifest:** [LICENSES.txt](file:///V:/VesperaStudio/Builds/Windows/LICENSES.txt)  
**Target Hardware Certified:** HP Victus 15-fa1xxx (`i7-13620H`, `16 GB DDR4`, `NVIDIA RTX 4050 Laptop 6 GB VRAM`, AC Power, Native `1920×1080`)

---

## 1. Live `Win64 Shipping` Hardware Certification (`M4.3`)

Measured directly on the freshly packaged [VesperaUE5.exe](file:///V:/VesperaStudio/Builds/Windows/VesperaUE5.exe) (`MEDIUM 60FPS` default preset, native `1920×1080`, 6-car Porsche 911 GT3 RS Cup field, 4 s warmup + 30 s active racing):

| Certification Metric | Pre-M0 Baseline | M4.3 Target | Measured `Win64 Shipping` | Verdict |
| :--- | :---: | :---: | :---: | :---: |
| **Dry 6-Car Median Frame Time** | `16.57 ms` (`60.4 FPS`) | `<= 15.0 ms` | **`9.406 ms` (`106.3 FPS`)** | **PASS** (`-5.6 ms` headroom) |
| **Dry 6-Car p95 Frame Time** | `46.03 ms` (VRAM cliff) | `<= 16.67 ms` | **`13.373 ms` (`74.8 FPS`)** | **PASS** (`p99 = 15.682 ms`) |
| **Wet + Floodlit Night Median** | — | `<= 15.0 ms` | **`8.911 ms` (`112.2 FPS`)** | **PASS** |
| **Wet + Floodlit Night p95** | — | `<= 18.5 ms` | **`11.399 ms` (`87.7 FPS`)** | **PASS** (`p99 = 13.036 ms`) |
| **Warm Hitches (`> 33.3 ms`)** | Frequent spillover | `0` | **`0` / `6,419` warm frames** | **PASS** |
| **Peak Dedicated VRAM (Per-Process)** | `5,892 MiB` (`99.5%`) | `<= 4,600 MiB` | **`1,987.1 MiB`** (`-3.9 GB`) | **PASS** (`2.6 GB` headroom) |

> [!NOTE]
> Even with an unrelated background `llama-server` process occupying `4,090.8 MiB` on the RTX 4050 during the Shipping run, `VesperaUE5-Win64-Shipping.exe` stayed under **`1,987.1 MiB`** dedicated VRAM and held **`> 106 FPS`** median with **`0`** hitches across both Dry and Wet+Night races.

---

## 2. Automated Verification Gate Results (`108/108` Passing)

| Suite | Scope Verified | Result |
| :--- | :--- | :---: |
| **UE5 + KinetiForge Automation** (`M0+M1+M2+M3+KinetiForge`) | Scalability CVars, S1→S2→S3 lap validation & versioned saves, 992 GT3 RS physics/mass/PDK/thermals, thread-safe Chaos bridge, multi-car AI Turn 1 occupancy, and all 90 restored KinetiForge physics tests | **`95/95` Passed (`0` Failed)** |
| **Rust Telemetry (`cargo test --offline`)** | `VSP2`/`VSP1` packet parsing, `is_finite()` NaN rejection, `30/60/120 Hz` timestamp-delta coach parity, invalid-lap reset, and bounded HTTP socket deadlines | **`7/7` Passed (`0` Failed)** |
| **Python Portable Paths (`test_vespera_paths.py`)** | `VESPERA_ROOT` portability, zero hardcoded `H:\` / `V:\` leakage, SHA-256 lock verification & ZipSlip guard | **`6/6` Passed (`0` Failed)** |
| **Packaged Distribution Hygiene** | `Master.strings.bank` zero `190E` check; zero `.pdb` files in `Builds\Windows` (archived to `V:\VesperaStudio\Cache\SymbolArchive\`); `LICENSES.txt` + release `vespera-telemetry.exe` present | **100% Verified** |

---

## 3. Live `1920×1080` DX12 Visual Verification Gallery (`M3` Sign-Off)

````carousel
![Dry 6-Car Porsche 911 GT3 RS (992) One-Make Cup Grid on Pit Straight — 6 distinct clearcoat liveries, 12 consolidated PBR slots, Race Essential HUD, textured Start Gantry, 1,997 MiB VRAM](C:/Users/harsh/.gemini/antigravity/brain/d9d4f042-a1eb-4900-b2d8-aed99f647b4e/m3_dry_pitstraight_6cup.png)
<!-- slide -->
![Turn 1 & Alpine Horizon — Guards Red 992 GT3 RS with carbon roof and OLED lightbar, smooth 84k-tri Dolomite Alpine ridge, zero faceted pyramids, zero debug cubes](C:/Users/harsh/.gemini/antigravity/brain/d9d4f042-a1eb-4900-b2d8-aed99f647b4e/m3_turn1_alpine_clean.png)
<!-- slide -->
![Pit Bay 0 Interactive Factory Dyno — Guards Red 992 GT3 RS on billet corner-weight scales with exposed carbon hood ducts, clear tinted glass interior, axle-hub dyno pods, and red alignment lasers](C:/Users/harsh/.gemini/antigravity/brain/d9d4f042-a1eb-4900-b2d8-aed99f647b4e/m3_pitbay0_dyno_porsche.png)
<!-- slide -->
![Floodlit Night Quick Race — High-intensity LED headlights across all 6 Cup Porsches, glowing crimson OLED lightbars and FIA rain strobes, fully textured Start Gantry with zero WorldGridMaterial](C:/Users/harsh/.gemini/antigravity/brain/d9d4f042-a1eb-4900-b2d8-aed99f647b4e/m3_night_floodlit.png)
<!-- slide -->
![Wet Storm Quick Race — Mirror-like wet tarmac SSR reflections of liveries, start lights, and headlights paired with subtle M_Vespera_RainStreaks_V3 optical rain and zero 2D white canvas lines](C:/Users/harsh/.gemini/antigravity/brain/d9d4f042-a1eb-4900-b2d8-aed99f647b4e/m3_wet_storm_3drain.png)
````

---

## 4. Key Changes Landed Across `M0` → `M4`

- **`M0` (Scalability, VRAM & Tests):** Fixed cold-boot `GraphicsQualityPreset` enforcement in [VesperaGameInstance.cpp](file:///V:/VesperaStudio/Project/VesperaUE5/Source/VesperaUE5/VesperaGameInstance.cpp) and [DefaultScalability.ini](file:///V:/VesperaStudio/Project/VesperaUE5/Config/DefaultScalability.ini), reverted `NeverStream` on large env maps, restored all 90 `KinetiForgeTests` in an `UncookedOnly` module, and standardized studio scripts via [vespera_paths.py](file:///V:/VesperaStudio/Tools/vespera_paths.py).
- **`M1` (Race Rules, Onboarding & Rust Coach):** Enforced monotonic `S1 -> S2 -> S3` checkpoint bitmask + `>= 98%` arc-length + universal 4-wheels-off validation with versioned `BestLap_Slot*.json` migration, synchronized authoritative weather across all 6 vehicles, locked sandbox keys during `Countdown`/`QuickRace`, defaulted new players to **Auto-PDK** with seamless `Q/E` paddle override + in-menu Controls & Credits screens, and upgraded [coach.rs](file:///V:/VesperaStudio/Rust/vespera-telemetry/src/coach.rs) / [packet.rs](file:///V:/VesperaStudio/Rust/vespera-telemetry/src/packet.rs) / [http_server.rs](file:///V:/VesperaStudio/Rust/vespera-telemetry/src/http_server.rs).
- **`M2` (Certified 992 GT3 RS Rig, Physics & Clean Flat-6 Audio):** Re-rigged `SK_Porsche_911_GT3RS` (`29` invalid CSR2/manual/Turbo-S nodes stripped, staggered `20"` F / `21"` R wheels, `88 -> 12` consolidated PBR materials under `/Game/Vehicles/Porsche_911_GT3RS/M2PBR`, `3` LODs), calibrated factory `525 PS / 465 Nm / 9,000 RPM` 7-speed PDK + `860 kgf @ 285 km/h` aero + unified `ComputeEffectiveVehicleMassKg()` (`39/61` scales) + live brake-bias rotor heat + rigid-body barrier scar trigger (`OnComponentHit`), and replaced all prohibited `190E` files with a 100% first-party physical 1D waveguide `1-6-2-4-3-5` Flat-6 `Master.bank`.
- **`M3` (Visuals, Thread-Safe Chaos & 6-Car AI):** Rebuilt smooth `SM_VesperaGP_MountainRing`, fixed mirrored hoarding UVs + `"VESPERA CERAMIC"` branding, replaced 2D canvas rain with subtle 3D `M_Vespera_RainStreaks_V3` + AI spray plumes, shipped the **Race Essential HUD** (`V` toggle) + 6 Cup liveries, eliminated worker-thread `UObject*` dereferences in [VehicleSuspensionContactBridge.cpp](file:///V:/VesperaStudio/Project/VesperaUE5/Plugins/KinetiForge/Source/KinetiForge/Private/VehicleSuspensionContactBridge.cpp), and added multi-car lateral occupancy + Lap 1 Turn 1 divebomb suppression in [VesperaAIController.cpp](file:///V:/VesperaStudio/Project/VesperaUE5/Source/VesperaUE5/VesperaAIController.cpp).
- **`M4` (Shipping Package & Certification):** Packaged `Win64 Shipping`, archived all `.pdb` symbols out of `Builds\Windows`, verified `LICENSES.txt` + zero `190E` in cooked banks, and certified `1080p60` / `<= 4,600 MiB` VRAM on hardware.

---

## 5. Remaining Human Gate (`M4.4`) & Launch Commands

All engineering, asset, audio, packaging, and hardware certification gates are **complete**. The only open checklist item is **`M4.4`** (live 6-driver human playtest):

- **Play the certified Shipping build:**
  ```powershell
  & "V:\VesperaStudio\Builds\Windows\VesperaUE5.exe"
  ```
- **Optional live telemetry coach (companion web dashboard at `http://127.0.0.1:20778`):**
  ```powershell
  & "V:\VesperaStudio\Builds\Windows\Telemetry\vespera-telemetry.exe"
  ```
- **User Records Preserved:** Original personal bests and settings remain backed up at [user_records_backup_pre_m0](file:///C:/Users/harsh/.gemini/antigravity/brain/d9d4f042-a1eb-4900-b2d8-aed99f647b4e/scratch/user_records_backup_pre_m0/) and intact in your live `Saved` directory.
