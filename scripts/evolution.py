"""Read-only conflict detection and reversible, evidence-backed memory changes.

All writes belong to the caller's transaction. Original notes are never rewritten.
"""
from datetime import date
import re

if __package__:
    from . import journal
else:
    import journal


# Match whole decisions only. Never infer exclusivity between different tools.
_SETTING = re.compile(r"((?:--)?[^\W\d][\w.-]*) *= *([\w@./:+%-]+)")
_NAME = r"([a-z_@][a-z0-9_+@./#-]{0,79}|[\u3400-\u9fff\u30a1-\u30faー]{1,8})"
_USAGE = (
    (True, re.compile(r"(?:use |使用 *)" + _NAME)),
    (False, re.compile(r"(?:(?:do not|don['’]t) use |(?:不要|禁止|請勿|请勿)使用 *)" + _NAME)),
    (True, re.compile(_NAME + r" *を *(?:使う|使用する)")),
    (False, re.compile(_NAME + r" *を *(?:使わない|使用しない)")),
)


def _require_memory(con, ident):
    if type(ident) is not int or not 0 < ident < 2**63:
        raise ValueError("Use a positive integer memory ID.")
    memory = con.execute("SELECT kind FROM memories WHERE id=?", (ident,)).fetchone()
    if not memory:
        raise ValueError(f"Unknown memory ID {ident}.")
    return memory[0]


def _text(value, field):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= 4000:
        raise ValueError(f"Provide 1–4000 characters for {field}.")
    return value.strip()


def annotate(con, memory_id, topic=None, valid_until=None):
    """Attach optional metadata once, during remember. Dates are inclusive in UTC."""
    if topic is None and valid_until is None:
        return {}
    kind = _require_memory(con, memory_id)
    if topic is not None:
        if kind != "decision":
            raise ValueError("Only decision notes can have a --topic.")
        topic = _text(topic, "topic")
    if valid_until is not None:
        try:
            if date.fromisoformat(valid_until).isoformat() != valid_until:
                raise ValueError
        except (TypeError, ValueError):
            raise ValueError("Use a valid YYYY-MM-DD date for --valid-until.") from None
    con.execute("""CREATE TABLE IF NOT EXISTS memory_metadata(
        memory_id INTEGER PRIMARY KEY REFERENCES memories, topic TEXT, valid_until TEXT)""")
    saved = con.execute("""INSERT INTO memory_metadata(memory_id,topic,valid_until)
        VALUES(?,?,?) ON CONFLICT(memory_id) DO NOTHING""", (memory_id, topic, valid_until))
    if not saved.rowcount:
        raise ValueError("This memory already has metadata.")
    return {key: value for key, value in (("topic", topic), ("valid_until", valid_until))
            if value is not None}


def _state(con):
    """Read older journals without creating tables or changing the schema version."""
    tables = {row[0] for row in con.execute("""SELECT name FROM sqlite_master
        WHERE type='table' AND name IN ('memory_metadata','memory_history')""")}
    expired, replacements = set(), {}
    if "memory_metadata" in tables:
        expired = {row[0] for row in con.execute(
            "SELECT memory_id FROM memory_metadata WHERE valid_until < ?", (journal.now()[:10],))}
    if "memory_history" in tables:
        # Each old ID's most recent action determines whether its edge is active.
        replacements = dict(con.execute("""SELECT old_id,new_id FROM memory_history
            WHERE action='supersede' AND id IN (SELECT max(id) FROM memory_history GROUP BY old_id)"""))
    return tables, expired, replacements


def inactive_ids(con):
    """Only memory IDs, never IDs in other namespaces such as events and rules."""
    _, expired, replacements = _state(con)
    return expired.union(replacements)


def _notes(con, tables, decisions_only=False):
    if "memory_metadata" in tables:
        sql = """SELECT m.*,t.topic,t.valid_until FROM memories m
                 LEFT JOIN memory_metadata t ON t.memory_id=m.id"""
    else:
        sql = "SELECT m.*,NULL AS topic,NULL AS valid_until FROM memories m"
    if decisions_only:
        sql += " WHERE m.kind='decision'"
    return con.execute(sql + " ORDER BY m.id")


