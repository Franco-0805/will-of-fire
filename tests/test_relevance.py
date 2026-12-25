"""Exercise independent evidence and preserve the previous version for comparison."""
from collections import Counter
import os
import sqlite3
import unittest
from unittest.mock import patch

from scripts import benchmark, journal, relevance, semantic


class RelevanceTests(unittest.TestCase):
    def setUp(self):
        self.con = sqlite3.connect(":memory:")
        self.con.row_factory = sqlite3.Row
        self.con.executescript(journal.SCHEMA)
        self.addCleanup(self.con.close)

    def note(self, body):
        return journal.remember(self.con, "lesson", body)

    def lookup(self, query, cosine, **options):
        with patch.object(semantic, "enabled", return_value=True), \
                patch.object(semantic, "similarities", return_value=cosine), \
                patch.object(semantic, "_passages", return_value={}), \
                patch.object(semantic, "_clause_support", return_value={}):
            return journal.search(self.con, query, explain=True, **options)

    def test_opposite_action_overrules_topic_similarity(self):
        self.note("Import employee records with the HR onboarding template.")
        self.note("Choose Export to download employee records as CSV.")
        q = "How do I export employee records?"
        hits = self.lookup(q, [0.90, 0.60])
        self.assertEqual([h["id"] for h in hits["results"]], [2])
        self.assertEqual(hits["results"][0]["match"]["operations"], ["export"])
        self.assertEqual(sum(hits["rejected"].values()), 1)
        self.assertEqual(len(self.lookup(q, [0.9, 0.6], mode="previous")["results"]), 2)
        for query in ("如何导出员工资料？", "如何匯出員工資料？", "社員名簿のエクスポート手順は？"):
            self.assertEqual([r["id"] for r in self.lookup(query, [0.90, 0.48])["results"]], [2])

    def test_specific_detail_needs_support(self):
        self.note("Attach the support ticket to the outgoing message.")
        self.note("Support attachments have a 15 MB limit.")
        response = self.lookup("What is the attachment size limit?", [0.95, 0.75])
        self.assertEqual([h["id"] for h in response["results"]], [2])
        self.assertEqual(response["rejected"], {"missing_detail": 1})
        self.assertFalse(self.lookup("What is the keyboard shortcut?", [0.80, 0.93])["results"])

    def test_identifier_integrity(self):
        self.assertNotIn("synchronize", relevance.actions("sync_contacts.py"))
        self.assertEqual(relevance.identifiers("run task_queue.py with --dry-run."),
                         {"task_queue.py", "--dry-run"})
        self.note("The task queue worker stores settings on disk.")
        self.note("Run task_queue.py from the scripts folder.")
        with patch.dict(os.environ, WILL_OF_FIRE_LITE="1"):
            result = journal.search(self.con, "Where did we keep task_queue.py last time?")
            self.assertEqual(result[0]["id"], 2)
            self.assertEqual(result[0]["match"]["identifiers"], ["task_queue.py"])

    def test_product_terms_directly_connect_languages_in_lite_mode(self):
        self.note("Edit a recurring event from its calendar menu.")
        self.note("Add guests to an individual event.")
        with patch.dict(os.environ, WILL_OF_FIRE_LITE="1"):
            hit, = journal.search(self.con, "修改重复日程")
            self.assertEqual(hit["id"], 1)
            self.assertIn("recurring_event_edits", hit["match"]["product_topics"])

    def test_local_evaluation_of_an_identifier_without_a_model(self):
        self.note("Tenant reports run archive_index.py overnight.")
        with patch.dict(os.environ, WILL_OF_FIRE_LITE="1"):
            result = journal.search(self.con, "archive_index.py")
            self.assertEqual(result[0]["match"]["basis"], "phrase")
            self.assertEqual(journal.search(self.con, "archived_jobs.py"), [])

    def test_outlier_requires_separation_and_a_real_comparison_set(self):
        self.assertIsNone(relevance.outlier([0.44]))
        self.assertIsNone(relevance.outlier([0.44] + [0.1] * 12))
        self.assertIsNone(relevance.outlier([0.44, 0.42, 0.18, 0.17, 0.14, 0.12]))
        self.assertIsNone(relevance.outlier([0.40, 0.20, 0.18, 0.17, 0.14, 0.12]))
        self.assertEqual(relevance.outlier([0.20, 0.44, 0.18, 0.17, 0.14, 0.12]), 1)

    def test_agreement_needs_multiple_supported_clauses(self):
        def check(scores, lead=0.1):
            return relevance.recover([], [], True, 0.47, lead, False, scores, set(), 0.0)

        self.assertEqual(check([0.63, 0.52]), "clause_agreement")
        self.assertIsNone(check([0.86, 0.12]))
        self.assertIsNone(check([0.63, 0.52], lead=-0.03))
        self.assertIsNone(check([]))


class PairedBenchmarks(unittest.TestCase):
    def test_independent_suites(self):
        for name in benchmark.HOLDOUT:
            _, notes, cases = benchmark.fixture(name)
            self.assertEqual(len({n[0] for n in notes}), 24)
            self.assertEqual(len({q for _, _, q, _ in cases}), 36)
            self.assertEqual(Counter(lang for _, lang, _, _ in cases),
                             {"en": 9, "ja": 9, "zh-Hans": 9, "zh-Hant": 9})
            self.assertEqual({t for _, _, _, t in cases if t is not None}, {n[0] for n in notes})
            self.assertEqual(sum(t is None for _, _, _, t in cases), 12)

    def test_all_uses_pooled_counts_and_isolated_databases(self):
        def mock_search(con, query, **options):
            self.assertEqual(con.execute("PRAGMA database_list").fetchone()["file"], "")
            return [{"id": 1}] if options["mode"] == "previous" else []

        report = benchmark.compare(mock_search)
        self.assertEqual(report["original"]["previous"]["cases"], 104)
        self.assertEqual(report["holdout"]["hybrid"]["cases"], 72)
        self.assertEqual(report["all"]["previous"]["false_matches"], 62)
        self.assertEqual(report["all"]["hybrid"]["unanswered_positives"], 114)
        self.assertIsNone(report["all"]["hybrid"]["first_result_precision"])
        self.assertEqual(report["all"]["hybrid"]["correct_first"], 0)
