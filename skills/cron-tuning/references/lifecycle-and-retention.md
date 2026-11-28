# Cron Lifecycle, Failure Matrix & Session Retention

Tài liệu tham chiếu đầy đủ cho cơ chế phản hồi lỗi cron, recheck bounded batch và dọn dẹp session lịch sử (tách từ `cron-tuning/SKILL.md` để giữ kích thước nạp mặc định nhỏ).

## Failure & Recovery Matrix

| Tình huống | Hành động bắt buộc |
|---|---|
| `lock_busy` / `canonical.lock` đang giữ bởi tiến trình khác | Bỏ qua lượt hiện tại cleanly (`0` mutations), không cố ghi đè hoặc bypass lock. |
| Provider `429` / rate limit / timeout | Dùng exponential backoff hoặc `Retry-After`; giảm `batch_size` nếu liên tiếp quá 2 lần thay vì ngủ cứng cố định. |
| Worker crash giữa batch hoặc mất lease | Giữ nguyên `.checkpoint/`, không sửa canonical; lượt sau đọc lại canonical trên đĩa + resume đúng những key chưa `translated`/`reviewed`. |
| `0` key dịch được trong >= 2 tick liên tiếp dù vẫn còn `pending` | Không lặp vô hạn: dừng job (`cron_remove`), ghi rõ blocker (ví dụ opaque payload / parser mismatch / schema drift) vào `reports/` và thông báo. |
| Canonical `pending == 0` nhưng còn `needs_context` / `rejected` | Pause/remove cron dịch chính; chuyển sang nhánh triage (`bientaptay` nếu <= 15 dòng, hoặc `external_agent_handoff.py` `scope="exception"` nếu > 15 dòng). |

## Completion Receipt & Hard Invariants

- Pending zero alone is insufficient: account for unresolved/rejected/review scope. A finished translation cron must stop itself cleanly. `no_agent` treats exit 0 and empty stdout as success and schedules the next tick; it does not stop. On the tick where canonical readback shows accepted == total and pending, rejected, and needs_review are all zero, execute job-completion cleanup.
- Write `state/completion_done.json` as `hermes.cron-completion/v1` using `templates/completion_receipt.json`. It must bind the exact job ID and workspace to the canonical SHA-256, row count and terminal-state counts; record validator/report hashes, scheduler removal plus readback and active-run count; and record semantic-QA and release status. `review_required`, missing, stale or hash-mismatched evidence is not complete and is never eligible for session deletion. Session retention remains `pending_user_verification` until a later user-requested audit passes.
- **CRON SELF-REMOVAL HARD INVARIANT:** Never rely on a cron subagent's LLM prompt instructions alone to call `cronjob_manage(action="remove")` on itself. The deterministic controller/script must self-clean via scheduler CLI/API when readback proves terminal completion (`completed_and_removed`, never leaving finished jobs in `paused` state).

## Post-completion Session Retention (6 Steps)

Keep per-tick cron sessions until the user asks Hermes to verify project completion. `cron_complete` means only that one agent turn returned a final assistant message; it does not mean the translation project is complete.

On a user-requested completion check:

1. Resolve the exact `job_id`, workspace, canonical path and allowed terminal row states from that project's `state/cron_binding.json`. Do not infer identity from a title or a matching project name.
2. Verify the scheduler no longer lists the exact job and its durable execution ledger has no claimed/running attempt. Require `state/completion_done.json` plus a binding status such as `completed_and_removed`, or an equivalent project-owned completion receipt.
3. Run the project's read-only canonical validator against the current canonical file. Require the row/key count and canonical SHA-256 to match the completion receipt; require every row to be in an allowed terminal state and all pending, rejected, needs-context and required-review counts to be zero. If packaging/import is part of the project contract, verify its release/import receipt too.
4. If any proof is absent, stale, mismatched or failing, retain all sessions and report the exact gap. Never decide from transcript wording, session end reason, age or progress percentage alone.
5. After every gate passes, enumerate only ended, unpinned sessions returned for this exact job ID. Export them to a local recovery archive first. Verify export session IDs, message counts and file hash against the candidate set before deleting those exact session IDs through the supported Hermes CLI/API.
6. Read the store back and confirm every selected ID is absent. Keep the export, completion evidence, deletion receipt and project cron receipts; do not remove project files or unrelated sessions. Do not run VACUUM automatically after each cleanup.

Never delete the currently executing session from inside its own worker. Run retention only after scheduler finalization and terminal execution readback; active-write guards or uncertain ownership mean retain and retry after resolution.
