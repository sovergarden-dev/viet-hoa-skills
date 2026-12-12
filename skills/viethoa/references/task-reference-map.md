# Task Reference Map — Lazy-Load Contract

Không nạp toàn bộ `references/`, `templates/` hoặc `scripts/` khi khởi động. Chỉ đọc đúng 1 reference theo phase hoặc engine đã được fingerprint xác nhận.

**Luồng chuẩn:** `viethoa/SKILL.md` → đúng reference bên dưới theo nhánh công việc → `fonttv` / `buildpatch` / `bientaptay` / `cron-tuning` chỉ khi chạm đúng phase. Không in stdout dài từ `execute_code` (chỉ tóm tắt JSON ngắn, chi tiết ghi vào `reports/`).

- **Plan 1 (Dịch chính bằng cron):** `references/translation-execution-modes.md` → `references/plan1-operating-contract.md` → `references/canonical-validation-and-merge-protocol.md` → `references/unattended-model-routing-and-prompt-budget.md` → `references/deterministic-batch-lifecycle.md`, sau đó đọc `cron-tuning` trước khi tạo job. Quét an toàn sau dịch bằng `scripts/plan1_safety_detector.py` (kèm `references/plan1-safety-guardrail-detection.md`).
- **Plan 2 (Bàn giao agent ngoài tổng quát v2):** `references/generic-external-agent-handoff.md` → `scripts/external_agent_handoff.py` (hỗ trợ `--guides-dir`, `--batch`, `--emit-checker`, `--zip-out`, `validate` nhận `.jsonl`/`.zip`, và quét pre-export hygiene / source collisions). Dùng cho `scope="full"` hoặc `scope="exception"`.
- **Phong cách dịch, Tên riêng & Xưng hô:** `references/source-faithful-translation-policy.md`, `references/name-provenance-policy.md`, `references/pronoun-audit-workflow.md`, `references/pronoun-consistency-policy.md`, `references/anti-domestication-corpus.md`, `references/english-source-semantic-policy.md`, `templates/proper-noun-ledger.csv`, `templates/pronoun-matrix-template.json`. Validate bằng `scripts/domestication_detector.py`, `scripts/audit_name_provenance.py`, `scripts/pronoun_validator.py`.
- **Biên tập thủ công & Trạng thái dự án:** `references/editor-handoff-protocol.md`, `references/editor-v2-integration-status.md`, `references/project-state-and-regression.md`, `references/active-cron-workbook-repair.md`, `templates/project-state.json`, `scripts/editor_handoff_v2.py`, rồi chuyển sang skill `bientaptay`.
- **QA, DLC & Runtime Verification:** `references/preparation-completion-gate.md`, `references/foundational-documents.md`, `references/injection-ladder.md`, `references/runtime-consumer-diagnostics.md`, `references/source-target-fidelity-and-branding-qa.md`, `references/game-update-delta-protocol.md`, `references/external-handoff-partial-acceptance-qa.md`, `references/external-vpk-qa-handoff-and-partial-merge.md`, `references/community-runtime-vpk-test-install-and-rollback.md`, `references/underthesea-optional-vietnamese-qa.md`.
- **Engine Guides (chỉ mở khi khớp engine):**
  - Unity Addressables / `StreamingAssets` / `TextAsset` HTML / `ScriptableContainer`: `references/engine-guides/unity-addressables-and-tmp-guide.md`
  - Unity IL2CPP TypeTree / PixelCrushers / legacy I2 / Encrypted / Source-Bypass / VPK: `references/engine-guides/unity-il2cpp-typetree-and-i2-guide.md`, `references/pixel-and-il2cpp-routing.md`
  - Unity TMP SDF / `UI.Text` / Adventure Creator IMGUI / GameFramework GFF / Pixel Font: `references/engine-guides/unity-tmp-sdf-and-font-guide.md`
  - Unreal (Pak / IoStore / `.locres` / DataTable / Articy / Signing / Kismet): `references/engine-guides/unreal-pak-and-iostore-guide.md`; nếu có INI kế thừa, CUE rời hoặc WebVTT: `references/unreal-legacy-ini-cue-vtt-handoff.md`.
  - Adobe AIR / GameMaker: `references/adobe-air-xlg-localization.md`, `references/gamemaker-scribble-pixel-font-vietnamese-refinement.md`.
- **Đóng gói Installer:** `viethoa` kết thúc khi artifact đã được runtime-accept cùng manifest SHA-256 nguồn/đích; sau đó mới chuyển sang skill `buildpatch`.
- **Lint nội bộ bộ skill:** `python -X utf8 skills/viethoa/scripts/lint_skill_package.py skills/viethoa`.
