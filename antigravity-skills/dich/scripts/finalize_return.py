import argparse
import csv
import hashlib
import json
import os
import re
import subprocess
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

KEEP = {"keep_identity", "exclude_or_keep_technical"}
_PUNCT_STRIP_RE = re.compile(r"[\s.!?…]+$")
_CJK_RE = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]")
_CYRILLIC_RE = re.compile(r"[\u0400-\u04ff]")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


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


def _edges(text):
    if not text:
        return ("", "")
    lstripped = text.lstrip()
    if not lstripped:
        return (text, "")
    lead = text[: len(text) - len(lstripped)]
    rstripped = text.rstrip()
    trail = text[len(rstripped) :]
    return (lead, trail)


class FallbackCandidateGate:
    def __init__(self, pairs, *alias_groups, manifest=None):
        self.pairs = {(p["task"]["domain"], p["task"]["key"]): p for p in pairs}
        self.alias_groups = list(alias_groups)
        self.token_patterns = {
            k: re.compile(v) for k, v in ((manifest or {}).get("token_patterns") or {}).items() if v
        }

    def issues(self, row, pair, *, enforce_punct_bypass=True):
        errs = []
        t = pair["task"]
        pol = pair.get("policy") or {}
        if row.get("package_id") != t.get("package_id"):
            errs.append("package_id_mismatch")
        if (row.get("translation_id"), row.get("domain"), row.get("key")) != (t.get("translation_id"), t.get("domain"), t.get("key")):
            errs.append("identity_mismatch")
        if row.get("source_sha256") != t.get("source_sha256"):
            errs.append("source_sha256_mismatch")
        status = row.get("candidate_status")
        if status not in {"completed", "refused", "needs_context"}:
            errs.append(f"invalid_status:{status}")
            return errs
        target = row.get("candidate_target") or ""
        notes = row.get("notes") or ""
        if status == "refused":
            if target != "" or not notes.strip():
                errs.append("invalid_refused_row")
            return errs
        if status == "needs_context":
            if not notes.strip():
                errs.append("needs_context_missing_notes")
            return errs

        src = t.get("source", "")
        policy_name = pol.get("translation_policy", "translate_full")
        if policy_name in KEEP:
            expected = pol.get("identity_expected") or src
            if target != expected:
                errs.append("keep_identity_mismatch")
            return errs
        if not target.strip() and not (src.isspace() and target == src):
            errs.append("blank_target")
            return errs
        if "\ufffd" in target:
            errs.append("replacement_char_u_fffd")
        if _edges(src) != _edges(target):
            errs.append("edge_whitespace_mismatch")
        if target.count("\n") != src.count("\n"):
            errs.append("newline_count_mismatch")
        if target.count("\t") != src.count("\t"):
            errs.append("tab_count_mismatch")
        expected_tokens = t.get("protected_tokens", [])
        pat_key = f"{t.get('translation_id', '')}::{t.get('domain', '')}"
        if pat_key in self.token_patterns:
            got_tokens = [m.group(0) for m in self.token_patterns[pat_key].finditer(target)]
            if Counter(expected_tokens) != Counter(got_tokens):
                errs.append("token_multiset_mismatch")
        elif expected_tokens:
            for tok, need in Counter(expected_tokens).items():
                if target.count(tok) < need:
                    errs.append(f"missing_token:{tok}")
                    break
        if src.strip() and any(ch.isalpha() for ch in src):
            if policy_name == "translate_full" and target == src:
                errs.append("untranslated_exact_source")
            elif enforce_punct_bypass and target != src and _PUNCT_STRIP_RE.sub("", target) == _PUNCT_STRIP_RE.sub("", src):
                errs.append("punctuation_padding_bypass")
        return errs


def checkpoint_filename(bfile):
    norm = bfile.replace("\\", "/").lstrip("/")
    if norm.startswith("batches/"):
        norm = norm[len("batches/") :]
    return norm.replace("/", "__")


def load_return_gate(pkg_dir):
    if (pkg_dir / "return_rules.py").is_file():
        sys.path.insert(0, str(pkg_dir))
        try:
            from return_rules import CandidateGate as imp_gate  # noqa: E402
            return imp_gate
        except (ImportError, AttributeError):
            pass
    return FallbackCandidateGate


