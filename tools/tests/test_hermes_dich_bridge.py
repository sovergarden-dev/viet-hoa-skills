"""End-to-end 5-row bridge test between viethoa external_agent_handoff and Antigravity dich scripts."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
HANDOFF_PATH = ROOT_DIR / "skills" / "viethoa" / "scripts" / "external_agent_handoff.py"
DICH_SCRIPTS = ROOT_DIR / "antigravity-skills" / "dich" / "scripts"
PREP_PATH = DICH_SCRIPTS / "prep_units.py"
FINALIZE_PATH = DICH_SCRIPTS / "finalize_return.py"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


handoff_mod = _load_module("viethoa_external_agent_handoff", HANDOFF_PATH)
finalize_mod = _load_module("dich_finalize_return", FINALIZE_PATH)


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


class HermesDichBridgeTests(unittest.TestCase):
    """Verify full handoff export, dich prep/checkpoint/finalize, and host validate_return."""

    def test_five_row_hermes_to_dich_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory(prefix="hermes-dich-bridge-") as tmp:
            root = Path(tmp).resolve()
            ws = root / "workspace"
            ws.mkdir()
            (ws / "dialogue.csv").write_text(
                "key,speaker,source,target,state,notes\n"
                "k1,Hero,Hello {0} {0},,pending,\n"
                "k2,System,Press Enter to continue.,,pending,\n"
                "k3,Mentor,Be careful out there!,,pending,\n"
                "k4,Merchant,Buy potion? {0},,pending,\n"
                "k5,Villain,What is this place?,,needs_context,\n",
                encoding="utf-8",
            )
            plan = {
                "package_id": "pkg_bridge_5",
                "project_id": "bridge_game",
                "tables": [
                    {
                        "translation_id": "dlg",
                        "domain": "story",
                        "path": "dialogue.csv",
                        "mapping": {
                            "key_column": "key",
                            "source_column": "source",
                            "target_column": "target",
                            "state_column": "state",
                            "notes_column": "notes",
                            "speaker_column": "speaker",
                        },
                        "token_pattern": r"\{[0-9]+\}",
                    }
                ],
            }

            outbound = ws / "outbound"
            host_private = ws / "host_private"
            handoff_zip = ws / "handoff_bundle.zip"
            export_res = handoff_mod.export_package(
                ws,
                plan,
                outbound,
                host_private,
                scope="full",
                batch=True,
                emit_checker=True,
                zip_out=handoff_zip,
                source_language="en",
                target_language="vi",
            )
            self.assertEqual(export_res["task_count"], 5)
            self.assertTrue(handoff_zip.is_file())
            prompt_file = host_private / "PROMPT_FOR_DICH.txt"
            self.assertTrue(prompt_file.is_file())
            self.assertIn("pkg_bridge_5", prompt_file.read_text(encoding="utf-8"))

            dich_work = root / "dich_work"
            pkg_dir = dich_work / "pkg"
            pkg_dir.mkdir(parents=True)
            with zipfile.ZipFile(handoff_zip, "r") as zf:
                zf.extractall(pkg_dir)

            prep = subprocess.run(
                [sys.executable, "-X", "utf8", str(PREP_PATH), "--work-dir", str(dich_work)],
                capture_output=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(prep.returncode, 0, prep.stdout + prep.stderr)
            units = json.loads((dich_work / "units.json").read_text(encoding="utf-8"))
            self.assertEqual(units["total_rows"], 5)

            p1_translations = {
                "k1": ("completed", "Chào {0} {0}", ""),
                "k2": ("completed", "Bấm Enter để tiếp tục.", ""),
                "k3": ("completed", "Cẩn thận nhé!", ""),
                "k4": ("completed", "Mua thuốc? {0}", ""),
                "k5": ("needs_context", "", "Need scene tone before translating."),
            }
            p2_translations = {
                "k1": ("completed", "Xin chào {0} {0}", ""),
                "k2": ("completed", "Nhấn Enter để tiếp tục.", ""),
                "k3": ("completed", "Ngoài kia cẩn thận nhé!", ""),
                "k4": ("completed", "Mua bình hồi máu? {0}", ""),
                "k5": ("needs_context", "", "Need scene tone: menacing or confused?"),
            }

            for batch in units["batches"]:
                bfile = batch["file"]
                cp_name = finalize_mod.checkpoint_filename(bfile)
                batch_rows = [json.loads(line) for line in (pkg_dir / bfile).read_text(encoding="utf-8").splitlines() if line.strip()]
                p1_rows, p2_rows = [], []
                for row in batch_rows:
                    base = {
                        "package_id": row["package_id"],
                        "translation_id": row["translation_id"],
                        "domain": row["domain"],
                        "key": row["key"],
                        "source_sha256": row["source_sha256"],
                    }
                    st1, tgt1, note1 = p1_translations[row["key"]]
                    p1_rows.append({**base, "candidate_status": st1, "candidate_target": tgt1, "notes": note1})
                    st2, tgt2, note2 = p2_translations[row["key"]]
                    p2_rows.append({**base, "candidate_status": st2, "candidate_target": tgt2, "notes": note2})
                _write_jsonl(dich_work / "checkpoints" / "pass1" / cp_name, p1_rows)
                _write_jsonl(dich_work / "checkpoints" / "pass2" / cp_name, p2_rows)

            return_zip = root / "RETURN_bridge.zip"
            fin = subprocess.run(
                [sys.executable, "-X", "utf8", str(FINALIZE_PATH), "--work-dir", str(dich_work), "--output-zip", str(return_zip)],
                capture_output=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(fin.returncode, 0, fin.stdout + fin.stderr)
            self.assertTrue(return_zip.is_file())
            receipt = json.loads((dich_work / "return_receipt.json").read_text(encoding="utf-8"))
            self.assertEqual(receipt["task_count"], 5)
            self.assertEqual(receipt["completed"], 4)
            self.assertEqual(receipt["needs_context"], 1)
            self.assertEqual(receipt["errors"], 0)

            report = handoff_mod.validate_return(ws, host_private / "host-manifest.json", dich_work / "results.jsonl")
            self.assertTrue(report["valid"], report)
            self.assertTrue(report["integrity_valid"], report)
            self.assertFalse(report["canonical_modified"])
            self.assertEqual(report["task_count"], 5)
            self.assertEqual(report["completed"], 4)
            self.assertEqual(report["needs_context"], 1)
            self.assertEqual(report["refused"], 0)
            self.assertFalse(report["translation_complete"])
            final_rows = {
                row["key"]: row
                for row in (json.loads(line) for line in (dich_work / "results.jsonl").read_text(encoding="utf-8").splitlines() if line.strip())
            }
            self.assertEqual(final_rows["k1"]["candidate_target"], "Xin chào {0} {0}")


if __name__ == "__main__":
    unittest.main()
