"""Exercise memory review against disposable version-one journals."""
import sqlite3
import unittest
from unittest.mock import patch

from scripts import evolution, journal


class EvolutionTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript(journal.SCHEMA)
        self.db.execute("BEGIN IMMEDIATE")

    def note(self, body, kind="decision", mission=None, **metadata):
        ident = journal.remember(self.db, kind, body, mission)["id"]
        evolution.annotate(self.db, ident, **metadata)
        return ident

    def test_v1_reads_do_not_migrate_or_rewrite_the_database(self):
        before = self.db.execute("PRAGMA schema_version").fetchone()[0]
        self.note("build.target=arm64")
        self.note("build.target=x86_64")
        self.db.execute("PRAGMA query_only=ON")
        report = evolution.audit(self.db)
        self.assertEqual(report["conflicts"][0]["ids"], [1, 2])
        self.assertEqual(report["conflicts"], evolution.conflicts(self.db))
        self.assertEqual(report["history"] + report["expired"] + report["superseded"], [])
        self.assertEqual(evolution.inactive_ids(self.db), set())
        self.assertEqual(self.db.execute("PRAGMA schema_version").fetchone()[0], before)

    def test_whole_assignments_across_missions_ignore_prose_and_non_decisions(self):
        first = journal.start(self.db, "First", "local", {"grade": "B"})["id"]
        second = journal.start(self.db, "Second", "local", {"grade": "B"})["id"]
        self.note("資料庫＝SQLite", mission=first)
        self.note("資料庫 = sqlite")
        self.note("資料庫=Test", kind="lesson")
        self.note("資料庫=演示 用於測試")
        self.note("資料庫=\n模擬")
        self.note("資料庫==範例")
        self.note("注意 資料庫=其他")
        self.note("資料庫=模擬", topic="local demo")
        self.assertEqual(evolution.conflicts(self.db), [])
        replacement = self.note("資料庫=Postgres", mission=second)
        self.assertEqual(evolution.conflicts(self.db, exclude=[replacement]), [])
        self.note("タイムゾーン=UTC")
        self.note("タイムゾーン=Asia/Tokyo")
        groups = evolution.conflicts(self.db)
        self.assertEqual([g["topic"] for g in groups], ["資料庫", "タイムゾーン"])
        self.assertEqual(groups[0]["reason"], "different_values")
        self.assertEqual(groups[0]["ids"], [1, 2, replacement])
        self.assertEqual([m["mission"] for m in groups[0]["memories"]], [first, None, second])
        self.assertEqual(evolution.inactive_ids(self.db), set())

    def test_explicit_topics_are_normalized_and_grouped_once(self):
        self.note("Use UTC", topic="  Ｃlock    Mode ")
        self.note("use  utc", topic="clock mode")
        project_note = self.note("UTCを使用", kind="project")
        with self.assertRaisesRegex(ValueError, "decision"):
            evolution.annotate(self.db, project_note, topic="clock mode")
        self.note("Use local time", topic="other mode")
        self.assertEqual(evolution.conflicts(self.db), [])
        ids = [self.note(f"オフセット {n}", topic="CLOCK MODE") for n in range(100)]
        groups = evolution.audit(self.db)["conflicts"]
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0]["ids"], [1, 2] + ids)
        self.assertEqual(groups[0]["reason"], "same_topic")

    def test_only_exact_inverse_choices_trigger_untagged_prose_warnings(self):
        self.note("Use pnpm.")
        self.note("使用 ＰＮＰＭ。")
        self.note("pnpm を使う")
        self.note("Use npm")
        self.note("Do not use pnpm in CI")
        self.note("If using Windows, do not use pnpm.")
        self.note("Example: do not use pnpm")
        self.note("Do not use\npnpm")
        self.note("不要使用 pnpm，除非有必要。")
        self.note("CI で pnpm を使わない")
        self.note("Do not use pnpm", kind="lesson")
        self.note("Do not use pnpm", topic="legacy")
        self.assertEqual(evolution.conflicts(self.db), [])
        for text in ("Do not use pnpm", "不要使用 pnpm", "pnpm を使わない。"):
            with self.subTest(text=text):
                ident = self.note(text)
                groups = evolution.conflicts(self.db)
                self.assertEqual(len(groups), 1)
                self.assertEqual(groups[0]["topic"], "pnpm")
                self.assertEqual(groups[0]["reason"], "opposite_instructions")
                self.assertEqual(groups[0]["ids"], [1, 2, 3, ident])
                evolution.supersede(self.db, ident, 1, "confirmed")
        self.assertEqual(evolution.conflicts(self.db), [])
        self.note("使用快取")
        self.note("禁止使用快取")
        self.note("キャッシュを使用する")
        self.note("キャッシュを使用しない")
        self.assertEqual([group["topic"] for group in evolution.conflicts(self.db)], ["快取", "キャッシュ"])

    def test_expiry_includes_the_last_utc_day_and_survives_reinstatement(self):
        old = self.note("mode=trial", valid_until="2028-02-29")
        new = self.note("mode=live")
        with patch.object(journal, "now", return_value="2028-02-29T23:59:59+00:00"):
            self.assertEqual(evolution.inactive_ids(self.db), set())
            self.assertEqual(len(evolution.conflicts(self.db)), 1)
        with patch.object(journal, "now", return_value="2028-03-01T00:00:00+00:00"):
            self.assertEqual(evolution.conflicts(self.db), [])
            with self.assertRaisesRegex(ValueError, "active"):
                evolution.supersede(self.db, new, old, "expired")
            evolution.supersede(self.db, old, new, "verified replacement")
            evolution.reinstate(self.db, old, "reviewed")
            self.assertEqual(evolution.inactive_ids(self.db), {old})
            self.assertEqual(evolution.audit(self.db)["expired"][0]["valid_until"], "2028-02-29")

    def test_only_the_last_review_per_original_controls_visibility(self):
        a, b, c = [self.note("region=" + region) for region in ("JP", "TW", "CA")]
        original = journal.rows(self.db, "SELECT * FROM memories ORDER BY id")
        first = evolution.supersede(self.db, a, b, "migration 12")
        second = evolution.supersede(self.db, b, c, "migration 13")
        self.assertEqual(evolution.inactive_ids(self.db), {a, b})
        self.assertEqual(evolution.conflicts(self.db), [])
        for old, new in ((c, a), (a, c), (c, c), (c, b)):
            with self.subTest(pair=(old, new)), self.assertRaises(ValueError):
                evolution.supersede(self.db, old, new, "invalid change")
        undo = evolution.reinstate(self.db, b, "migration 13 reverted")
        self.assertEqual(undo["new_id"], c)
        with self.assertRaises(ValueError):
            evolution.reinstate(self.db, b, "duplicate")
        self.assertEqual(evolution.conflicts(self.db)[0]["ids"], [b, c])
        final = evolution.supersede(self.db, c, b, "confirmed TW")
        self.db.execute("PRAGMA query_only=ON")
        report = evolution.audit(self.db)
        self.assertEqual(report["history"], [first, second, undo, final])
        self.assertEqual([(r["id"], r["new_id"]) for r in report["superseded"]], [(a, b), (c, b)])
        self.assertEqual(journal.rows(self.db, "SELECT * FROM memories ORDER BY id"), original)
        self.assertEqual(evolution.inactive_ids(self.db), {a, c})

    def test_validation_and_rollback_leave_no_partial_metadata_or_history(self):
        a, b = self.note("One"), self.note("Two")
        before = self.db.execute("PRAGMA schema_version").fetchone()[0]
        for invalid in (True, 0, -1, "1", 999, 2**63):
            with self.subTest(ident=invalid), self.assertRaises(ValueError):
                evolution.supersede(self.db, a, invalid, "test")
        for invalid in ("2029-02-29", "2028-1-01", "20280401", "2028-W01-1", 20280401, ""):
            with self.subTest(date=invalid), self.assertRaises(ValueError):
                evolution.annotate(self.db, a, valid_until=invalid)
        with self.assertRaises(ValueError):
            evolution.annotate(self.db, a, topic="   ")
        for evidence in (None, "", "  ", "x" * 4001):
            with self.subTest(evidence=evidence), self.assertRaises(ValueError):
                evolution.supersede(self.db, a, b, evidence)
        self.assertEqual(self.db.execute("PRAGMA schema_version").fetchone()[0], before)
        self.assertEqual(evolution.annotate(self.db, a, topic=" QA "), {"topic": "QA"})
        with self.assertRaises(ValueError):
            evolution.annotate(self.db, a, topic="new")
        evolution.supersede(self.db, a, b, "check passed")
        with self.assertRaises(ValueError):
            evolution.reinstate(self.db, a, "  ")
        self.assertEqual(evolution.inactive_ids(self.db), {a})
        self.db.rollback()
        self.assertEqual(self.db.execute("PRAGMA schema_version").fetchone()[0], before)
        self.assertEqual(evolution.inactive_ids(self.db), set())
