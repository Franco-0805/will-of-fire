"""Test the scorer with known rankings, independently of the retrieval engine."""

from collections import Counter
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


spec = importlib.util.spec_from_file_location(
    "benchmark", Path(__file__).resolve().parents[1] / "scripts" / "benchmark.py"
)
benchmark = importlib.util.module_from_spec(spec)
spec.loader.exec_module(benchmark)


class BenchmarkTests(unittest.TestCase):
    def test_workflow_checks_in_both_import_modes(self):
        root = Path(__file__).resolve().parents[1]
        expected = {"failure_recorded", "pending_rule_hidden", "approval_requires_evidence",
                    "cross_mission_recurrence", "approved_rule_found", "revoked_rule_hidden",
                    "next_step_recovered"}
        with tempfile.TemporaryDirectory() as cwd:
            for folder, module in [(root, "scripts.benchmark"), (root / "scripts", "benchmark")]:
                with self.subTest(module=module):
                    code = ("import json, sys; sys.path.insert(0, sys.argv[1]); "
                            f"from {module} import workflow_checks; "
                            "print(json.dumps([workflow_checks(), workflow_checks()]))")
                    output = subprocess.check_output(
                        [sys.executable, "-I", "-B", "-c", code, str(folder)], cwd=cwd, timeout=20
                    )
                    first, second = json.loads(output)
                    self.assertEqual(first, second)
                    self.assertEqual(set(first["checks"]), expected)
                    for name, passed in first["checks"].items():
                        self.assertIs(passed, True, name)
                    self.assertEqual(first["total"], len(expected))
                    self.assertEqual(first["passed"], len(expected))
                    self.assertEqual(list(Path(cwd).iterdir()), [])

    def test_fixture_integrity(self):
        ids = {note[0] for note in benchmark.NOTES}
        cases = benchmark.CASES
        self.assertEqual(len(ids), len(benchmark.NOTES))
        self.assertEqual(len(set(case[2] for case in cases)), len(cases))
        self.assertEqual(Counter(c[0] for c in cases), {
            "literal": 6, "paraphrase": 10, "cross_language": 10, "negative": 6,
        })
        self.assertEqual({c[1] for c in cases}, {"en", "zh-Hant", "ja"})
        for category, _, _, target in cases:
            self.assertEqual(category == "negative", target is None)
            if target is not None:
                self.assertIn(target, ids)

    def test_coding_suite(self):
        from scripts import benchmark as production, coding_cases
        self.assertEqual(len({n[0] for n in coding_cases.NOTES}), 28)
        self.assertEqual(len({c[2] for c in coding_cases.CASES}), 24)
        expected = {c[3] for c in coding_cases.CASES if c[3] is not None}
        self.assertEqual(expected, set(range(1, 17)))
        for lang in ("en", "ja", "zh-Hans", "zh-Hant"):
            self.assertEqual(Counter(c[0] for c in coding_cases.CASES if c[1] == lang),
                             {"literal": 1, "cross_language": 2, "paraphrase": 1, "negative": 2})
        report = production.run(lambda *args, **kwargs: [], suite="coding")
        self.assertEqual(report["counts"], {"memories": 28, "cases": 24,
                                            "positives": 16, "negatives": 8})

    def test_scores_use_one_based_rank_and_separate_denominators(self):
        responses = {}
        ranks = iter([1, 2, 3, 4, 20, 21])
        false_matches = 2
        for category, _, query, target in benchmark.CASES:
            others = [note[0] for note in benchmark.NOTES if note[0] != target]
            if category == "literal":
                responses[query] = others[:next(ranks) - 1] + [target]
            elif category == "negative" and false_matches:
                responses[query] = [others[0]]
                false_matches -= 1

        def controlled(con, query, **options):
            self.assertEqual(options["limit"], 20)
            self.assertFalse(options["history"])
            self.assertIsNone(options["kind"])
            # Deliberately return the rank-21 result to test the scorer's own cutoff.
            return [{"id": n} for n in responses.get(query, [])]

        report = benchmark.run(controlled, modes=("hybrid",))
        self.assertEqual(list(report["modes"]), ["hybrid"])
        scores = report["modes"]["hybrid"]
        self.assertEqual(report["counts"], {"memories": 40, "cases": 32,
                                            "positives": 26, "negatives": 6})
        self.assertAlmostEqual(scores["top1"], 1 / 26)
        self.assertAlmostEqual(scores["recall_at_3"], 3 / 26)
        self.assertAlmostEqual(scores["mrr"], (1 + 1/2 + 1/3 + 1/4 + 1/20) / 26)
        self.assertAlmostEqual(scores["false_match_rate"], 2 / 6)
        self.assertEqual(scores["categories"]["literal"]["recall_at_3"], 0.5)
        self.assertIsNone(scores["categories"]["literal"]["false_match_rate"])
        self.assertIsNone(scores["categories"]["negative"]["mrr"])
        self.assertEqual(scores["categories"]["paraphrase"]["top1"], 0)
        self.assertEqual([p["rank"] for p in scores["predictions"] if p["category"] == "literal"],
                         [1, 2, 3, 4, 20, None])

    def test_deterministic_report_in_fresh_memory_databases(self):
        calls = Counter()

        def empty(con, query, **options):
            mode = options["mode"]
            calls[mode] += 1
            if calls[mode] == 1:
                self.assertEqual(con.execute("PRAGMA database_list").fetchone()["file"], "")
                self.assertEqual(con.execute("SELECT count(*) FROM memories").fetchone()[0], 40)
                # Fails on cross-mode database reuse.
                con.execute("CREATE TEMP TABLE mode_probe (id INTEGER)")
            return []

        first = benchmark.run(empty)
        self.assertEqual(calls, {"keyword": 32, "hybrid": 32, "semantic": 32})
        calls.clear()
        self.assertEqual(first, benchmark.run(empty))
        self.assertEqual(first, json.loads(json.dumps(first, allow_nan=False)))
        for scores in first["modes"].values():
            self.assertEqual(scores["mrr"], 0)
            self.assertEqual(scores["false_match_rate"], 0)
            self.assertEqual(len(scores["predictions"]), 32)


if __name__ == "__main__":
    unittest.main()
