#!/usr/bin/env python3
"""Synchronize monorepo localization skills into local Hermes and Antigravity skill directories."""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent

HERMES_SKILL_MAP: dict[str, str] = {
    "viethoa": "gaming/viethoa",
    "fonttv": "gaming/fonttv",
    "bientaptay": "software-development/bientaptay",
    "buildpatch": "software-development/buildpatch",
    "cron-tuning": "software-development/cron-tuning",
}


def default_hermes_skills_dir() -> Path:
    """Resolve the default local Hermes skills directory without hardcoding machine paths."""
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        candidate = Path(local_app_data) / "hermes" / "skills"
        if candidate.parent.exists():
            return candidate
    return Path.home() / ".hermes" / "skills"


def default_antigravity_skills_dir() -> Path:
    """Resolve the default Antigravity user skills directory."""
    return Path.home() / ".gemini" / "config" / "skills"


def _sha256_bytes(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def _collect_relative_files(base: Path) -> dict[str, Path]:
    if not base.exists():
        return {}
    files: dict[str, Path] = {}
    for p in sorted(base.rglob("*")):
        if not p.is_file() or "__pycache__" in p.parts or p.suffix == ".pyc":
            continue
        files[p.relative_to(base).as_posix()] = p
    return files


def compute_sync_plan(src: Path, dst: Path) -> dict[str, list[str]]:
    """Compute missing, changed, and extra relative file paths between src and dst."""
    src_files = _collect_relative_files(src)
    dst_files = _collect_relative_files(dst)
    src_keys = set(src_files)
    dst_keys = set(dst_files)

    missing = sorted(src_keys - dst_keys)
    extra = sorted(dst_keys - src_keys)
    changed = sorted(k for k in (src_keys & dst_keys) if _sha256_bytes(src_files[k]) != _sha256_bytes(dst_files[k]))
    return {"missing": missing, "changed": changed, "extra": extra}


def apply_mirror_sync(src: Path, dst: Path, *, dry_run: bool = False) -> dict[str, list[str]]:
    """Mirror src into dst byte-for-byte, removing stale files and empty directories."""
    if not src.is_dir():
        raise FileNotFoundError(f"Source skill directory missing: {src}")
    plan = compute_sync_plan(src, dst)
    if dry_run:
        return plan

    dst.mkdir(parents=True, exist_ok=True)
    for rel in plan["extra"]:
        (dst / rel).unlink()
    for dirpath, dirnames, filenames in os.walk(dst, topdown=False):
        dp = Path(dirpath)
        if dp == dst:
            continue
        if dp.name == "__pycache__":
            shutil.rmtree(dp, ignore_errors=True)
        elif not dirnames and not filenames:
            dp.rmdir()

    for rel in plan["missing"] + plan["changed"]:
        target = dst / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src / rel, target)
    return plan


def run_pre_sync_checks(repo_root: Path, skills_to_lint: list[Path]) -> int:
    """Run vendor, hygiene, and package lint gates before modifying live directories."""
    steps: list[list[str]] = [
        [sys.executable, "-X", "utf8", str(repo_root / "tools" / "vendor_shared.py"), "--check"],
        [sys.executable, "-X", "utf8", str(repo_root / "tools" / "check_hygiene.py")],
    ]
    linter = repo_root / "skills" / "viethoa" / "scripts" / "lint_skill_package.py"
    if linter.is_file() and skills_to_lint:
        steps.append([sys.executable, "-X", "utf8", str(linter), *[str(p) for p in skills_to_lint]])
    for cmd in steps:
        res = subprocess.run(cmd, cwd=repo_root, check=False)
        if res.returncode != 0:
            return res.returncode
    return 0


def build_sync_pairs(
    repo_root: Path,
    hermes_dir: Path,
    antigravity_dir: Path,
    *,
    include_dich: bool,
) -> list[tuple[str, Path, Path]]:
    pairs: list[tuple[str, Path, Path]] = [
        (name, repo_root / "skills" / name, hermes_dir / rel)
        for name, rel in HERMES_SKILL_MAP.items()
    ]
    if include_dich:
        pairs.append(("dich", repo_root / "antigravity-skills" / "dich", antigravity_dir / "dich"))
    return pairs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=ROOT_DIR)
    parser.add_argument("--hermes-skills-dir", type=Path, default=None)
    parser.add_argument("--antigravity-skills-dir", type=Path, default=None)
    parser.add_argument("--include-dich", action="store_true", help="Also sync antigravity-skills/dich")
    parser.add_argument("--check", action="store_true", help="Verify parity without writing")
    parser.add_argument("--dry-run", action="store_true", help="Print planned changes without writing")
    parser.add_argument("--no-lint", action="store_true", help="Skip pre-sync vendor/hygiene/lint gates")
    args = parser.parse_args(argv)

    repo_root = args.repo_root.resolve()
    hermes_dir = (args.hermes_skills_dir or default_hermes_skills_dir()).expanduser().resolve()
    antigravity_dir = (args.antigravity_skills_dir or default_antigravity_skills_dir()).expanduser().resolve()

    if not args.check and not args.no_lint:
        hermes_srcs = [repo_root / "skills" / name for name in HERMES_SKILL_MAP]
        rc = run_pre_sync_checks(repo_root, hermes_srcs)
        if rc != 0:
            return rc

    pairs = build_sync_pairs(repo_root, hermes_dir, antigravity_dir, include_dich=args.include_dich)
    drifts = 0
    for name, src, dst in pairs:
        if not src.is_dir():
            print(f"[ERROR] Missing source skill {name}: {src}", file=sys.stderr)
            return 2
        if args.check:
            plan = compute_sync_plan(src, dst)
        else:
            plan = apply_mirror_sync(src, dst, dry_run=args.dry_run)
        changed_count = len(plan["missing"]) + len(plan["changed"]) + len(plan["extra"])
        if changed_count:
            drifts += changed_count
            mode = "DRIFT" if args.check else ("DRY-RUN" if args.dry_run else "SYNCED")
            print(f"[{mode}] {name}: +{len(plan['missing'])} ~{len(plan['changed'])} -{len(plan['extra'])} -> {dst}")
        else:
            print(f"[OK] {name}: 100% parity -> {dst}")

    if args.check and drifts > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
