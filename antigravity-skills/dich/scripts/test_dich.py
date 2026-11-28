"""Regression test suite for Antigravity /dich localization pipeline scripts."""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

DICH_SCRIPTS = Path(__file__).resolve().parent
FINALIZE_PATH = DICH_SCRIPTS / "finalize_return.py"
PREP_PATH = DICH_SCRIPTS / "prep_units.py"
WF_PATH = DICH_SCRIPTS / "wf_translate.py"

spec = importlib.util.spec_from_file_location("dich_finalize_return", FINALIZE_PATH)
finalize_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(finalize_mod)


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


_MINIMAL_RETURN_RULES = '''"""Minimal CandidateGate matching viethoa external-agent-handoff/v1 for standalone v2 checker tests."""
import json
import re
from collections import Counter
from pathlib import Path

KEEP = {"keep_identity", "exclude_or_keep_technical"}


class CandidateGate:
    def __init__(self, pairs, *alias_groups, manifest=None):
        self.pairs = {(p["task"]["domain"], p["task"]["key"]): p for p in pairs}
        self.token_patterns = {k: re.compile(v) for k, v in ((manifest or {}).get("token_patterns") or {}).items() if v}

    def issues(self, row, pair, *, enforce_punct_bypass=True):
        errs = []
        t = pair["task"]
        if row.get("package_id") != t.get("package_id") or row.get("source_sha256") != t.get("source_sha256"):
            errs.append("header_mismatch")
        target = row.get("candidate_target") or ""
        if row.get("candidate_status") == "completed":
            pat_key = f"{t.get('translation_id', '')}::{t.get('domain', '')}"
            if pat_key in self.token_patterns:
                got = [m.group(0) for m in self.token_patterns[pat_key].finditer(target)]
                if Counter(t.get("protected_tokens", [])) != Counter(got):
                    errs.append("token_multiset_mismatch")
            elif not target.strip():
                errs.append("blank_target")
        return errs


def load_package(pkg_dir: Path):
    manifest = json.loads((pkg_dir / "manifest.json").read_text(encoding="utf-8"))
    tasks = {}
    for line in (pkg_dir / "tasks.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            tasks[(r["translation_id"], r["domain"], r["key"])] = r
    return manifest, tasks


def load_policies(pkg_dir: Path):
    return {}


def validate_results_lines(manifest, tasks, lines, *, policies=None):
    pairs = [{"task": t, "policy": {"translation_policy": "translate_full"}} for t in tasks.values()]
    gate = CandidateGate(pairs, manifest=manifest)
    errors = []
    seen = set()
    for line_no, raw in enumerate(lines, start=1):
        if not raw.strip():
            continue
        row = json.loads(raw)
        ident = (row["translation_id"], row["domain"], row["key"])
        seen.add(ident)
        errs = gate.issues(row, gate.pairs[(ident[1], ident[2])])
        if errs:
            errors.append(f"Line {line_no}: {errs}")
    if len(seen) != len(tasks):
        errors.append("missing tasks")
    return {"valid": len(errors) == 0, "errors": errors}
'''

_MINIMAL_CHECK_RETURN = '''import json
import sys
import zipfile
from pathlib import Path
from return_rules import load_package, load_policies, validate_results_lines

pkg_dir = Path(sys.argv[1]).resolve(strict=True)
res_path = Path(sys.argv[2]).resolve(strict=True)
if res_path.suffix.lower() == ".zip":
    with zipfile.ZipFile(res_path, "r") as zf:
        lines = zf.read("results.jsonl").decode("utf-8").splitlines()
else:
    lines = res_path.read_text(encoding="utf-8").splitlines()
manifest, tasks = load_package(pkg_dir)
report = validate_results_lines(manifest, tasks, lines, policies=load_policies(pkg_dir))
print(json.dumps(report))
raise SystemExit(0 if report["valid"] else 2)
'''


class DichPipelineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()

    def tearDown(self):
        self.tmp.cleanup()

    def test_v1_jp_to_vi_prep_and_finalize(self):
        work_dir = self.root / "work_v1"
        pkg = work_dir / "pkg"
        pkg.mkdir(parents=True)
        tasks = [
            {
                "package_id": "pkg_jp_v1",
                "translation_id": "dlg",
                "domain": "story",
                "key": "k1",
                "source": "こんにちは",
                "source_sha256": _sha256_text("こんにちは"),
                "protected_tokens": [],
                "context": {"speaker": "Hero"},
            },
            {
                "package_id": "pkg_jp_v1",
                "translation_id": "dlg",
                "domain": "story",
                "key": "k2",
                "source": "HP: {0}",
                "source_sha256": _sha256_text("HP: {0}"),
                "protected_tokens": ["{0}"],
                "context": {},
            },
        ]
        _write_jsonl(pkg / "tasks.jsonl", tasks)
        (pkg / "manifest.json").write_text(
            json.dumps({
                "package_id": "pkg_jp_v1",
                "project_id": "jp_game",
                "source_language": "ja",
                "target_language": "vi",
                "task_count": 2,
                "token_patterns": {"dlg::story": r"\{[0-9]+\}"},
            }),
            encoding="utf-8",
        )

        prep_res = subprocess.run(
            [sys.executable, str(PREP_PATH), "--work-dir", str(work_dir)],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(prep_res.returncode, 0, prep_res.stdout + prep_res.stderr)
        units_data = json.loads((work_dir / "units.json").read_text(encoding="utf-8"))
        self.assertEqual(units_data["batch_base_dir"], "synth_batches")
        self.assertEqual(units_data["total_rows"], 2)
        bfile = units_data["batches"][0]["file"]

        cp_name = finalize_mod.checkpoint_filename(bfile)
        bad_rows = [
            {**tasks[0], "candidate_target": "Xin chào", "candidate_status": "completed", "notes": ""},
            {**tasks[1], "candidate_target": "HP bi thieu token", "candidate_status": "completed", "notes": ""},
        ]
        good_rows = [
            {**tasks[0], "candidate_target": "Xin chào", "candidate_status": "completed", "notes": ""},
            {**tasks[1], "candidate_target": "Máu: {0}", "candidate_status": "completed", "notes": ""},
        ]
        for row in bad_rows + good_rows:
            row.pop("source", None)
            row.pop("protected_tokens", None)
            row.pop("context", None)

        _write_jsonl(work_dir / "checkpoints" / "pass1" / cp_name, good_rows)
        _write_jsonl(work_dir / "checkpoints" / "pass2" / cp_name, bad_rows)

        out_zip = work_dir / "out.zip"
        fail_res = subprocess.run(
            [sys.executable, str(FINALIZE_PATH), "--work-dir", str(work_dir), "--output-zip", str(out_zip)],
            capture_output=True, text=True, check=False,
        )
        self.assertNotEqual(fail_res.returncode, 0)

        _write_jsonl(work_dir / "checkpoints" / "pass2" / cp_name, good_rows)
        ok_res = subprocess.run(
            [sys.executable, str(FINALIZE_PATH), "--work-dir", str(work_dir), "--output-zip", str(out_zip)],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(ok_res.returncode, 0, ok_res.stdout + ok_res.stderr)
        self.assertTrue(out_zip.is_file())
        receipt = json.loads((work_dir / "return_receipt.json").read_text(encoding="utf-8"))
        self.assertEqual(receipt["completed"], 2)
        self.assertEqual(receipt["task_count"], 2)
        self.assertEqual(receipt["errors"], 0)
        with zipfile.ZipFile(out_zip, "r") as zf:
            self.assertIn("results.jsonl", zf.namelist())

    def test_v2_speakers_lane_separation_and_package_checker(self):
        work_dir = self.root / "work_v2"
        pkg = work_dir / "pkg"
        (pkg / "batches").mkdir(parents=True)
        (pkg / "guides").mkdir(parents=True)

        spk_row = {
            "package_id": "pkg_v2_lane",
            "translation_id": "t",
            "domain": "speakers",
            "key": "spk_1",
            "source": "Guard",
            "source_sha256": _sha256_text("Guard"),
            "protected_tokens": [],
            "context": {},
        }
        ui_row = {
            "package_id": "pkg_v2_lane",
            "translation_id": "t",
            "domain": "ui",
            "key": "ui_1",
            "source": "Open {0}",
            "source_sha256": _sha256_text("Open {0}"),
            "protected_tokens": ["{0}"],
            "context": {},
        }
        _write_jsonl(pkg / "tasks.jsonl", [spk_row, ui_row])
        _write_jsonl(pkg / "batches" / "batch_001.jsonl", [spk_row])
        _write_jsonl(pkg / "batches" / "batch_002.jsonl", [ui_row])
        (pkg / "batches.json").write_text(
            json.dumps({
                "batches": [
                    {"file": "batches/batch_001.jsonl", "rows": 1, "episode": "0", "lane": "speakers", "scene_or_table": "speakers"},
                    {"file": "batches/batch_002.jsonl", "rows": 1, "episode": "0", "lane": "ui", "scene_or_table": "ui"},
                ]
            }),
            encoding="utf-8",
        )
        (pkg / "manifest.json").write_text(
            json.dumps({
                "package_id": "pkg_v2_lane",
                "project_id": "v2_game",
                "source_language": "en",
                "target_language": "vi",
                "task_count": 2,
                "token_patterns": {"t::ui": r"\{[0-9]+\}"},
            }),
            encoding="utf-8",
        )
        (pkg / "guides" / "english-policy.csv").write_text(
            "domain,key,translation_policy,locked_english_terms,identity_expected\n"
            "speakers,spk_1,translate_full,[],\n"
            "ui,ui_1,translate_full,[],\n",
            encoding="utf-8",
        )
        (pkg / "guides" / "source-collisions.csv").write_text(
            "source_sha256,count,domains,keys,speakers\n",
            encoding="utf-8",
        )
        (pkg / "return_rules.py").write_text(_MINIMAL_RETURN_RULES, encoding="utf-8")
        (pkg / "check_return.py").write_text(_MINIMAL_CHECK_RETURN, encoding="utf-8")

        prep_res = subprocess.run(
            [sys.executable, str(PREP_PATH), "--work-dir", str(work_dir)],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(prep_res.returncode, 0, prep_res.stdout + prep_res.stderr)
        units_data = json.loads((work_dir / "units.json").read_text(encoding="utf-8"))
        self.assertEqual([u["lane"] for u in units_data["units"]], ["speakers", "ui"])

        p1 = {
            "batches/batch_001.jsonl": [{"package_id": "pkg_v2_lane", "translation_id": "t", "domain": "speakers", "key": "spk_1", "source_sha256": spk_row["source_sha256"], "candidate_target": "Lính gác", "candidate_status": "completed", "notes": ""}],
            "batches/batch_002.jsonl": [{"package_id": "pkg_v2_lane", "translation_id": "t", "domain": "ui", "key": "ui_1", "source_sha256": ui_row["source_sha256"], "candidate_target": "Mở {0}", "candidate_status": "completed", "notes": ""}],
        }
        for bf, rows in p1.items():
            cp = finalize_mod.checkpoint_filename(bf)
            _write_jsonl(work_dir / "checkpoints" / "pass1" / cp, rows)
            _write_jsonl(work_dir / "checkpoints" / "pass2" / cp, rows)

        fin_res = subprocess.run(
            [sys.executable, str(FINALIZE_PATH), "--work-dir", str(work_dir), "--output-zip", str(work_dir / "pkg_v2-return.zip")],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(fin_res.returncode, 0, fin_res.stdout + fin_res.stderr)
        self.assertIn("Running check_return.py", fin_res.stdout)

    def test_residual_cjk_detection_and_keep_policy(self):
        self.assertTrue(finalize_mod.has_untranslated_source("こんにちは", "こんにちは", "translate_full", "ja"))
        self.assertTrue(finalize_mod.has_untranslated_source("你好世界", "你好世界", "translate_full", "zh"))
        self.assertTrue(finalize_mod.has_untranslated_source("안녕하세요", "안녕하세요", "translate_full", "ko"))
        self.assertFalse(finalize_mod.has_untranslated_source("こんにちは", "Xin chào", "translate_full", "ja"))
        self.assertFalse(finalize_mod.has_untranslated_source("こんにちは", "こんにちは", "keep_identity", "ja"))

    def test_nested_batch_checkpoint_filename_preserves_subdir(self):
        a = finalize_mod.checkpoint_filename("batches/sub_a/batch_001.jsonl")
        b = finalize_mod.checkpoint_filename("batches/sub_b/batch_001.jsonl")
        self.assertNotEqual(a, b)
        self.assertTrue(a.endswith(".jsonl") and b.endswith(".jsonl"))

    def test_wf_translate_ast_no_sibling_imports_and_unicode_locked_terms(self):
        src = WF_PATH.read_text(encoding="utf-8")
        compile(src, str(WF_PATH), "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
        tree = ast.parse(src, filename=str(WF_PATH))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.assertNotIn(alias.name, {"prep_units", "finalize_return"})
            elif isinstance(node, ast.ImportFrom):
                self.assertNotIn(node.module, {"prep_units", "finalize_return"})

        pure_body = [
            node for node in tree.body
            if not (isinstance(node, ast.Expr) and isinstance(node.value, ast.Await))
        ]
        mod_ast = ast.Module(body=pure_body, type_ignores=[])
        ns: dict = {"__name__": "wf_translate_tested"}
        exec(compile(mod_ast, str(WF_PATH), "exec"), ns)
        fn = ns["is_bare_locked_term"]
        self.assertTrue(fn("Max", ["Max"]))
        self.assertTrue(fn("Chloé!", ["Chloé"]))
        self.assertTrue(fn("蒼天", ["蒼天"]))
        self.assertTrue(fn("「蒼天」", ["蒼天"]))
        self.assertFalse(fn("Hello Max today", ["Max"]))
        self.assertFalse(fn("蒼天の空", ["蒼天"]))


if __name__ == "__main__":
    unittest.main()
