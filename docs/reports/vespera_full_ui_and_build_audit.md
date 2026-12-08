# Project Vespera — Full UI, Button, Layout & Shipping Build Audit

> [!TIP]
> **READY TO RACE:** All 7 live `1920×1080` DX12 screens have zero clipping/overlap, all **96 UE5 + 7 Rust** automated tests pass (`0` failures), and the fresh `Win64 Shipping` build (`V:\VesperaStudio\Builds\Windows\VesperaUE5.exe`) passed live launch smoke verification (`ExitCode=0`).

---

## 1. Visual Verification — All 7 Live `1920×1080` DX12 Screens

````carousel
![Main Menu — Live 3D showcase, 3-car selector, equal-width crimson/obsidian action rows](C:/Users/harsh/.gemini/antigravity/brain/d9d4f042-a1eb-4900-b2d8-aed99f647b4e/ui_audit_main_menu.png)
<!-- slide -->
![Settings & Controls — Zero text clipping, accurate keybinds, manual gearbox & High Lumen defaults](C:/Users/harsh/.gemini/antigravity/brain/d9d4f042-a1eb-4900-b2d8-aed99f647b4e/ui_audit_settings.png)
<!-- slide -->
![Credits & Attributions — Full licensing attribution with clean Return button](C:/Users/harsh/.gemini/antigravity/brain/d9d4f042-a1eb-4900-b2d8-aed99f647b4e/ui_audit_credits.png)
<!-- slide -->
![Pause Menu — Clean modal over paused race, zero Pit Radio overlap, ESC resumes cleanly](C:/Users/harsh/.gemini/antigravity/brain/d9d4f042-a1eb-4900-b2d8-aed99f647b4e/ui_audit_pause_menu.png)
<!-- slide -->
![Factory Setup Pad & Dyno Bay — 4-corner weights on 2 clean lines, ESC rolls out to pit lane](C:/Users/harsh/.gemini/antigravity/brain/d9d4f042-a1eb-4900-b2d8-aed99f647b4e/ui_audit_factory_dyno.png)
<!-- slide -->
![FIA Race Classification — Live podium/grid results with Instant Rematch, Dyno Bay, and Main Menu](C:/Users/harsh/.gemini/antigravity/brain/d9d4f042-a1eb-4900-b2d8-aed99f647b4e/ui_audit_race_finished.png)
<!-- slide -->
![Full Broadcast HUD (BMW M4 GT3) — Start Lights, Pit Radio cleanly docked below, zero overlap, 4-corner thermals & 42-segment arc tach](C:/Users/harsh/.gemini/antigravity/brain/d9d4f042-a1eb-4900-b2d8-aed99f647b4e/ui_audit_full_hud_bmw.png)
````

---

## 2. Verification Report (`verification-loop`)

| Gate | Scope | Result | Evidence |
| :--- | :--- | :---: | :--- |
| **1. Build** | `VesperaUE5Editor` (Dev) + `VesperaUE5` (`Win64 Shipping`) | **PASS** | `Build.bat` `17.3s` + `RunUAT BuildCookRun` `107.8s` (`861` cooked packages, `0` errors) |
| **2. Automated Tests (UE5)** | `VesperaUE5.M0 + M1 + M2 + M3 + UI + KinetiForge` | **PASS** | **96/96 passed** (`91` succeeded, `5` succeededWithWarnings, `0` failed, `0` skipped) |
| **3. Automated Tests (Rust)** | `vespera-telemetry` UDP packet, coach, CSV logger, HTTP server | **PASS** | **7/7 passed** (`cargo test --offline`, `0.00s`) |
| **4. Visual UI Audit** | All 7 Slate menus & Full Broadcast HUD (`1920×1080` DX12) | **PASS** | All 7 PNGs visually inspected; Pit Radio DPI overlap caught & fixed |
| **5. Packaged Launch Smoke** | `V:\VesperaStudio\Builds\Windows\VesperaUE5.exe` (`-NoMenu`) | **PASS** | `SHIPPING_SMOKE_EXIT=0`, fresh `Master.bank` (`309 KB`), `vespera-telemetry.exe`, `LICENSES.txt` |

---

## 3. All 14 UI, Button, Layout & Gameplay Fixes Landed

