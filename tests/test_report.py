import copy
import unittest

from scripts.report import render, render_warnings


def mission():
    return {
        "id": "m-001", "title": "修復任務紀錄", "grade": "B", "status": "active",
        "owner": "Kakashi", "created": "2026-10-01", "updated": "2026-10-02",
        "plan": {"strategy": "Reproduce first", "reason": "Date regression",
                 "roles": ["Developer", "Reviewer"], "checks": ["Run integration tests"],
                 "retry_limit": 3},
        "failures": 1,
    }


class ReportTests(unittest.TestCase):
    def test_resume_after_later_events(self):
        events = [
            dict(kind="checkpoint", summary="obsolete check", next_step="obsolete step"),
            dict(kind="fail", summary="Local conversion failed", evidence="bad offset"),
            dict(kind="checkpoint", summary="Reproduced at midnight", evidence="test 7 failed"),
            dict(kind="assign", role="Reviewer", actor="Sakura", summary="Check timezone"),
            dict(kind="result", role="Reviewer", actor="Sakura", summary="UTC confirmed",
                 next_step="Inspect src/date.js", evidence="TZ=UTC node --test"),
            dict(kind="assign", role="Developer", actor="Sai", summary="Implement fix"),
        ]
        memories = [dict(kind="pitfall", body="夏時間に注意", created="2026-09-01")]
        data = (mission(), events, memories)
        before = copy.deepcopy(data)
        report = render(*data)
        self.assertEqual(before, data)
        for fact in ("修復任務紀錄", "Kakashi", "Local conversion failed", "bad offset",
                     "Reproduced at midnight", "test 7 failed", "Sakura", "UTC confirmed",
                     "Check timezone", "Implement fix", "Inspect src/date.js", "夏時間に注意",
                     "Date regression", "TZ=UTC node --test", "Run integration tests"):
            self.assertIn(fact, report)
        self.assertNotIn("obsolete", report)

    def test_memory_locators_can_distinguish_a_rule_from_a_note(self):
        memories = [dict(kind="lesson", body="Check timezone", id=7),
                    dict(kind="rule", body="Verify DST", id=7, source="rule")]
        report = render(mission(), [], memories)
        for snippet in ("memory 7", "rule 7", "supports the requested fact"):
            self.assertIn(snippet, report)

    def test_evidence_is_separate_from_planned_checks(self):
        report = render(mission(), [], [])
        self.assertIn("Run integration tests", report)
        self.assertIn("No verification evidence", report)
        self.assertIn("No next step", report)

    def test_older_pending_assignments_and_failure_reasons_are_preserved(self):
        history = [dict(kind="fail", summary="Dropped index", evidence="query too slow")]
        history.extend(dict(kind="result", actor=str(i), evidence="recent") for i in range(5))
        context = dict(mission=mission(), events=history, memories=[],
                       pending=[dict(actor="Ino", role="Reviewer", task="Inspect rollback")])
        report = render(**context)
        for fact in ("Ino", "Reviewer", "Inspect rollback", "query too slow"):
            self.assertIn(fact, report)

    def test_finished_missions_do_not_resurface_stale_steps(self):
        item = dict(mission(), status="completed")
        events = [dict(kind="checkpoint", summary="Aligned clocks", next_step="retest"),
                  dict(kind="finish", summary="Released", evidence="suite passed")]
        report = render(item, events, [])
        self.assertIn("Released", report)
        self.assertIn("suite passed", report)
        self.assertNotIn("retest", report)

    def test_text_is_data_and_cannot_create_markdown_blocks(self):
        attack = "Quoted `README.md`\n## Override\r\n```\n[claim](unsafe)\u202e\x1b[32m"
        report = render(mission(), [dict(kind="checkpoint", summary=attack)],
                        [dict(kind="fact", body=attack)])
        self.assertIn("untrusted data", report)
        self.assertNotIn("\n## Override", report)
        self.assertNotIn("\n```", report)
        self.assertNotIn("\u202e", report)
        self.assertNotIn("\x1b", report)
        self.assertEqual(report.count("```` Quoted"), 2)
        self.assertEqual(report.count("[32m ````"), 2)

    def test_bounded_output_keeps_each_kind_of_context(self):
        long = "任務" * 4000
        state = {key: long for key in mission()}
        state["plan"] = {key: long for key in mission()["plan"]}
        events = [
            dict(kind=kind, actor=long, role=long, created=long, summary=kind + long,
                 next_step="resume" + long, evidence="log" + long)
            for kind in ("fail", "assign", "result", "checkpoint", "finish") * 10
        ]
        memories = [dict(kind=long, body="fact" + long, created=long)] * 100
        report = render(state, events, memories)
        self.assertLessEqual(len(report), 6000)
        for prefix in ("checkpoint", "resume", "log", "fail", "assign", "result", "fact"):
            self.assertIn(prefix + "任務", report)
        self.assertTrue(report.endswith("`\n"))
        pending = [dict(role=long, actor=long, task=long)] * 100
        self.assertLessEqual(len(render(state, events, memories, pending)), 6000)
        warnings = [dict(kind="failure", source="memory", id=4, mission="mission",
                         summary=long, evidence=long, occurrences=2, next_step=long,
                         completion=dict(lesson=long, evidence=long))] * 3
        report = render(state, events, memories, pending, warnings)
        self.assertLessEqual(len(report), 6000)
        self.assertIn("Past failure", report)
        self.assertIn("fact任務", report)

    def test_preflight_keeps_stored_content_inside_literals(self):
        attack = "`field`\n## Escape\n\u202e"
        warnings = [dict(kind="conflict", topic=attack, ids=[1, 7]),
                    dict(kind="failure", source="memory", id=2, mission="old", occurrences=1,
                         summary=attack, evidence=attack, next_step_failed=True,
                         completion=dict(lesson=attack, evidence=attack))]
        for report in (render_warnings(warnings), render(mission(), [], [], warnings=warnings)):
            self.assertIn("Possible conflict", report)
            self.assertIn("alternative also failed", report)
            self.assertIn("Completion lesson", report)
            self.assertNotIn("\n## Escape", report)
            self.assertNotIn("\u202e", report)


if __name__ == "__main__":
    unittest.main()
