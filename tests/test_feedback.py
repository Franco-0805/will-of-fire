"""All feedback checks use disposable, in-memory v1 journals."""
import sqlite3
import unittest

from scripts import feedback, journal, reflection


class FeedbackTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(journal.SCHEMA)
        self.mission = journal.start(self.db, "Fix date", "tester", {"grade": "C"})["id"]
        journal.remember(self.db, "lesson", "Check time zone", self.mission)
        self.db.commit()
        self.db.execute("BEGIN IMMEDIATE")

    def test_scope_normalization_undo_and_privacy(self):
        other = sqlite3.connect(":memory:")
        self.addCleanup(other.close)
        other.executescript("\n".join(self.db.iterdump()))
        secret = "secret-pin-8341"
        result = feedback.set_dismissed(self.db, "  ＡＢＣ   " + secret, "memory", 1)
        self.assertEqual(result, dict(source="memory", id=1, dismissed=True, changed=True))
        query = "abc " + secret
        self.assertEqual(feedback.excluded(self.db, query), {("memory", 1)})
        self.assertEqual(feedback.excluded(other, query), set())
        self.assertEqual(feedback.excluded(self.db, query + "?"), set())
        self.assertNotIn(secret, "\n".join(self.db.iterdump()))
        self.assertFalse(feedback.set_dismissed(self.db, query, "memory", 1)["changed"])
        self.assertTrue(feedback.set_dismissed(self.db, query, "memory", 1, False)["changed"])
        self.assertFalse(feedback.set_dismissed(self.db, query, "memory", 1, False)["changed"])
        self.assertEqual(feedback.excluded(self.db, query), set())
        self.assertEqual(self.db.execute("SELECT body FROM memories").fetchone()[0], "Check time zone")

    def test_source_identity_and_rule_approval(self):
        reflection.reflect(self.db, self.mission, rule="Check the time zone")
        with self.assertRaisesRegex(ValueError, "unapproved"):
            feedback.set_dismissed(self.db, "date", "rule", 1)
        reflection.review(self.db, 1, "approve", "Checked")
        for source in ("rule", "memory", "event"):
            feedback.set_dismissed(self.db, "date", source, 1)
        self.assertEqual(feedback.excluded(self.db, "date"), {("event", 1), ("memory", 1), ("rule", 1)})
        reflection.review(self.db, 1, "revoke")
        feedback.set_dismissed(self.db, "date", "memory", 1, False)
        self.assertEqual(feedback.excluded(self.db, "date"), {("event", 1)})
        self.db.execute("UPDATE events SET evidence='New evidence'")
        self.assertEqual(feedback.excluded(self.db, "date"), set())

    def test_edits_deletions_and_reused_ids(self):
        feedback.set_dismissed(self.db, "zone", "memory", 1)
        self.db.execute("UPDATE memories SET body='Changed'")
        self.assertEqual(feedback.excluded(self.db, "zone"), set())
        self.assertTrue(feedback.set_dismissed(self.db, "zone", "memory", 1)["changed"])
        self.db.execute("DELETE FROM memories")
        self.assertEqual(feedback.excluded(self.db, "zone"), set())
        with self.assertRaisesRegex(ValueError, "Unknown"):
            feedback.set_dismissed(self.db, "zone", "memory", 1)
        self.db.execute("INSERT INTO memories VALUES(1,?,'lesson','Changed','later')", (self.mission,))
        self.assertEqual(feedback.excluded(self.db, "zone"), set())

    def test_schema_neutral_reads_validation_and_rollback(self):
        version = self.db.execute("PRAGMA schema_version").fetchone()[0]
        self.assertEqual(feedback.excluded(self.db, "date"), set())
        self.assertFalse(feedback.set_dismissed(self.db, "date", "memory", 1, False)["changed"])
        for args in ((" ", "event", 1), ("a", "unknown", 1), ("a", "rule", 1),
                     ("a", "memory", True), ("a", "event", 2**63), ("a", "event", 1, "false")):
            with self.subTest(args=args), self.assertRaises(ValueError):
                feedback.set_dismissed(self.db, *args)
        self.assertEqual(self.db.execute("PRAGMA schema_version").fetchone()[0], version)
        feedback.set_dismissed(self.db, "date", "event", 1)
        self.db.execute("PRAGMA query_only=ON")
        self.assertEqual(feedback.excluded(self.db, "date"), {("event", 1)})
        self.db.rollback()
        self.assertEqual(self.db.execute("PRAGMA schema_version").fetchone()[0], version)
        self.assertEqual(feedback.excluded(self.db, "date"), set())
