# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.3.2] - 2026-12-12

### Added
- **viethoa:** Added `mapping.domain_column` support in `skills/viethoa/scripts/external_agent_handoff.py` (`_parse_canonical_rows`, `_read_canonical_table_by_domain`, `export_package`, `validate_return`) so combined canonical CSVs can emit per-row domains instead of one fixed domain.
- **viethoa:** Added pre-export `english-policy.csv` policy-gap scanning (`_scan_policy_gaps`, `_detect_non_source_script`, `_load_reference_coverage`) emitting `guides/policy-gap-warnings.csv` for unlisted locked `name-provenance-ledger.csv` standalone rows and non-source-script dominant rows (`>= 3` non-modifier letters and `>= 50%` outside `source_language` after stripping `protected_tokens`, blocking under `--strict-hygiene`) plus non-blocking `guides/reference-untranslated-audit.csv` with per-namespace absence ratios when `>= 2` `guides/references/*.tsv` files exist.
- **viethoa:** Added 6 regression tests in `skills/viethoa/scripts/tests/test_external_agent_handoff.py` covering `domain_column`, misaligned `domain::key` rejection, `source_sha256`/`identity_expected` drift, locked ledger gaps, non-source-script detection (with modifier/homoglyph negative controls), and non-blocking reference-untranslated audit.

### Changed
- **viethoa & docs:** Updated `skills/viethoa/references/english-source-semantic-policy.md`, `skills/viethoa/references/preparation-completion-gate.md`, and `skills/viethoa/references/generic-external-agent-handoff.md` with Phase-0 foreign-script and all-references-untranslated namespace audit rules, and pointed the standalone `viethoa` download link in `README.md` to `1.3.2`.
- **skills & dich:** Added `platforms: [windows, linux, macos]` metadata to `viethoa` and `cron-tuning`, linked `references/contracts/canonical-invariants-contract.md` in `buildpatch`, `cron-tuning`, and `fonttv`, shortened `bientaptay` frontmatter description, completed missing reference entries in `skills/viethoa/references/task-reference-map.md`, and switched `antigravity-skills/dich/SKILL.md` CLI examples to `python -B -X utf8`.

### Fixed
- **viethoa:** Added fail-closed `_validate_english_policy_alignment()` in `skills/viethoa/scripts/external_agent_handoff.py` to reject mismatched `(domain, key)` prefixes (such as split `domain`/`key` vs `all` + `Domain::Key`), `source_sha256` mismatches, and `identity_expected` mismatches before generating an outbound handoff package.

## [1.3.1] - 2026-11-29

### Added
- **antigravity-skills & bridge:** Versioned Antigravity `dich` skill into `antigravity-skills/dich/` and added a 5-row Hermes↔`dich` end-to-end integration test (`tools/tests/test_hermes_dich_bridge.py`) covering `external_agent_handoff.py`, `PROMPT_FOR_DICH.txt`, `prep_units.py`, Pass 1/2 checkpoints, `finalize_return.py`, and `validate_return`.
- **tools:** Added pure-stdlib `tools/sync_hermes.py` (parity sync + `--check`, `--dry-run`, `--include-dich`) and `tools/package_release.py` (deterministic 6-ZIP + `SHA256SUMS.txt` bundler with out-of-repo `--out-dir` guard) with unit tests in `tools/tests/test_release_and_sync_tools.py`.
- **buildpatch:** Added `skills/buildpatch/scripts/tests/test_chassis_compile.py` verifying .NET 8 `InstallerChassis` compilation, `--layout-probe`, `--render-probe`, `verify_installer_gui_layout.py`, and `verify_signature.py` on Windows hosts.

### Changed
- **ci:** Installed `numpy`, `pillow`, `fonttools`, and `uharfbuzz` for `fonttv` tests, upgraded `actions/checkout` to `v7.0.1` (`node24`) and `actions/setup-python` to `v7.1.0` (`node24`) across both jobs in `.github/workflows/ci.yml`, and wired `skills/buildpatch/scripts/tests` plus `antigravity-skills/dich/scripts` tests into `hygiene-and-contracts`.
- **docs:** Updated `README.md` §2 monorepo tree with `tools/sync_hermes.py`, `tools/package_release.py`, and `antigravity-skills/dich/`, and pointed the standalone `viethoa` download link to `1.3.1`.

