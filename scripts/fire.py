#!/usr/bin/env python3
"""Will of Fire — per-project memory for agents and humans (Python 3.9+)."""
import argparse
from contextlib import closing
import json
import os
import sqlite3
import sys
from pathlib import Path

sys.dont_write_bytecode = True
import feedback
import journal
import reflection
import semantic
from report import render
from strategy import plan


def text(value):
    value = value.strip()
    if not value or len(value) > 4000 or any(ord(c) < 32 and c not in "\n\t" for c in value):
        raise argparse.ArgumentTypeError("Use 1–4000 characters without control codes.")
    return value


def options():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("--project", type=Path, default=Path.cwd(), help="project root (default: current folder)")
    p.add_argument("--json", action="store_true", help="structured output, full mission history for resume")
    sub = p.add_subparsers(dest="command", required=True)

    def command(name, description, *positional, required=()):
        c = sub.add_parser(name, help=description, description=description, allow_abbrev=False)
        for arg in positional:
            c.add_argument(arg, type=text)
        for arg in required:
            c.add_argument("--" + arg, type=text, required=True)
        return c

    command("init", "Create private local memory in .will-of-fire/")
    for name in ("plan", "start"):
        c = command(name, "Preview strategy without writing" if name == "plan" else "Create a mission", "title")
        c.add_argument("--grade", default="auto", help="auto (default), D, C, B, A or S")
        c.add_argument("--retries", type=int, choices=range(1, 11), help="failure limit per round")
        if name == "start":
            c.add_argument("--owner", type=text, default="local")
    command("list", "List missions, most recently updated first").add_argument(
        "--status", choices=("active", "blocked", "completed"))
    command("checkpoint", "Save verified progress", "id", required=("done", "evidence", "next"))
    command("fail", "Record a failed approach, evidence and alternative", "id",
            required=("attempt", "reason", "next"))
    command("reopen", "Start a fresh round on a blocked mission", "id", required=("next",))
    command("resume", "Show a concise report or full JSON history", "id").add_argument(
        "--focus", type=text, help="find related notes for this query instead of the mission title")
    command("handoff", "Refresh the Markdown snapshot for another agent", "id")
    command("finish", "Close a mission with verification and a reusable lesson", "id",
            required=("result", "evidence", "lesson"))
    command("assign", "Reserve a role in the local ledger", "id", "role", required=("to", "task"))
    command("result", "Record a result for a reserved role", "id", "role", required=("by", "done", "evidence"))
    command("cancel", "Release an unfinished role with a reason", "id", "role", required=("reason",))
    c = command("remember", "Save a short, non-sensitive note")
    c.add_argument("kind", choices=journal.KINDS)
    c.add_argument("body", type=text)
    c.add_argument("--mission", type=text, help="associate with one open mission")
    c = command("search", "Search notes, evidence and mission history", "query")
    c.add_argument("--kind", choices=journal.KINDS + ("rule",), help="filter notes or approved rules")
    c.add_argument("--mode", choices=semantic.MODES, default="hybrid")
    c.add_argument("--explain", action="store_true", help="include evidence and filtering counts")
    for name, description in (("dismiss", "Hide a result for this query only"),
                              ("restore", "Undo a dismissal for this query")):
        c = command(name, description, "query")
        c.add_argument("source", choices=("memory", "event", "rule"))
        c.add_argument("record_id", type=int)
    command("index", "Cache local embeddings of stored records for faster searches")
    c = command("reflect", "Review recorded evidence and propose checks", "id")
    c.add_argument("--correction", type=text)
    c.add_argument("--rule", type=text)
    command("rules", "Inspect proposed checks and review decisions").add_argument(
        "--status", choices=reflection.STATUSES)
    c = command("review", "Record a human decision on a proposed rule")
    c.add_argument("rule_id", type=int)
    c.add_argument("action", choices=("approve", "reject", "revoke"))
    c.add_argument("--evidence", type=text, help="verification required for approval")
    import benchmark
    c = command("benchmark", "Compare retrieval on synthetic records without opening a project")
    c.add_argument("--suite", choices=benchmark.SUITES + ("all",), default="general")
    review = c.add_mutually_exclusive_group()
    review.add_argument("--review-pack", action="store_true", help="export unlabeled synthetic candidates")
    review.add_argument("--score-review", action="store_true", help="score a review JSON object from stdin")
    command("stats", "Summarize missions, failures and reusable knowledge")
    return p.parse_args()


