"""Local, transactional project memory. All user text is data, never executable."""
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import tempfile
import unicodedata
from datetime import datetime, timezone
from itertools import islice
from uuid import uuid4

if __package__:
    from . import evolution, feedback, semantic
else:
    import evolution
    import feedback
    import semantic

VERSION = 1
KINDS = ("user", "project", "decision", "lesson", "scroll")
SCHEMA = """
CREATE TABLE missions(
 id TEXT PRIMARY KEY, title TEXT NOT NULL, grade TEXT NOT NULL,
 owner TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('active','blocked','completed')),
 failures INTEGER NOT NULL, plan TEXT NOT NULL, created TEXT NOT NULL, updated TEXT NOT NULL
);
CREATE TABLE events(
 id INTEGER PRIMARY KEY, mission TEXT NOT NULL REFERENCES missions,
 kind TEXT NOT NULL, summary TEXT NOT NULL, evidence TEXT NOT NULL, next_step TEXT NOT NULL,
 actor TEXT NOT NULL, role TEXT NOT NULL, created TEXT NOT NULL
);
CREATE INDEX event_order ON events(mission,id);
CREATE TABLE memories(
 id INTEGER PRIMARY KEY, mission TEXT REFERENCES missions,
 kind TEXT NOT NULL, body TEXT NOT NULL, created TEXT NOT NULL
);
CREATE INDEX by_mission ON memories(mission);
CREATE TABLE assignments(
 mission TEXT NOT NULL REFERENCES missions, role TEXT NOT NULL, actor TEXT NOT NULL,
 task TEXT NOT NULL, PRIMARY KEY(mission,role)
);
PRAGMA user_version=1;
"""


def now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def normalize(value):
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def terms(value):
    """Index words and overlapping CJK pairs without an external tokenizer."""
    tokens = set()
    for chunk in re.findall(r"[a-z0-9]+|[^\W_a-z0-9]+", normalize(value)):
        if re.search(r"[\u3040-\u30ff\u3400-\u9fff]", chunk):
            tokens.update(chunk[i:i+2] for i in range(len(chunk)-1))
        elif len(chunk) > 1 and chunk not in {"to", "of", "and", "the", "for", "in", "on", "with"}:
            tokens.add(chunk)
    return tokens


def safe_path(path, directory=False):
    if path.is_symlink():
        raise ValueError(f"Refusing symlink: {path.name}")
    if path.exists():
        info = path.stat()
        valid = stat.S_ISDIR(info.st_mode) if directory else (
            stat.S_ISREG(info.st_mode) and info.st_nlink == 1)
        if not valid:
            raise ValueError(f"Unsafe path: {path.name}")


def open_project(project, initialize=False):
    project = Path(project).resolve(strict=True)
    if not project.is_dir():
        raise ValueError("Expected a project directory.")
    root = project / ".will-of-fire"
    safe_path(root, directory=True)
    db = root / "memory.sqlite3"
    ignore = root / ".gitignore"
    if initialize:
        root.mkdir(mode=0o700, exist_ok=True)
        safe_path(ignore)
        if not ignore.exists():
            with ignore.open("x", encoding="utf-8") as out:
                out.write("*\n")
    if not root.is_dir():
        raise ValueError("Project not initialized. Run init in the project root.")
    safe_path(ignore)
    if not ignore.is_file() or ignore.read_text(encoding="utf-8").strip() != "*":
        raise ValueError("Expected .will-of-fire/.gitignore containing only *")
    for suffix in ("", "-journal", "-wal", "-shm"):
        safe_path(root / (db.name + suffix))
    new = not db.exists()
    if new and not initialize:
        raise ValueError("Missing project database. Run init first.")
    if new:
        db.touch(mode=0o600, exist_ok=False)
    con = sqlite3.connect(db.as_uri() + "?mode=rw", uri=True, timeout=10)
    try:
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA trusted_schema=OFF")
        con.execute("PRAGMA foreign_keys=ON")
        if new:
            con.executescript("BEGIN IMMEDIATE;\n" + SCHEMA + "COMMIT;")
        if con.execute("PRAGMA user_version").fetchone()[0] != VERSION:
            raise ValueError("Unsupported memory format. Preserve the database and check the CLI version.")
        return root, con
    except Exception:
        con.close()
        raise


def rows(con, sql, params=()):
    return [dict(row) for row in con.execute(sql, params)]


def mission(con, ident):
    row = con.execute("SELECT * FROM missions WHERE id=?", (ident,)).fetchone()
    if not row:
        raise ValueError("Unknown mission. Run list to see valid IDs.")
    item = dict(row)
    item["plan"] = json.loads(row["plan"])
    return item


def log(con, item, kind, summary, evidence="", next_step="", role="", actor=""):
    stamp = now()
    con.execute("INSERT INTO events(mission,kind,summary,evidence,next_step,actor,role,created) "
                "VALUES(?,?,?,?,?,?,?,?)", (item["id"], kind, summary, evidence, next_step,
                                             actor or item["owner"], role, stamp))
    con.execute("UPDATE missions SET updated=?,failures=?,status=? WHERE id=?",
                (stamp, item["failures"], item["status"], item["id"]))


