"""Use an in-memory v1 journal. No filesystem, network, or external programs."""
import json
import sqlite3
import unittest
from types import SimpleNamespace

from scripts import journal, reflection, strategy


class ReflectionTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript(journal.SCHEMA)
        self.item = journal.start(self.db, "Repair local dates", "Ino", strategy.plan("date", "B"))
        self.mid = self.item["id"]
        self.db.commit()
        self.db.execute("BEGIN IMMEDIATE")

    def fail(self, attempt="Change parsing", reason="Wrong date"):
        command = SimpleNamespace(command="fail", attempt=attempt, reason=reason, next="Inspect UTC offset")
        journal.change(self.db, command, self.item)

    def test_reads_are_schema_neutral_and_writes_roll_back(self):
        version = self.db.execute("PRAGMA schema_version").fetchone()[0]
        self.assertEqual(reflection.rules(self.db), [])
        with self.assertRaises(ValueError):
            reflection.review(self.db, 1, "approve", "proof")
        with self.assertRaises(ValueError):
            reflection.reflect(self.db, "missing")
        self.assertEqual(self.db.execute("PRAGMA schema_version").fetchone()[0], version)
        reflection.reflect(self.db, self.mid, rule="Test around midnight")
        self.assertTrue(reflection.rules(self.db))
        self.db.rollback()
        self.assertEqual(self.db.execute("PRAGMA schema_version").fetchone()[0], version)
        self.assertEqual(reflection.rules(self.db), [])

    def test_no_invented_outcomes_or_proposals_for_sparse_history(self):
        report = reflection.reflect(self.db, self.mid)
        self.assertIsNone(report["outcome"])
        self.assertIsNone(report["hypothesis"])
        self.assertEqual(report["failures"], [])
        self.assertEqual(report["rules"], [])
        self.assertEqual(report, reflection.reflect(self.db, self.mid))
        self.db.execute("DELETE FROM events")
        self.assertEqual(reflection.reflect(self.db, self.mid)["history"], [])
        with self.assertRaises(ValueError):
            reflection.reflect(self.db, self.mid, correction="  ")

    def test_completed_mission_and_later_evidence_remain_distinct(self):
        self.fail()
        journal.log(self.db, self.item, "checkpoint", "Captured offset", "TZ=Asia/Tokyo", "Retest")
        journal.change(self.db, SimpleNamespace(command="finish", result="Correct date",
                                               evidence="test_local passed", lesson="Keep the offset"), self.item)
        before = journal.context(self.db, self.item)
        report = reflection.reflect(self.db, self.mid)
        self.assertEqual(report["status"], "completed")
        self.assertEqual(report["outcome"]["evidence"], "test_local passed")
        self.assertEqual(report["failures"][0]["subsequent_evidence"]["evidence"], "TZ=Asia/Tokyo")
        self.assertTrue(report["hypothesis"])
        body = report["rules"][0]["body"]
        for observed in ("Change parsing", "Wrong date", "Inspect UTC offset", "TZ=Asia/Tokyo"):
            self.assertIn(observed, body)
        self.assertIn("unverified", body)
        self.assertNotIn("Retest", report["next_action"])
        self.assertEqual(report["rules"][0]["status"], "pending")
        self.assertEqual(before, journal.context(self.db, self.item))
        self.assertEqual(report, json.loads(json.dumps(report)))

    def test_repeated_signal_yields_one_candidate_with_traceable_events(self):
        self.fail()
        original_id = reflection.reflect(self.db, self.mid)["rules"][0]["id"]
        self.fail("Change formatting", " WRONG   date ")
        report = reflection.reflect(self.db, self.mid)
        self.assertEqual(report["patterns"][0]["count"], 2)
        self.assertEqual(len(report["rules"]), 1)
        proposal = report["rules"][0]
        self.assertEqual(proposal["id"], original_id)
        self.assertIn("2 failures", proposal["body"])
        self.assertIn("Wrong date", report["hypothesis"])
        self.assertIn("Change formatting", proposal["body"])
        self.assertEqual(proposal["provenance"]["source"], "repeated_pattern")
        self.assertEqual(proposal["provenance"]["events"], [e["id"] for e in report["failures"]])
        self.assertIsNone(report["failures"][0]["subsequent_evidence"])
        self.assertEqual(report, reflection.reflect(self.db, self.mid))
        self.assertEqual(len(reflection.rules(self.db, "pending")), 1)

    def test_already_failed_alternative_is_not_suggested_as_new(self):
        self.fail()
        self.fail("Inspect UTC offset", "Locale mismatch")
        report = reflection.reflect(self.db, self.mid)
        for candidate in report["rules"]:
            self.assertIn("also has a recorded failure", candidate["body"])
            self.assertNotIn("unverified alternative", candidate["body"])
        self.assertNotIn("Inspect UTC offset", report["next_action"])

    def test_correction_is_inert_and_explicit_rule_has_priority(self):
        text = "更新時區'; DROP TABLE missions; --"
        proposal = reflection.reflect(self.db, self.mid, correction=text)["rules"][0]
        self.assertIn(text, proposal["body"])
        self.assertEqual(proposal["provenance"]["source"], "correction")
        other = reflection.reflect(self.db, self.mid, correction=text, rule="Check timezone")["rules"][0]
        self.assertEqual(other["body"], "Check timezone")
        self.assertEqual(other["provenance"]["correction"], text)
        reflection.reflect(self.db, self.mid, rule="  CHECK timezone  ")
        self.assertEqual(len(reflection.rules(self.db)), 2)
        self.assertEqual(reflection.rules(self.db, "approved"), [])

    def test_approval_requires_evidence_and_revocation_is_final(self):
        self.fail()
        rid = reflection.reflect(self.db, self.mid)["rules"][0]["id"]
        for evidence in ("", "  \n", None):
            with self.assertRaises(ValueError):
                reflection.review(self.db, rid, "approve", evidence)
        with self.assertRaises(ValueError):
            reflection.review(self.db, rid, "revoke")
        approved = reflection.review(self.db, rid, "approve", "verified DST case")
        self.assertEqual(reflection.rules(self.db, "approved"), [approved])
        self.assertEqual(approved["evidence"], "verified DST case")
        with self.assertRaises(ValueError):
            reflection.review(self.db, rid, "reject", "invalid transition")
        revoked = reflection.review(self.db, rid, "revoke", "changed specification")
        self.assertEqual(revoked["status"], "revoked")
        self.assertEqual(revoked["evidence"], approved["evidence"])
        self.assertEqual(reflection.rules(self.db, "approved"), [])
        self.assertEqual(reflection.reflect(self.db, self.mid)["rules"], [revoked])

    def test_rejection_survives_new_history_and_new_mission_keeps_provenance(self):
        self.fail()
        rid = reflection.reflect(self.db, self.mid)["rules"][0]["id"]
        rejected = reflection.review(self.db, rid, "reject", "scope too broad")
        with self.assertRaises(ValueError):
            reflection.review(self.db, rid, "approve", "obsolete")
        journal.log(self.db, self.item, "checkpoint", "Inspected UTC", "offset +9", "review")
        self.assertEqual(reflection.reflect(self.db, self.mid)["rules"], [rejected])
        other = journal.start(self.db, "Review calendar dates", "Sai", self.item["plan"])
        journal.log(self.db, other, "fail", "Inspect DST", "Wrong date", "Inspect UTC")
        report = reflection.reflect(self.db, other["id"])
        self.assertEqual(report["patterns"][0]["related_events"][0]["mission"], self.mid)
        self.assertEqual(report["rules"][0]["status"], "pending")
        self.assertEqual(reflection.rules(self.db, "rejected"), [rejected])


if __name__ == "__main__":
    unittest.main()