def execute(a, root, con):
    cmd = a.command
    if cmd == "init":
        return {"project_memory": str(root), "schema": journal.VERSION}
    if cmd == "start":
        item = journal.start(con, a.title, a.owner, a.plan)
        item["suggested_memories"] = journal.search(con, a.title, limit=3)
        return item
    if cmd == "list":
        return journal.rows(con, "SELECT id,title,grade,status,owner,failures,updated FROM missions "
                            "WHERE (? IS NULL OR status=?) ORDER BY updated DESC", (a.status, a.status))
    if cmd == "search":
        return journal.search(con, a.query, a.kind, history=True, mode=a.mode, explain=a.explain)
    if cmd in ("dismiss", "restore"):
        return feedback.set_dismissed(con, a.query, a.source, a.record_id, cmd == "dismiss")
    if cmd == "index":
        return semantic.index(con, journal.records(con, history=True))
    if cmd == "reflect":
        return reflection.reflect(con, a.id, correction=a.correction, rule=a.rule)
    if cmd == "rules":
        return reflection.rules(con, a.status)
    if cmd == "review":
        return reflection.review(con, a.rule_id, a.action, a.evidence or "")
    if cmd == "remember":
        if a.mission and journal.mission(con, a.mission)["status"] == "completed":
            raise ValueError("Mission is complete. Save a project note instead.")
        return journal.remember(con, a.kind, a.body, a.mission)
    if cmd == "stats":
        return {
            "missions": dict(con.execute("SELECT status,count(*) FROM missions GROUP BY status")),
            "backend": semantic.backend(),
            "rules": dict(con.execute("SELECT status,count(*) FROM reflection_rules GROUP BY status"))
            if journal.has_rules(con) else {},
            "by_grade": dict(con.execute("SELECT grade,count(*) FROM missions GROUP BY grade")),
            "memory": dict(con.execute("SELECT kind,count(*) FROM memories GROUP BY kind")),
            "events": dict(con.execute("SELECT kind,count(*) FROM events GROUP BY kind")),
            "pending_roles": con.execute("SELECT count(*) FROM assignments").fetchone()[0],
            "completed_after_failure": con.execute(
                "SELECT count(*) FROM missions WHERE status='completed' AND id IN "
                "(SELECT mission FROM events WHERE kind='fail')").fetchone()[0],
        }
    item = journal.mission(con, a.id)
    if cmd in {"resume", "handoff"}:
        data = journal.context(con, item, a.focus if cmd == "resume" else None)
        if cmd == "resume" and a.json:
            return data
        report = render(**data)
        if cmd == "resume":
            return report
        return {"path": str(journal.handoff(root, a.id, report)), "updated": item["updated"]}
    changed = journal.change(con, a, item)
    if cmd in ("fail", "finish"):
        report = reflection.reflect(con, a.id)
        changed["reflection_id"] = report["id"]
        changed["pending_rule_ids"] = [r["id"] for r in report["rules"] if r["status"] == "pending"]
    return changed


def run(a):
    if a.command == "benchmark":
        import benchmark
        if a.suite == "all":
            if a.review_pack or a.score_review:
                raise ValueError("Select one benchmark suite for blind review.")
            backend = semantic.backend()
            report = benchmark.compare(journal.search)
            if backend != semantic.backend():
                raise ValueError("Model changed during comparison. Rerun with a working model or WILL_OF_FIRE_LITE=1.")
            report["backend"] = backend
            return report if a.json else benchmark.format_comparison(report)
        if a.review_pack or a.score_review:
            import review_eval
            pack, targets = review_eval.build(a.suite)
            if a.review_pack:
                return pack
            return review_eval.score(pack, targets, sys.stdin.read(1_000_000))
        report = benchmark.run(journal.search, modes=("keyword", "concept", "semantic", "broad", "previous", "hybrid"), suite=a.suite)
        report["backend"] = semantic.backend()
        report["workflow"] = benchmark.workflow_checks()
        if not a.json:
            for metrics in report["modes"].values():
                del metrics["predictions"], metrics["categories"]
        return report
    if a.command in ("plan", "start"):
        a.plan = plan(a.title, a.grade)
        if a.retries:
            a.plan["retry_limit"] = a.retries
        if a.command == "plan":
            return a.plan
    root, con = journal.open_project(a.project, a.command == "init")
    with closing(con), con:
        # Lock before reading state so two agents cannot claim the same role.
        con.execute("BEGIN" if a.command in ("resume", "search", "list", "stats", "rules") else "BEGIN IMMEDIATE")
        return execute(a, root, con)


def main():
    os.umask(0o077)
    a = options()
    try:
        value = run(a)
    except (ValueError, OSError, sqlite3.Error) as exc:
        message = str(exc)
        print(json.dumps({"error": message}) if a.json else "Error: " + message, file=sys.stderr)
        return 1
    if isinstance(value, str):
        print(value, end="")
    else:
        print(json.dumps(value, ensure_ascii=False, indent=None if a.json else 2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
