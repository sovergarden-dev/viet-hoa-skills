#!/usr/bin/env python3
"""Lint structural integrity, markdown links, JSON templates, hygiene, and active asset contracts for viet-hoa skills."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT_LEVEL_DISALLOWED_RE = (
    re.compile(r"c:[/\\]users[/\\]rurus", re.IGNORECASE),
    re.compile(r"g:[/\\]ai[/\\]hermes", re.IGNORECASE),
    re.compile(r"d:[/\\]steamlibrary", re.IGNORECASE),
    re.compile(r"[\w\.-]+@(?:bot\.cue\.im|cue\.im)", re.IGNORECASE),
    re.compile(r"gho_[a-zA-Z0-9_]{30,}"),
    re.compile(r"\b(?:Well_Dweller|Third_Crisis|Neon_Night_18|Bo_Teal_Lotus|Apocalypse_with_Femboy)\b", re.IGNORECASE),
)
ALLOWLIST_SCAN = {"lint_skill_package.py", "check_hygiene.py"}
LINK_PATTERN = re.compile(r"`((?:references|templates|scripts|assets)/[^`\s]+)`")
ARCHIVE_REF_RE = re.compile(r"_archive/")

VIETHOA_REQUIRED_PATHS = [
    "SKILL.md",
    "references/contracts/canonical-invariants-contract.md",
    "references/task-reference-map.md",
    "references/generic-external-agent-handoff.md",
    "references/anti-domestication-corpus.md",
    "references/english-source-semantic-policy.md",
    "references/injection-ladder.md",
    "references/engine-guides/unity-addressables-and-tmp-guide.md",
    "references/engine-guides/unreal-pak-and-iostore-guide.md",
    "references/unreal-legacy-ini-cue-vtt-handoff.md",
    "scripts/_vendor/hermes_io.py",
    "scripts/external_agent_handoff.py",
    "scripts/plan1_safety_detector.py",
    "scripts/domestication_detector.py",
    "scripts/pronoun_validator.py",
    "scripts/audit_name_provenance.py",
    "scripts/editor_handoff_v2.py",
    "templates/project-state.json",
    "templates/english-policy.csv",
    "templates/proper-noun-ledger.csv",
]


def check_frontmatter(skill_md: Path) -> list[str]:
    issues: list[str] = []
    text = skill_md.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        return [f"{skill_md.name}: missing YAML frontmatter"]
    parts = text.split("---\n", 2)
    if len(parts) < 3:
        return [f"{skill_md.name}: unclosed YAML frontmatter"]
    fm = parts[1]
    for required_key in ("name:", "description:", "version:"):
        if required_key not in fm:
            issues.append(f"{skill_md.name}: missing frontmatter key '{required_key}'")
    return issues


def check_markdown_links(skill_dir: Path, md_file: Path) -> list[str]:
    issues: list[str] = []
    text = md_file.read_text(encoding="utf-8", errors="ignore")
    # Strip fenced code blocks before extracting relative path references
    stripped = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
    if ARCHIVE_REF_RE.search(stripped):
        issues.append(f"{md_file.relative_to(skill_dir).as_posix()}: references archived path '_archive/'")
    for match in LINK_PATTERN.finditer(stripped):
        rel = match.group(1).split("#", 1)[0].rstrip(".,:;)")
        if not rel or "*" in rel or "<" in rel or "{" in rel or rel.endswith("/"):
            continue
        target = skill_dir / rel
        if not target.exists():
            issues.append(f"{md_file.relative_to(skill_dir).as_posix()}: broken path link '{rel}'")
    return issues


def check_json_templates(skill_dir: Path) -> list[str]:
    issues: list[str] = []
    tpl_dir = skill_dir / "templates"
    if not tpl_dir.is_dir():
        return issues
    for jf in sorted(tpl_dir.rglob("*.json")):
        try:
            json.loads(jf.read_text(encoding="utf-8"))
        except Exception as exc:
            issues.append(f"{jf.relative_to(skill_dir).as_posix()}: invalid JSON ({exc})")
    return issues


def check_hygiene(skill_dir: Path) -> list[str]:
    issues: list[str] = []
    for path in sorted(skill_dir.rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts or path.name in ALLOWLIST_SCAN:
            continue
        if path.suffix.lower() in {".ttf", ".otf", ".png", ".ico", ".bmp", ".jpg", ".font"}:
            continue
        txt = path.read_text(encoding="utf-8", errors="ignore")
        for pat in ROOT_LEVEL_DISALLOWED_RE:
            if pat.search(txt):
                issues.append(f"{path.relative_to(skill_dir).as_posix()}: disallowed pattern matched ({pat.pattern})")
    return issues


def lint_skill(skill_dir: Path) -> tuple[bool, list[str], dict[str, int]]:
    skill_dir = skill_dir.resolve()
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        return False, [f"Missing SKILL.md in {skill_dir}"], {}

    issues: list[str] = []
    issues.extend(check_frontmatter(skill_md))
    issues.extend(check_markdown_links(skill_dir, skill_md))
    ref_dir = skill_dir / "references"
    if ref_dir.is_dir():
        for ref_md in sorted(ref_dir.rglob("*.md")):
            issues.extend(check_markdown_links(skill_dir, ref_md))
    issues.extend(check_json_templates(skill_dir))
    issues.extend(check_hygiene(skill_dir))

    if skill_dir.name == "viethoa":
        for rel in VIETHOA_REQUIRED_PATHS:
            if not (skill_dir / rel).exists():
                issues.append(f"viethoa missing required active asset: {rel}")

    file_count = sum(1 for p in skill_dir.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    skill_bytes = len(skill_md.read_text(encoding="utf-8").replace("\r\n", "\n").encode("utf-8"))
    if skill_bytes > 15360:
        issues.append(f"SKILL.md LF size {skill_bytes} exceeds 15360 bytes")

    stats = {"files": file_count, "skill_md_lf_bytes": skill_bytes}
    return len(issues) == 0, issues, stats


def main(argv: list[str]) -> int:
    if not argv:
        print("Usage: lint_skill_package.py <skill_dir> [<skill_dir> ...]", file=sys.stderr)
        return 2
    all_ok = True
    results = []
    for raw in argv:
        ok, issues, stats = lint_skill(Path(raw))
        if not ok:
            all_ok = False
        results.append({"skill": raw, "ok": ok, "stats": stats, "issues": issues})
    print(json.dumps({"all_ok": all_ok, "results": results}, ensure_ascii=False, indent=2))
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
