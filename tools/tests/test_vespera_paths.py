"""
TDD Unit Tests for Vespera Studio Portable Paths, Safe Zip Extraction & Dependency Lock (M0.4 / ISS-24).
"""
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
import zipfile

TOOLS_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

import vespera_paths  # noqa: E402


class TestVesperaPathsAndGuards(unittest.TestCase):
    def test_studio_root_resolution_uses_env_or_relative(self):
        root = vespera_paths.get_studio_root()
        self.assertTrue(os.path.isdir(root))
        self.assertTrue(os.path.isdir(vespera_paths.get_ue_project_dir()))
        self.assertTrue(
            os.path.isfile(os.path.join(vespera_paths.get_ue_project_dir(), "VesperaUE5.uproject"))
        )

    def test_env_override_resolves_custom_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = os.environ.get("VESPERA_ROOT")
            try:
                os.environ["VESPERA_ROOT"] = tmp
                self.assertEqual(os.path.normpath(vespera_paths.get_studio_root()), os.path.normpath(tmp))
            finally:
                if old is None:
                    os.environ.pop("VESPERA_ROOT", None)
                else:
                    os.environ["VESPERA_ROOT"] = old

    def test_safe_extract_zip_blocks_zip_slip_traversal(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("../escaped_payload.txt", "malicious")
        buf.seek(0)
        with tempfile.TemporaryDirectory() as tmp:
            zpath = os.path.join(tmp, "bad.zip")
            out_dir = os.path.join(tmp, "dest")
            os.makedirs(out_dir, exist_ok=True)
            with open(zpath, "wb") as f:
                f.write(buf.getvalue())
            with self.assertRaises(ValueError):
                vespera_paths.safe_extract_zip(zpath, out_dir)
            self.assertFalse(os.path.exists(os.path.join(tmp, "escaped_payload.txt")))

    def test_safe_extract_zip_allows_clean_nested_files(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("FMODStudio/FMODStudio.uplugin", '{"FileVersion": 3}')
        buf.seek(0)
        with tempfile.TemporaryDirectory() as tmp:
            zpath = os.path.join(tmp, "good.zip")
            out_dir = os.path.join(tmp, "dest")
            with open(zpath, "wb") as f:
                f.write(buf.getvalue())
            vespera_paths.safe_extract_zip(zpath, out_dir)
            self.assertTrue(os.path.isfile(os.path.join(out_dir, "FMODStudio", "FMODStudio.uplugin")))

    def test_sha256_verification_and_lockfile(self):
        lock_path = os.path.join(TOOLS_DIR, "dependencies.lock.json")
        self.assertTrue(os.path.isfile(lock_path), "Missing Tools/dependencies.lock.json")
        with open(lock_path, "r", encoding="utf-8") as f:
            lock = json.load(f)
        self.assertIn("artifacts", lock)
        self.assertGreaterEqual(len(lock["artifacts"]), 1)

        with tempfile.NamedTemporaryFile(delete=False) as tf:
            tf.write(b"vespera-deterministic-test")
            tpath = tf.name
        try:
            expected = hashlib.sha256(b"vespera-deterministic-test").hexdigest()
            self.assertTrue(vespera_paths.verify_file_sha256(tpath, expected))
            self.assertFalse(vespera_paths.verify_file_sha256(tpath, "0" * 64))
        finally:
            os.remove(tpath)

    def test_fetch_fmod_has_no_cloudfront_signed_query_tokens(self):
        fmod_script = os.path.join(TOOLS_DIR, "fetch_fmod_direct.py")
        with open(fmod_script, "r", encoding="utf-8") as f:
            src = f.read()
        self.assertNotIn("Key-Pair-Id=", src)
        self.assertNotIn("Signature=", src)
        self.assertNotIn(".extractall(", src)


if __name__ == "__main__":
    unittest.main()