### Slate Menus & Visual Polish ([VesperaSlateMenu.cpp](file:///V:/VesperaStudio/Project/VesperaUE5/Source/VesperaUE5/VesperaSlateMenu.cpp))
1. **Vibrant Custom Button Style (`GetVesperaButtonStyle`):** Replaced dull CoreStyle button darkening with a `WhiteBrush` style — crisp F1/GT7 crimson (`#D62129`) active/primary buttons, smoked obsidian (`#1C2433`) secondary buttons, and clear hover/press lift.
2. **Main Menu (`780 px`) Live Showcase:** Equal-width `FillWidth` rows across Session, Track, `[1] BMW M4 GT3 (G82) | [2] APEX F1-26 HYBRID | [3] PORSCHE 911 GT3 RS`, Weather, Lighting, and 2-row Action Footer; clicking any car/weather/lighting button updates the live 3D showcase immediately.
3. **Settings & Controls (`780 px`) Zero Clipping:** Shortened cramped labels (`LOW (1400MB) | MEDIUM 60FPS (1800MB) | HIGH LUMEN (2200MB)`, `HUD: FULL [V]`, `UDP: ON`) and aligned all 4 Controls Reference lines 1:1 with [DefaultInput.ini](file:///V:/VesperaStudio/Project/VesperaUE5/Config/DefaultInput.ini).
4. **Factory Setup Pad & Dyno (`470 px`):** Split 4-corner weights onto 2 clean lines (`FL/FR` + `RL/RR`) with zero truncation.
5. **Pause Menu:** Restored `FACTORY SETUP PAD & DYNO [G]` button permanently on all sessions.

### Input, Camera & HUD Fixes ([VesperaBroadcastHUD.cpp](file:///V:/VesperaStudio/Project/VesperaUE5/Source/VesperaUE5/VesperaBroadcastHUD.cpp), [VesperaRaceVehicle.cpp](file:///V:/VesperaStudio/Project/VesperaUE5/Source/VesperaUE5/VesperaRaceVehicle.cpp), [DefaultInput.ini](file:///V:/VesperaStudio/Project/VesperaUE5/Config/DefaultInput.ini))
6. **`ESC` / `P` Unpause Fix:** Set `PauseBind.bExecuteWhenPaused = true` so pressing `ESC` or `P` while paused reliably resumes driving.
7. **Factory Garage `ESC` Rollout Fix:** Pressing `ESC` inside the Factory Dyno Bay now triggers `RollOutToPitLane()` cleanly and resets `ChaseSpringArm` behind the car instead of stranding the vehicle frozen on the scales.
8. **Pit Radio DPI-Safe Positioning:** `DrawPitRadioCommsBar()` hides over modal menus (`Pause/Settings/Credits/Finished`) and automatically drops cleanly beneath the 5 Start Lights / top-right telemetry panel under 125%–150% Windows DPI scaling (`W ≈ 1280px`) — zero overlap anywhere.
9. **HUD Bleed & Typography Cleanup:** Driving HUD stays completely hidden behind `MainMenu`, `Settings` (from menu), `Credits`, `FactorySetupDyno`, and `RaceFinished`; replaced `•` glyphs with clean ASCII `|` separators and tightened bottom-left ribbon (`1/2/3 Car | Q/E Shift | C Cam | G Dyno | V HUD | ESC`).
10. **Live Car Swap Wiring:** `SwitchToRosterClass()` now forwards `CachedCircuit` to the spawned car and preserves `bShowMouseCursor = true` + `FInputModeGameAndUI` when swapping cars from the Main Menu showcase.
11. **Secondary TC Keybinds:** Added `-` (`Hyphen`) and `=` (`Equals`) alongside `;` / `'` for `TcDown` / `TcUp`.

### Restored Gameplay Baseline & Tests
12. **Original Feel + 3-Car Roster + Real Audio + 88-Material Porsche:** BMW M4 GT3 default (`Slot 1`), manual shifting (`Q/E`), Full Broadcast HUD, `HIGH LUMEN 100%`, live `1/2/3` + `G` + `T` shortcuts, original 88-material `SK_Porsche_911_GT3RS` (`368,800` tris), and real-recorded FMOD `Master.bank` (`309,632 B`).
13. **New Automated UI & Controls Test Suite:** Added [VesperaUIAndControlsTests.cpp](file:///V:/VesperaStudio/Project/VesperaUE5/Source/VesperaUE5/Private/Tests/VesperaUIAndControlsTests.cpp) (`VesperaUE5.UI.AllMenusButtonsAndFunctions`) verifying all 6 menu screens, every button callback, `ESC` unpause, settings persistence, and `DefaultInput.ini` bindings.
14. **Fresh Packaged Deliverable:** Rebuilt `V:\VesperaStudio\Builds\Windows\VesperaUE5.exe` + `Telemetry\vespera-telemetry.exe` + `LICENSES.txt` and archived debug `.pdb`s into `V:\VesperaStudio\Cache\SymbolArchive\`.

---

## 4. What To Do Next (Prioritized Roadmap)

| Priority | Action | Effort | Payoff |
| :---: | :--- | :---: | :--- |
| **1 (Now)** | **Playtest the fresh packaged build** (`V:\VesperaStudio\Builds\Windows\VesperaUE5.exe`): click through Main Menu → Settings → `START SESSION`, test `1/2/3` car swap, `Q/E` manual shifting, `G` Dyno Bay (`ESC` roll-out), `ESC` pause/resume, and finish a 3-lap Quick Race. | **10 min** | Confirms your real feel, audio, Porsche visuals, and every button on your screen. |
| **2 (Next)** | **Live Telemetry Companion Check:** Run `V:\VesperaStudio\Builds\Windows\Telemetry\vespera-telemetry.exe` alongside the game and open `http://127.0.0.1:8080` to verify live UDP race telemetry & AI coach tips. | **5 min** | Verifies the full 2-screen pit-wall experience. |
| **3 (When Ready for Public Release)** | **Commercial Real-Engine Audio Pack (`\$90–\$250`):** Replace the non-commercial FMOD 190E dyno example loops with commercially licensed Porsche Flat-6 + GT3 S58/V8 recordings before any public/Steam/Itch distribution. | **2–4 hrs** | Gives each car a distinct, legally cleared commercial engine signature. |
| **4 (Optional Dev Hardware)** | **Upgrade HP Victus RAM (`16 GB → 32 GB DDR4-3200 2×16 GB SO-DIMM`):** Eliminates UBT/Cook memory throttling (`max parallel actions capped to 3`) and cuts Shipping package time roughly in half. | **30 min** | Faster daily UE5 editor + packaging workflow. |
| **5 (Milestone M4.4)** | **External 6-Driver Playtest:** Hand the `Builds\Windows` zip to 3–6 friends and log first-time fun, lap times, and "want another go" feedback. | **1 weekend** | Validates real player fun & difficulty balance. |