def load_valid_cp(cp_dir, bfile, expected_tasks, gate, *, enforce_punct_bypass=True):
    p = cp_dir / checkpoint_filename(bfile)
    if not p.exists():
        return None
    try:
        rows = [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]
    except Exception:
        return None
    if len(rows) != len(expected_tasks):
        return None
    by_ident = {(r.get("domain"), r.get("key")): r for r in rows}
    if len(by_ident) != len(expected_tasks):
        return None
    for t in expected_tasks:
        r = by_ident.get((t["domain"], t["key"]))
        if r is None:
            return None
        pair = gate.pairs[(t["domain"], t["key"])]
        try:
            errs = gate.issues(r, pair, enforce_punct_bypass=enforce_punct_bypass)
        except TypeError:
            errs = gate.issues(r, pair)
        if errs:
            return None
    return [by_ident[(t["domain"], t["key"])] for t in expected_tasks]


def write_jsonl_atomic(path, rows):
    tmp = path.with_suffix(".jsonl.tmp")
    content = "".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n" for r in rows)
    tmp.write_bytes(content.encode("utf-8"))
    os.replace(tmp, path)


def parse_duration_s(kind, timing):
    if not timing or len(timing) != 2:
        return None
    if kind == "commentary":
        try:
            d = (float(timing[1]) - float(timing[0])) / 1000.0
            return d if d > 0 else None
        except ValueError:
            return None
    if kind == "cutscene":
        try:
            def to_s(ts):
                a = ts.split(":")
                return int(a[0]) * 3600 + int(a[1]) * 60 + float(a[2])
            d = to_s(timing[1]) - to_s(timing[0])
            return d if d > 0 else None
        except (ValueError, IndexError):
            return None
    return None


def classify_exception(source, key, notes):
    if "Text not localized" in source or "[Placeholder]" in source:
        return "engine_unlocalized_stub"
    if '="' in source or '’ ="' in source:
        return "corrupted_source"
    low = notes.lower()
    if any(w in low for w in ("policy", "chính sách", "english-policy", "keep_identity", "ban nhạc", "band")):
        return "policy_conflict"
    return "other"


def has_untranslated_source(src, tgt, policy_name, src_lang):
    if policy_name != "translate_full":
        return False
    lang = str(src_lang or "en").lower().split("-")[0].split("_")[0]
    if lang in {"ja", "zh", "ko"}:
        return len(_CJK_RE.findall(tgt)) >= 2
    if lang in {"ru", "uk", "bg"}:
        return len(_CYRILLIC_RE.findall(tgt)) >= 2
    if len(re.findall(r"[A-Za-z]{2,}", tgt)) >= 4:
        return not bool(re.search(r"[^\x00-\x7F]", tgt))
    return False


