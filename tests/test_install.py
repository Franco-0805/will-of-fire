"""Black-box installation tests. All subprocesses use an isolated home and source."""

from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


BEGIN = "<!-- will-of-fire:begin -->"
END = "<!-- will-of-fire:end -->"


class InstallTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.codex = self.home / "custom codex"
        self.rules = self.codex / "AGENTS.md"
        self.skill = self.home / ".agents" / "skills" / "will-of-fire"
        self.project = self.home / "my project"
        self.project.mkdir()
        self.src = self.home / "source"
        shutil.copytree(Path(__file__).resolve().parents[1], self.src,
                        ignore=shutil.ignore_patterns(".git", ".will-of-fire", "__pycache__", "tests"))

    def invoke(self, *args, reject=False, installed=False, reply=""):
        script = self.skill / "scripts" / "fire.py" if installed else self.src / "install.py"
        self.assertTrue(script.is_file(), script)
        result = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(script), *args],
            cwd=self.project, capture_output=True, encoding="utf-8", timeout=15, input=reply,
            env={"HOME": str(self.home), "USERPROFILE": str(self.home),
                 "CODEX_HOME": str(self.codex), "TMPDIR": str(self.home)},
        )
        self.assertEqual(result.returncode == 0, not reject, result.stdout + result.stderr)
        self.assertNotIn("Traceback (most recent call last)", result.stderr)
        return result.stdout

    def test_dry_run_creates_nothing(self):
        before = set(self.home.rglob("*"))
        self.invoke("--all", "--dry-run")
        self.assertEqual(set(self.home.rglob("*")), before)

    def test_reinstall_and_uninstall_keep_user_rules_and_project_history(self):
        self.codex.mkdir()
        original = "Keep my preferences.\n保留專案紀錄。\n"
        self.rules.write_text(original, encoding="utf-8")
        unrelated = self.codex / "config.toml"
        unrelated.write_bytes(b"# untouched\n")
        self.invoke("--all")
        rules = self.rules.read_text(encoding="utf-8")
        self.assertIn(original, rules)
        self.assertIn("<!-- automation: auto-start memory handoff lessons -->", rules)
        self.assertEqual((rules.count(BEGIN), rules.count(END)), (1, 1))
        self.assertTrue((self.skill / "SKILL.md").is_file())
        self.invoke("init", installed=True)
        self.invoke("start", "Rescue the archive", installed=True)
        self.invoke("--all")
        self.assertEqual(self.rules.read_text(encoding="utf-8"), rules)
        self.assertIn("Rescue the archive", self.invoke("list", installed=True))
        with self.rules.open("a", encoding="utf-8") as f:
            f.write("\nMy later instructions.\n")
        self.invoke("--uninstall")
        self.assertFalse(self.skill.exists())
        retained = self.rules.read_text(encoding="utf-8")
        self.assertIn(original, retained)
        self.assertIn("My later instructions.", retained)
        self.assertNotIn(BEGIN, retained)
        self.assertNotIn(END, retained)
        self.assertEqual(unrelated.read_bytes(), b"# untouched\n")
        self.invoke("--basic")
        self.assertIn("Rescue the archive", self.invoke("list", installed=True))

    def test_installed_skill_can_run_benchmarks_and_find_synonyms(self):
        self.invoke("--basic")
        self.assertIn("coding-notes-v1", self.invoke("benchmark", "--suite", "coding", installed=True))
        self.assertIn("mission-notes-v1", self.invoke("benchmark", installed=True))
        self.assertIn("precision-notes-v1", self.invoke("benchmark", "--suite", "precision",
                                                      "--review-pack", installed=True))
        summary = self.invoke("benchmark", "--suite", "all", installed=True)
        self.assertIn("False matches", summary)
        self.assertIn("Holdout", summary)
        self.assertFalse((self.project / ".will-of-fire").exists())
        self.invoke("init", installed=True)
        self.invoke("remember", "lesson", "API timeout", installed=True)
        self.assertIn("API timeout", self.invoke("search", "伺服器沒有回應", installed=True))

    def test_selective_features_and_basic_mode(self):
        self.invoke("--basic")
        self.assertTrue((self.skill / "SKILL.md").is_file())
        self.assertFalse(self.rules.exists())
        for option, flags in [("--auto-start", "auto-start"), ("--memory", "memory"),
                              ("--handoff", "memory handoff"), ("--lessons", "memory lessons")]:
            with self.subTest(option=option):
                self.invoke(option)
                rules = self.rules.read_text(encoding="utf-8")
                self.assertEqual(rules.count(BEGIN), 1)
                self.assertIn(f"<!-- automation: {flags} -->", rules)
        self.invoke("--basic")
        if self.rules.exists():
            self.assertNotIn(BEGIN, self.rules.read_text(encoding="utf-8"))

    def test_unmanaged_skill_is_preserved(self):
        self.skill.mkdir(parents=True)
        local = self.skill / "SKILL.md"
        local.write_bytes(b"Locally maintained")
        self.invoke("--all", reject=True)
        self.assertEqual(local.read_bytes(), b"Locally maintained")
        self.assertFalse(self.rules.exists())

    def test_symlink_to_another_skill_is_rejected(self):
        self.skill.parent.mkdir(parents=True)
        try:
            self.skill.symlink_to(self.project, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Directory symlinks unavailable")
        self.invoke("--all", reject=True)
        self.assertTrue(self.skill.is_symlink())
        self.assertEqual(list(self.project.iterdir()), [])

    def test_malformed_markers_cause_no_partial_changes(self):
        self.codex.mkdir()
        for markers in (BEGIN, END, END + "\n" + BEGIN, BEGIN + "\n" + BEGIN + "\n" + END):
            with self.subTest(markers=markers):
                original = f"Private notes\n{markers}\n".encode()
                self.rules.write_bytes(original)
                self.invoke("--all", reject=True)
                self.assertEqual(self.rules.read_bytes(), original)
                self.assertFalse(self.skill.exists())


    def test_active_override_and_new_user_text(self):
        self.codex.mkdir()
        self.rules.write_text("Untouched", encoding="utf-8")
        override = self.codex / "AGENTS.override.md"
        override.write_bytes(b"Original")
        self.invoke("--all")
        self.assertIn(BEGIN, override.read_text(encoding="utf-8"))
        with override.open("ab") as f:
            f.write(b"Added later")
        self.invoke("--uninstall")
        self.assertEqual(override.read_bytes(), b"Original\nAdded later")
        self.assertEqual(self.rules.read_bytes(), b"Untouched")
        backups = self.home / ".agents" / "will-of-fire-backups"
        self.assertIn(b"Original", [p.read_bytes() for p in backups.rglob(override.name)])

    def test_menu_cancel_and_custom_selection(self):
        self.invoke(reply="2\nn\n")
        self.assertFalse(self.skill.exists())
        self.assertFalse(self.rules.exists())
        self.invoke(reply="3\ny\nn\ny\nn\ny\n")
        self.assertIn("<!-- automation: auto-start memory handoff -->",
                      self.rules.read_text(encoding="utf-8"))
        self.invoke(reply="4\ny\n")
        self.assertFalse(self.skill.exists())

    def test_user_edits_survive_upgrade_attempt(self):
        self.invoke("--all")
        existing = self.rules.read_bytes()
        local = self.skill / "SKILL.md"
        local.write_bytes(b"My changes")
        self.invoke("--basic", reject=True)
        self.assertEqual(local.read_bytes(), b"My changes")
        self.assertEqual(existing, self.rules.read_bytes())

    def test_upgrade_retains_previous_version_and_no_newline(self):
        self.codex.mkdir()
        self.rules.write_bytes(b"first\r\nsecond")
        self.invoke("--memory")
        old = (self.skill / "SKILL.md").read_bytes()
        (self.src / "SKILL.md").write_bytes(old + b"updated")
        self.invoke("--all")
        self.assertEqual((self.skill / "SKILL.md").read_bytes(), old + b"updated")
        backups = self.home / ".agents" / "will-of-fire-backups"
        self.assertIn(old, [p.read_bytes() for p in backups.rglob("SKILL.md")])
        self.invoke("--uninstall")
        self.assertEqual(self.rules.read_bytes(), b"first\r\nsecond")


if __name__ == "__main__":
    unittest.main()
