#!/usr/bin/env python3
"""Package deterministic standalone skill archives, full suite bundle, and SHA256SUMS.txt."""
from __future__ import annotations

import argparse
import hashlib
import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SKILLS = ("viethoa", "cron-tuning", "fonttv", "bientaptay", "buildpatch")
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+(?:[-+][A-Za-z0-9.-]+)?$")
FIXED_ZIP_TIME = (2026, 1, 1, 0, 0, 0)
FULL_BUNDLE_TOP_FILES = ("LICENSE", "NOTICE.md", "README.md", "CHANGELOG.md", ".gitignore")
FULL_BUNDLE_DIRS = ("_shared", "tools", "skills", "antigravity-skills")
EXCLUDED_NAMES = {"__pycache__", ".git", "_dogfood", "dogfood"}


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def _should_skip(rel_parts: tuple[str, ...]) -> bool:
    return any(part in EXCLUDED_NAMES or part.endswith(".pyc") for part in rel_parts)


def _write_deterministic_zip(dest: Path, entries: list[tuple[Path, str]]) -> None:
    """Write entries into dest ZIP deterministically and verify integrity via testzip()."""
    tmp = dest.with_suffix(".zip.tmp")
    with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for src, arcname in sorted(entries, key=lambda item: item[1]):
            info = zipfile.ZipInfo(filename=arcname, date_time=FIXED_ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zf.writestr(info, src.read_bytes())
    with zipfile.ZipFile(tmp, "r") as zf:
        bad = zf.testzip()
        if bad is not None:
            raise RuntimeError(f"Corrupted ZIP member {bad} in {dest.name}")
    tmp.replace(dest)


def _collect_dir_entries(base: Path, arc_prefix: str) -> list[tuple[Path, str]]:
    entries: list[tuple[Path, str]] = []
    for p in sorted(base.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(base)
        if _should_skip(rel.parts):
            continue
        entries.append((p, f"{arc_prefix}/{rel.as_posix()}"))
    return entries


def validate_out_dir(out_dir: Path, repo_root: Path) -> Path:
    resolved_out = out_dir.expanduser().resolve()
    resolved_root = repo_root.resolve()
    if resolved_out == resolved_root or resolved_out.is_relative_to(resolved_root):
        raise ValueError(f"--out-dir must be outside the repository root ({resolved_root}): {resolved_out}")
    return resolved_out


def run_verify_gates(repo_root: Path) -> int:
    steps = [
        [sys.executable, "-X", "utf8", str(repo_root / "tools" / "vendor_shared.py"), "--check"],
        [sys.executable, "-X", "utf8", str(repo_root / "tools" / "check_hygiene.py")],
    ]
    linter = repo_root / "skills" / "viethoa" / "scripts" / "lint_skill_package.py"
    if linter.is_file():
        steps.append([sys.executable, "-X", "utf8", str(linter), *[str(repo_root / "skills" / s) for s in SKILLS]])
    for cmd in steps:
        res = subprocess.run(cmd, cwd=repo_root, check=False)
        if res.returncode != 0:
            return res.returncode
    return 0


def build_release_bundle(repo_root: Path, version: str, out_dir: Path, *, skip_verify: bool = False) -> list[Path]:
    clean_ver = version.lstrip("v")
    if not VERSION_RE.match(clean_ver):
        raise ValueError(f"Invalid version string: {version}")
    out = validate_out_dir(out_dir, repo_root)
    if not skip_verify:
        rc = run_verify_gates(repo_root)
        if rc != 0:
            raise RuntimeError(f"Pre-package verification gates failed with exit {rc}")

    out.mkdir(parents=True, exist_ok=True)
    artifacts: list[Path] = []
    for skill in SKILLS:
        skill_dir = repo_root / "skills" / skill
        if not skill_dir.is_dir():
            raise FileNotFoundError(f"Missing skill directory: {skill_dir}")
        zip_path = out / f"{skill}-{clean_ver}.zip"
        _write_deterministic_zip(zip_path, _collect_dir_entries(skill_dir, skill))
        artifacts.append(zip_path)

    full_entries: list[tuple[Path, str]] = []
    for fname in FULL_BUNDLE_TOP_FILES:
        fpath = repo_root / fname
        if fpath.is_file():
            full_entries.append((fpath, fname))
    for dname in FULL_BUNDLE_DIRS:
        dpath = repo_root / dname
        if dpath.is_dir():
            full_entries.extend(_collect_dir_entries(dpath, dname))
    suite_zip = out / f"viet-hoa-skills-{clean_ver}.zip"
    _write_deterministic_zip(suite_zip, full_entries)
    artifacts.append(suite_zip)

    sums_path = out / "SHA256SUMS.txt"
    lines = [f"{_sha256_file(p)}  {p.name}\n" for p in sorted(artifacts, key=lambda x: x.name)]
    sums_path.write_text("".join(lines), encoding="utf-8", newline="\n")
    artifacts.append(sums_path)
    return artifacts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True, help="Release version, e.g. 1.3.0")
    parser.add_argument("--out-dir", type=Path, required=True, help="Output directory strictly outside repository root")
    parser.add_argument("--repo-root", type=Path, default=ROOT_DIR)
    parser.add_argument("--skip-verify", action="store_true", help="Skip vendor/hygiene/lint gates")
    args = parser.parse_args(argv)

    try:
        artifacts = build_release_bundle(
            args.repo_root.resolve(),
            args.version,
            args.out_dir,
            skip_verify=args.skip_verify,
        )
    except (ValueError, FileNotFoundError, RuntimeError) as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    for path in artifacts:
        print(path.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
