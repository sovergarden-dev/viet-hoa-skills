"""Compile and probe tests for the buildpatch InstallerChassis template."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from PIL import Image

SKILL_DIR = Path(__file__).resolve().parents[2]
TEMPLATES_DIR = SKILL_DIR / "templates"
SCRIPTS_DIR = SKILL_DIR / "scripts"
VERIFY_LAYOUT = SCRIPTS_DIR / "verify_installer_gui_layout.py"
VERIFY_SIGNATURE = SCRIPTS_DIR / "verify_signature.py"


def _stage_chassis_project(root: Path) -> tuple[Path, Path]:
    """Copy the chassis template plus minimal valid assets into root and return (csproj, bg_png)."""
    assets = root / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    for name in ("InstallerChassis.csproj", "InstallerChassis.cs", "app.manifest"):
        shutil.copy2(TEMPLATES_DIR / name, root / name)
    for asset_name in ("AlexBrush-Regular.ttf", "alex-brush-OFL.txt"):
        shutil.copy2(TEMPLATES_DIR / "assets" / asset_name, assets / asset_name)

    bg_path = assets / "background.png"
    Image.new("RGB", (2048, 1152), (24, 30, 42)).save(bg_path, format="PNG")
    Image.new("RGBA", (16, 16), (40, 80, 160, 255)).save(assets / "app.ico", format="ICO")

    with zipfile.ZipFile(assets / "payload.zip", "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("readme.txt", "probe payload\n")
    (assets / "payload-manifest.json").write_text(
        json.dumps({"schema": "buildpatch/payload-manifest/v1", "files": []}),
        encoding="utf-8",
    )
    return root / "InstallerChassis.csproj", bg_path


class ChassisCompileTests(unittest.TestCase):
    """Verify InstallerChassis compiles cleanly and passes layout and signature probes."""

    @unittest.skipUnless(
        sys.platform == "win32" and shutil.which("dotnet") is not None,
        "Windows + .NET SDK required to compile net8.0-windows chassis",
    )
    def test_chassis_compiles_and_passes_probes(self) -> None:
        with tempfile.TemporaryDirectory(prefix="buildpatch-chassis-test-") as tmp:
            root = Path(tmp)
            csproj, bg_path = _stage_chassis_project(root)

            build = subprocess.run(
                ["dotnet", "build", str(csproj), "-c", "Release", "--nologo"],
                cwd=root,
                capture_output=True,
                encoding="utf-8",
                timeout=120,
            )
            self.assertEqual(build.returncode, 0, f"dotnet build failed:\n{build.stdout}\n{build.stderr}")

            exe = root / "bin" / "Release" / "net8.0-windows" / "win-x64" / "GameName-VietHoa-build00000000.exe"
            self.assertTrue(exe.is_file(), f"Missing built executable: {exe}")

            layout_out = root / "layout-probe-96.json"
            layout_probe = subprocess.run(
                [str(exe), "--layout-probe", "96", "1920", "1080", "--out", str(layout_out)],
                capture_output=True,
                encoding="utf-8",
                timeout=30,
            )
            self.assertEqual(layout_probe.returncode, 0, layout_probe.stderr)
            layout_data = json.loads(layout_out.read_text(encoding="utf-8"))
            self.assertTrue(layout_data.get("passed"), layout_data)

            render_96 = root / "render-probe-96.png"
            render_probe = subprocess.run(
                [str(exe), "--render-probe", "96", "1920", "1080", str(render_96)],
                capture_output=True,
                encoding="utf-8",
                timeout=30,
            )
            self.assertEqual(render_probe.returncode, 0, render_probe.stderr)
            self.assertTrue(render_96.is_file())

            example_layout = TEMPLATES_DIR / "installer-gui-layout.example.json"
            verify_layout = subprocess.run(
                [
                    sys.executable,
                    "-X",
                    "utf8",
                    str(VERIFY_LAYOUT),
                    str(example_layout),
                    "--csharp",
                    str(root / "InstallerChassis.cs"),
                    "--screenshot",
                    str(render_96),
                ],
                capture_output=True,
                encoding="utf-8",
                timeout=30,
            )
            self.assertEqual(verify_layout.returncode, 0, verify_layout.stdout + verify_layout.stderr)
            self.assertTrue(json.loads(verify_layout.stdout).get("valid"), verify_layout.stdout)

            sig_dir = root / "sig-proof"
            verify_sig = subprocess.run(
                [
                    sys.executable,
                    "-X",
                    "utf8",
                    str(VERIFY_SIGNATURE),
                    str(exe),
                    "--layout",
                    str(example_layout),
                    "--background",
                    str(bg_path),
                    "--out",
                    str(sig_dir),
                ],
                capture_output=True,
                encoding="utf-8",
                timeout=60,
            )
            self.assertEqual(verify_sig.returncode, 0, verify_sig.stdout + verify_sig.stderr)
            self.assertTrue(json.loads(verify_sig.stdout).get("passed"), verify_sig.stdout)


if __name__ == "__main__":
    unittest.main()
