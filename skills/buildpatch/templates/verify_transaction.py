"""Run the exact packaged EXE against a disposable game tree, not the live game."""
from __future__ import annotations

import argparse
import ctypes as c
from ctypes import wintypes as w
import hashlib
import json
import msvcrt
import os
from pathlib import Path
import subprocess
import tempfile
import time


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def snapshot(root: Path, *, skip_paths: set[str] | None = None, skip_prefix: str = "") -> dict[str, tuple[int, str]]:
    excluded = skip_paths or set()
    res: dict[str, tuple[int, str]] = {}
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        if rel in excluded or (skip_prefix and p.name.startswith(skip_prefix)):
            continue
        res[rel] = (p.stat().st_size, sha(p.read_bytes()))
    return res


def hold_without_delete(path: Path):
    kernel = c.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE]
    kernel.CreateFileW.restype = w.HANDLE
    kernel.CloseHandle.argtypes = [w.HANDLE]
    handle = kernel.CreateFileW(str(path), 0x80000000, 0x00000001, None, 3, 0x80, None)
    if handle in (None, c.c_void_p(-1).value):
        raise c.WinError(c.get_last_error())
    return kernel, handle


def create_sparse_standin(dest: Path, size: int) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("wb") as f:
        ctl = c.WinDLL("kernel32", use_last_error=True)
        ctl.DeviceIoControl.argtypes = [w.HANDLE, w.DWORD, w.LPVOID, w.DWORD, w.LPVOID, w.DWORD, c.POINTER(w.DWORD), w.LPVOID]
        out = w.DWORD()
        if not ctl.DeviceIoControl(msvcrt.get_osfhandle(f.fileno()), 0x900C4, None, 0, None, 0, c.byref(out), None):
            raise c.WinError(c.get_last_error())
        f.truncate(size)


