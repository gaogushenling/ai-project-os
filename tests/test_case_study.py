"""Check the public history replay and its offline failure path."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import case_study as study


class HistoryTests(unittest.TestCase):
    def test_missing_history_explains_recovery_without_writing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaisesRegex(ValueError, "full clone") as missing:
                study.snapshot(root, study.REVISIONS[0])
            self.assertIn("python scripts/aios.py benchmark", str(missing.exception))
            self.assertEqual([], list(root.iterdir()))
            study.git(root, "init", "-q")
            with self.assertRaisesRegex(ValueError, "fetch --unshallow"):
                study.snapshot(root, study.REVISIONS[0])
            self.assertEqual([".git"], [entry.name for entry in root.iterdir()])

    def test_snapshot_disables_transports_and_replacement_refs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").mkdir()
            result = subprocess.CompletedProcess([], 0, b"{}\r\n")
            # Swapping the mapping avoids dropping empty Git config values on Windows.
            with patch.object(os, "environ", {**os.environ, "GIT_DIR": "inherited"}), patch.object(
                    subprocess, "run", return_value=result) as process:
                blobs = study.snapshot(root, study.REVISIONS[-1])
            self.assertEqual({study.CATALOG: result.stdout, study.MEMORY: result.stdout}, blobs)
            self.assertEqual(2, process.call_count)
            for call in process.call_args_list:
                self.assertEqual(["git", "--no-replace-objects", "cat-file", "blob"], call.args[0][:4])
                env = call.kwargs["env"]
                self.assertEqual("", env["GIT_ALLOW_PROTOCOL"])
                self.assertEqual("1", env["GIT_NO_LAZY_FETCH"])
                self.assertNotIn("GIT_DIR", env)

    def test_field_order_and_file_bytes_are_distinct_checks(self):
        def fixture(repo, revision):
            base = revision == study.REVISIONS[0]
            data = {"entry_contract": {"required": ["a", "b"] if base else ["b", "a"],
                                       "optional": ["c"]}}
            return {study.MEMORY: json.dumps(data).encode(),
                    study.CATALOG: b'{"skill_projects":[{"id":"superpowers","impacts":["read"]}]}'}

        with patch.object(study, "snapshot", side_effect=fixture):
            report = study.replay()
        self.assertEqual(3, report["scores"]["history_only"]["false_reuse"])
        self.assertEqual(3, report["scores"]["checked"]["recheck_still_true"])
        self.assertEqual(3, report["scores"]["checked"]["reuse"])
        self.assertFalse(any(r["checked"] and not r["still_true"] for r in report["cases"]))

    def test_cli_replays_public_blobs_from_a_different_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {**os.environ, "GIT_DIR": str(Path(tmp) / "unrelated")}
            p = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/aios.py"),
                                "case-study", "--format", "json"], env=env,
                               cwd=tmp, capture_output=True, text=True, encoding="utf-8")
            self.assertEqual([], list(Path(tmp).iterdir()))
        if p.returncode == 2 and study.HISTORY_HELP in p.stderr:
            # Accept the archive/shallow path only when at least one input really is missing.
            self.assertEqual("", p.stdout)
            if (ROOT / ".git").exists():
                env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
                env.update(GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="")
                self.assertTrue(any(subprocess.run(
                    ["git", "--no-replace-objects", "cat-file", "-e", f"{sha}:{name}"],
                    cwd=ROOT, env=env, capture_output=True, timeout=15,
                ).returncode for sha in study.REVISIONS for name in set(study.INPUTS.values())))
            return
        self.assertEqual(0, p.returncode, p.stderr)
        self.assertEqual(self.published(), json.loads(p.stdout))

    @staticmethod
    def published():
        return json.loads((ROOT / "examples/history/results.json").read_bytes())

    def test_published_case_includes_cost_of_conservative_rechecks(self):
        data = self.published()
        self.assertEqual(0, data["model_runs"])
        self.assertEqual(study.REVISIONS[0], data["baseline"])
        self.assertEqual(9, len(data["cases"]))
        self.assertEqual({(sha, key) for sha in study.REVISIONS[1:] for key in study.INPUTS},
                         {(r["revision"], r["task"]) for r in data["cases"]})
        for mode, reuse, errors, extra in (
                ("history_only", 9, 3, 0), ("revision_only", 0, 0, 6), ("checked", 5, 0, 1)):
            self.assertEqual({"reuse": reuse, "false_reuse": errors, "recheck_still_true": extra},
                             data["scores"][mode])
        extra = [r for r in data["cases"] if not r["checked"] and r["still_true"]]
        self.assertEqual([("56494f0", "memory-required")],
                         [(r["revision"][:7], r["task"]) for r in extra])


if __name__ == "__main__":
    unittest.main()
