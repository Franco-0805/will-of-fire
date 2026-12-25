"""Exercise the installed CLI across processes, with no state in the checkout."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


CLI = Path(__file__).resolve().parents[1] / "scripts" / "fire.py"


class FireCLI(unittest.TestCase):
    def setUp(self):
        self.assertTrue(CLI.is_file(), f"Missing CLI: {CLI}")
        sandbox = tempfile.TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        self.cwd = Path(sandbox.name)
        self.project = self.cwd / "第七班 mission log"
        self.project.mkdir()
        self.store = self.project / ".will-of-fire"
        self.command("init")

    def command(self, *args, as_json=False, reject=False, use_cwd=False):
        argv = [sys.executable, "-B", "-X", "utf8", str(CLI)]
        if not use_cwd:
            argv.extend(["--project", str(self.project)])
        if as_json:
            argv.append("--json")
        result = subprocess.run(
            [*argv, *args], cwd=self.cwd, capture_output=True, encoding="utf-8",
            timeout=15,
        )
        detail = f"{args!r}\nstdout: {result.stdout}\nstderr: {result.stderr}"
        if reject:
            self.assertGreater(result.returncode, 0, detail)
            self.assertNotIn("Traceback (most recent call last)", result.stderr, detail)
            return
        self.assertEqual(result.returncode, 0, detail)
        return json.loads(result.stdout) if as_json else result.stdout

    def read(self, *args, **kwargs):
        return self.command(*args, as_json=True, **kwargs)

    def start(self, *options):
        return self.read("start", "Repair the mission log", *options)["id"]

    def test_preview_does_not_create_storage_or_start_a_mission(self):
        title = "Review midnight timestamps"
        options = ("--grade", "A", "--retries", "4")
        preview = self.read("plan", title, *options, use_cwd=True)
        self.assertFalse((self.cwd / ".will-of-fire").exists())
        self.assertEqual(self.read("list"), [])
        started = self.read("start", title, *options)
        self.assertEqual(started["plan"], preview)

    def test_explicit_init_and_project_isolation(self):
        self.assertTrue(self.store.is_dir())
        self.assertEqual((self.store / ".gitignore").read_text(encoding="utf-8").strip(), "*")
        self.command("start", "No consent", use_cwd=True, reject=True)
        self.assertFalse((self.cwd / ".will-of-fire").exists())
        self.command("init", use_cwd=True)
        self.command("start", "Other project", use_cwd=True)
        self.assertEqual(self.read("list"), [])
        mid = self.start()
        self.command("init")
        self.assertEqual([item["id"] for item in self.read("list")], [mid])
        self.assertEqual(len(self.read("list", use_cwd=True)), 1)

    def test_checkpoint_survives_a_new_process_and_handoff(self):
        mission = self.read("start", "日付の修正", "--grade", "B", "--owner", "alice")
        mid = mission["id"]
        self.assertEqual(mission["grade"], "B")
        self.assertEqual(mission["owner"], "alice")
        self.assertEqual(mission["status"], "active")
        self.assertTrue(mission["plan"])
        done, evidence, step = "重現跨日錯誤", "date.test.js:17", "Check UTC offset"
        self.command("checkpoint", mid, "--done", done, "--evidence", evidence, "--next", step)
        state = self.read("resume", mid)
        self.assertEqual(state["mission"]["id"], mid)
        self.assertTrue(state["events"])
        self.command("handoff", mid)
        note = (self.store / "handoffs" / f"{mid}.md").read_text(encoding="utf-8")
        for fact in (done, evidence, step):
            self.assertIn(fact, json.dumps(state, ensure_ascii=False))
            self.assertIn(fact, note)

    def test_handoff_does_not_follow_a_redirected_directory(self):
        mid = self.start()
        outside = self.cwd / "elsewhere"
        outside.mkdir()
        handoffs = self.store / "handoffs"
        if handoffs.exists():
            handoffs.rmdir()
        try:
            handoffs.symlink_to(outside, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Directory symlinks unavailable")
        self.command("handoff", mid, reject=True)
        self.assertEqual(list(outside.iterdir()), [])

    def test_unknown_mission_cannot_create_an_orphan(self):
        self.command("handoff", "missing", reject=True)
        self.command("remember", "lesson", "orphan", "--mission", "missing", reject=True)
        self.assertFalse((self.store / "handoffs" / "missing.md").exists())
        self.assertEqual(self.read("search", "orphan"), [])
        self.assertEqual(self.read("list"), [])

    def test_failed_attempts_are_distinct_and_bounded(self):
        mid = self.start("--retries", "2")
        first = ("fail", mid, "--attempt", "Rebuild", "--reason", "Stale cache",
                 "--next", "Clear cache")
        self.command(*first)
        self.command(*first, reject=True)
        self.command("fail", mid, "--attempt", "  REBUILD ", "--reason", "Same error",
                     "--next", "Clear cache", reject=True)
        self.assertEqual(self.read("resume", mid)["mission"]["status"], "active")
        self.command("fail", mid, "--attempt", "Clear cache", "--reason", "Offline",
                     "--next", "Ask for a fixture")
        self.assertEqual(self.read("resume", mid)["mission"]["status"], "blocked")
        self.command("fail", mid, "--attempt", "Try again", "--reason", "Offline",
                     "--next", "Wait", reject=True)
        self.command("reopen", mid, "--next", "Use fixture")
        self.command("fail", mid, "--attempt", "Use fixture", "--reason", "Bad date",
                     "--next", "Read timestamp")
        state = self.read("resume", mid)
        self.assertEqual(state["mission"]["status"], "active")
        self.assertIn("Stale cache", json.dumps(state["events"]))

    def test_memories_are_searchable_across_sessions(self):
        mid = self.start()
        for kind in ("user", "project", "decision", "lesson", "scroll"):
            with self.subTest(kind=kind):
                token = f"木葉-{kind}"
                self.command("remember", kind, token, "--mission", mid)
                matches = self.read("search", token)
                self.assertIsInstance(matches, list)
                self.assertIn(token, json.dumps(matches, ensure_ascii=False))
        memories = self.read("resume", mid)["memories"]
        self.assertIn("木葉-decision", json.dumps(memories, ensure_ascii=False))
        self.assertEqual(self.read("search", "no-such-entry"), [])

    def test_fail_and_finish_review_proposals_in_separate_processes(self):
        mid = self.start()
        failed = self.read("fail", mid, "--attempt", "Trust local time",
                           "--reason", "Wrong date", "--next", "Inspect offset")
        pending = self.read("rules", "--status", "pending")
        self.assertEqual(failed["pending_rule_ids"], [pending[0]["id"]])
        self.assertEqual(self.read("search", "Wrong date", "--kind", "rule"), [])
        self.command("review", str(pending[0]["id"]), "approve", reject=True)
        closed = self.read("finish", mid, "--result", "Fixed", "--evidence", "Passed boundary tests",
                           "--lesson", "Set an explicit zone")
        self.assertNotEqual(closed["reflection_id"], failed["reflection_id"])
        self.assertEqual(closed["pending_rule_ids"], failed["pending_rule_ids"])
        self.assertEqual(self.read("stats")["rules"], {"pending": 1})
        suggestion = self.read("reflect", mid, "--correction", "Include daylight saving",
                               "--rule", "Check DST transition fixtures")["rules"][0]
        rid = str(suggestion["id"])
        self.assertNotIn(suggestion["body"], self.command("resume", mid))
        self.command("review", rid, "approve", "--evidence", "Spring and fall checks passed")
        self.assertIn(suggestion["body"], self.command("resume", mid))
        match = self.read("start", "DST transition fixtures")["suggested_memories"][0]
        self.assertEqual(match["source"], "rule")
        self.command("review", rid, "revoke")
        self.command("review", str(pending[0]["id"]), "reject")
        self.assertEqual(self.read("stats")["rules"], {"revoked": 1, "rejected": 1})
        self.assertNotIn(suggestion["body"], self.command("resume", mid))

    def test_benchmark_does_not_open_or_initialize_project(self):
        for suite, count in (("general", 32), ("coding", 24), ("precision", 48)):
            result = self.read("benchmark", "--suite", suite, use_cwd=True)
            self.assertEqual(result["counts"]["cases"], count)
            self.assertEqual(result["workflow"]["passed"], result["workflow"]["total"])
            self.assertEqual(len(result["modes"]["hybrid"]["predictions"]), count)
            self.assertFalse((self.cwd / ".will-of-fire").exists())

    def test_feedback_and_focus_survive_restarting_the_cli(self):
        note = self.read("remember", "project", "Calendar midnight boundary test")
        query = "calendar midnight"
        key = ("memory", str(note["id"]))
        before = self.read("search", query, "--kind", "project", "--explain")
        self.assertEqual(before["results"][0]["match"]["basis"], "phrase")
        self.assertTrue(self.read("dismiss", query, *key)["changed"])
        self.assertFalse(self.read("dismiss", query, *key)["changed"])
        empty = self.read("search", "CALENDAR  MIDNIGHT", "--kind", "project", "--explain")
        self.assertEqual(empty["reason"], "all_dismissed")
        self.assertEqual(empty["dismissed"], 1)
        self.assertEqual(empty["hidden"], [{"source": "memory", "id": note["id"]}])
        self.assertEqual(self.read("search", query, "--mode", "broad"), [])
        self.assertTrue(self.read("search", "boundary"))
        mission = self.read("start", query)
        self.assertFalse(mission["suggested_memories"])
        self.assertFalse(self.read("resume", mission["id"])["memories"])
        self.assertIn(note["body"], self.command("resume", mission["id"], "--focus", "boundary"))
        self.assertTrue(self.read("restore", query, *key)["changed"])
        self.assertIn(note["body"], self.command("resume", mission["id"]))
        self.command("dismiss", query, "rule", str(note["id"]), reject=True)
        self.command("restore", query, "memory", "0", reject=True)

    def test_result_belongs_to_the_assigned_agent(self):
        mid = self.start()
        self.command("assign", mid, "reviewer", "--to", "alice", "--task", "Review dates")
        result = ("--done", "Checked rounding", "--evidence", "dates.test.js passed")
        self.command("result", mid, "reviewer", "--by", "bob", *result, reject=True)
        self.command("finish", mid, "--result", "Too early", "--evidence", "No review",
                     "--lesson", "Wait", reject=True)
        self.command("result", mid, "reviewer", "--by", "alice", *result)
        self.command("result", mid, "reviewer", "--by", "alice", *result, reject=True)
        self.assertIn("dates.test.js passed", json.dumps(self.read("resume", mid)))

    def test_cancel_releases_role_without_accepting_a_stale_result(self):
        mid = self.start()
        self.command("assign", mid, "editor", "--to", "alice", "--task", "Review docs")
        self.command("assign", mid, "editor", "--to", "bob", "--task", "Replace", reject=True)
        self.command("cancel", mid, "editor", "--reason", "Shift ended")
        self.command("assign", mid, "editor", "--to", "bob", "--task", "Resume review")
        self.command("result", mid, "editor", "--by", "alice", "--done", "Late result",
                     "--evidence", "Old revision", reject=True)
        pending = self.read("resume", mid)["pending"]
        self.assertEqual([assignment["actor"] for assignment in pending], ["bob"])

    def test_completed_mission_is_closed_to_further_edits(self):
        mid = self.start()
        summary = ("finish", mid, "--result", "Fixed dates", "--evidence", "12 tests passed",
                   "--lesson", "Test midnight")
        self.command(*summary)
        before = self.read("resume", mid)
        self.assertEqual(before["mission"]["status"], "completed")
        self.command(*summary, reject=True)
        self.command("checkpoint", mid, "--done", "Late edit", "--evidence", "Unverified",
                     "--next", "Undo", reject=True)
        self.command("reopen", mid, "--next", "Undo", reject=True)
        self.command("remember", "lesson", "Late edit", "--mission", mid, reject=True)
        after = self.read("resume", mid)
        self.assertEqual(after["mission"], before["mission"])
        self.assertEqual(after["events"], before["events"])
        self.assertIn("Test midnight", json.dumps(after))
        stats = self.read("stats")
        self.assertEqual(stats["missions"], {"completed": 1})
        self.assertEqual(stats["memory"], {"lesson": 1})
        self.assertEqual(stats["events"]["finish"], 1)


if __name__ == "__main__":
    unittest.main()