### Fixed
- **bientaptay:** Added POSIX `fcntl` locking fallback in `InstallerLock` (`skills/bientaptay/scripts/template_swap.py`) so Linux CI runners execute lock tests without Windows `msvcrt`.
- **buildpatch:** Fixed `CS0120` static-context compile errors (`S(8)` -> `form.S(8)`) on lines 560 and 583 of `skills/buildpatch/templates/InstallerChassis.cs`.

## [1.3.0] - 2026-11-29

### Added
- **viethoa:** Added three consolidated engine guides (`references/engine-guides/unity-il2cpp-typetree-and-i2-guide.md`, `references/engine-guides/unity-tmp-sdf-and-font-guide.md`, `references/engine-guides/unreal-pak-and-iostore-guide.md`), active legacy handoff guide (`references/unreal-legacy-ini-cue-vtt-handoff.md`), and `host_private/PROMPT_FOR_DICH.txt` emission in `scripts/external_agent_handoff.py` with tests in `scripts/tests/test_external_agent_handoff.py`.
- **buildpatch:** Added starter templates (`templates/InstallerChassis.csproj`, `templates/app.manifest`, `templates/verify_transaction.py`, `templates/assets/AlexBrush-Regular.ttf`, `templates/assets/alex-brush-OFL.txt`) and mechanical signature validator (`scripts/verify_signature.py`).
- **fonttv & cron-tuning:** Added `fonttv/references/sdf-atlas-weight-parity.md` and `cron-tuning` self-removal lifecycle doc/template (`references/lifecycle-and-retention.md`, `templates/completion_receipt.json`).

### Changed
- **viethoa & companion skills:** Streamlined `SKILL.md` across all 5 skills under the 15 KB budget, consolidated 52 fragmented single-session Unity/Unreal notes into 4 authoritative engine guides (alongside expanded `engine-guides/unity-addressables-and-tmp-guide.md`), and updated cross-references (`pixel-and-il2cpp-routing.md`, `task-reference-map.md`, `injection-ladder.md`, `unattended-model-routing-and-prompt-budget.md`).
- **buildpatch:** Upgraded `templates/InstallerChassis.cs` and `templates/installer-gui-layout.example.json` alignment with `scripts/verify_installer_gui_layout.py` and updated `references/high-dpi-and-display-scaling-contract.md` and `references/native-gui-implementation.md`.
- **ci & tooling:** Expanded `.github/workflows/ci.yml` to run full `fonttv`, `bientaptay`, and `cron-tuning` test discovery plus `verify_installer_gui_layout.py`, generalized `lint_skill_package.py`, and tightened `tools/check_hygiene.py` per-skill file count budget from `<= 130` to `<= 90`.

### Removed
- **viethoa & fonttv:** Archived retired v2.5 two-phase handoff scripts/templates/docs (`_archive/viethoa-v2.5/`), single-game case files (`_archive/case-studies/viethoa/`, `_archive/case-studies/fonttv/`), and superseded fragmented Unity/Unreal notes (`_archive/engine-notes/viethoa/`).

## [1.2.1] - 2026-11-09
### Fixed & Improved
- **Cross-Layout Companion Skill Resolution:** `bientaptay/scripts/install_bientaptay.py`, `bientaptay/scripts/tests/test_install_fault.py`, and `viethoa/scripts/tests/test_editor_v2_dotnet.py` now automatically resolve sibling skills across both the Hermes category layout (`gaming/viethoa`, `software-development/bientaptay`) and the monorepo layout (`skills/viethoa`, `skills/bientaptay`), enabling 100% execution of all .NET 8 WPF/Core fault-injection tests inside the monorepo (0 skipped).
- **CI Linter Generalization:** Generalized `viethoa/scripts/lint_skill_package.py` and `.github/workflows/ci.yml` to audit frontmatter, empty files, and backticked package links across all 5 skills (`viethoa`, `fonttv`, `bientaptay`, `buildpatch`, `cron-tuning`).
- **FontTV Optional Dependency Guard:** Guarded `DotShapes` in `fonttv/scripts/tests/test_p1.py` with `HAS_FONTTOOLS` so stdlib-only Python environments cleanly skip instead of failing on `ModuleNotFoundError`.
- **Cron Self-Removal Alignment:** Aligned `viethoa/references/plan1-operating-contract.md` and `viethoa/references/translation-execution-modes.md` with the `cron-tuning` hard invariant (`hermes cron remove <exact_job_id>` from worker script + `hermes cron list` readback, never leaving completed jobs in `paused` state).

