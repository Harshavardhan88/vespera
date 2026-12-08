import os
import subprocess
import sys
import zipfile

FSPKG = r"V:\VesperaStudio\FMOD\examples\Examples.fspackage"
AUDIO_ASSETS = r"V:\VesperaStudio\FMODProjects\VesperaAudio\Assets"
CAR_DIR = os.path.join(AUDIO_ASSETS, "Vehicles", "Car Engine")
os.makedirs(CAR_DIR, exist_ok=True)

extracted = 0
with zipfile.ZipFile(FSPKG, "r") as z:
    for member in z.namelist():
        if "veh_car_engine_190e_" in member.lower() and member.lower().endswith(".ogg"):
            fname = os.path.basename(member)
            out_path = os.path.join(CAR_DIR, fname)
            with z.open(member) as src, open(out_path, "wb") as dst:
                dst.write(src.read())
            extracted += 1

print(f"[RESTORE AUDIO] Extracted {extracted} real-recorded 190E dyno engine loops -> {CAR_DIR}")
assert extracted == 12, f"Expected 12 190E OGG files, got {extracted}"

# Regenerate original EngineSim-IR foley & character layers (exhaust pop, ITB, F1 turbine, gearbox whine, wind, kerb, wet, gravel)
subprocess.run([sys.executable, r"V:\VesperaStudio\Tools\build_vespera_foley_wavs.py"], check=True)
print("[RESTORE AUDIO] Regenerated original EngineSim-IR foley WAVs!")
