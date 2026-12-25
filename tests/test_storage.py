"""Concurrency and isolation checks against real temporary local databases."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "fire.py"


class StorageTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.command("init")
        self.mid = json.loads(self.command("start", "Repair calendar dates").stdout)["id"]

    def call(self, *args):
        return subprocess.run([sys.executable, "-B", "-X", "utf8", str(SCRIPT), "--json", *args],
                              cwd=self.root, capture_output=True, encoding="utf-8", timeout=20)

    def command(self, *args):
        proc = self.call(*args)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return proc

    def state(self):
        return json.loads(self.command("resume", self.mid).stdout)

    def test_one_writer_wins_and_concurrent_notes_survive(self):
        def claim(agent):
            return self.call("assign", self.mid, "QA", "--to", agent, "--task", "Review")

        def save(number):
            self.command("remember", "decision", f"resolution {number}", "--mission", self.mid)

        with ThreadPoolExecutor(max_workers=4) as pool:
            claims = list(pool.map(claim, ("one", "two", "three", "four")))
            list(pool.map(save, range(8)))
        self.assertEqual(sum(c.returncode == 0 for c in claims), 1)
        state = self.state()
        self.assertEqual(len(state["pending"]), 1)
        self.assertEqual(sum(e["kind"] == "assign" for e in state["events"]), 1)
        self.assertEqual({m["body"] for m in state["memories"]},
                         {f"resolution {number}" for number in range(8)})

    def test_reload_lesson_and_finish_snapshot(self):
        self.command("fail", self.mid, "--attempt", "System zone", "--reason", "Flaky",
                     "--next", "Check offset")
        self.command("handoff", self.mid)
        filename = self.root / ".will-of-fire" / "handoffs" / (self.mid + ".md")
        self.assertIn("Check offset", filename.read_text(encoding="utf-8"))
        lesson = "Prefer explicit zones. " * 10 + "Validate in Tokyo."
        self.command("finish", self.mid, "--result", "Fixed offset",
                     "--evidence", "Tests passed", "--lesson", lesson)
        self.command("init")
        self.command("handoff", self.mid)
        report = filename.read_text(encoding="utf-8")
        self.assertNotIn("Check offset", report)
        self.assertIn(lesson, report)
        self.assertEqual(self.state()["mission"]["status"], "completed")
        next_mission = json.loads(self.command("start", "Repair calendar dates").stdout)
        self.assertIn(lesson, next_mission["suggested_memories"][0]["body"])

    def test_redirected_database_rejected(self):
        db = self.root / ".will-of-fire" / "memory.sqlite3"
        target = self.root / "original"
        db.rename(target)
        db.symlink_to(target)
        self.assertNotEqual(self.call("start", "should not write").returncode, 0)
        self.assertNotEqual(self.call("init").returncode, 0)

    def test_empty_evidence_never_commits(self):
        before = self.state()
        self.assertNotEqual(self.call("finish", self.mid, "--result", "Fixed",
                                      "--evidence", "  ", "--lesson", "Check the date").returncode, 0)
        self.assertEqual(before, self.state())

    def test_search_can_find_evidence_from_an_earlier_session(self):
        self.command("checkpoint", self.mid, "--done", "Reproduced reported issue",
                     "--evidence", "Broken at Asia/Tokyo in calendar_test.py:27",
                     "--next", "Review conversion")
        hit = json.loads(self.command("search", "Tokyo").stdout)[0]
        self.assertEqual((hit["mission"], hit["source"], hit["kind"]),
                         (self.mid, "event", "checkpoint"))
        self.assertIn("calendar_test.py:27", hit["body"])
        self.assertEqual(json.loads(self.command("search", "Tokyo", "--kind", "lesson").stdout), [])
