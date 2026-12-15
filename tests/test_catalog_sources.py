"""Offline checks for the opt-in source audit. Git never reaches a remote."""

import io
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_catalog_sources as checker

REPO = "https://github.com/example/project"
SHA = "1234567890" * 4
FILES = {"LICENSE", "README.md", "SKILL.md", "skills/web/SKILL.md", "packages/mcp/src/index.ts"}


def project(**overrides):
    return {"id": "demo", "repository_url": REPO, "source_url": REPO,
            "license_url": REPO + "/blob/main/LICENSE", "recommended_skills": [
                {"id": "web", "source_url": REPO + "/tree/main/skills/web"},
                {"id": "single", "source_url": REPO + "/blob/main/SKILL.md"},
            ], **overrides}


class CatalogSourceTests(unittest.TestCase):
    def test_skill_locations_and_default_branch(self):
        self.assertEqual(checker.problems(project(), "main", FILES), [])
        errors = checker.problems(project(), "main", FILES - {"SKILL.md", "skills/web/SKILL.md"})
        self.assertEqual(len(errors), 2)
        self.assertIn("web", str(errors))
        self.assertIn("single", str(errors))
        self.assertTrue(checker.problems(project(), "master", FILES))
        self.assertTrue(checker.problems(project(), "main", FILES - {"LICENSE"}))

    def test_child_license_path_must_exist_in_the_same_repository(self):
        skill = {"id": "web", "source_url": REPO + "/tree/main/skills/web",
                 "license_url": REPO + "/blob/main/skills/web/LICENSE"}
        item = project(recommended_skills=[skill])
        self.assertIn("LICENSE", str(checker.problems(item, "main", FILES)))
        self.assertEqual([], checker.problems(item, "main", FILES | {"skills/web/LICENSE"}))

    def test_exact_mcp_directory_and_same_repository(self):
        item = project(source_url=REPO + "/tree/main/packages/mcp", recommended_skills=[])
        self.assertEqual(checker.problems(item, "main", FILES), [])
        for url in (REPO + "/tree/main/packages/m", REPO + "/blob/main/packages/mcp",
                    REPO + "-fork/tree/main/packages/mcp", REPO + "/tree/other/packages/mcp"):
            self.assertTrue(checker.problems(dict(item, source_url=url), "main", FILES))

    def test_readme_license_anchor_needs_real_heading(self):
        item = project(license_url=REPO + "#license")
        self.assertEqual(checker.problems(item, "main", FILES, "# Project\n## License\nMIT"), [])
        self.assertTrue(checker.problems(item, "main", FILES, "See [License](#license)"))
        self.assertTrue(checker.problems(item, "main", FILES, "~~~md\n## License\n~~~"))

    def test_unsafe_repositories_never_start_git(self):
        with patch.object(checker.subprocess, "run") as run:
            for url in ("https://github.com.evil.invalid/a/b", "https://x@github.com/a/b",
                        REPO + "/../other", REPO + "?token=abc", "file:///tmp/local", "ssh://host/repo"):
                with self.subTest(url=url):
                    with self.assertRaises(ValueError):
                        checker.check(project(repository_url=url), 5)
            run.assert_not_called()

    def test_clone_is_noninteractive_shallow_and_does_not_check_out_files(self):
        tree = "".join(f"100644 blob {SHA}\t{name}\0" for name in FILES)
        tree += f"120000 blob {SHA}\tlink/SKILL.md\0"
        with patch.object(checker.subprocess, "run") as run:
            run.side_effect = [subprocess.CompletedProcess([], 0, s)
                               for s in ("", SHA + "\n", "main\n", tree)]
            item = project(recommended_skills=[{"id": "link", "source_url": REPO + "/tree/main/link"}])
            sha, branch, errors = checker.check(item, 5)
            self.assertEqual((sha, branch), (SHA, "main"))
            self.assertIn("link", str(errors))
            first = run.call_args_list[0]
            for option in ("clone", "--no-checkout", "--depth=1", "--filter=blob:none", "--no-tags"):
                self.assertIn(option, first.args[0])
            self.assertEqual(first.kwargs["env"]["GIT_TERMINAL_PROMPT"], "0")
            self.assertEqual(first.kwargs["timeout"], 5)
            self.assertFalse(Path(first.kwargs["cwd"]).exists())

    def test_failures_do_not_hide_remaining_revisions_or_print_remote_output(self):
        items = [project(id=i) for i in ("slow", "unreachable", "broken", "good")]
        reports = [subprocess.TimeoutExpired("git", 1),
                   subprocess.CalledProcessError(1, "git", stderr="private upstream output"),
                   (SHA, "main", ["missing LICENSE"]), (SHA, "main", [])]
        output = io.StringIO()
        with patch.object(checker, "check", side_effect=reports), redirect_stdout(output):
            self.assertEqual(checker.audit(items, 5), 1)
        text = output.getvalue()
        for token in ("slow", "unreachable", "broken", "good", SHA, "missing LICENSE"):
            self.assertIn(token, text)
        self.assertNotIn("private upstream output", text)