## [1.2.0] - 2026-11-09
### 🚀 Official Stable Release (Buildpatch v0.6.0 & FontTV v0.23.0)
- **buildpatch (v0.6.0):**
  - Upgraded `templates/InstallerChassis.cs` to the v0.6.0 Production Chassis featuring Single Source of Truth (SSOT) layout geometry, mathematical PerMonitorV2 High-DPI scaling, dynamic `FontCache`, and automated self-probing layout verification.
  - Updated `templates/installer-gui-layout.example.json` to the 8-control canonical dock specification (`folder`, `build`, `path`, `browse`, `uninstall`, `install`, `status`, `signature`).
  - Added `references/high-dpi-and-display-scaling-contract.md` and `scripts/verify_installer_dpi_matrix.py` enforcing numerical DPI validation across scaling tuples (100%, 125%, 150%, 200%).
  - Added `references/unity-tmp-font-and-glyph-integrity-contract.md` and `scripts/verify_tmp_glyph_map.py` enforcing the Unity TextMeshPro SDF glyph collision and Vietnamese coverage gate.
- **fonttv (v0.23.0):**
  - Added Rule #3 (*Decoder before effect*) in `SKILL.md` and expanded `references/font-engineering-research.md` with offline BC3 payload/trailer boundary verification rules.
  - Added critical pre-baked TextMeshPro SDF glyph collision guardrails in `references/strategy-p1-replace.md`, mandating fallback FontAsset chains (`m_FallbackFontAssetTable`) or runtime `UILanguageFontSettings` redirection instead of raw `m_FontData` replacement.
- **viethoa (v2.24.1):**
  - Promoted `v1.1.1-rc.1` and `v1.1.1-rc.2` directional kinship disambiguation, token-window occurrence matching, and Ren'Py/TMP placeholder tag masking (`INTERPOLATION_TAG_PATTERN`) to stable.
- **Local Hermes Agent Synchronization:**
  - Synchronized all 5 skills (`viethoa`, `fonttv`, `bientaptay`, `buildpatch`, `cron-tuning`) 100% byte-for-byte (0 CRLF) between the monorepo and local Hermes Agent skills directory.

## [1.1.0] - 2026-10-12
### 🚀 Official Stable Release Promotion
- **Promoted to Stable on Same Commit:** Promoted directly from `v1.1.0-rc.1` (commit `768d6a7e6603751996406958b8d0483d8a47322f`) following 100% pass on real-world multi-genre dogfooding validation (C29).
- **Dogfooding Validation Results (C29 Exit Criteria):**
  - Total real-world game lines audited: **7,866 lines** across 3 independent game projects (Classic RPG, Asian Mythology, and Adult Cyberpunk).
  - **Precision Rate: 100%** (4/4 flagged cases verified as True Positives on bureaucratic jargon softening).
  - **Recall Rate: 100%** (18/18 synthetic positive injection test cases detected across all 4 categories).
  - **Negative Controls: 0 False Positives** across 52 paired controls (including NFD decomposed variants and rich-text tags).
  - **P0 Blockers: 0**.
- **Audited & Approved:** Formally certified under Notion AI Red Team Round 4 verdict `SY07-R4-T6-PCDK-20261012-1BBC`.

## [1.1.1-rc.2] - 2026-10-13

