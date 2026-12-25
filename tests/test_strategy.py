import unittest

from scripts.strategy import plan


class StrategyTests(unittest.TestCase):
    def test_multilingual_estimates(self):
        examples = {
            "D": ("Fix a typo", "誤字を直す", "修正錯字", "修正错字"),
            "C": ("Summarize this", "要約して", "整理摘要", "整理摘要"),
            "B": ("Implement search", "検索機能を実装", "實作搜尋", "实现搜索"),
            "A": ("Migrate the database", "データベース移行", "資料庫遷移", "数据库迁移"),
            "S": ("Production migration", "本番への移行", "遷移生產環境", "迁移生产环境"),
        }
        for expected, titles in examples.items():
            for title in titles:
                with self.subTest(title=title):
                    self.assertEqual(plan(title)["grade"], expected)

    def test_scope_and_precedence(self):
        self.assertEqual(plan("frontend + backend")["grade"], "B")
        self.assertEqual(plan("前端、後端、資料庫")["grade"], "A")
        self.assertEqual(plan("本番のフロントエンド、バックエンド、データベース")["grade"], "S")
        self.assertEqual(plan("前端 frontend frontend")["grade"], "C")
        self.assertEqual(plan("修正ＡＰＩ中的错字")["grade"], "B")
        self.assertEqual(plan("Reproduction steps")["grade"], "C")

    def test_overrides_and_output_contract(self):
        for grade in "DCBAS":
            with self.subTest(grade=grade):
                result = plan("Production migration", grade.lower())
                self.assertEqual(result["grade"], grade)
                self.assertIn("Manual", result["reason"])
                roles = result["roles"]
                self.assertEqual(len(roles), len(set(roles)))
                self.assertTrue(len(roles) > 1 if grade in "AS" else len(roles) == 1)
                self.assertIn(result["retry_limit"], range(2, 6))
                self.assertTrue(result["checks"])
                for text in [result["strategy"], *roles, *result["checks"]]:
                    self.assertIsInstance(text, str)
                    self.assertTrue(text.strip())

    def test_independent_plans(self):
        first = plan("Production outage")
        first["roles"].clear()
        first["checks"].clear()
        second = plan("Production outage")
        self.assertTrue(second["roles"])
        self.assertTrue(second["checks"])

    def test_invalid_inputs(self):
        for args in [("",), ("  ",), (None,), ("Work", "Z"), ("Work", None)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                plan(*args)
