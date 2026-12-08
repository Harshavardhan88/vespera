import glob
import os


def stats(p):
    if not os.path.exists(p):
        return (False, 0, 0.0)
    c = 0
    b = 0
    for r, ds, fs in os.walk(p):
        for f in fs:
            c += 1
            try:
                b += os.path.getsize(os.path.join(r, f))
            except OSError:
                pass
    return (True, c, round(b / (1024 * 1024 * 1024), 2))


print("=== 1. V:\\VesperaStudio COMPLETE STUDIO AUDIT ===")
for sub in [
    r"V:\VesperaStudio\UE_5.5",
    r"V:\VesperaStudio\VS2022",
    r"V:\VesperaStudio\VSShared",
    r"V:\VesperaStudio\EpicGames",
    r"V:\VesperaStudio\FMOD",
    r"V:\VesperaStudio\Blender",
    r"V:\VesperaStudio\EngineSim",
    r"V:\VesperaStudio\Cache\DDC",
    r"V:\VesperaStudio\Cache\VaultCache",
    r"V:\VesperaStudio\Cache\VSCache",
    r"V:\VesperaStudio\Downloads",
    r"V:\VesperaStudio\Project\VesperaUE5",
]:
    ex, c, gb = stats(sub)
    print(f"{sub:<40} | exists={str(ex):<5} | files={c:<7} | size={gb:>6.2f} GB")

print("\n=== 2. CRITICAL STUDIO EXECUTABLES & PLUGINS ===")
exes = [
    r"V:\VesperaStudio\UE_5.5\Engine\Binaries\Win64\UnrealEditor.exe",
    r"V:\VesperaStudio\UE_5.5\Engine\Binaries\Win64\UnrealEditor-Cmd.exe",
    r"V:\VesperaStudio\UE_5.5\Engine\Build\BatchFiles\Build.bat",
    r"V:\VesperaStudio\UE_5.5\Engine\Build\BatchFiles\RunUAT.bat",
    r"V:\VesperaStudio\VS2022\Common7\IDE\devenv.exe",
    r"V:\VesperaStudio\EpicGames\Launcher\Portal\Binaries\Win64\EpicGamesLauncher.exe",
    r"V:\VesperaStudio\FMOD\FMOD Studio.exe",
    r"V:\VesperaStudio\Blender\blender-4.4.3-windows-x64\blender.exe",
    r"V:\VesperaStudio\EngineSim\engine-sim-v0.1.14a\bin\engine-sim-app.exe",
    r"V:\VesperaStudio\Project\VesperaUE5\VesperaUE5.uproject",
    r"V:\VesperaStudio\Project\VesperaUE5\Plugins\KinetiForge\KinetiForge.uplugin",
    r"V:\VesperaStudio\Project\VesperaUE5\Plugins\FMODStudio\FMODStudio.uplugin",
    r"V:\VesperaStudio\Project\VesperaUE5\RawAssets\Vehicles\SK_ApexF1_26.fbx",
    r"V:\VesperaStudio\Project\VesperaUE5\RawAssets\Vehicles\SK_BMW_M4_GT3.fbx",
    r"V:\VesperaStudio\Project\VesperaUE5\RawAssets\Vehicles\SK_Porsche_911_GT3RS.fbx",
]
for p in exes:
    tag = "PASS" if os.path.exists(p) else "FAIL"
    print(f"[{tag}] {p}")

cl_paths = glob.glob(r"V:\VesperaStudio\VS2022\VC\Tools\MSVC\*\bin\Hostx64\x64\cl.exe")
print("[PASS] MSVC cl.exe:" if cl_paths else "[FAIL] MSVC cl.exe MISSING!", cl_paths[0] if cl_paths else "")

print("\n=== 3. C: DRIVE CLEANLINESS CHECK ===")
for cp in [
    r"C:\Program Files\Epic Games",
    r"C:\Program Files (x86)\Epic Games",
    r"C:\Program Files\Microsoft Visual Studio\2022",
    r"C:\Program Files\FMOD SoundSystem",
]:
    print(f"{cp:<55} -> exists={os.path.exists(cp)}")
