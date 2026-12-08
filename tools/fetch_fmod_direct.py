"""
Portable, SHA-256-verified FMOD Studio 2.03.15 archive verifier & ZipSlip-safe plugin extractor.
No hardcoded drive letters or expiring CloudFront signed URLs (M0.4 / ISS-24 / VESP-SEC-07).
"""
import os
import subprocess
import sys

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

import vespera_paths  # noqa: E402

ITEMS = [
    ("fmodstudio20315ue5.5win64.zip", "VESPERA_FMOD_PLUGIN_URL"),
    ("fmodstudio20315win64-installer.exe", "VESPERA_FMOD_INSTALLER_URL"),
]


def main() -> None:
    dl_dir = vespera_paths.get_downloads_dir()
    pdir = os.path.join(vespera_paths.get_ue_project_dir(), "Plugins")
    os.makedirs(dl_dir, exist_ok=True)
    lock = vespera_paths.load_dependencies_lock().get("artifacts", {})

    for fn, url_env in ITEMS:
        spec = lock.get(fn)
        if not spec:
            raise RuntimeError(f"Missing lockfile entry for {fn}")
        exp_sz = int(spec["size_bytes"])
        exp_hash = str(spec["sha256"])
        dst = os.path.join(dl_dir, fn)

        if os.path.isfile(dst) and os.path.getsize(dst) == exp_sz and vespera_paths.verify_file_sha256(dst, exp_hash):
            print(f"[VERIFIED LOCK] {dst} ({exp_sz} bytes, SHA-256 OK)")
            continue

        url = os.environ.get(url_env, "").strip()
        if not url:
            raise RuntimeError(
                f"{fn} missing or hash mismatch in {dl_dir}. "
                f"Download from fmod.com/download or supply {url_env} environment variable."
            )
        subprocess.run(
            ["curl.exe", "-L", "--retry", "5", "--retry-delay", "2", "-C", "-", "-o", dst, url],
            check=True,
        )
        if os.path.getsize(dst) != exp_sz or not vespera_paths.verify_file_sha256(dst, exp_hash):
            raise RuntimeError(f"Integrity check failed for {dst} against dependencies.lock.json")
        print(f"[DOWNLOADED & VERIFIED] {dst}")

    zpath = os.path.join(dl_dir, "fmodstudio20315ue5.5win64.zip")
    if not os.path.isfile(os.path.join(pdir, "FMODStudio", "FMODStudio.uplugin")):
        print(f"[SAFE UNZIP] Extracting FMODStudio UE 5.5 plugin -> {pdir}")
        vespera_paths.safe_extract_zip(zpath, pdir)
    print("[PLUGINS READY]", os.listdir(pdir))


if __name__ == "__main__":
    main()
