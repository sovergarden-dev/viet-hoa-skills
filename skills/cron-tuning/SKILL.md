---
name: cron-tuning
description: Use when starting or tuning translation cron workers.
version: 1.6.0
contract_version: "1.0.0"
platforms: [windows, linux, macos]
metadata:
  hermes:
    related_skills: [viethoa, bientaptay]
---

# Translation cron tuning

Apply at FIRST creation, not only after slow runs. Scope is the requested project. Historical evidence does not authorize modifying unrelated jobs.

## Safety

Shared write/lock contract: `references/contracts/canonical-invariants-contract.md`.

Preserve full keys, source, tokens, glossary/name policy, validator, checkpoint, OS lock, single writer, atomic commit and readback. Structural acceptance is not semantic review. Live game assets stay read-only. Pin the provider/model authorized for the specific project and verify the effective route. There is no blanket model-family prohibition; project-specific authorization still controls. Never reduce reasoning/review or change model silently for speed.

Preparation-only authorization does not permit translation probes. Use approved fixtures or report calibration awaiting authorization. Keep benchmark candidates outside canonical until normal writer acceptance.

## First-launch gate

1. Discover scheduler semantics (completion-relative vs wall-clock), actual timeout layers, overlap handling, lock, durable heartbeat, quotas and shared queue. Never assume a universal timeout or schedule.
2. Fingerprint route/model/effective effort/output cap, worker/prompt/validator versions, language pair, domain and source-length distribution. Historical settings are seeds, not optimal defaults.
3. Select bounded authorized representative source: short UI, dialogue, long and token-heavy text. Preserve context/scene boundaries. Limit both rows and serialized input/output budgets. Set request, cost and elapsed-time ceilings before probing.
4. Compare conservative seed and adjacent batch sizes, one variable at a time. Seek at least three comparable observations per candidate as an initial heuristic, not statistical assurance; interleave baseline/candidate to expose drift. Stop escalation at cliff, timeout, truncation or quality regression.
5. Measure queue, staging, provider, validation, commit/readback, pacing and scheduler idle separately. Optimize unique accepted rows per end-to-end wall time including failures/waits; also report source volume, rejected/unresolved counts, token usage if available, sample size, median and observed tails. Do not present tiny-sample P95 as reliable.
6. Choose fastest stable configuration passing unchanged structural AND project language-review gates. Weak evidence means provisional plus explicit recheck trigger, not fabricated optimum.
7. Before unattended launch test two-process lock contention (no second send/writer), crash recovery on copies, stale candidate rejection, budget exit and completion cleanup. Verify effective route, not labels.
8. Create via supported scheduler tools and read back exact ID, schedule, workspace, route and state. Verify first authorized commits and idle gaps from receipts/canonical readback. Created is not live-verified.

## Continuous execution

Prefer deterministic no-agent stage/model/validate/commit/readback where project contract permits. No skill/history/web preload per packet. A frequent cron can be recovery launcher, not a universal mandatory schedule. Nonblocking OS lock covers entire worker lifetime; lock-busy exits without duplicate inference.

DELIVERY POLICY (MANDATORY STANDING CONVENTION):
- All translation cron jobs must be created or configured with silent background delivery (`deliver='local'`).
- Never post per-tick execution summary cards into the active chat surface (`deliver='origin'` or home channel) unless the user explicitly requests live chat monitoring.
- The worker continues to write durable state to `state/worker_state.json`, `state/heartbeat.jsonl`, and receipts to `reports/cron_receipts/` so progress remains fully inspectable on-demand without chat spam.

Continue packets without arbitrary sleep when quota permits. Use measured pacing and Retry-After, not fixed 0.5–1 second sleeps. Derive session budget from actual timeouts and measured request/validation/commit reserve. Do not start a packet without finishing reserve. JSONL progress does NOT renew scheduler claims: verify durable heartbeat binding separately.

Shared single-flight provider requires existing shared lane and measured queue time/fairness; no parallel competing benchmarks or bypass. Do not silently replace older per-tick contracts with continuous execution.

## Failure, recheck & completion contract

- Never extract JSON by first/last brace, spin infinitely on `0` accepted rows across consecutive ticks, or strip whitespace-only source rows; never match human-readable bracket cues (`[LOCKED]`, `[mumbling]`) as immutable format tokens. Full failure matrix and bounded recheck rules: `references/lifecycle-and-retention.md`.
- **Completion receipt & self-removal (CRITICAL):** Never rely on an LLM cron turn to call `cronjob_manage(action="remove")` on itself (causes `Fire claim ownership lost`). The worker/controller must verify readback (`pending == 0`, unresolved == 0), write `state/completion_done.json` (`templates/completion_receipt.json`, `hermes.cron-completion/v1`), remove via CLI `hermes cron remove <exact_job_id>` (never leave finished jobs `paused`), and read back `hermes cron list`.
- **Post-completion session retention:** Retain per-tick cron sessions until a user-requested audit verifies scheduler absence + canonical readback + exported recovery archive hash. Execute the full 6-step procedure in `references/lifecycle-and-retention.md`.

## Historical lessons

Đọc `references/calibration-history.md` khi chọn seed. Batch size thuộc project, không thuộc shared profile; seed không phải optimum.

## Minimality

Reuse lifecycle/metrics/benchmark tools before creating frameworks. Every code change needs a runnable regression check. Add features only for measured bottlenecks; never cut QA to reduce token cost.

## Phạm vi kiểm lại

Docs-only: kiểm contract/link và test helper bị ảnh hưởng; không rebuild/reinstall dự án. Tái dùng evidence chỉ khi input/output hashes, tool/config, build, scope và loại proof khớp. Không gọi skip là PASS. Thay artifact thì kiểm lại gate phụ thuộc; riêng installer EXE đổi byte phải chạy lại exact-EXE suite.
