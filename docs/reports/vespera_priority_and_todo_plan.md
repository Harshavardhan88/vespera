# Project Vespera — Master Priority List & Execution To-Do Plan

**Status:** Milestones `M0`–`M4.3` Executed, Verified & Certified (`Win64 Shipping` 1080p60 Ready; `M4.4` Human Playtest Ready)  
**Active Project:** [VesperaUE5.uproject](file:///V:/VesperaStudio/Project/VesperaUE5/VesperaUE5.uproject) (`UE 5.5.4` · `KinetiForge` · `FMOD 2.03.15` · `Rust Telemetry`)  
**Governing Plans Checked & Reconciled:**
1. [vespera_technical_director_review.md](file:///C:/Users/harsh/.gemini/antigravity/brain/d9d4f042-a1eb-4900-b2d8-aed99f647b4e/vespera_technical_director_review.md) *(Latest 26-issue technical & performance audit + Milestones M0–M4)*
2. [vespera_visual_evolution_comparison.md](file:///C:/Users/harsh/.gemini/antigravity/brain/d9d4f042-a1eb-4900-b2d8-aed99f647b4e/vespera_visual_evolution_comparison.md) *(Latest visual regression diagnosis across Turn 1, Wet Rain, Night & Dyno Bay)*
3. [phase5_vespera_gold_master_spec.md](file:///C:/Users/harsh/.gemini/antigravity/brain/d9d4f042-a1eb-4900-b2d8-aed99f647b4e/phase5_vespera_gold_master_spec.md) & [ue5_production_plan.md](file:///C:/Users/harsh/.gemini/antigravity/brain/d9d4f042-a1eb-4900-b2d8-aed99f647b4e/ue5_production_plan.md) *(Locked creative mandate & 60 FPS RTX 4050 guardrails)*
4. [vespera_ciso_security_audit_report.md](file:///C:/Users/harsh/.gemini/antigravity/brain/d9d4f042-a1eb-4900-b2d8-aed99f647b4e/vespera_ciso_security_audit_report.md) *(Deferred distribution hardening; only zero-cost local code guards folded into M0/M1/M3)*

> [!IMPORTANT]
> **Non-Deviation Charter (Strict Scope Guardrails):**
> - **Keep Existing Stack:** Stay on **UE 5.5.4 + KinetiForge + FMOD Studio 2.03.15 + Rust** inside `V:\VesperaStudio` (`C:` clean; `H:\game 0 ]` read-only donor archive). Do **not** migrate to UE 5.6.
> - **Creative Mandate Preserved:** 100% grounded European motorsport realism. **Never** reintroduce arcade XP/bounty/gem popups, slow-motion aids, Phantom Car #00 tropes, or Asymmetric Predator. *Blackout Elimination* stays strictly in the Post-M4 backlog.
> - **Hardware Target Floor:** Native `1920×1080` on `RTX 4050 6 GB` (`p95 <= 16.67 ms` dry, `p95 <= 18.5 ms` wet/night, `0` warm hitches `> 33.3 ms`, dedicated VRAM `<= 4,600 MiB`).
> - **Zero Blind Shipping:** Preserve user saves (`BestLap_Slot1..3.json`, `VesperaSettings.json`) via isolated test paths/versioned migration, and verify every visual/performance gate with live DX12 GPU captures.

---

## 0. Skills Governance Matrix (How Our Skills Enforce Execution)

| Skill Activated | Source Path | Exact Role in This Plan |
| :--- | :--- | :--- |
| **ECC `tdd-workflow` & `cpp-testing`** | [tdd-workflow](file:///C:/Users/harsh/.gemini/library/ecc/skills/tdd-workflow/SKILL.md) · [cpp-testing](file:///C:/Users/harsh/.gemini/library/ecc/skills/cpp-testing/SKILL.md) | Enforces `Plan Task -> Failing Test (RED) -> Minimal Fix (GREEN) -> Refactor` across UE5 Automation Tests (`KinetiForgeTests` + `VesperaUE5` specs) and `cargo test --offline`. |
| **ECC `cpp-coding-standards`** | [cpp-coding-standards](file:///C:/Users/harsh/.gemini/library/ecc/skills/cpp-coding-standards/SKILL.md) | Enforces C++20 Core Guidelines in `Source/VesperaUE5`: `const`/`constexpr` over magic numbers (`Con.1–5`, `ES.45`), `enum class` (`Enum.3`), RAII & thread-safe Chaos particle handles without worker `UObject*` races (`CP.2`, `CP.20`). |
| **ECC `rust-patterns`** | [rust-patterns](file:///C:/Users/harsh/.gemini/library/ecc/skills/rust-patterns/SKILL.md) | Enforces zero `.unwrap()` in `vespera-telemetry`, `is_finite()` boundary parsing (*Parse, don't validate*), bounded `16`-worker HTTP pool with socket deadlines, and atomic temp-file + `fs::rename` output. |
| **ECC `verification-loop`** | [verification-loop](file:///C:/Users/harsh/.gemini/library/ecc/skills/verification-loop/SKILL.md) | Mandatory 6-gate sign-off at the end of every milestone (`Build -> DataValidation -> CVar/Shader Lint -> Automated Tests -> License/Path Scan -> Live RTX 4050 DX12 Target Acceptance`). |
| **ECC `plan-orchestrate`** | [plan-orchestrate](file:///C:/Users/harsh/.gemini/library/ecc/skills/plan-orchestrate/SKILL.md) | Encodes self-contained, scope-locked `[Plan: ...#step-N]` execution prompts in Section 4 so no future session can widen scope or skip acceptance checks. |
| **Design `design-taste-frontend`** | [SKILL.md](file:///C:/Users/harsh/.gemini/config/skills/taste-skill/SKILL.md) | Applies anti-slop visual & UI rules across Slate Menus, Broadcast HUD, Track Signage, and the `127.0.0.1:20778` Telemetry Web UI: **fact agreement** (`fact-agree` between UI copy and C++ specs), equal edges, one visual system, decluttered Race HUD hierarchy, and zero untextured/mirrored/placeholder visuals. |

---

## 1. Master Priority List (`P0` → `P3`, Ranked by Impact)

### Priority `P0` — Critical Blockers (VRAM Cliff, Broken Scalability & Legal Audio Blocker)
*Nothing else is safe to ship or benchmark until these three items are resolved.*

1. **`P0-1` · Fix Cold-Boot Scalability Override & Restore True Lumen Tier (`ISS-02` — `M0`)**
   - **Why #1:** Cold launches silently run hidden UE5 constructor `Epic` (`sg.* = 3`, `r.Streaming.PoolSize = 3200 MB`), overflowing `6 GB` VRAM—while clicking `SAVE & BACK` in Settings clamps GI/Reflections to `1`, permanently killing Lumen even on `HIGH`.
   - **Target Files:** [VesperaGameInstance.cpp](file:///V:/VesperaStudio/Project/VesperaUE5/Source/VesperaUE5/VesperaGameInstance.cpp), [DefaultScalability.ini](file:///V:/VesperaStudio/Project/VesperaUE5/Config/DefaultScalability.ini), [DefaultEngine.ini](file:///V:/VesperaStudio/Project/VesperaUE5/Config/DefaultEngine.ini).
2. **`P0-2` · Eliminate the `5,892 / 5,920 MiB` (`99.5%`) RTX 4050 VRAM Spillover Cliff (`ISS-03` — `M0` + `M2`)**
   - **Why #2:** Six `368,800`-tri / `88`-material 992 GT3 RS meshes (`528` draw sections/pass) + `NeverStream` 2K/4K textures push VRAM over `5,920 MiB`, collapsing `60.4 FPS` (`16.57 ms`) down to `21.7 FPS` (`46.03 ms`).
   - **Target Files/Assets:** `DefaultScalability.ini` (`PoolSize = 1600–1800 MB`), revert `NeverStream` on large env maps (`M0`), merge `SK_Porsche_911_GT3RS` `88 -> <= 12` materials, and build `LOD1 (65k)` / `LOD2 (22k)` for the 5 AI cars (`M2`).
3. **`P0-3` · Replace Non-Redistributable FMOD `190E` Example Loops with Authentic Flat-6 Audio (`ISS-01` — `M2`)**
   - **Why #3:** All 12 `veh_car_engine_190E_*.ogg` files violate [FMOD LICENSE.TXT](file:///V:/VesperaStudio/FMOD/LICENSE.TXT#L71-L80) Clause `1.4(i)` (*"not to be redistributed"*) and make a `9,000 RPM` Flat-6 (`3x` firing order) sound like a pitch-shifted 4-cylinder (`2x` order).
   - **Target Files/Assets:** [fmod_build_vespera_banks.js](file:///V:/VesperaStudio/Tools/fmod_build_vespera_banks.js), `VesperaAudio.fspro`, `Master.bank` (using licensed 992 Flat-6 pack `\$90–\$250`, or explicitly labelled 6-cylinder `EngineSim` render bank `\$0` bridge).

---

### Priority `P1` — High-Impact Race Integrity, Onboarding, Car Authenticity & Visual Regressions
*Fixes everything that breaks gameplay trust, first-time usability, physics realism, and visual polish.*

4. **`P1-1` · Lock Authoritative Session State Machine, Circuit Binding & Synchronized Weather (`ISS-08`, `ISS-09`, `ISS-11`, `ISS-12` — `M1`)**
   - Inject `AVesperaCircuitSpline` before `PlayerCar` start (`ISS-08`); broadcast `bWetWeather` authoritatively to all 6 cars + tarmac MIDs + `RainVeilMesh` (`ISS-09`); block `G` Factory Garage teleport and `1/2/3` car-swapping during `Countdown` and `QuickRace` (`ISS-11`); keep trailing AI finishing laps with smooth spline-bin time gaps after player crosses the line (`ISS-12`).
5. **`P1-2` · Enforce `S1 → S2 → S3` Checkpoint Lap Validation & Versioned Personal Bests (`ISS-06`, `ISS-07` — `M1`)**
   - Require forward monotonic `S1 -> S2 -> S3` sector bitmask + `>= 98%` forward arc-length; enforce 4-wheels-off track limits universally for PB eligibility; add `SchemaVersion / TrackHash / SpecHash / Weather` to `BestLap_Slot*.json` and quarantine existing partial-bin records (`27.39 s`, `54.12 s`, `65.16 s`) into `LegacyUnverified/` without deleting user data.
6. **`P1-3` · Unblock First-Time Players with Default Auto-PDK Shifting, Controls Card & Honest UI Copy (`ISS-10` + Label Mismatches — `M1`)**
   - Default new profiles to **Automatic PDK Shifting** (with instant `Q/E` / `LB/RB` manual override + Settings toggle), add an in-menu Controls Reference card + HUD upshift cue, scope Milestone 1 UI cleanly around the **992 GT3 RS One-Make Cup**, and fix dishonest menu copy (`120Hz Chaos / 240Hz Drivetrain`, real UDP tick rate, real Proving Ground dimensions).
7. **`P1-4` · Calibrate 2023 Porsche 911 GT3 RS (992) Physics, Re-Rig Staggered Wheels & Fix False Crash Scar (`ISS-04`, `ISS-05`, `ISS-13` — `M2`)**
   - Remove hardcoded `530 Nm` (`594 PS`), `+70%` downforce, and `2.40 mu` F1-grip overrides in [VesperaRaceVehicle.cpp](file:///V:/VesperaStudio/Project/VesperaUE5/Source/VesperaUE5/VesperaRaceVehicle.cpp); match published 992 GT3 RS data (`525 PS @ 8,500 rpm`, `465 Nm @ 6,300 rpm`, exact 7-speed PDK `3.75..0.84 × 4.27`, `860 kgf @ 285 km/h`, `1.44/1.50 mu`, `0–100` in `3.2 s`, `296 km/h` Vmax); re-rig staggered `20"` F / `21"` R wheels & strip `CSR2` badge / manual clutch pedal; compute crash G from rigid-body `ChassisCollider` + `OnComponentHit` wall impulse instead of airborne wheel speed (`ISS-13`).
8. **`P1-5` · Fix All Screenshot-Verified Visual Regressions across Turn 1, Rain, Night, Dyno & HUD (`ISS-15` — `M3`)**
   - Smooth normals + DEM rock detail on `SM_VesperaGP_MountainRing` (no flat-shaded pyramids); fix mirrored right-side hoarding UV (`"OBRAC OBMERB"`) and replace trademark `"BREMBO"` with `"VESPERA CERAMIC"`; hide the 4 Turn 1 black debug cubes; replace 2D white Canvas rain lines (`DrawOpticalRainOverlay`) with world-space 3D rain sheets, wet asphalt SSR/roughness, and AI tire spray; force `EnsureIsComplete()` on Start Gantry & pit boxes in Night mode; apply PBR workshop materials to Pit Bay 0 dyno pods/cabinets; add decluttered **Race Essential HUD** preset + 6 distinct grid liveries/numbers.
9. **`P1-6` · Make Chaos Async Suspension Contact Lookup Thread-Safe (`ISS-14` — `M3`)**
   - Replace worker-thread `UPrimitiveComponent*` / `UPhysicalMaterial*` dereferences in [VehicleSuspensionContactBridge.h](file:///V:/VesperaStudio/Project/VesperaUE5/Plugins/KinetiForge/Source/KinetiForge/Public/VehicleSuspensionContactBridge.h) with physics-thread `FChaosPhysicsMaterial` particle handles so car teardown/GC can never race async physics ticks.

---

### Priority `P2` — Engineering Safety Net, Mechanical Consistency, AI Pack Racecraft & Rust Coach
*Locks in deterministic tests, accurate setup physics, clean Lap 1 racing, and portable build scripts.*

10. **`P2-1` · Restore All `90` Disabled KinetiForge Automation Tests (`ISS-22` — `M0`)**
    - Move `Plugins/KinetiForge/_DevTestsDisabled` into an `UncookedOnly` / `DeveloperTool` module (`KinetiForgeTests`) and fix `VehicleFrozenBaseline.h` CSV paths (`91/91` tests green).
11. **`P2-2` · Make Python/Blender Studio Pipeline Idempotent & Path-Portable (`ISS-24` — `M0`)**
    - Create `Tools/vespera_paths.py` (`VESPERA_ROOT`), eliminate hardcoded `H:\game 0 ]` / `V:\` literals across active scripts, add `dependencies.lock.json` SHA-256 + ZipSlip validation, and tag procedural actors so map updates never wipe paddock/dyno work.
12. **`P2-3` · Fix Rust Telemetry Coach Timestamp Integration & Session Packet Semantics (`ISS-16` — `M1`)**
    - Integrate `pkt.timestamp_sec - prev_timestamp_sec` in [coach.rs](file:///V:/VesperaStudio/Rust/vespera-telemetry/src/coach.rs) instead of dividing sample counts by `120.0`, add `SessionId` + `LastLapTimeSec` + `LapValid` (`VSP2` w/ `VSP1` fallback), and write `LatestCoachReport.json` atomically.
13. **`P2-4` · Unify Vehicle Mass/Scales, Live Brake-Bias Thermals, NA Dyno Sweep & Scalar Tire Grip (`ISS-18`, `ISS-19`, `ISS-20`, `ISS-23` — `M2`)**
    - Single `ComputeEffectiveVehicleMassKg()` (`Dry + Fuel + Driver + Ballast`) matching 4-corner scales (`39/61` Porsche front clamp lowered to `0.36`); wire `LiveFrontBrakeBias` into [VesperaAeroAndThermalComponent.cpp](file:///V:/VesperaStudio/Project/VesperaUE5/Source/VesperaUE5/VesperaAeroAndThermalComponent.cpp); hide `ECU BOOST MAP` on NA engines & stop `PublishAllTelemetry` from overwriting FMOD dyno RPM; add `SetTireFrictionMultiplier()` to skip 96/s curve-table rebuilds.
14. **`P2-5` · Multi-Car Turn 1 AI Occupancy Awareness & Real Weekend Qualifying Grid (`ISS-17`, `ISS-21` — `M3`)**
    - Accumulate lateral occupied intervals across all cars within `[-6 m, +22 m]` in [VesperaAIController.cpp](file:///V:/VesperaStudio/Project/VesperaUE5/Source/VesperaUE5/VesperaAIController.cpp) (disabling Lap 1 Turn 1 divebombs); seed Sunday race grid from Saturday Qualifying rank and award podium on `FinalPos <= 3`.

---

### Priority `P3` — Local Input/Socket Hygiene, Micro-Optimization & Dev RAM Upgrade
*Zero-cost local hardening folded into active edits + optional compile-speed hardware upgrade.*

15. **`P3-1` · Fold Zero-Cost Input & Loopback Guards into M1/M3 (`ISS-25`)**
    - Sanitize `is_finite()` in [packet.rs](file:///V:/VesperaStudio/Rust/vespera-telemetry/src/packet.rs) + cap [http_server.rs](file:///V:/VesperaStudio/Rust/vespera-telemetry/src/http_server.rs) to `16` threads with `1.5 s` socket read deadlines (`M1`); clamp `VesperaTrackWear.json` (`<= 160` decals, `Scale` in `0.5..2.5`, finite transforms) in [VesperaRaceGameState.cpp](file:///V:/VesperaStudio/Project/VesperaUE5/Source/VesperaUE5/VesperaRaceGameState.cpp) (`M3`).
16. **`P3-2` · Cache Missing-Actor Lookups on Proving Ground (`ISS-26` — `M1`)**
    - Gate `FindInWorld` and `UpdateLiveFiaFlagPanels` with `bSearchedCircuitOnce` / `bSearchedFlagPanelsOnce` so `L_VesperaProvingGround` runs `0` `TActorIterator` scans after Frame 1.
17. **`P3-3` · Optional Dev-Machine Compile Upgrade (`32 GB DDR4-3200 SODIMM` — Independent)**
    - Upgrade `2×8 GB` to **Crucial `CT2K16G4SFRA32A` (`2×16 GB DDR4-3200 CL22 1.2V`)** (`~\$55–\$75`) to lift UBT from `1` parallel action (`1.56 GB` free RAM) to all `10` physical cores (`3–5×` faster C++ builds). *Not required for packaged game FPS.*

---

## 2. Execution Dependency Graph (Zero-Drift Sequence)

```mermaid
flowchart LR
    START["Owner Sign-Off<br/>(4 Scope Decisions)"] --> M0["M0: Scalability/VRAM Fix,<br/>Portable Paths & 91 Tests<br/>(P0-1, P0-2a, P2-1, P2-2)"]
    M0 --> M1["M1: Session State, S1-S3 Timing,<br/>Auto-PDK & Rust Coach<br/>(P1-1, P1-2, P1-3, P2-3, P3-1a, P3-2)"]
    M1 --> M2["M2: 992 GT3 RS Physics, Mesh/LODs,<br/>Mass/Thermals & Flat-6 Bank<br/>(P0-2b, P0-3, P1-4, P2-4)"]
    M2 --> M3["M3: Horizon/Rain/Night Visuals,<br/>Thread-Safe Chaos & 6-Car AI<br/>(P1-5, P1-6, P2-5, P3-1b)"]
    M3 --> M4["M4: Win64 Shipping 1080p60 Cert,<br/>Clean Credits/PDBs & 6-User Playtest"]
```

---

## 3. Master Milestone-by-Milestone To-Do Checklist

> [!NOTE]
> **Immediate Day-1 Kickoff ("First 3 Concrete Tasks Today" from TD Review):**  
> Checking off **`M0.1` + `M0.2`** (Task 1: VRAM/Scalability emergency valve), **`M1.1` + `M1.2`** (Task 2: Session & `S1->S2->S3` lap timing integrity), and **`M1.3` + `M2.2`** (Task 3: 992 GT3 RS one-make UI lock + default Auto-PDK + real `525 PS` / PDK specs) delivers the fastest playable leap in a single day without touching binary meshes first.

### Milestone `M0` — Reproducible Baseline, Scalability/VRAM Valve & Test Suite (`1.0 – 1.5 Days`)
- [x] **`M0.1` (`P0-1` / `ISS-02`):** Fix `UVesperaGameInstance::Init()` + `PostLoadMapWithWorld` in [VesperaGameInstance.cpp](file:///V:/VesperaStudio/Project/VesperaUE5/Source/VesperaUE5/VesperaGameInstance.cpp) so saved `GraphicsQualityPreset` overrides constructor `Epic` (`sg.* = 3`) on cold boot, and map `LOW (0)`, `MEDIUM 60FPS (1: SSR, GI=1, Pool=1600MB)`, and `HIGH LUMEN (2: Lumen GI/Refl=2, ScreenPercentage=85, Pool=1800MB)` cleanly in [DefaultScalability.ini](file:///V:/VesperaStudio/Project/VesperaUE5/Config/DefaultScalability.ini).
- [x] **`M0.2` (`P0-2a` / `ISS-03`):** Revert `NeverStream=True` on large `2K/4K` environment/HDRI textures where mip streaming belongs, keeping peak D3D12 dedicated VRAM `< 4,500 MiB` (`>= 1.4 GB` safety margin under `5,920 MiB`).
- [x] **`M0.3` (`P2-1` / `ISS-22`):** Restore `Plugins/KinetiForge/_DevTestsDisabled` (`90` tests) into a `KinetiForgeTests` (`UncookedOnly`) module and fix `VehicleFrozenBaseline.h` CSV lookup path so all `91` KinetiForge tests compile and run headless without entering `Win64 Shipping`.
- [x] **`M0.4` (`P2-2` / `ISS-24`):** Add `Tools/vespera_paths.py` (`VESPERA_ROOT`), remove hardcoded `H:\game 0 ]` / `V:\` paths in active build tools, add `dependencies.lock.json` SHA-256 + ZipSlip extraction guard, and enforce non-destructive actor tagging for level scripts.
- [x] **`M0` Verification Gate (`verification-loop`):** UBT compiles (`0` errors); `test_vespera_paths.py` `6/6`; `Automation RunTests VesperaUE5.M0+KinetiForge` `92/92` passed; cold-boot Shipping peak VRAM `1,987.1 MiB` (`< 4,500 MiB`).

### Milestone `M1` — Race Integrity, Session State Machine, Beginner Controls & Rust Coach (`2.5 – 3.5 Days`)
- [x] **`M1.1` (`P1-1` / `ISS-08`, `ISS-09`, `ISS-11`, `ISS-12`):**
  - Bind `AVesperaCircuitSpline` onto `PlayerCar` and all 5 AI cars before race logic starts (`playerCircuit == 1` on Frame 1) + add `bSearchedCircuitOnce` / `bSearchedFlagPanelsOnce` cache (`ISS-26`).
  - Move authoritative `bWetWeather` to `AVesperaRaceGameState::SetSessionWeather(bool)` updating all 6 vehicles, tarmac MIDs, sky, and `RainVeilMesh` visibility on initial Wet spawn; lock `T` weather toggle during `QuickRace`.
  - Block `ToggleFactoryGarage` (`G` / Pause menu) and `1/2/3` / D-Pad live car-swapping during `Countdown` and `QuickRace`.
  - Keep ticking AI racers after player crosses `TotalRaceLaps` (or compute deterministic finish completion) and compute live gaps via spline time-interpolation bins.
- [x] **`M1.2` (`P1-2` / `ISS-06`, `ISS-07`):**
  - Add TDD tests (`RED -> GREEN`) for `S1 -> S2 -> S3` ordered checkpoint bitmask + `>= 0.98 * TotalLengthM` forward distance + instant lap invalidation on reverse S/F crossing, mid-lap reset (`R`), or 4-wheels-off track limits across Practice/Hotlap/Race.
  - Version `BestLap_Slot*.json` (`SchemaVersion`, `TrackHash`, `VehicleSpecHash`, `Weather`, `SessionMode`) and auto-archive existing partial-bin saves to `Saved/VesperaRecords/LegacyUnverified/` (preserving user files untouched).
- [x] **`M1.3` (`P1-3` / `ISS-10` + `design-taste-frontend` `fact-agree`):**
  - Add **Automatic / Manual PDK Shifting** setting (defaulting new profiles to `Automatic` with instant `Q/E` / `LB/RB` override + upshift HUD indicator) and an in-menu **Controls Card**.
  - Scope Milestone 1 Main Menu cleanly to **Porsche 911 GT3 RS (992) One-Make Cup** (placing BMW & F1-26 behind a clearly marked `DEV LAB` toggle until reworked) and reconcile all menu/settings labels with real runtime values (`120Hz Chaos / 240Hz Drivetrain`, real Proving Ground size, real UDP rate).
- [x] **`M1.4` (`P2-3` & `P3-1a` / `ISS-16`, `ISS-25` — `rust-patterns`):**
  - Update [coach.rs](file:///V:/VesperaStudio/Rust/vespera-telemetry/src/coach.rs) to integrate `pkt.timestamp_sec` deltas (`±0.02 s` parity across `30/60/120 Hz`), emit explicit completed-lap time/validity (`VSP2` w/ `VSP1` compatibility), write `LatestCoachReport.json` via temp-file + `fs::rename`, enforce `is_finite()` in [packet.rs](file:///V:/VesperaStudio/Rust/vespera-telemetry/src/packet.rs), and cap [http_server.rs](file:///V:/VesperaStudio/Rust/vespera-telemetry/src/http_server.rs) to `16` threads with `1.5 s` read deadlines.
- [x] **`M1` Verification Gate (`verification-loop`):** `cargo test --offline` passes (`7/7` unit + `30/60/120 Hz` replay + `NaN`/timeout tests); UE5 timing/session automation tests pass (`RED -> GREEN`).

### Milestone `M2` — Verified 992 GT3 RS Physics, Mesh/LOD Cleanup & Authentic Flat-6 Audio (`4.0 – 6.0 Days`)
- [x] **`M2.1` (`P0-2b` & `P1-4a` / `ISS-03`, `ISS-04`):**
  - Re-rig `SK_Porsche_911_GT3RS` in Blender (`4.4.3`): clean staggered `275/35 ZR20` (`R=349.8 mm`) front & `335/30 ZR21` (`R=367.3 mm`) rear wheel/tire/rotor skinning, remove `TwiXeR_992_CSR2_Badge_0` and manual clutch pedal / manual shifter knob (`29` nodes stripped), consolidate `88 -> 12` material slots (`/Game/Vehicles/Porsche_911_GT3RS/M2PBR`), and generate `LOD1` + `LOD2` (`3` LODs verified).
- [x] **`M2.2` (`P1-4b` / `ISS-05`, `ISS-13`):**
  - Drive `AVesperaPorscheGT3RSVehicle` strictly from calibrated `DA_Spec_Porsche_911_GT3RS` (`525 PS @ 8,500 rpm`, `465 Nm @ 6,300 rpm`, `9,000 rpm` redline, exact 7-speed PDK `3.75 / 2.38 / 1.72 / 1.34 / 1.11 / 0.96 / 0.84 × 4.27`, `Cd=0.53 / Cl=1.077` -> `860.1 kgf @ 285 km/h`, `CdDRS=0.38`, Cup 2 R calibrated grip).
  - Fix collision scar G-calculation (`ISS-13`) to use rigid-body `ChassisCollider->GetPhysicsLinearVelocity()` + `OnComponentHit` normal impulse, and clear the false sticky scar state on repair/reset.
- [x] **`M2.3` (`P2-4` / `ISS-18`, `ISS-19`, `ISS-20`, `ISS-23`):**
  - Implement `ComputeEffectiveVehicleMassKg()` (`1,395 kg` dry + fuel + `75 kg` driver + ballast) so `ChassisCollider->GetMass()` and `GetCornerWeightsKg()` (`39/61` front clamp lowered to `0.36`) match within `±0.5 kg`.
  - Pass `LiveFrontBrakeBias` into `UVesperaAeroAndThermalComponent::StepAeroAndThermal`; hide `ECU BOOST MAP` on NA cars (`MaxBoostBar <= 0`) and gate `PublishAllTelemetry` FMOD overwrite during `bDynoPullRunning`; add `UVehicleWheelComponent::SetTireFrictionMultiplier()` scalar setter.
- [x] **`M2.4` (`P0-3` / `ISS-01`):**
  - Strip all 12 prohibited `veh_car_engine_190E_*.ogg` files from `VesperaAudio` and rebuild `Master.bank` around 100% first-party physical 1D waveguide `9,000 RPM` Flat-6 (`1-6-2-4-3-5`) on-load/off-load/6-ITB/PDK-shift assets, `IsAI` mix parameter, and zero `(2)` duplicate params.
- [x] **`M2` Verification Gate (`verification-loop`):** `0` `190E` files in `VesperaAudio` or cooked `Master.strings.bank`; `VesperaUE5.M2` + `M0+M1+KinetiForge` `94/94` passed (`RED -> GREEN`); 6-car VRAM `1,987.1 MiB` (`< 4,200 MiB`).

### Milestone `M3` — Track/Weather Visual Overhaul, Thread-Safe Chaos & 6-Car AI Racecraft (`3.0 – 4.5 Days`)
- [x] **`M3.1` (`P1-5` / `ISS-15` — Track, Weather, Night, Dyno & HUD Visual Polish):**
  - Rebuild `SM_VesperaGP_MountainRing` (`84,480` smooth tris) with welded smooth vertex normals (`0` faceted pyramid bands).
  - Fix mirrored right-side hoarding UVs (`"OBRAC OBMERB"`) and replace `"BREMBO CARBON"` with IP-clean `"VESPERA CERAMIC"`; hide any Turn 1 debug cubes in game.
  - Delete flat 2D white-line `DrawOpticalRainOverlay()`; wire world-space 3D `M_Vespera_RainStreaks_V3` + animated wet-asphalt puddle ripples/SSR + AI rear-tire spray plumes.
  - Call `EnsureIsComplete()` on Start Gantry & pit-wall materials so Floodlit Night (`680k` headlights) never drops to grey `WorldGridMaterial`, and dress Pit Bay 0 dyno pods/cabinets with PBR materials.
  - Add 6 distinct Porsche 992 Cup liveries (`Guards Red`, `Weissach White`, `Racing Yellow`, `Gentian Blue`, `Python Green`, `GT Silver`) and a clean **Race Essential HUD** mode (`V` toggle, `32 px` margins).
- [x] **`M3.2` (`P1-6` / `ISS-14` — `cpp-coding-standards` `CP.2`):**
  - Refactor `FVehicleSuspensionContactBridge` to use Chaos physics-thread `FPhysicsObjectInternalInterface::GetRead()/GetWrite()` (`FPBDRigidParticleHandle*`) with zero worker-thread `UObject*` dereferences.
- [x] **`M3.3` (`P2-5` & `P3-1b` / `ISS-17`, `ISS-21`, `ISS-25`):**
  - Upgrade `AVesperaAIController::ComputeRacecraftLaneAndPace` with multi-car lateral occupancy interval merging (`SelectCleanLateralLane`) and Lap 1 Turn 1 (`< 650 m`) divebomb suppression (`ShouldAllowDivebomb`).
  - Seed Sunday race starting grid from Saturday Qualifying standings (`QualifyingGridSlot`), fix `FinalPos <= 3` podium check, and clamp `VesperaTrackWear.json` (`<= 160` entries, `Scale` in `0.5..2.5`, `IsFinite`).
- [x] **`M3` Verification Gate (`verification-loop`):** `VesperaUE5.M0+M1+M2+M3+KinetiForge` `95/95` passed (`0` failures); all 5 live `1920×1080` DX12 GPU screenshots (Pit Straight, Turn 1, Dyno Bay, Night, Wet Storm) visually verified clean.

### Milestone `M4` — Packaged 1080p60 Certification, Distribution Hygiene & 6-Player Playtest (`2.0 – 3.0 Days`)
- [x] **`M4.1` (Clean Win64 Shipping Package & Symbol Separation):**
  - Packaged fresh `Win64 Shipping` (`-iostore -compressed -nodebuginfo`, `532.40 MiB` IoStore, `V:\VesperaStudio\Builds\Windows\VesperaUE5.exe`) with all `.pdb` files archived to `V:\VesperaStudio\Cache\SymbolArchive\` (`0` PDBs in `Builds\Windows`) + fresh release `Telemetry\vespera-telemetry.exe` (`7/7` Rust tests).
- [x] **`M4.2` (Legal & Attribution Compliance):**
  - Added in-game Credits screen + `V:\VesperaStudio\Builds\Windows\LICENSES.txt` covering FMOD Studio (`Clause 3` notice), `KinetiForge` (`MIT`), PolyHaven (`CC0`), UE5, and verified zero `190E` strings in packaged `Master.strings.bank`.
- [x] **`M4.3` (1080p60 Performance Certification on `HP Victus 15` RTX 4050):**
  - Verified on AC Power at native `1920×1080`: Dry 6-car median **`9.406 ms`** (`106.3 FPS`, `<= 15.0 ms`), p95 **`13.373 ms`** (`<= 16.67 ms`), **`0`** warm hitches `> 33.3 ms`; Wet + Night 6-car median **`8.911 ms`** (`112.2 FPS`), p95 **`11.399 ms`** (`<= 18.5 ms`), **`0`** warm hitches `> 33.3 ms`; Per-process Peak Dedicated VRAM **`1,987.1 MiB`** (`<= 4,600 MiB`).
- [ ] **`M4.4` (Structured 6-Participant Playtest Gate — Ready for Live Drivers):**
  - Execute the 6-driver protocol (`3` beginners, `3` sim racers) on `V:\VesperaStudio\Builds\Windows\VesperaUE5.exe`: cold onboarding `< 35 s` to lights-out, `>= 2/3` beginner Lap 1 survival in Auto-PDK mode, `>= 5/6` accurate position-change attribution, and `>= 4/6` voluntary `"RACE AGAIN"` clicks.

---

## 4. Ready-to-Use Scoped Step Prompts (`ECC plan-orchestrate` Format)

When you authorize implementation, each milestone step below is already scoped with its exact `[Plan: ...]` link, verifiable `Acceptance:` gates, and locked `Out of scope:` guardrails:

```bash
# Step 1 (M0 — Scalability, VRAM & 91 KinetiForge Tests)
/orch-fix-defect "[Plan: vespera_priority_and_todo_plan.md#step-M0] Fix cold-boot scalability override in VesperaGameInstance.cpp and DefaultScalability.ini (PoolSize 1600-1800MB, restore HIGH Lumen 85%), revert env NeverStream, add Tools/vespera_paths.py, and re-enable 90 KinetiForge tests in UncookedOnly module; Acceptance: sg.* CVars match preset on cold boot; Shipping 6-car VRAM <4500 MiB; 91/91 KinetiForge tests pass; Out of scope: UE 5.6 upgrade, Blackout Elimination, NTFS ACL locking"

# Step 2 (M1 — Session State, S1-S3 Lap Timing, Auto-PDK & Rust Coach)
/orch-fix-defect "[Plan: vespera_priority_and_todo_plan.md#step-M1] Bind CircuitSpline pre-BeginPlay, sync authoritative Wet/Dry state across all 6 cars and RainVeilMesh, block G/1-2-3 in Countdown/QuickRace, enforce S1-S2-S3 checkpoint + 4-wheels-off lap validation with versioned BestLap migration, add default Auto-PDK + Controls UI, and fix Rust coach timestamp dt + socket bounds; Acceptance: cargo test passes 30/60/120Hz parity; 0 shortcut PBs accepted; all 6 cars finish with valid 3-lap times"

# Step 3 (M2 — 992 GT3 RS Physics, Staggered Rig/LODs & Clean Flat-6 Bank)
/orch-change-feature "[Plan: vespera_priority_and_todo_plan.md#step-M2] Re-rig SK_Porsche_911_GT3RS staggered 20/21 wheels, strip CSR2/manual-clutch parts, merge 88 to <=12 materials + LOD1/2, calibrate 525PS/465Nm/PDK/860kgf/Cup2R physics, unify rigid-body & corner-scale mass, wire live brake bias to rotor heat, fix airborne crash-scar bug, and replace 190E FMOD loops with clean Flat-6 bank; Acceptance: 0 190E files in bank; 0-100 in 3.2+-0.15s and 296+-3 km/h Vmax; 0 false crest scars"

# Step 4 (M3 — Visual Polish, Thread-Safe Chaos Bridge & 6-Car AI Racecraft)
/orch-fix-defect "[Plan: vespera_priority_and_todo_plan.md#step-M3] Smooth SM_VesperaGP_MountainRing normals, fix mirrored hoarding UV to VESPERA CERAMIC, hide Turn 1 debug cubes, replace 2D Canvas rain lines with 3D rain + wet SSR/spray, fix Night gantry WorldGridMaterial + PBR dyno boxes, make VehicleSuspensionContactBridge physics-thread safe, and add multi-car AI Turn 1 occupancy + Qualifying grid seeding; Acceptance: 0 visual regressions in Day/Wet/Night captures; 30 GC car-reset stress test 0 crashes; 10/10 clean Turn 1 starts"
```