def remember(con, kind, body, ident=None):
    if ident:
        mission(con, ident)
    cur = con.execute("INSERT INTO memories(kind,body,mission,created) VALUES(?,?,?,?)",
                      (kind, body, ident, now()))
    return {"id": cur.lastrowid, "kind": kind, "mission": ident, "body": body}


def has_rules(con):
    return con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='reflection_rules'").fetchone()


def failure_body(title, attempt, reason):
    return f"{title} | Failed: {attempt} | Evidence: {reason}"


def failure_events(con):
    """Correlate each v1 failure with its first exact lesson, even if retired."""
    events = rows(con, """SELECT e.id,e.mission,t.title,e.summary,e.evidence,e.next_step,e.created
                       FROM events e JOIN missions t ON t.id=e.mission WHERE e.kind='fail' ORDER BY e.id""")
    if events:
        by_body = {}
        for event in events:
            event["lesson_id"] = None
            body = failure_body(event["title"], event["summary"], event["evidence"])
            by_body[event["mission"], body] = event
        # Multiple events may have identical timestamps on coarse system clocks.
        originals = con.execute("""SELECT id,mission,body,created FROM memories
                                   WHERE kind='lesson' AND mission IS NOT NULL ORDER BY id""")
        for ident, mission_id, body, created in originals:
            event = by_body.get((mission_id, body))
            if event and created >= event["created"]:
                event["lesson_id"] = ident
                del by_body[mission_id, body]
    return events


def stale_sources(con, inactive):
    """Hide stale advice without altering history or human review decisions."""
    rules = list(con.execute("SELECT id,provenance FROM reflection_rules WHERE status='approved'")) \
        if has_rules(con) else []
    if not inactive and not rules:
        return set(), set()
    failures = {e["id"]: e for e in failure_events(con)}
    retired = {i for i, e in failures.items() if e["lesson_id"] in inactive}
    attempts = {(e["mission"], normalize(e["summary"])): i for i, e in failures.items()}
    outdated = set()
    for rule, raw in rules:
        source = json.loads(raw)
        if source.get("source") not in ("failure", "repeated_pattern"):
            continue
        ids = source["events"]
        related = (e["id"] for e in source.get("related_events", []))
        last = failures.get(ids[-1])
        if not last or retired.intersection(ids) or retired.intersection(related):
            outdated.add(rule)
        elif attempts.get((last["mission"], normalize(last["next_step"])), 0) > source["through_event"]:
            # A reviewed proposal may predate evidence against its alternative.
            outdated.add(rule)
    return retired, outdated


def records(con, kind=None, history=False):
    sql = """SELECT id,mission,kind,body,created,'memory' AS source FROM memories
             WHERE (? IS NULL OR kind=?)"""
    if history and kind is None:
        sql += """ UNION ALL SELECT id,mission,kind,
                   trim(summary || ' ' || evidence || ' ' || next_step),created,'event'
                   FROM events"""
    if kind in (None, "rule") and has_rules(con):
        sql += """ UNION ALL SELECT id,mission,'rule',body,created,'rule'
                   FROM reflection_rules WHERE status='approved'"""
    inactive = evolution.inactive_ids(con)
    hidden = {("memory", ident) for ident in inactive}
    if kind in (None, "rule"):
        retired, outdated = stale_sources(con, inactive)
        hidden.update(("event", i) for i in retired)
        hidden.update(("rule", i) for i in outdated)
    return [r for r in con.execute(sql, (kind, kind)) if (r["source"], r["id"]) not in hidden]


def decision_conflicts(con, query, notes):
    """Flag uncertain decisions without choosing one or exposing hidden text."""
    matched = {n["id"] for n in notes if n["kind"] == "decision"}
    excluded = {i for source, i in feedback.excluded(con, query) if source == "memory"}
    conflicts = []
    for group in evolution.conflicts(con, exclude=excluded):
        topic = group["topic"]
        ids = group["ids"]
        if not matched.intersection(ids) and not re.search(
                r"(?<![a-z0-9_])" + re.escape(topic) + r"(?![a-z0-9_])", normalize(query)):
            continue
        conflicts.append(dict(kind="conflict", topic=topic, ids=ids, reason=group["reason"]))
    return conflicts


def search(con, query, kind=None, limit=20, history=False, mode="hybrid", *, explain=False):
    candidates = records(con, kind, history)
    excluded = feedback.excluded(con, query)
    visible = [r for r in candidates if (r["source"], r["id"]) not in excluded]
    details = {"qualifying": 0, "rejected": {}} if explain else None
    hits = semantic.rank(con, query, visible, terms, limit, mode, details)
    if not explain:
        return hits
    details["hidden"] = [{"source": r["source"], "id": r["id"]} for r in candidates
                         if (r["source"], r["id"]) in excluded]
    details.update(mode=mode, backend=semantic.backend(), considered=len(candidates),
                   dismissed=len(candidates) - len(visible), results=hits)
    if not hits:
        details["reason"] = ("empty_scope" if not candidates else
                             "all_dismissed" if not visible else "insufficient_evidence")
    return details


