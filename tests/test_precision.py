"""Evidence filtering and scoped feedback against isolated synthetic notes."""
import json
import os
import sqlite3
import unittest
from unittest.mock import patch

from scripts import benchmark, journal, precision_cases, review_eval, semantic


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(journal.SCHEMA)
        env = patch.dict(os.environ, WILL_OF_FIRE_LITE="1")
        env.start()
        self.addCleanup(env.stop)

    def note(self, body):
        journal.remember(self.db, "project", body)

    def search(self, query, **kwargs):
        return journal.search(self.db, query, **kwargs)

    def test_code_constraint_wins_over_semantic_similarity(self):
        self.note("HTTP 403 during upload. Ask the owner for access.")
        self.note("HTTP 413 during upload. Split the file.")
        with patch.object(semantic, "enabled", return_value=True), \
                patch.object(semantic, "similarities", return_value=[0.97, 0.15]):
            result = self.search("How did we fix HTTP 413?", explain=True)
        self.assertEqual([r["id"] for r in result["results"]], [2])
        self.assertEqual(result["results"][0]["match"]["basis"], "error_code")
        self.assertEqual(result["rejected"], {"different_code": 1})
        self.assertFalse(self.search("HTTP 41"))
        self.assertFalse(self.search("Which HTTP 503 remedy worked?"))

    def test_direct_lookup_and_boundaries(self):
        self.note("The capital city appears on page 1.")
        self.assertFalse(self.search("API"))
        self.assertTrue(self.search("API", mode="broad"))
        self.note("API timeout after three seconds")
        self.assertEqual(self.search("ＡＰＩ")[0]["id"], 2)
        self.assertEqual(self.search("伺服器沒有回應")[0]["match"]["basis"], "glossary_lookup")

    def test_single_concept_is_not_an_answer(self):
        self.note("Use a new Docker container image to refresh the runtime.")
        q = "Can we schedule nightly builds for the container image?"
        self.assertTrue(self.search(q, mode="broad"))
        result = self.search(q, explain=True)
        self.assertEqual(result["reason"], "insufficient_evidence")
        self.assertEqual(result["rejected"], {"topic_only": 1})
        self.assertNotIn("refresh", json.dumps(result))

    def test_duration_information_can_cross_languages(self):
        self.note("Meeting rooms are assigned by reception.")
        self.note("沒有報到的會議室預約會保留十五分鐘。")
        with patch.object(semantic, "enabled", return_value=True), \
                patch.object(semantic, "similarities", return_value=[0.95, 0.84]):
            for q in ("How many minutes will we keep a room?", "会议室预订会保留多久？",
                      "會議室會保留幾分鐘？", "会議室の予約は何分後に消える？"):
                result = self.search(q, explain=True)
                self.assertEqual([r["id"] for r in result["results"]], [2], q)
                self.assertEqual(result["rejected"], {"missing_measurement": 1})
        literal = self.search("会议室预订会保留多久？", mode="keyword")
        self.assertEqual(literal[0]["match"]["shared_terms"], ["保留"])

    def test_abstention_and_clause_support_without_native_model(self):
        self.note("An incident was reported. Use the new queue.")
        with patch.object(semantic, "enabled", return_value=True), \
                patch.object(semantic, "similarities", return_value=[0.51]), \
                patch.object(semantic, "_passages", side_effect=[{}, {0: 0.73}]):
            self.assertFalse(self.search("How can we resolve stalled jobs?"))
            hit, = self.search("How can we resolve stalled jobs?")
            self.assertEqual(hit["match"]["basis"], "supporting_passage")
            self.assertEqual(hit["match"]["passage_cosine"], 0.73)

    def test_no_automatic_cross_topic_project_notes(self):
        self.note("Quarterly garden planting schedule")
        mission = journal.start(self.db, "Fix receipt rounding", "local", {"grade": "C"})
        journal.remember(self.db, "user", "Use traditional Chinese")
        context = journal.context(self.db, mission)
        self.assertEqual([m["kind"] for m in context["memories"]], ["user"])
        focused = journal.context(self.db, mission, "planting schedule")
        self.assertEqual(focused["memories"][0]["body"], "Quarterly garden planting schedule")
        self.assertEqual(focused["events"], context["events"])


class ReviewTests(unittest.TestCase):
    def test_precision_fixture_and_hidden_labels(self):
        self.assertEqual(len({n[0] for n in precision_cases.NOTES}), 24)
        cases = precision_cases.CASES
        self.assertEqual(len({case[2] for case in cases}), 48)
        self.assertEqual(sum(case[3] is None for case in cases), 24)
        with patch.dict(os.environ, WILL_OF_FIRE_LITE="1"):
            pack, answers = review_eval.build("precision")
            self.assertEqual(pack, review_eval.build("precision")[0])
        self.assertEqual(len(answers), 48)
        for row in pack["questions"]:
            self.assertEqual(set(row), {"key", "question", "candidates"})
            self.assertLessEqual(len(row["candidates"]), 3)
        blank = {"pack": pack["pack"], "reviews": dict.fromkeys(answers)}
        report = review_eval.score(pack, answers, json.dumps(blank))
        self.assertEqual((report["missed_target"], report["correct_abstention"]), (24, 24))

    def test_review_rejects_stale_unverifiable_or_duplicate_claims(self):
        pack = {"fixture": "example", "backend": "offline", "pack": "tiny",
                "questions": [{"key": "x", "candidates": ["new version", "old version"]}]}
        answers = {"x": "new version"}
        raw = '{"pack":"tiny","reviews":{"x":"new"}}'
        self.assertEqual(review_eval.score(pack, answers, raw)["supported_target"], 1)
        for invalid in (raw.replace("tiny", "other"), raw.replace("new", "invented"),
                        raw.replace("new", "version"), raw.replace('"x":', '"x":null,"x":'),
                        raw.replace('"x":"new"', ''), "not JSON"):
            with self.assertRaises(ValueError):
                review_eval.score(pack, answers, invalid)

    def test_first_result_precision_counts_all_nonempty_returns(self):
        scores = benchmark._metrics([
            dict(rank=1, expected_id=1, predicted_ids=[1]),
            dict(rank=None, expected_id=1, predicted_ids=[]),
            dict(rank=None, expected_id=None, predicted_ids=[1]),
            dict(rank=None, expected_id=None, predicted_ids=[]),
        ])
        self.assertEqual(scores["first_result_precision"], 0.5)
        self.assertEqual(scores["unanswered_positives"], 1)
