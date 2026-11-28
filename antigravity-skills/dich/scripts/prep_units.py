import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

HIGH_STAKES_LANES = {"cutscene", "diary", "consequence", "sms"}
HIGH_STAKES_STAGES = {"nightmare", "alternate_timeline", "photo_jump", "alternate_transition"}


def parse_notes_meta(raw):
    if isinstance(raw, dict):
        return raw
    if not raw or not isinstance(raw, str):
        return {}
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            return parsed
        return {"raw_notes": raw}
    except Exception:
        return {"raw_notes": raw}


def load_policies(pkg_dir):
    pol_path = pkg_dir / "guides" / "english-policy.csv"
    pol_by_key = {}
    if pol_path.exists():
        with pol_path.open("r", encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                pol_by_key[(r["domain"], r["key"])] = r
    return pol_by_key


def synthesize_batches(work_dir: Path, pkg_dir: Path, max_rows: int, max_chars: int):
    tasks_path = pkg_dir / "tasks.jsonl"
    tasks = [json.loads(line) for line in tasks_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    synth_dir = work_dir / "synth_batches"
    synth_dir.mkdir(parents=True, exist_ok=True)
    for old in synth_dir.glob("*.jsonl"):
        old.unlink()

    groups = defaultdict(list)
    for t in tasks:
        groups[(t.get("translation_id", ""), t.get("domain", ""))].append(t)

    batches_meta = []
    batch_idx = 0
    for (tid, dom), group_rows in groups.items():
        cur = []
        cur_chars = 0
        for row in group_rows:
            s_len = len(row.get("source", ""))
            if cur and (len(cur) >= max_rows or cur_chars + s_len > max_chars):
                batch_idx += 1
                fname = f"batch_{batch_idx:03d}.jsonl"
                (synth_dir / fname).write_text(
                    "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in cur),
                    encoding="utf-8",
                )
                batches_meta.append({
                    "file": fname,
                    "rows": len(cur),
                    "episode": "0",
                    "lane": dom or tid or "general",
                    "scene_or_table": tid or dom or "main",
                })
                cur = []
                cur_chars = 0
            cur.append(row)
            cur_chars += s_len
        if cur:
            batch_idx += 1
            fname = f"batch_{batch_idx:03d}.jsonl"
            (synth_dir / fname).write_text(
                "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in cur),
                encoding="utf-8",
            )
            batches_meta.append({
                "file": fname,
                "rows": len(cur),
                "episode": "0",
                "lane": dom or tid or "general",
                "scene_or_table": tid or dom or "main",
            })
    return batches_meta


def main():
    cli = argparse.ArgumentParser(description="Prepare scene-coherent canonical units and mirror map from a localization package.")
    cli.add_argument("--work-dir", type=Path, required=True, help="Scratch work directory containing pkg/")
    cli.add_argument("--max-rows", type=int, default=150)
    cli.add_argument("--max-chars", type=int, default=22000)
    cli.add_argument("--out", type=Path, default=None)
    args = cli.parse_args()

    work_dir = args.work_dir
    pkg_dir = work_dir / "pkg"
    out_path = args.out or (work_dir / "units.json")

    manifest = json.loads((pkg_dir / "manifest.json").read_text(encoding="utf-8"))
    batches_json_path = pkg_dir / "batches.json"
    if batches_json_path.exists():
        raw_batches = json.loads(batches_json_path.read_text(encoding="utf-8"))
        batches_meta = raw_batches["batches"] if isinstance(raw_batches, dict) else raw_batches
        batch_base_dir = "pkg"
        batch_root = pkg_dir
    else:
        batches_meta = synthesize_batches(work_dir, pkg_dir, args.max_rows, args.max_chars)
        batch_base_dir = "synth_batches"
        batch_root = work_dir / "synth_batches"

    pol_by_key = load_policies(pkg_dir)

    batch_rows = {}
    batch_chars = {}
    batch_sigs = {}
    batch_high_stakes = {}

    for b in batches_meta:
        bfile = b.get("file") or b.get("path")
        if not bfile:
            raise ValueError(f"Batch entry missing 'file'/'path': {b}")
        b["file"] = bfile
        rows = [json.loads(line) for line in (batch_root / bfile).read_text(encoding="utf-8").splitlines() if line.strip()]
        expected_n = b.get("rows", b.get("row_count"))
        if expected_n is not None:
            assert len(rows) == expected_n, f"Row count mismatch in {bfile}: {len(rows)} != {expected_n}"
        batch_rows[bfile] = rows
        batch_chars[bfile] = sum(len(r["source"]) for r in rows)
        stages = set()
        sig_rows = []
        has_explicit_exc = False
        for r in rows:
            notes = parse_notes_meta(r.get("context", {}).get("notes", ""))
            stages.add(notes.get("stage", ""))
            if r.get("preserve_explicit_content") or r.get("exception_status"):
                has_explicit_exc = True
            pol = pol_by_key.get(
                (r["domain"], r["key"]),
                {"translation_policy": "translate_full", "locked_english_terms": "[]", "identity_expected": ""},
            )
            sig_rows.append((
                r["source_sha256"],
                notes.get("speaker", r.get("context", {}).get("speaker", "")),
                notes.get("kind", ""),
                pol["translation_policy"],
                pol["locked_english_terms"],
                pol["identity_expected"],
            ))
        ctx_ids = tuple(b.get("context_ids", []))
        batch_sigs[bfile] = (tuple(sig_rows), ctx_ids)
        batch_high_stakes[bfile] = (
            has_explicit_exc
            or "branch_tone_or_sensitive_scene" in b.get("flags", [])
            or b.get("lane", "") in HIGH_STAKES_LANES
            or bool(stages & HIGH_STAKES_STAGES)
        )

    seen_sigs = {}
    mirror_map = {}
    canonical_batches = []
    for b in batches_meta:
        bfile = b["file"]
        sig = batch_sigs[bfile]
        if sig in seen_sigs:
            mirror_map[bfile] = seen_sigs[sig]
        else:
            seen_sigs[sig] = bfile
            canonical_batches.append(b)

    by_ep_scene = defaultdict(list)
    for b in batches_meta:
        by_ep_scene[(str(b.get("episode", "0")), b.get("scene_or_table", ""))].append(b["file"])
    neighbor_map = {}
    for _, flist in by_ep_scene.items():
        for i, bf in enumerate(flist):
            neighbor_map[bf] = (
                flist[i - 1] if i > 0 else None,
                flist[i + 1] if i + 1 < len(flist) else None,
            )

    units = []
    cur = None

    def flush():
        nonlocal cur
        if not cur:
            return
        first_bf = cur["batch_files"][0]
        last_bf = cur["batch_files"][-1]
        prev_bf = neighbor_map[first_bf][0]
        next_bf = neighbor_map[last_bf][1]
        if prev_bf in cur["batch_files"]:
            prev_bf = None
        if next_bf in cur["batch_files"]:
            next_bf = None
        cur["prev_context_batch"] = prev_bf
        cur["next_context_batch"] = next_bf
        units.append(cur)
        cur = None

    for b in canonical_batches:
        bfile = b["file"]
        rows_n = len(batch_rows[bfile])
        chars_n = batch_chars[bfile]
        hs = batch_high_stakes[bfile]
        ep = str(b.get("episode", "0"))
        lane = b.get("lane", "general")
        if (
            cur
            and cur["episode"] == ep
            and cur["lane"] == lane
            and cur["high_stakes"] == hs
            and cur["total_rows"] + rows_n <= args.max_rows
            and cur["total_chars"] + chars_n <= args.max_chars
        ):
            cur["batch_files"].append(bfile)
            cur["total_rows"] += rows_n
            cur["total_chars"] += chars_n
        else:
            flush()
            cur = {
                "unit_id": f"U{len(units) + 1:04d}",
                "episode": ep,
                "lane": lane,
                "high_stakes": hs,
                "batch_files": [bfile],
                "total_rows": rows_n,
                "total_chars": chars_n,
            }
    flush()

    canon_row_sum = sum(u["total_rows"] for u in units)
    mirror_row_sum = sum(len(batch_rows[bf]) for bf in mirror_map)
    total_rows = canon_row_sum + mirror_row_sum
    expected_total = manifest.get("task_count", total_rows)
    assert total_rows == expected_total, (
        f"Row sum mismatch: {canon_row_sum} + {mirror_row_sum} != {expected_total}"
    )
    accounted = {bf for u in units for bf in u["batch_files"]} | set(mirror_map.keys())
    all_files = {b["file"] for b in batches_meta}
    assert accounted == all_files, f"Batch accounting diff: {accounted ^ all_files}"

    hs_units = sum(1 for u in units if u["high_stakes"])
    payload = {
        "package_id": manifest.get("package_id", ""),
        "batch_base_dir": batch_base_dir,
        "batches": [{"file": b["file"], "rows": len(batch_rows[b["file"]]), "episode": str(b.get("episode", "0")), "lane": b.get("lane", "general"), "scene_or_table": b.get("scene_or_table", ""), "context_ids": b.get("context_ids", []), "flags": b.get("flags", [])} for b in batches_meta],
        "total_batches": len(batches_meta),
        "canonical_batches": len(canonical_batches),
        "mirror_batches": len(mirror_map),
        "mirror_rows": mirror_row_sum,
        "canonical_rows": canon_row_sum,
        "total_rows": total_rows,
        "fast_path_eligible": total_rows <= 50,
        "unit_count": len(units),
        "high_stakes_units": hs_units,
        "routine_units": len(units) - hs_units,
        "mirror_map": mirror_map,
        "units": units,
    }
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"units.json written: {len(units)} canonical units ({hs_units} high_stakes, {len(units) - hs_units} routine; "
        f"{canon_row_sum} rows), {len(mirror_map)} mirror batches ({mirror_row_sum} rows), total={total_rows}, "
        f"batch_base_dir={batch_base_dir}, fast_path={total_rows <= 50}"
    )


if __name__ == "__main__":
    main()