### Added
- **viethoa**: Bổ sung bộ lọc che chắn thẻ định dạng và biến nội suy (`INTERPOLATION_TAG_PATTERN` & `mask_tags_and_placeholders`) bảo toàn chuẩn C28 cho engine Ren'Py (`[player_name]`, `[name!u]`, `[x:.2f]`, `[[...]]`, `{{...}}`, `{color=...}`, `{b}`, `{i}`, `{u}`, `{s}`, `{w}`, `{p}`, `{nw}`, `{fast}`, `{a=...}`), Unity TMP (`<color=...>`, `<style=...>`, `<b>`, `<i>`), và code placeholders (`%(name)s`, `%s`, `{0}`, `${variable}`).
- **viethoa**: Bổ sung unit test `test_renpy_tag_isolation_and_formatting` bảo đảm đại từ bên trong thẻ không bị bóc tách nhầm thành xưng hô hội thoại.
- **viethoa**: Xây dựng Tier-1 Ren'Py placeholder mini-harness độc lập ngoài repo tại `_dogfood/renpy_tier1/` (75 dòng thoại synthetic, tuân thủ C26), đạt 100% trên cả 5 bất biến (Placeholder Parity, Tag Balancing, Tag Isolation, 0/50 Clean FP + 25/25 Dirty Recall, C28 100% NFC).
- **viethoa**: Mở rộng bộ kiểm thử hồi quy `skills/viethoa/scripts/tests/test_pronoun_validator.py` lên 32 ca lỗi synthetic và 52 ca chuẩn đối chứng (phủ toàn diện các bẫy từ đồng âm `con, ba, u, thầy, cháu`).
- **viethoa**: Bổ sung kiểm thử byte-exact Unicode NFC cho chuẩn C28, đảm bảo trường dữ liệu báo cáo luôn giữ nguyên dạng NFC bất biến kể cả khi nạp input NFD decomposed.
- **ci**: Ghim runner cố định `ubuntu-24.04 LTS`, thiết lập timeout 10 phút, ghim SHA commit cho `actions/checkout@11bd719` (# v4.2.2) và `actions/setup-python@4237552` (# v5.4.0), bổ sung job `canary-runner` trên `ubuntu-latest` (`continue-on-error: true`) và `.github/dependabot.yml`.
- **docs**: Ghi nhận phán quyết chính thức Notion AI Red Team Round 5 (`SY07-R5-T7-PCDK-20261012-E86E`).

### Fixed
- **viethoa**: Tái cấu trúc thứ tự ưu tiên trong `scan_dialogue_rows`: tra cứu ma trận quan hệ 6 cấp (`best_rule`) trước khi áp dụng rào chắn giới tính chưa xác định (`Unknown-Gender Guardrail`), tự động miễn trừ đại từ tự xưng hợp lệ của người nói (`allowed_self`).
- **viethoa**: Nâng cấp thuật toán `find_standalone_occurrences` kiểm tra trên chuỗi token gốc, phân biệt triệt để số từ `ba` (trước phân loại từ số lượng), danh từ thân tộc người cha `ba` (trước hạt hô ngữ), danh từ 1 ký tự `u` (trước từ tình thái mẹ), và cụm đại từ tập thể/phản thân (`anh em mình`, `tâm hồn mình`).

## [1.1.1-rc.1] - 2026-10-12

### Fixed
- **viethoa**: Nâng cấp lõi `scripts/pronoun_validator.py` sang kiến trúc Token-Window Standalone Occurrence Matching (`find_standalone_occurrences`), giải quyết triệt để vấn đề over-suppression và false positives trên các cụm từ quan hệ thân tộc.
- **viethoa**: Bổ sung bộ lọc tiền tố ngữ cảnh `LEFT_MODIFIERS` (`các`, `mấy`, `đám`, `lũ`, `nhóm`, `lời`, `tiếng`, `theo`, `nhờ`) và hậu tố chỉ định `RIGHT_DEMONSTRATIVES` (`ấy`, `đó`, `này`, `kia`), phân biệt chính xác đại từ gọi trực tiếp với danh từ sở hữu/tường thuật ngôi thứ ba (`lời anh dặn`) và đại từ nhóm (`các em`).
- **viethoa**: Mở rộng `COMPOUND_FALSE_POSITIVES` với các danh từ thân tộc và trạng từ phản thân (`anh trai`, `chị gái`, `em út`, `một mình`, `tự mình`, `chính mình`).
- **viethoa**: Mở rộng tập từ vựng thân tộc tiếng Việt (`ALL_SELF_PRONOUNS` bổ sung `mẹ, cha, bố, ba, má, thầy, u`; `DIRECT_CALL_PRONOUNS` bổ sung `con, cháu`).
- **viethoa**: Chuẩn hóa toàn diện hai chiều Unicode theo quy chuẩn C28: so khớp view qua `NFKC + casefold`, xuất bằng chứng và báo cáo giữ 100% chuẩn `NFC`.
- **viethoa**: Cập nhật tài liệu kỹ thuật `references/pronoun-consistency-policy.md` và bổ sung unit test đối chứng đạt Recall 100% (5/5) trên synthetic injections và Specificity 100% (0/7 FP) trên golden clean rows.

## [1.1.0-rc.1] - 2026-10-12
### ⚠️ Behavioral & Breaking Changes Warning
- **`domestication_detector.py` Exit Code Behavior:** Scans now exit with status code `1` whenever any violations are detected (previously informative). CI pipelines relying on strict status codes must handle this accordingly.
- **Detector Preprocessing View:** Matching now applies a strict whitelist tag-masking pass (stripping Unity TextMeshPro tags like `<color=...>`, `<sprite=...>` and placeholders like `{player}`, `{0}`, `%s` while preserving mathematical operators like `<` and `>`) combined with `NFKC` and `casefold()` on matching views. Output `source` and `target` remain 100% faithful in Unicode `NFC`.
- **18+ Content Notice:** Rule definitions and test suites explicitly cover adult terminology and colloquial slang to protect source-fidelity against administrative softening.

### Added
- **Anti-Domestication Detection Engine Expansion (P2b / C20, C27, C28):**
  - Expanded from 4 to **18 high-confidence default rules** across 4 categories:
    - *18+ Adult Euphemisms & Softening:* `horny_euphemism`, `perversion_bureaucratic`, `creampie_softening`, `slut_whore_bureaucratic`, `cum_ejaculation_softening`, `dildo_flattening`.
    - *Western Brands & Proper Nouns:* `blackdog_brand`, `titan_group_brand`, `styx_brew_brand`, `silver_bullet_brand`, `night_city_proper_noun`.
    - *Japanese Romaji Names:* `romaji_suzume`, `romaji_yukari`, `romaji_kazuha`, `romaji_shinji`, `romaji_hotaru`.
    - *Archaic Loanwords & Brand Flattening:* `trenchcoat_archaic_loanword`, `weatherbear_brand_flattening`.
  - Narrow project-specific terms (such as mascot `Dino`) are deliberately managed via project-level ledgers rather than global default rules to prevent false-positives on general vocabulary (e.g. `dinosaur fossil` -> `hóa thạch khủng long`, verified by test case `neg_52`).
  - Added `skills/viethoa/references/anti-domestication-corpus.md` documenting policies, categories, and preprocessing architecture.
  - Added `skills/viethoa/templates/proper-noun-ledger.csv` for project-level proper noun locking.
  - Expanded test suite `test_domestication_detector.py` to 13 tests with **52 paired negative controls** (including NFD decomposed variants and tag-embedded sentences) achieving **0 false-positives** (C29).
- **FontTV Router Modularization & End-to-End Golden Tests (P2a / C19, C23):**
  - Streamlined `skills/fonttv/SKILL.md` from 14.9 KB down to **8,358 bytes UTF-8 LF** (well under the 10 KB budget), eliminating token context bloat.
  - Extracted comprehensive operational guides into 3 new modular reference documents:
    - `references/unity-tmp-fallback-and-weight-policy.md`: Unity TMP mixed-weight & ransom-note fallback prevention rules.
    - `references/tool-inventory-and-verdicts.md`: Full 7-script audit capability inventory, exit codes `0..4`, semantic re-execution, and isolated test execution requirements.
    - `references/workflow-and-route-lifecycle.md`: Detailed 10-step font engineering lifecycle, route classification (A/B/C), and release proof acceptance gates.
  - Added `tools/tests/test_router_golden.py` validating link resolution (19/19 links resolve on disk), size budgets, and mandatory reading directives.
- **Dogfooding Hygiene Barrier (C26):**
  - Enhanced `tools/check_hygiene.py` with an internal game workspace pattern scanner to prevent confidential project names or proprietary raw assets from leaking into the public repository.
  - Added `.gitignore` patterns for `dogfood/` and `_dogfood/`.
- **Release Distribution Artifact Architecture (C24):**
  - Standalone release packages contain **7 verified assets**: 5 standalone skill archives (`viethoa-*.zip`, `cron-tuning-*.zip`, `fonttv-*.zip`, `bientaptay-*.zip`, `buildpatch-*.zip`), 1 complete monorepo suite archive (`viet-hoa-skills-*.zip`), and 1 cryptographic checksum file (`SHA256SUMS.txt`).

## [1.0.1] - 2026-10-12
### Added
- **GitHub Actions CI/CD Pipeline:** Automated verification on Ubuntu (`.github/workflows/ci.yml`) covering vendor synchronization, security/hygiene audit, locking invariants unit tests, and skill package linting.
- **Stand-alone Release Distribution:** Automated standalone packaging for each skill with `SHA256SUMS.txt` cryptographic verification.

## [1.0.0] - 2026-10-12
### Added
- **5 Core Localization Skills for Hermes Agent:**
  - `viethoa`: Main orchestrator, source-faithful translation, anti-domestication, exact-key merge, and pronoun matrix.
  - `cron-tuning`: Continuous background cron execution, model routing, and token budget management.
  - `fonttv`: Automated Vietnamese font expansion (TrueType, OpenType, SDF) and Unicode engine composition.
  - `bientaptay`: Integration with the BienTapTay bilingual CSV desktop editor.
  - `buildpatch`: Transactional Windows patch installer generation with guarded rollback.
- **Shared Invariants Contract v1.0.0 (`_shared/contracts/canonical-invariants-contract.md`):**
  - `INV-ATOM`: Atomic temporary sibling file writing and atomic replacement.
  - `INV-LOCK`: Cross-platform binary OS file locking with sidecar metadata envelope (`canonical.lock.json`).
  - `INV-CSV`: Exact composite key `(domain, key)` integrity and human-locked row preservation.
  - `INV-RB`: Clear demarcation of rollback responsibilities between translation data and engine binaries.
- **Shared I/O Library (`_shared/lib/hermes_io.py`):** Concurrency-safe file locking, atomic commits, and exact-key dictionary merging.
- **Hermetic Vendoring Tool (`tools/vendor_shared.py`):** Automated contract and library synchronization into each skill for 100% standalone viability.
- **Hygiene & Security Linter (`tools/check_hygiene.py`):** Automated auditing against local machine path leaks, private credentials, and copyrighted binary assets.
- **Legal Compliance & Attribution:** `LICENSE` (MIT) and `NOTICE.md` acknowledging upstream inheritance from `kann420/VH-Workflow-Skill`.

### Changed
- **Token Context Bloat Reduction:** Redesigned all `SKILL.md` files as Lazy-Load Routers, reducing token size by 60–75% (all skills under the 15 KB limit) with detailed technical guides moved to `references/`.

### Audited By
- **Notion AI Red Team Auditor (Workspace Sy07):**
  - Round 1 (Architecture & Token Budget): `SY07-R1-T1T2-PCDK-20261012-1EDB` (Conditional Pass)
  - Round 2 (Hygiene & Monorepo Packaging): `SY07-R2-T3T4-PCDK-20261012-32F6` (Conditional Pass)
  - Round 3 (Release Verification & Checksum Integrity): `SY07-R3-T5-PCDK-20261012-4D93` (Conditional Pass)
  - Round 4 (Release Gating & Dogfooding Strategy): `SY07-R4-T6-PCDK-20261012-1BBC` (Conditional Pass)
