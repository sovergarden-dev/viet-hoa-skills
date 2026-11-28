"""Tests for tools/sync_hermes.py and tools/package_release.py using isolated temp directories."""
from __future__ import annotations

import hashlib
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
SYNC_SCRIPT = ROOT_DIR / "tools" / "sync_hermes.py"
PACKAGE_SCRIPT = ROOT_DIR / "tools" / "package_release.py"


class ReleaseAndSyncToolTests(unittest.TestCase):
    """Verify sync_hermes.py mirror/check parity and package_release.py 7-asset output + guards."""

    def test_sync_hermes_and_dich_check_drift_and_clean_extra(self) -> None:
        with tempfile.TemporaryDirectory(prefix="test-sync-hermes-") as tmp:
            base = Path(tmp)
            hermes_dir = base / "hermes_skills"
            antigravity_dir = base / "antigravity_skills"

            dry = subprocess.run(
                [
                    sys.executable,
                    "-X",
                    "utf8",
                    str(SYNC_SCRIPT),
                    "--hermes-skills-dir",
                    str(hermes_dir),
                    "--antigravity-skills-dir",
                    str(antigravity_dir),
                    "--include-dich",
                    "--dry-run",
                    "--no-lint",
                ],
                capture_output=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(dry.returncode, 0, dry.stdout + dry.stderr)
            self.assertFalse(hermes_dir.exists())

            sync = subprocess.run(
                [
                    sys.executable,
                    "-X",
                    "utf8",
                    str(SYNC_SCRIPT),
                    "--hermes-skills-dir",
                    str(hermes_dir),
                    "--antigravity-skills-dir",
                    str(antigravity_dir),
                    "--include-dich",
                    "--no-lint",
                ],
                capture_output=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(sync.returncode, 0, sync.stdout + sync.stderr)
            self.assertTrue((hermes_dir / "gaming" / "viethoa" / "SKILL.md").is_file())
            self.assertTrue((antigravity_dir / "dich" / "SKILL.md").is_file())

            check_ok = subprocess.run(
                [
                    sys.executable,
                    "-X",
                    "utf8",
                    str(SYNC_SCRIPT),
                    "--hermes-skills-dir",
                    str(hermes_dir),
                    "--antigravity-skills-dir",
                    str(antigravity_dir),
                    "--include-dich",
                    "--check",
                ],
                capture_output=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(check_ok.returncode, 0, check_ok.stdout + check_ok.stderr)

            stale_file = hermes_dir / "gaming" / "fonttv" / "stale_leftover.txt"
            stale_file.write_text("stale", encoding="utf-8")
            check_drift = subprocess.run(
                [
                    sys.executable,
                    "-X",
                    "utf8",
                    str(SYNC_SCRIPT),
                    "--hermes-skills-dir",
                    str(hermes_dir),
                    "--antigravity-skills-dir",
                    str(antigravity_dir),
                    "--include-dich",
                    "--check",
                ],
                capture_output=True,
                encoding="utf-8",
                check=False,
            )
            self.assertNotEqual(check_drift.returncode, 0)

            resync = subprocess.run(
                [
                    sys.executable,
                    "-X",
                    "utf8",
                    str(SYNC_SCRIPT),
                    "--hermes-skills-dir",
                    str(hermes_dir),
                    "--antigravity-skills-dir",
                    str(antigravity_dir),
                    "--include-dich",
                    "--no-lint",
                ],
                capture_output=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(resync.returncode, 0, resync.stdout + resync.stderr)
            self.assertFalse(stale_file.exists())

    def test_package_release_guards_repo_dir_and_builds_seven_verified_assets(self) -> None:
        rejected = subprocess.run(
            [
                sys.executable,
                "-X",
                "utf8",
                str(PACKAGE_SCRIPT),
                "--version",
                "0.0.1-test",
                "--out-dir",
                str(ROOT_DIR / "dist-forbidden"),
                "--skip-verify",
            ],
            capture_output=True,
            encoding="utf-8",
            check=False,
        )
        self.assertNotEqual(rejected.returncode, 0)
        self.assertFalse((ROOT_DIR / "dist-forbidden").exists())

        with tempfile.TemporaryDirectory(prefix="test-package-release-") as tmp:
            out_dir = Path(tmp) / "release-out"
            pack = subprocess.run(
                [
                    sys.executable,
                    "-X",
                    "utf8",
                    str(PACKAGE_SCRIPT),
                    "--version",
                    "0.0.1-test",
                    "--out-dir",
                    str(out_dir),
                    "--skip-verify",
                ],
                capture_output=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(pack.returncode, 0, pack.stdout + pack.stderr)

            expected_zips = [
                "viethoa-0.0.1-test.zip",
                "cron-tuning-0.0.1-test.zip",
                "fonttv-0.0.1-test.zip",
                "bientaptay-0.0.1-test.zip",
                "buildpatch-0.0.1-test.zip",
                "viet-hoa-skills-0.0.1-test.zip",
            ]
            for name in expected_zips:
                zp = out_dir / name
                self.assertTrue(zp.is_file(), f"Missing {zp}")
                with zipfile.ZipFile(zp, "r") as zf:
                    self.assertIsNone(zf.testzip())

            with zipfile.ZipFile(out_dir / "viethoa-0.0.1-test.zip", "r") as zf:
                names = set(zf.namelist())
                self.assertIn("viethoa/SKILL.md", names)
                self.assertIn("viethoa/scripts/_vendor/hermes_io.py", names)

            with zipfile.ZipFile(out_dir / "viet-hoa-skills-0.0.1-test.zip", "r") as zf:
                self.assertIn("antigravity-skills/dich/SKILL.md", set(zf.namelist()))

            sums_lines = [line for line in (out_dir / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines() if line]
            self.assertEqual(len(sums_lines), 6)
            for line in sums_lines:
                expected_hash, fname = line.split("  ", 1)
                actual_hash = hashlib.sha256((out_dir / fname).read_bytes()).hexdigest()
                self.assertEqual(expected_hash, actual_hash)


if __name__ == "__main__":
    unittest.main()