def main():
    cli = argparse.ArgumentParser(description="Audit Pass 2 checkpoints, propagate mirrors, reconcile aliases, and package return ZIP.")
    cli.add_argument("--work-dir", type=Path, required=True)
    cli.add_argument("--output-zip", type=Path, default=None)
    cli.add_argument("--audit-only", action="store_true")
    cli.add_argument("--reconcile-aliases", action="store_true")
    args = cli.parse_args()

    work_dir = args.work_dir
    pkg_dir = work_dir / "pkg"
    cp_p1 = work_dir / "checkpoints" / "pass1"
    cp_p2 = work_dir / "checkpoints" / "pass2"
    units_data = json.loads((work_dir / "units.json").read_text(encoding="utf-8"))
    manifest = json.loads((pkg_dir / "manifest.json").read_text(encoding="utf-8"))

    batch_base = pkg_dir if units_data.get("batch_base_dir", "pkg") == "pkg" else (work_dir / units_data["batch_base_dir"])
    batches_meta = units_data.get("batches")
    if not batches_meta:
        raw_batches = json.loads((pkg_dir / "batches.json").read_text(encoding="utf-8"))
        batches_meta = raw_batches["batches"] if isinstance(raw_batches, dict) else raw_batches

    gate_cls = load_return_gate(pkg_dir)

    pol_by_key = {}
    pol_path = pkg_dir / "guides" / "english-policy.csv"
    if pol_path.exists():
        with pol_path.open("r", encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                pol_by_key[(r["domain"], r["key"])] = r

    pairs = []
    batch_rows_map = {}
    batch_meta_map = {}
    key_to_domains = defaultdict(list)
    for b in batches_meta:
        bf = b.get("file") or b.get("path")
        b["file"] = bf
        batch_meta_map[bf] = b
        rows = [json.loads(l) for l in (batch_base / bf).read_text(encoding="utf-8").splitlines() if l.strip()]
        batch_rows_map[bf] = rows
        for t in rows:
            if t["domain"] not in key_to_domains[t["key"]]:
                key_to_domains[t["key"]].append(t["domain"])
            pol = pol_by_key.setdefault(
                (t["domain"], t["key"]),
                {"domain": t["domain"], "key": t["key"], "source_sha256": t["source_sha256"], "translation_policy": "translate_full", "locked_english_terms": "[]", "identity_expected": ""},
            )
            pairs.append({"task": t, "policy": pol})

    default_dom = manifest.get("project_id", "")
    aliases = []
    for grp in manifest.get("case_alias_groups", []):
        resolved = []
        for item in grp:
            if isinstance(item, (list, tuple)) and len(item) == 2:
                resolved.append((item[0], item[1]))
            else:
                k = str(item)
                for d in (key_to_domains.get(k) or [default_dom]):
                    resolved.append((d, k))
        if len(resolved) >= 2:
            aliases.append(resolved)

    try:
        gate = gate_cls(pairs, *aliases, manifest=manifest)
    except TypeError:
        gate = gate_cls(pairs, *aliases)

    canon_batches = [bf for u in units_data["units"] for bf in u["batch_files"]]
    mirror_map = units_data["mirror_map"]

    p1_ok = {bf: load_valid_cp(cp_p1, bf, batch_rows_map[bf], gate, enforce_punct_bypass=not args.audit_only) for bf in canon_batches}
    p2_ok = {bf: load_valid_cp(cp_p2, bf, batch_rows_map[bf], gate, enforce_punct_bypass=not args.audit_only) for bf in canon_batches}

    p1_done_batches = sum(1 for v in p1_ok.values() if v is not None)
    p1_done_rows = sum(len(v) for v in p1_ok.values() if v is not None)
    p2_done_batches = sum(1 for v in p2_ok.values() if v is not None)
    p2_done_rows = sum(len(v) for v in p2_ok.values() if v is not None)

    print(
        f"Canonical progress: Pass1={p1_done_batches}/{len(canon_batches)} batches ({p1_done_rows}/{units_data['canonical_rows']} rows), "
        f"Pass2={p2_done_batches}/{len(canon_batches)} batches ({p2_done_rows}/{units_data['canonical_rows']} rows)"
    )

    if not args.audit_only and p2_done_batches != len(canon_batches):
        raise SystemExit(f"ERROR: Cannot package yet; {len(canon_batches) - p2_done_batches} canonical batches still missing Pass 2.")

    propagated = 0
    for m_bf, c_bf in mirror_map.items():
        if p2_ok.get(c_bf) is None:
            continue
        m_tasks = batch_rows_map[m_bf]
        c_tasks = batch_rows_map[c_bf]
        assert len(m_tasks) == len(c_tasks), f"Mirror len mismatch {m_bf} vs {c_bf}"
        assert batch_meta_map[m_bf].get("context_ids") == batch_meta_map[c_bf].get("context_ids"), f"context_ids mismatch {m_bf}"
        c_res_by_idx = p2_ok[c_bf]
        m_out = []
        for mt, ct, cres in zip(m_tasks, c_tasks, c_res_by_idx):
            assert mt["source_sha256"] == ct["source_sha256"], f"source_sha256 mismatch in {m_bf}"
            mp = pol_by_key[(mt["domain"], mt["key"])]
            cp = pol_by_key[(ct["domain"], ct["key"])]
            assert (mp["translation_policy"], mp["locked_english_terms"], mp["identity_expected"]) == (
                cp["translation_policy"], cp["locked_english_terms"], cp["identity_expected"]
            ), f"policy mismatch in {m_bf}"
            m_out.append({
                "package_id": mt["package_id"],
                "translation_id": mt["translation_id"],
                "domain": mt["domain"],
                "key": mt["key"],
                "source_sha256": mt["source_sha256"],
                "candidate_target": cres["candidate_target"],
                "candidate_status": cres["candidate_status"],
                "notes": cres["notes"],
            })
        if not args.audit_only:
            write_jsonl_atomic(cp_p2 / checkpoint_filename(m_bf), m_out)
        propagated += 1
        p2_ok[m_bf] = m_out

    res_by_ident = {}
    task_by_ident = {}
    batch_of_ident = {}
    for bf, rows in batch_rows_map.items():
        for t in rows:
            ident = (t["domain"], t["key"])
            task_by_ident[ident] = t
            batch_of_ident[ident] = bf
        cp_rows = p2_ok.get(bf)
        if cp_rows is not None:
            for r in cp_rows:
                res_by_ident[(r["domain"], r["key"])] = r

    alias_diffs = []
    for grp in aliases:
        vals = {ident: res_by_ident[ident]["candidate_target"] for ident in grp if ident in res_by_ident and res_by_ident[ident]["candidate_status"] == "completed"}
        if len(set(vals.values())) > 1:
            alias_diffs.append({f"{d}::{k}": v for (d, k), v in vals.items()})
            if args.reconcile_aliases and not args.audit_only:
                chosen_ident = sorted(vals.keys(), key=lambda x: (x[1].isupper(), len(vals[x])))[0]
                chosen_v = vals[chosen_ident]
                for ident in vals:
                    res_by_ident[ident]["candidate_target"] = chosen_v
                    bf = batch_of_ident[ident]
                    updated = [res_by_ident[(t["domain"], t["key"])] for t in batch_rows_map[bf]]
                    write_jsonl_atomic(cp_p2 / checkpoint_filename(bf), updated)

    exceptions = []
    stub_marked_completed = []
    em_dash_rows = []
    cps_outliers = []
    suspicious_source = []
    punct_bypass_rows = []
    src_lang = manifest.get("source_language", "en")

    for ident, r in res_by_ident.items():
        t = task_by_ident[ident]
        src = t["source"]
        pol = pol_by_key[ident]
        notes_meta = parse_notes_meta(t.get("context", {}).get("notes", ""))
        if r["candidate_status"] != "completed":
            exceptions.append({
                "batch": batch_of_ident[ident],
                "domain": ident[0],
                "key": ident[1],
                "status": r["candidate_status"],
                "category": classify_exception(src, ident[1], r["notes"]),
                "source": src[:120],
                "notes": r["notes"],
            })
        else:
            tgt = r["candidate_target"]
            if "Text not localized" in src or "[Placeholder]" in src:
                stub_marked_completed.append({"batch": batch_of_ident[ident], "domain": ident[0], "key": ident[1], "source": src, "target": tgt})
            if tgt != src and src.strip() and any(ch.isalpha() for ch in src) and _PUNCT_STRIP_RE.sub("", tgt) == _PUNCT_STRIP_RE.sub("", src) and pol["translation_policy"] not in KEEP:
                punct_bypass_rows.append({"batch": batch_of_ident[ident], "domain": ident[0], "key": ident[1], "source": src[:100], "target": tgt[:100]})
            if "—" in tgt or "–" in tgt:
                em_dash_rows.append({"domain": ident[0], "key": ident[1], "target": tgt[:120]})
            dur = parse_duration_s(notes_meta.get("kind", ""), notes_meta.get("timing"))
            if dur and dur >= 1.5:
                cps = len(tgt) / dur
                if cps > 24.0:
                    cps_outliers.append({"batch": batch_of_ident[ident], "key": ident[1], "dur_s": round(dur, 2), "cps": round(cps, 1), "target": tgt})
            if has_untranslated_source(src, tgt, pol["translation_policy"], src_lang):
                suspicious_source.append({"batch": batch_of_ident[ident], "domain": ident[0], "key": ident[1], "source": src[:100], "target": tgt[:100]})

    ui_drift = []
    col_path = pkg_dir / "guides" / "source-collisions.csv"
    if col_path.exists():
        ui_groups = defaultdict(list)
        with col_path.open("r", encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                if "keys" in row and "domains" in row and "speakers" in row:
                    if not row["speakers"].strip():
                        for dom in [d for d in row["domains"].split("|") if d]:
                            for k in [kk for kk in row["keys"].split("|") if kk]:
                                if (dom, k) in task_by_ident:
                                    ui_groups[(row["source_sha256"], dom)].append((dom, k))
                elif not row.get("speaker") and row.get("kind") in {"interface", "interaction", "journal", "achievement", "system"}:
                    doms = key_to_domains.get(row["key"], [])
                    for dom in doms:
                        ui_groups[(row["source_sha256"], row.get("kind", ""), row.get("stage", ""))].append((dom, row["key"]))
        for grp_id, idents in ui_groups.items():
            targets = {res_by_ident[idn]["candidate_target"] for idn in idents if idn in res_by_ident and res_by_ident[idn]["candidate_status"] == "completed"}
            if len(targets) > 1:
                ui_drift.append({"group": list(grp_id), "keys": [k for _, k in idents], "targets": sorted(targets)})

    exc_cat = Counter(e["category"] for e in exceptions)
    exc_status = Counter(e["status"] for e in exceptions)
    qa_report = {
        "pass1_canonical_batches": p1_done_batches,
        "pass2_canonical_batches": p2_done_batches,
        "mirrors_propagated": propagated,
        "total_pass2_rows_audited": len(res_by_ident),
        "exceptions_total": len(exceptions),
        "exceptions_by_status": dict(exc_status),
        "exceptions_by_category": dict(exc_cat),
        "stub_marked_completed_count": len(stub_marked_completed),
        "stub_marked_completed": stub_marked_completed,
        "punct_bypass_count": len(punct_bypass_rows),
        "punct_bypass_sample": punct_bypass_rows[:20],
        "alias_diffs": alias_diffs,
        "ui_collision_drift_count": len(ui_drift),
        "ui_collision_drift_sample": ui_drift[:20],
        "suspicious_untranslated_source_count": len(suspicious_source),
        "suspicious_untranslated_source": suspicious_source[:25],
        "em_dash_count": len(em_dash_rows),
        "cps_gt_24_count": len(cps_outliers),
        "cps_gt_24_sample": cps_outliers[:20],
        "exceptions_detail": exceptions,
    }
    (work_dir / "qa_report.json").write_text(json.dumps(qa_report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"QA audited {len(res_by_ident)} rows | exceptions={len(exceptions)} {dict(exc_status)} {dict(exc_cat)} | "
        f"stubs_completed={len(stub_marked_completed)} | punct_bypass={len(punct_bypass_rows)} | ui_drift={len(ui_drift)} | "
        f"suspicious_src={len(suspicious_source)} | em_dash={len(em_dash_rows)} | cps>24={len(cps_outliers)}"
    )

    if args.audit_only:
        return

    results_path = work_dir / manifest.get("return_member", "results.jsonl")
    all_out_rows = []
    for b in sorted(batches_meta, key=lambda x: x["file"]):
        bf = b["file"]
        rows = [json.loads(l) for l in (cp_p2 / checkpoint_filename(bf)).read_text(encoding="utf-8").splitlines() if l.strip()]
        all_out_rows.extend(rows)

    write_jsonl_atomic(results_path, all_out_rows)
    out_zip = args.output_zip or (work_dir / manifest.get("return_zip", "RETURN.zip"))
    out_zip.parent.mkdir(parents=True, exist_ok=True)
    tmp_zip = out_zip.with_suffix(".zip.tmp")
    with zipfile.ZipFile(tmp_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(results_path, arcname=manifest.get("return_member", "results.jsonl"))
    os.replace(tmp_zip, out_zip)

    check_script = pkg_dir / "check_return.py"
    if check_script.is_file():
        print("Running check_return.py on results.jsonl...")
        r1 = subprocess.run([sys.executable, str(check_script), str(pkg_dir), str(results_path)], check=False)
        if r1.returncode != 0:
            raise SystemExit(f"check_return.py failed on {results_path} (exit {r1.returncode})")
        print(f"Running check_return.py on {out_zip}...")
        r2 = subprocess.run([sys.executable, str(check_script), str(pkg_dir), str(out_zip)], check=False)
        if r2.returncode != 0:
            raise SystemExit(f"check_return.py failed on {out_zip} (exit {r2.returncode})")
    else:
        print("No check_return.py in package; running built-in FallbackCandidateGate validation...")
        for r in all_out_rows:
            errs = gate.issues(r, gate.pairs[(r["domain"], r["key"])])
            if errs:
                raise SystemExit(f"FallbackCandidateGate failed for {(r['domain'], r['key'])}: {errs}")
        with zipfile.ZipFile(out_zip, "r") as zf:
            member = manifest.get("return_member", "results.jsonl")
            if member not in zf.namelist():
                raise SystemExit(f"Missing {member} in {out_zip}")
            zip_rows = [json.loads(l) for l in zf.read(member).decode("utf-8").splitlines() if l.strip()]
            assert len(zip_rows) == len(all_out_rows), f"ZIP row count mismatch: {len(zip_rows)} != {len(all_out_rows)}"

    receipt = {
        "schema": "dich/return-receipt/v2",
        "package_id": manifest.get("package_id", ""),
        "task_count": len(all_out_rows),
        "completed": sum(1 for r in all_out_rows if r["candidate_status"] == "completed"),
        "needs_context": sum(1 for r in all_out_rows if r["candidate_status"] == "needs_context"),
        "refused": sum(1 for r in all_out_rows if r["candidate_status"] == "refused"),
        "results_path": str(results_path),
        "results_sha256": sha256_bytes(results_path.read_bytes()),
        "zip_path": str(out_zip),
        "zip_sha256": sha256_bytes(out_zip.read_bytes()),
        "punct_bypass_warnings": len(punct_bypass_rows),
        "errors": 0,
    }
    (work_dir / "return_receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"SUCCESS: Validated {out_zip} (sha256={receipt['zip_sha256'][:16]}...)")


if __name__ == "__main__":
    main()
