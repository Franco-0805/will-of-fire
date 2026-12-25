"""Retrieval, fallback and optional local model tests. No model download is triggered."""
from contextlib import redirect_stderr
from io import StringIO
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from scripts import journal, reflection, semantic, strategy


class RetrievalTests(unittest.TestCase):
    def setUp(self):
        self.con = sqlite3.connect(":memory:")
        self.addCleanup(self.con.close)
        self.con.row_factory = sqlite3.Row
        self.con.executescript(journal.SCHEMA)
        journal.remember(self.con, "lesson", "API timeout after three seconds")
        journal.remember(self.con, "decision", "Store Japanese text as UTF-8")

    def test_synonyms_without_model_or_index(self):
        with patch.dict(os.environ, WILL_OF_FIRE_LITE="1"), patch.object(semantic, "encode") as model:
            for query in ("後端沒有回應", "请求超时", "サーバーから応答がない"):
                self.assertEqual(journal.search(self.con, query, mode="keyword"), [])
                for mode in ("concept", "semantic", "hybrid"):
                    hit, = journal.search(self.con, query, mode=mode)
                    self.assertEqual(hit["id"], 1)
                    self.assertIn("timeout", hit["match"]["concepts"])
                    self.assertIsNone(hit["match"]["cosine"])
            self.assertEqual(journal.search(self.con, "後端沒有回應", "decision"), [])
            self.assertEqual(journal.search(self.con, "What is the capital of France?"), [])
            with self.assertRaises(ValueError):
                journal.search(self.con, "timeout", mode="dense")
            with self.assertRaises(ValueError):
                semantic.index(self.con, journal.records(self.con))
            model.assert_not_called()
            self.assertIsNone(semantic._cache(self.con))

    def test_missing_weights_do_not_break_recall(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, WILL_OF_FIRE_LITE="0"), \
                patch.object(semantic.model, "RUNTIME", Path(temp)), \
                patch.object(semantic, "_model_failed", False), \
                patch.object(semantic, "similarities", side_effect=OSError), redirect_stderr(StringIO()) as errors:
            (Path(temp) / "ready").touch()
            with self.assertRaises(ValueError):
                journal.search(self.con, "timeout", mode="dense")
            self.assertEqual(journal.search(self.con, "timeout")[0]["id"], 1)
            self.assertIn("Falling back", errors.getvalue())
            self.assertFalse(semantic.enabled())

    def test_memory_and_approved_rule_do_not_collide(self):
        with patch.dict(os.environ, WILL_OF_FIRE_LITE="1"):
            item = journal.start(self.con, "API timeout", "local", strategy.plan("API timeout"))
            rule, = reflection.reflect(self.con, item["id"], rule="Measure API timeout first")["rules"]
            self.assertEqual(rule["id"], 1)
            self.assertEqual(journal.search(self.con, "API timeout", kind="rule"), [])
            reflection.review(self.con, 1, "approve", "Checked slow and fast responses.")
            notes = journal.context(self.con, item)["memories"]
            self.assertEqual({(r["kind"], r["id"]) for r in notes}, {("rule", 1), ("lesson", 1)})
            reflection.review(self.con, 1, "revoke")
            self.assertEqual(journal.search(self.con, "API timeout", kind="rule"), [])

    @unittest.skipUnless(semantic.enabled(), "Requires the separately installed local model")
    def test_real_model_index_is_incremental_and_queries_are_read_only(self):
        records = journal.records(self.con)
        self.assertEqual(semantic.index(self.con, records)["added"], 2)
        self.assertEqual(semantic.index(self.con, records)["added"], 0)
        prev = self.con.total_changes
        hit = journal.search(self.con, "API timeout after three seconds", mode="dense")[0]
        self.assertGreater(hit["match"]["cosine"], 0.9)
        self.assertEqual(hit["id"], 1)
        journal.search(self.con, "a new query")
        self.assertEqual(self.con.total_changes, prev)
        self.assertEqual(self.con.execute("SELECT count(*) FROM fire_vectors").fetchone()[0], 2)
        journal.remember(self.con, "lesson", "Check disk space.")
        self.assertEqual(semantic.index(self.con, journal.records(self.con))["added"], 1)
        self.con.execute("DELETE FROM memories WHERE id=1")
        semantic.index(self.con, journal.records(self.con))
        self.assertEqual(self.con.execute("SELECT count(*) FROM fire_vectors").fetchone()[0], 2)