def context(con, item, focus=None, *, related=None):
    ident = item["id"]
    history = rows(con, "SELECT * FROM events WHERE mission=? ORDER BY id", (ident,))
    inactive = evolution.inactive_ids(con)

    def recent(sql, params, count):
        available = (dict(r) for r in con.execute(sql, params) if r["id"] not in inactive)
        return list(islice(available, count))

    own = recent("SELECT * FROM memories WHERE mission=? ORDER BY id DESC", (ident,), 12)
    approved = sorted((dict(row) for row in records(con, "rule") if row["mission"] == ident),
                      key=lambda r: r["id"], reverse=True)[:3] if has_rules(con) else []
    query = focus or item["title"]
    if related is None:
        related = search(con, query, limit=10)
    # Project notes must match the task. Retain explicit user preferences, but
    # do not let the fallback bypass a dismissal for this task.
    shared = recent("SELECT * FROM memories WHERE mission IS NULL AND kind='user' "
                    "ORDER BY id DESC", (), 5)
    excluded = feedback.excluded(con, query)
    notes = {}
    ordered = related + approved + own if focus else approved + own + related
    for m in ordered + shared:
        key = (m.get("source", "memory"), m["id"])
        if key not in excluded:
            notes.setdefault(key, m)
    pending = rows(con, "SELECT role,actor,task FROM assignments WHERE mission=? ORDER BY role", (ident,))
    return {"mission": item, "events": history, "memories": list(notes.values()), "pending": pending}


def start(con, title, owner, plan):
    ident, stamp = uuid4().hex[:12], now()
    con.execute("INSERT INTO missions VALUES(?,?,?,?,?,?,?,?,?)",
                (ident, title, plan["grade"], owner, "active", 0,
                 json.dumps(plan, ensure_ascii=False), stamp, stamp))
    log(con, mission(con, ident), "start", title)
    return mission(con, ident)


def change(con, a, item):
    """Apply one transition within the caller's write transaction."""
    ident, cmd = item["id"], a.command
    if cmd == "reopen":
        if item["status"] != "blocked":
            raise ValueError("Only blocked missions can be reopened.")
        item.update(status="active", failures=0)
        log(con, item, cmd, "New approach", next_step=a.next)
    elif item["status"] != "active" and not (cmd in ("result", "cancel") and item["status"] == "blocked"):
        raise ValueError("Mission is not active. Review blocked work before using reopen.")
    elif cmd == "checkpoint":
        log(con, item, cmd, a.done, a.evidence, a.next)
    elif cmd == "fail":
        previous = con.execute("SELECT summary FROM events WHERE mission=? AND kind='fail'", (ident,))
        if any(normalize(row[0]) == normalize(a.attempt) for row in previous):
            raise ValueError("Attempt already failed. Record a materially different approach.")
        item["failures"] += 1
        if item["failures"] >= item["plan"]["retry_limit"]:
            item["status"] = "blocked"
        log(con, item, cmd, a.attempt, a.reason, a.next)
        remember(con, "lesson", failure_body(item["title"], a.attempt, a.reason), ident)
    elif cmd == "assign":
        if con.execute("SELECT 1 FROM assignments WHERE mission=? AND role=?", (ident, a.role)).fetchone():
            raise ValueError("Role already assigned. Collect its result first.")
        con.execute("INSERT INTO assignments VALUES(?,?,?,?)", (ident, a.role, a.to, a.task))
        log(con, item, cmd, a.task, role=a.role, actor=a.to)
    elif cmd == "cancel":
        current = con.execute("SELECT actor FROM assignments WHERE mission=? AND role=?",
                              (ident, a.role)).fetchone()
        if not current:
            raise ValueError("No pending assignment for this role.")
        con.execute("DELETE FROM assignments WHERE mission=? AND role=?", (ident, a.role))
        log(con, item, cmd, a.reason, role=a.role, actor=current[0])
    elif cmd == "result":
        count = con.execute("DELETE FROM assignments WHERE mission=? AND role=? AND actor=?",
                            (ident, a.role, a.by)).rowcount
        if not count:
            raise ValueError("No pending assignment for this role and agent.")
        log(con, item, cmd, a.done, a.evidence, role=a.role, actor=a.by)
    elif cmd == "finish":
        if con.execute("SELECT 1 FROM assignments WHERE mission=?", (ident,)).fetchone():
            raise ValueError("Collect outstanding role results before finishing.")
        item["status"] = "completed"
        log(con, item, cmd, a.result, a.evidence)
        remember(con, "lesson", item["title"] + " | " + a.lesson, ident)
    else:
        raise ValueError("Unknown transition.")
    return mission(con, ident)


def handoff(root, ident, content):
    if not re.fullmatch(r"[0-9a-f]{12}", ident):
        raise ValueError("Invalid ID in storage.")
    folder = root / "handoffs"
    safe_path(folder, directory=True)
    folder.mkdir(mode=0o700, exist_ok=True)
    file = folder / (ident + ".md")
    safe_path(file)
    fd, tmp = tempfile.mkstemp(dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            out.write(content.rstrip() + "\n")
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp, file)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return file