def _choice(note):
    body = journal.normalize(note["body"])
    single_line = len(note["body"].splitlines()) == 1
    setting = _SETTING.fullmatch(body) if single_line else None
    if note["topic"]:
        return ("same_topic", journal.normalize(note["topic"])), setting.groups() if setting else body
    if setting:
        return ("different_values", setting[1]), setting[2]
    if single_line:
        phrase = body.removesuffix(".").removesuffix("。")
        for affirmative, pattern in _USAGE:
            match = pattern.fullmatch(phrase)
            if match:
                return ("opposite_instructions", match[1]), affirmative
    return None


def _conflicts(decisions):
    # One group per normalized topic or inferred key, even with many revisions.
    groups = {}
    for note in decisions:
        choice = _choice(note)
        if not choice:
            continue
        key, value = choice
        values, notes = groups.setdefault(key, (set(), []))
        values.add(value)
        notes.append(dict(note))
    return [dict(topic=topic, reason=reason, ids=[n["id"] for n in notes], memories=notes)
            for (reason, topic), (values, notes) in groups.items() if len(values) > 1]


def conflicts(con, *, exclude=()):
    """Return possible conflicts among active decisions without loading review history."""
    tables, expired, replacements = _state(con)
    hidden = expired.union(replacements, exclude)
    return _conflicts(row for row in _notes(con, tables, decisions_only=True)
                      if row["id"] not in hidden)


def audit(con):
    """List review candidates, inactive originals and the chronological audit trail."""
    tables, expired, replacements = _state(con)
    outdated, superseded, decisions = [], [], []
    for row in _notes(con, tables):
        ident = row["id"]
        if ident in expired:
            outdated.append(dict(row))
        if ident in replacements:
            superseded.append(dict(row, new_id=replacements[ident]))
        elif ident not in expired and row["kind"] == "decision":
            decisions.append(row)
    history = journal.rows(con, "SELECT * FROM memory_history ORDER BY id") if "memory_history" in tables else []
    return dict(conflicts=_conflicts(decisions), expired=outdated, superseded=superseded, history=history)


def _record(con, action, old_id, new_id, evidence):
    evidence = _text(evidence, "evidence")
    con.execute("""CREATE TABLE IF NOT EXISTS memory_history(
        id INTEGER PRIMARY KEY, action TEXT NOT NULL CHECK(action IN ('supersede','reinstate')),
        old_id INTEGER NOT NULL REFERENCES memories, new_id INTEGER NOT NULL REFERENCES memories,
        evidence TEXT NOT NULL, created TEXT NOT NULL, CHECK(old_id<>new_id))""")
    created = journal.now()
    event = con.execute("""INSERT INTO memory_history(action,old_id,new_id,evidence,created)
        VALUES(?,?,?,?,?)""", (action, old_id, new_id, evidence, created))
    return dict(id=event.lastrowid, action=action, old_id=old_id, new_id=new_id,
                evidence=evidence, created=created)


def supersede(con, old_id, new_id, evidence):
    """Link an original to a current replacement, never to itself or into a cycle."""
    _require_memory(con, old_id)
    _require_memory(con, new_id)
    if old_id == new_id:
        raise ValueError("A memory cannot supersede itself.")
    _, expired, replacements = _state(con)
    if old_id in replacements:
        raise ValueError("Memory already superseded. Reinstate it before changing the replacement.")
    # An active target has no outgoing edge, so cannot lead back to old_id.
    if new_id in expired or new_id in replacements:
        raise ValueError("The replacement must be an active memory.")
    return _record(con, "supersede", old_id, new_id, evidence)


def reinstate(con, old_id, evidence):
    """Undo the current supersession. Any original expiry date still applies."""
    _require_memory(con, old_id)
    _, _, replacements = _state(con)
    if old_id not in replacements:
        raise ValueError("Only superseded memories can be reinstated.")
    return _record(con, "reinstate", old_id, replacements[old_id], evidence)
