import json
import os
import re
import subprocess
import urllib.request
import zipfile

ROOT = r"V:\VesperaStudio"
DOWNLOADS = os.path.join(ROOT, "Downloads")
HDR = {"User-Agent": "VesperaStudio/2.0"}


def ensure_dirs():
    for sub in (
        "Downloads",
        "Blender",
        "EngineSim",
        "EpicGames",
        "UE_5.5",
        "Cache",
        r"Cache\DDC",
        r"Cache\VaultCache",
        r"Cache\VSCache",
        "VS2022",
        "VSShared",
        "FMOD",
        "Plugins",
        "Project",
    ):
        os.makedirs(os.path.join(ROOT, sub), exist_ok=True)
    print(f"[OK] Studio directory tree ready at {ROOT}")


def download(url, dest):
    if os.path.exists(dest) and os.path.getsize(dest) > 50_000:
        print(f"[SKIP] {dest} ({os.path.getsize(dest) // (1024*1024)} MB)")
        return dest
    print(f"[GET]  {url} -> {dest}")
    tmp = dest + ".part"
    req = urllib.request.Request(url, headers=HDR)
    with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as f:
        total = 0
        while True:
            chunk = r.read(1024 * 512)
            if not chunk:
                break
            f.write(chunk)
            total += len(chunk)
    os.replace(tmp, dest)
    print(f"[DONE] {os.path.basename(dest)} ({total // (1024*1024)} MB)")
    return dest


def extract_zip(zip_path, target_dir, marker_file):
    marker = os.path.join(target_dir, marker_file)
    if os.path.exists(marker):
        print(f"[SKIP] Already extracted: {target_dir}")
        return
    print(f"[UNZIP] {os.path.basename(zip_path)} -> {target_dir}")
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(target_dir)
    # Mark extraction complete
    with open(marker, "w", encoding="utf-8") as f:
        f.write("OK\n")


def find_latest_blender_zip():
    for ver in ("Blender4.4", "Blender4.3"):
        try:
            url = f"https://download.blender.org/release/{ver}/"
            html = urllib.request.urlopen(urllib.request.Request(url, headers=HDR), timeout=20).read().decode("utf-8", "ignore")
            zips = re.findall(r'href="(blender-[0-9\.]+-windows-x64\.zip)"', html)
            if zips:
                return f"{url}{zips[-1]}", zips[-1]
        except Exception as e:
            print(f"[WARN] Blender {ver} lookup failed: {e}")
    return None, None


def find_latest_engine_sim_zip():
    for repo in ("Engine-Simulator/engine-sim-community-edition", "ange-yaghi/engine-sim"):
        try:
            url = f"https://api.github.com/repos/{repo}/releases/latest"
            d = json.loads(urllib.request.urlopen(urllib.request.Request(url, headers=HDR), timeout=20).read())
            for a in d.get("assets", []):
                name = a["name"].lower()
                if name.endswith(".zip") and ("win" in name or "build" in name or "engine" in name):
                    return a["browser_download_url"], a["name"]
            # Fallback to any .zip
            for a in d.get("assets", []):
                if a["name"].lower().endswith(".zip"):
                    return a["browser_download_url"], a["name"]
        except Exception as e:
            print(f"[WARN] EngineSim {repo} lookup failed: {e}")
    return None, None


def clone_kinetiforge():
    kf_dir = os.path.join(ROOT, "Plugins", "KinetiForge")
    if os.path.exists(os.path.join(kf_dir, ".git")):
        print(f"[SKIP] KinetiForge already cloned at {kf_dir}")
        return
    print(f"[GIT]  Cloning myoozy/KinetiForge-Vehicle-System -> {kf_dir}")
    subprocess.run(
        ["git", "clone", "--depth", "1", "https://github.com/myoozy/KinetiForge-Vehicle-System.git", kf_dir],
        check=True,
    )


def configure_ue_cache_env():
    # Redirect Unreal Engine's massive DerivedDataCache (15-30 GB!) onto V:\VesperaStudio\Cache\DDC so C: stays clean!
    ddc_path = os.path.join(ROOT, "Cache", "DDC")
    subprocess.run(["setx", "UE-LocalDataCachePath", ddc_path], check=False)
    print(f"[ENV]  UE-LocalDataCachePath = {ddc_path}")


def main():
    ensure_dirs()
    configure_ue_cache_env()

    # 1. Clone KinetiForge UE5 C++ Async 240Hz Pacejka Vehicle Physics Plugin
    clone_kinetiforge()

    # 2. Download & Extract Blender Portable (.zip -> 0 bytes on C:)
    b_url, b_name = find_latest_blender_zip()
    if b_url:
        b_zip = download(b_url, os.path.join(DOWNLOADS, b_name))
        extract_zip(b_zip, os.path.join(ROOT, "Blender"), ".extracted")

    # 3. Download & Extract AngeTheGreat Engine Simulator (.zip -> 0 bytes on C:)
    e_url, e_name = find_latest_engine_sim_zip()
    if e_url:
        e_zip = download(e_url, os.path.join(DOWNLOADS, e_name))
        extract_zip(e_zip, os.path.join(ROOT, "EngineSim"), ".extracted")

    # 4. Download Epic Games Launcher MSI directly into V:\VesperaStudio\Downloads
    epic_msi = download(
        "https://launcher-public-service-prod06.ol.epicgames.com/launcher/api/installer/download/EpicGamesLauncherInstaller.msi",
        os.path.join(DOWNLOADS, "EpicGamesLauncherInstaller.msi"),
    )

    # 5. Download Visual Studio 2022 Community bootstrapper directly into V:\VesperaStudio\Downloads
    vs_exe = download(
        "https://aka.ms/vs/17/release/vs_Community.exe",
        os.path.join(DOWNLOADS, "vs_Community.exe"),
    )

    print("\n=== ALL V:\\VesperaStudio DOWNLOADS & PORTABLE TOOLS READY ===")
    print("Epic MSI :", epic_msi)
    print("VS 2022  :", vs_exe)


if __name__ == "__main__":
    main()