def run(
    exe: Path,
    payload_manifest: Path,
    trial_manifest: Path,
    report_path: Path,
    *,
    state_file: str,
    install_dir_name: str,
    app_id: str,
    build_id: str,
    skip_prefix: str = "",
) -> None:
    manifest = json.loads(payload_manifest.read_bytes())
    trial = json.loads(trial_manifest.read_bytes())
    expected_hash = sha(exe.read_bytes())
    run_count, cases = 0, {}
    source = Path(trial["game_root"])
    skip_paths = {p["path"].replace("\\", "/") for p in manifest.get("stock_paks", [])}
    scratch = Path(os.environ.get("LOCALAPPDATA", tempfile.gettempdir())) / "hermes" / "cache" / "scratch"
    scratch.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="buildpatch-exact-exe-test-", dir=scratch) as tmp:
        sandbox = Path(tmp).resolve()
        games = sandbox / "Thư viện Steam" / "steamapps"
        game = games / "common" / install_dir_name
        game.mkdir(parents=True)
        acf = games / f"appmanifest_{app_id}.acf"
        correct_acf = (
            f'"AppState"\n{{\n "appid" "{app_id}"\n "installdir" "{install_dir_name}"\n'
            f' "buildid" "{build_id}"\n "StateFlags" "4"\n "UserConfig" {{ "language" "english" }}\n}}\n'
        ).encode("utf-8")
        acf.write_bytes(correct_acf)

        for pin in manifest.get("executables", []):
            dest = game / pin["path"]
            dest.parent.mkdir(parents=True, exist_ok=True)
            data = (source / pin["path"]).read_bytes()
            assert len(data) == pin["size"] and sha(data) == pin["sha256"]
            dest.write_bytes(data)

        for pin in manifest.get("stock_paks", []):
            create_sparse_standin(game / pin["path"], pin["size"])

        trial_root = trial_manifest.parent
        for pin in manifest["entries"]:
            dest = game / pin["path"]
            dest.parent.mkdir(parents=True, exist_ok=True)
            if pin.get("stock_sha256"):
                stock = (trial_root / "original" / pin["path"]).read_bytes()
                assert len(stock) == pin["stock_size"] and sha(stock) == pin["stock_sha256"]
                dest.write_bytes(stock)

        unrelated = game / "notes-user.bin"
        unrelated.write_bytes(b"unchanged unrelated file")
        assert not (game / state_file).exists()

        def snap():
            return snapshot(game, skip_paths=skip_paths, skip_prefix=skip_prefix)

        def call(mode: str, *, expect: int = 0):
            nonlocal run_count
            run_count += 1
            before = time.perf_counter()
            proc = subprocess.run([str(exe), mode, str(game)], cwd=sandbox, capture_output=True, encoding="utf-8", errors="replace", timeout=40)
            duration = time.perf_counter() - before
            assert proc.returncode == expect, (mode, proc.returncode, proc.stdout, proc.stderr)
            return duration, (proc.stdout + proc.stderr).strip()

        def pin_targets():
            for pin in manifest["entries"]:
                data = (game / pin["path"]).read_bytes()
                assert (sha(data), len(data)) == (pin["target_sha256"], pin["target_size"]), pin["path"]

        initial = snap()
        pinned = manifest["entries"]
        stock_entries = [p for p in pinned if p.get("stock_sha256")]
        added_entries = [p for p in pinned if not p.get("stock_sha256")]

        # 1. Wrong build ID refused cleanly with 0 writes
        unsupported_build = f"{int(build_id) + 1}" if build_id.isdigit() else f"{build_id}_unsupported"
        acf.write_bytes(correct_acf.replace(build_id.encode(), unsupported_build.encode()))
        call("--install", expect=1)
        assert snap() == initial
        acf.write_bytes(correct_acf)
        cases["unsupported_build_no_write"] = True

        # 2. Tampered stock file refused cleanly
        if stock_entries:
            tampered = game / stock_entries[-1]["path"]
            raw = tampered.read_bytes()
            tampered.write_bytes(bytes([raw[0] ^ 1]) + raw[1:])
            before_refusal = snap()
            call("--install", expect=1)
            assert snap() == before_refusal
            tampered.write_bytes(raw)
            cases["tampered_stock_no_write"] = True

        # 3. Lock/rollback failure mid-install
        if stock_entries:
            lock_target = game / stock_entries[len(stock_entries) // 2]["path"]
            kernel, handle = hold_without_delete(lock_target)
            try:
                call("--install", expect=1)
                assert snap() == initial and not (game / state_file).exists()
            finally:
                assert kernel.CloseHandle(handle)
            cases["rollback_locked_file_install"] = True

        # 4. Clean install + idempotency
        seconds, _ = call("--install")
        assert (game / state_file).is_file()
        pin_targets()
        expected_tree = initial | {x["path"]: (x["target_size"], x["target_sha256"]) for x in pinned}
        expected_tree[state_file] = snap()[state_file]
        assert snap() == expected_tree
        cases["clean_install_targets_verified"] = len(pinned)
        cases["install_seconds"] = round(seconds, 3)

        times = {n: (game / n).stat().st_mtime_ns for n in expected_tree}
        call("--install")
        assert snap() == expected_tree
        assert times == {n: (game / n).stat().st_mtime_ns for n in expected_tree}
        cases["idempotent_reinstall_no_write"] = True

        # 5. Tampered owned file refusal on uninstall
        if added_entries:
            modified = game / added_entries[-1]["path"]
            raw_mod = modified.read_bytes()
            modified.write_bytes(raw_mod + b"changed")
            before_refusal = snap()
            call("--uninstall", expect=1)
            assert snap() == before_refusal
            modified.write_bytes(raw_mod)
            cases["modified_owned_file_refusal"] = True

        # 6. Clean uninstall + idempotent uninstall
        call("--uninstall")
        assert snap() == initial
        call("--uninstall")
        assert snap() == initial
        cases["clean_and_idempotent_uninstall"] = True

    assert sha(exe.read_bytes()) == expected_hash
    report = {"exe_sha256": expected_hash, "exact_exe_runs": run_count, "cases": cases}
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe", type=Path)
    parser.add_argument("--payload-manifest", type=Path, required=True)
    parser.add_argument("--trial-manifest", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--state-file", required=True)
    parser.add_argument("--install-dir", required=True)
    parser.add_argument("--app-id", required=True)
    parser.add_argument("--build-id", required=True)
    parser.add_argument("--skip-prefix", default="", help="Optional filename prefix to omit from snapshots")
    args = parser.parse_args()
    run(
        args.exe.resolve(strict=True),
        args.payload_manifest.resolve(strict=True),
        args.trial_manifest.resolve(strict=True),
        args.report,
        state_file=args.state_file,
        install_dir_name=args.install_dir,
        app_id=args.app_id,
        build_id=args.build_id,
        skip_prefix=args.skip_prefix,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
