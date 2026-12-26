"""Preflight checks use only temporary project journals and offline retrieval."""
import os
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts import alerts, evolution, feedback, journal, reflection, semantic


class AlertTests(unittest.TestCase):
    def setUp(self):
        sandbox = tempfile.TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        _, self.db = journal.open_project(sandbox.name, initialize=True)
        self.addCleanup(self.db.close)
        offline = patch.dict(os.environ, WILL_OF_FIRE_LITE="1")
        offline.start()
        self.addCleanup(offline.stop)

    def mission(self, title="Import roster.csv"):
        return journal.start(self.db, title, "test", {"grade": "B", "retry_limit": 5})

    def fail(self, item, attempt="Read entire file", reason="HTTP 413", step="Try batches"):
        command = SimpleNamespace(command="fail", attempt=attempt, reason=reason, next=step)
        journal.change(self.db, command, item)

    def test_no_model_or_schema_changes_for_empty_or_unsubstantiated_notes(self):
        with patch.object(semantic, "rank", side_effect=AssertionError("unexpected ranking")):
            self.assertEqual(alerts.preview(self.db, "roster.csv"), [])
            item = self.mission()
            journal.remember(self.db, "lesson", "Import roster.csv | Failed: X | Evidence: Y", item["id"])
            reflection.reflect(self.db, item["id"], rule="Check roster.csv")
            self.db.execute("PRAGMA query_only=ON")
            self.assertEqual(alerts.preview(self.db, "roster.csv"), [])

    def test_traceable_failure_and_first_later_check_are_read_only(self):
        item = self.mission()
        self.fail(item, "Read | Evidence: x", "HTTP 413 | Failed: y")
        journal.log(self.db, item, "checkpoint", "Examined server", "1 MiB limit", "Retest")
        journal.log(self.db, item, "finish", "Closed", "Tests passed")
        self.db.commit()
        self.db.execute("PRAGMA query_only=ON")
        before = list(self.db.iterdump())
        warning, = alerts.preview(self.db, "roster.csv")
        self.assertEqual(warning, dict(kind="failure", source="memory", id=1, event_id=2,
                                      mission=item["id"], summary="Read | Evidence: x",
                                      evidence="HTTP 413 | Failed: y", next_step="Try batches",
                                      occurrences=1, subsequent_evidence=dict(
                                          id=3, kind="checkpoint", summary="Examined server",
                                          evidence="1 MiB limit")))
        self.assertEqual(list(self.db.iterdump()), before)

    def test_repeated_evidence_only_counts_relevant_visible_failures(self):
        self.fail(self.mission(), reason="Payload too large")
        self.fail(self.mission(), attempt="Upload as JSON", reason="ＰＡＹＬＯＡＤ   too large")
        self.fail(self.mission("Change email signature"), reason="Payload too large")
        warning, = alerts.preview(self.db, "roster.csv")
        self.assertEqual(warning["occurrences"], 2)
        feedback.set_dismissed(self.db, "ROSTER.CSV", "memory", warning["id"])
        other, = alerts.preview(self.db, "roster.csv")
        self.assertEqual(other["occurrences"], 1)
        self.assertNotEqual(other["id"], warning["id"])
        feedback.set_dismissed(self.db, "roster.csv", "event", other["event_id"])
        self.assertFalse(alerts.preview(self.db, "roster.csv"))
        self.assertEqual(alerts.preview(self.db, "Import roster.csv")[0]["occurrences"], 2)

    def test_completion_is_separate_from_proposals_and_only_shown_while_active(self):
        item = self.mission("Import roster.csv | Verify IDs")
        self.fail(item)
        journal.log(self.db, item, "checkpoint", "Reproduced", "http  413", "Inspect headers")
        journal.log(self.db, item, "checkpoint", "Traced payload", "Gateway limit 1 MiB", "Retest")
        command = SimpleNamespace(command="finish", result="Imported", evidence="All 32 IDs present",
                                  lesson="Check gateway limits | Verify every ID")
        journal.change(self.db, command, item)
        query = "roster.csv"
        warning, = alerts.preview(self.db, query)
        self.assertEqual(warning["completion"], dict(id=2, event_id=5, lesson=command.lesson,
                                                    evidence=command.evidence))
        self.assertEqual(warning["subsequent_evidence"]["id"], 4)
        self.assertEqual(warning["next_step"], "Try batches")
        for source, ident in (("memory", 2), ("event", 5)):
            feedback.set_dismissed(self.db, query, source, ident)
            self.assertNotIn("completion", alerts.preview(self.db, query)[0])
            feedback.set_dismissed(self.db, query, source, ident, False)
        journal.remember(self.db, "lesson", "Gateway switched")
        evolution.supersede(self.db, 2, 3, "New policy")
        self.assertNotIn("completion", alerts.preview(self.db, query)[0])

    def test_unrelated_work_and_conflicting_operations_or_error_codes(self):
        self.fail(self.mission(), step="Review invoice template")
        for query in ("Export roster.csv", "Import guests.csv", "Import roster.csv HTTP 403",
                      "Review invoice template", "Calendar widget", "Failed", "Evidence"):
            with self.subTest(query=query):
                self.assertFalse(alerts.preview(self.db, query))
        self.assertEqual(alerts.preview(self.db, "Investigate HTTP 413")[0]["id"], 1)

    def test_generic_task_words_and_partial_identifiers_are_insufficient(self):
        self.fail(self.mission("Fix timezone issue"))
        self.fail(self.mission("Repair task_queue.py in test mode"))
        self.fail(self.mission("Test project release"))
        for query in ("Fix", "project", "test project", "Fix login issue", "Repair task_manager.py in test mode"):
            with self.subTest(query=query):
                self.assertFalse(alerts.preview(self.db, query))
        self.assertTrue(alerts.preview(self.db, "Check task_queue.py"))

    def test_shared_task_phrases_without_a_shared_subject_are_insufficient(self):
        for original, unrelated in (("Add new invoice", "Add new feature"),
                                    ("Add user login", "Add user photos"),
                                    ("更新用户密码", "更新用户头像"),
                                    ("修复用户密码重置功能", "修复用户头像上传功能")):
            with self.subTest(query=unrelated):
                self.fail(self.mission(original))
                self.assertFalse(alerts.preview(self.db, unrelated))
                self.assertTrue(alerts.preview(self.db, original))

    def test_shared_project_prefix_and_weak_vector_are_not_warnings(self):
        self.fail(self.mission("Team Seven: compare retrieval results"))
        self.assertFalse(alerts.preview(self.db, "Team Seven: package a new release"))
        self.assertTrue(alerts.preview(self.db, "Team Seven: compare retrieval results"))
        self.assertTrue(alerts.preview(self.db, "Team Seven: HTTP 413"))
        hit = {"body": "修复用户密码重置功能", "match": {"basis": "vector", "cosine": 0.58}}
        self.assertFalse(alerts._supported("修复用户头像上传功能", hit, set()))

    def test_an_alternative_that_also_failed_is_not_suggested(self):
        item = self.mission()
        with patch.object(journal, "now", return_value=journal.now()):
            self.fail(item)
            self.fail(item, "TRY   batches", "HTTP 429", "Inspect rate limits")
        query = "roster.csv"
        self.assertEqual(len(alerts.preview(self.db, query)), 2)
        for source, ident in (("memory", 2), ("event", 3)):
            feedback.set_dismissed(self.db, query, source, ident)
            warning, = alerts.preview(self.db, query)
            self.assertTrue(warning["next_step_failed"])
            self.assertEqual(warning["next_step"], "")
            self.assertNotIn("batches", str(warning))
            self.assertNotIn("HTTP 429", str(warning))
            feedback.set_dismissed(self.db, query, source, ident, False)
        journal.remember(self.db, "lesson", "New policy")
        evolution.supersede(self.db, 2, 3, "New policy")
        warning, = alerts.preview(self.db, query)
        self.assertTrue(warning["next_step_failed"])
        self.assertEqual(warning["next_step"], "")
        self.assertNotIn("HTTP 429", str(warning))

    def test_only_approved_applicable_rules_with_review_evidence(self):
        item = self.mission()
        rule = "Check changes to recurring events"
        reflection.reflect(self.db, item["id"], rule=rule)
        query = "修改重复日程"
        self.assertFalse(alerts.preview(self.db, query))
        reflection.review(self.db, 1, "approve", "Passed weekly and monthly cases")
        warning, = alerts.preview(self.db, query)
        self.assertEqual(warning, dict(kind="rule", source="rule", id=1, mission=item["id"],
                                      summary=rule, evidence="Passed weekly and monthly cases",
                                      next_step="", occurrences=1))
        feedback.set_dismissed(self.db, query, "rule", 1)
        self.assertFalse(alerts.preview(self.db, query))
        self.assertTrue(alerts.preview(self.db, rule))
        reflection.review(self.db, 1, "revoke")
        self.assertFalse(alerts.preview(self.db, rule))

    def test_retired_failure_cannot_return_via_derived_rule_or_index(self):
        item = self.mission()
        self.fail(item)
        reflection.reflect(self.db, item["id"])
        reflection.review(self.db, 1, "approve", "Replayed the original request")
        reflection.reflect(self.db, item["id"], rule="Inspect unrelated records")
        reflection.review(self.db, 2, "approve", "Separate check")
        self.assertEqual([r["body"] for r in alerts.index_records(self.db)],
                         ["Import roster.csv | Read entire file | HTTP 413"])
        journal.remember(self.db, "lesson", "New service")
        evolution.supersede(self.db, 1, 2, "Old procedure retired")
        self.assertFalse(alerts.index_records(self.db))
        self.assertFalse(alerts.preview(self.db, "HTTP 413"))
        self.assertFalse(journal.search(self.db, "HTTP 413", history=True, mode="keyword"))
        self.assertEqual([r["id"] for r in journal.records(self.db, "rule")], [2])
        self.assertNotIn("HTTP 413", str(journal.context(self.db, item)["memories"]))
        self.assertEqual(len(reflection.rules(self.db, "approved")), 2)
        evolution.reinstate(self.db, 1, "Service restored")
        self.assertEqual(len(journal.records(self.db, "rule")), 2)
        self.fail(item, "Try batches", "HTTP 429", "Inspect gateway")
        self.assertEqual([r["id"] for r in journal.records(self.db, "rule")], [2])

    def test_retired_lessons_and_hidden_checks_do_not_resurface(self):
        item = self.mission()
        self.fail(item)
        journal.log(self.db, item, "checkpoint", "More work", "New evidence", "Repeat")
        query = "roster.csv"
        feedback.set_dismissed(self.db, query, "event", 3)
        self.assertNotIn("subsequent_evidence", alerts.preview(self.db, query)[0])
        journal.remember(self.db, "lesson", "Changed server")
        copied = self.db.execute("SELECT body FROM memories WHERE id=1").fetchone()[0]
        journal.remember(self.db, "lesson", copied, item["id"])
        evolution.supersede(self.db, 1, 2, "New instructions")
        self.assertFalse(alerts.preview(self.db, query))
        evolution.reinstate(self.db, 1, "Reverted")
        self.assertTrue(alerts.preview(self.db, query))
        evolution.annotate(self.db, 1, valid_until="2000-01-01")
        self.assertFalse(alerts.preview(self.db, query))

    def test_bound_after_grouping_and_truncate_only_for_display(self):
        for n in range(4):
            self.fail(self.mission(), reason="x" * 500 + str(n))
        self.fail(self.mission(), reason="x" * 500 + "3")
        warnings = alerts.preview(self.db, "roster.csv")
        self.assertEqual(len(warnings), 3)
        self.assertEqual(warnings[0]["occurrences"], 2)
        self.assertLessEqual(len(warnings[0]["evidence"]), 240)
        self.assertTrue(warnings[0]["evidence"].endswith("…"))
        self.assertEqual(len(alerts.preview(self.db, "roster.csv", limit=1)), 1)
        self.assertFalse(alerts.preview(self.db, "roster.csv", limit=0))
        with self.assertRaises(ValueError):
            alerts.preview(self.db, "roster.csv", limit=-1)
