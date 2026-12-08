"""
Centralized portable studio path resolver, SHA-256 lockfile verifier,
ZipSlip-safe archive extractor, and non-destructive UE5 actor tag helper (M0.4 / ISS-24).
"""
from __future__ import annotations

import hashlib
import json
import os
import zipfile
from pathlib import Path
from typing import Dict, Any

PROCEDURAL_ACTOR_TAG = "Vespera_Procedural"


def get_studio_root() -> str:
    env_root = os.environ.get("VESPERA_ROOT", "").strip()
    if env_root:
        return os.path.abspath(env_root)
    return str(Path(__file__).resolve().parent.parent)


def get_tools_dir() -> str:
    return os.path.join(get_studio_root(), "Tools")


def get_downloads_dir() -> str:
    return os.path.join(get_studio_root(), "Downloads")


def get_ue_project_dir() -> str:
    return os.path.join(get_studio_root(), "Project", "VesperaUE5")


def get_ue_content_dir() -> str:
    return os.path.join(get_ue_project_dir(), "Content")


def get_raw_assets_dir() -> str:
    return os.path.join(get_ue_project_dir(), "RawAssets")


def get_fmod_project_dir() -> str:
    return os.path.join(get_studio_root(), "FMODProjects", "VesperaAudio")


def get_donor_archive_dir() -> str:
    """Optional upstream donor root; never required when RawAssets are staged locally."""
    env_donor = os.environ.get("VESPERA_DONOR_ROOT", "").strip()
    if env_donor:
        return os.path.abspath(env_donor)
    return os.path.join(get_raw_assets_dir(), "DonorGLB")


def compute_file_sha256(file_path: str) -> str:
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().lower()


def verify_file_sha256(file_path: str, expected_sha256: str) -> bool:
    if not os.path.isfile(file_path):
        return False
    return compute_file_sha256(file_path) == expected_sha256.strip().lower()


def load_dependencies_lock() -> Dict[str, Any]:
    lock_path = os.path.join(Path(__file__).resolve().parent, "dependencies.lock.json")
    with open(lock_path, "r", encoding="utf-8") as f:
        return json.load(f)


def safe_extract_zip(zip_path: str, dest_dir: str) -> None:
    """Extract a ZIP archive while strictly blocking ZipSlip path traversal."""
    dest_real = os.path.realpath(os.path.abspath(dest_dir))
    os.makedirs(dest_real, exist_ok=True)
    prefix = dest_real if dest_real.endswith(os.sep) else (dest_real + os.sep)

    with zipfile.ZipFile(zip_path, "r") as zf:
        for member in zf.infolist():
            raw_name = member.filename.replace("\\", "/")
            if raw_name.startswith("/") or ":" in raw_name:
                raise ValueError(f"Unsafe absolute archive member rejected: {member.filename}")
            target_real = os.path.realpath(os.path.join(dest_real, raw_name))
            if target_real != dest_real and not target_real.startswith(prefix):
                raise ValueError(f"ZipSlip traversal attempt rejected: {member.filename}")

        for member in zf.infolist():
            raw_name = member.filename.replace("\\", "/")
            target_path = os.path.realpath(os.path.join(dest_real, raw_name))
            if member.is_dir() or raw_name.endswith("/"):
                os.makedirs(target_path, exist_ok=True)
            else:
                os.makedirs(os.path.dirname(target_path), exist_ok=True)
                with zf.open(member, "r") as src, open(target_path, "wb") as dst:
                    while True:
                        buf = src.read(512 * 1024)
                        if not buf:
                            break
                        dst.write(buf)
