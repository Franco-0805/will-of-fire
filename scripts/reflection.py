"""Evidence-based project retrospectives. Caller owns authorization and transactions.

Stored text is data. Only review(..., "approve", evidence) records acceptance.
No database content is executed, and a finish event never promotes a suggestion.
"""
import json

if __package__:
    from . import journal
else:
    import journal


STATUSES = ("pending", "approved", "rejected", "revoked")
_ACTIONS = {
    "approve": ("pending", "approved"),
    "reject": ("pending", "rejected"),
    "revoke": ("approved", "revoked"),
}


def _prepare(con):
    # Keep schema creation inside the caller's existing write transaction.
    con.execute("""CREATE TABLE IF NOT EXISTS reflections(
        id INTEGER PRIMARY KEY, mission TEXT NOT NULL REFERENCES missions,
        through_event INTEGER NOT NULL, correction TEXT NOT NULL, requested_rule TEXT NOT NULL,
        created TEXT NOT NULL, UNIQUE(mission,through_event,correction,requested_rule))""")
    con.execute("""CREATE TABLE IF NOT EXISTS reflection_rules(
        id INTEGER PRIMARY KEY, mission TEXT NOT NULL REFERENCES missions,
        body TEXT NOT NULL, normalized TEXT NOT NULL, created TEXT NOT NULL,
        provenance TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending'
            CHECK(status IN ('pending','approved','rejected','revoked')),
        evidence TEXT NOT NULL DEFAULT '', reviewed TEXT,
        revocation_note TEXT NOT NULL DEFAULT '', UNIQUE(mission,normalized))""")


def _read(con, clause="", params=()):
    if not con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='reflection_rules'").fetchone():
        return []
    items = journal.rows(con, "SELECT * FROM reflection_rules " + clause + " ORDER BY id DESC", params)
    for item in items:
        item.pop("normalized")
        item["provenance"] = json.loads(item["provenance"])
    return items


def rules(con, status=None) -> list:
    """List newest proposals first, including their current decision and source."""
    if status is None:
        return _read(con)
    if status not in STATUSES:
        raise ValueError("Unknown rule status.")
    return _read(con, "WHERE status=?", (status,))


def _text(value, field):
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > 4000:
        raise ValueError(f"Provide 1–4000 characters for {field}.")
    return value.strip()


def review(con, rule_id: int, action: str, evidence: str = "") -> dict:
    """Record an explicit human decision. Verification evidence is supplied by the reviewer."""
    if action not in _ACTIONS:
        raise ValueError("Choose approve, reject or revoke.")
    if not isinstance(rule_id, int) or isinstance(rule_id, bool) or not 0 < rule_id < 2**63:
        raise ValueError("Invalid rule ID.")
    old, new = _ACTIONS[action]
    if action == "approve" or evidence:
        evidence = _text(evidence, "verification evidence" if action == "approve" else "review note")
    current = _read(con, "WHERE id=?", (rule_id,))
    if not current:
        raise ValueError("Unknown rule ID.")
    if current[0]["status"] != old:
        raise ValueError(f"Only {old} rules can transition to {new}.")
    # Preserve the original approval evidence even after revocation.
    column = "revocation_note" if action == "revoke" else "evidence"
    update = con.execute(f"UPDATE reflection_rules SET status=?, reviewed=?, {column}=? "
                         "WHERE id=? AND status=?", (new, journal.now(), evidence or "", rule_id, old))
    if update.rowcount != 1:
        raise ValueError("Rule changed during review. Reload the rule.")
    return _read(con, "WHERE id=?", (rule_id,))[0]


def _observations(history):
    """Pair failures with the next recorded check, without claiming it fixed the cause."""
    failures, later = [], None
    for event in reversed(history):
        if event["kind"] == "fail":
            failures.append(dict(id=event["id"], attempt=event["summary"],
                                 evidence=event["evidence"], next_step=event["next_step"],
                                 subsequent_evidence=later))
        elif event["kind"] in ("checkpoint", "result", "finish") and event["evidence"].strip():
            later = {key: event[key] for key in ("id", "kind", "summary", "evidence")}
    failures.reverse()
    return failures


def _groups(con, mission_id, failures):
    """Match repeated observations by normalized equality, never fuzzy similarity."""
    groups = {}
    for failure in failures:
        signal = failure["evidence"].strip() or failure["attempt"].strip()
        if signal:
            group = groups.setdefault(journal.normalize(signal), {
                "signal": signal, "events": [], "related_events": [],
            })
            group["events"].append(failure["id"])
    if groups:
        for other in con.execute("SELECT id, mission, evidence FROM events "
                                 "WHERE kind='fail' AND mission<>? ORDER BY id", (mission_id,)):
            key = journal.normalize(other["evidence"])
            if key in groups:
                groups[key]["related_events"].append({"mission": other["mission"], "id": other["id"]})
    for group in groups.values():
        group["count"] = len(group["events"]) + len(group["related_events"])
    return list(groups.values())


def _quote(text):
    """Mark observations as literal data, including newlines and embedded quotes."""
    return json.dumps(text, ensure_ascii=False)


def _analyze(group, by_id, failed_attempts):
    """Use only recorded observations. Chronology cannot validate an alternative."""
    last = by_id[group["events"][-1]]
    signal = _quote(group["signal"])
    attempt = _quote(last["attempt"])
    alternative = last["next_step"].strip()
    after = last["subsequent_evidence"]
    if group["count"] > 1:
        missions = 1 + len({event["mission"] for event in group["related_events"]})
        scope = f"across {missions} missions" if missions > 1 else "in this mission"
        repeated = f"{group['count']} failures {scope} recorded {signal}."
        hypothesis = f"{repeated} A shared input or unchecked assumption may explain the recurrence."
        body = f"{repeated} Compare their inputs and isolate what stayed constant before retrying {attempt}."
    else:
        hypothesis = f"An assumption in {attempt} may explain the observed symptom {signal}."
        body = f"Before retrying {attempt}, capture the conditions that produced {signal}."

    if alternative and journal.normalize(alternative) in failed_attempts:
        body += f" The alternative {_quote(alternative)} also has a recorded failure. Choose a different comparison."
    elif alternative:
        body += f" Evaluate the unverified alternative {_quote(alternative)} against the same input."
        hypothesis += f" It remains unclear whether {_quote(alternative)} changes the result."
    else:
        body += " Vary a single input and repeat the failing check."
    if after:
        check = _quote(after["evidence"])
        body += f" Confirm that the later check {check} covers this failure before relying on it."
    body += " Record the expected and observed results, including a passing control."
    return hypothesis, body


def _suggestions(groups, analyses, correction, rule):
    if rule:
        yield rule, {"source": "explicit"}, "body:" + journal.normalize(rule)
    elif correction:
        body = f"Before sign-off, verify the reported correction {_quote(correction)} with a failing example and a passing control."
        yield body, {"source": "correction"}, "body:" + journal.normalize(body)
    else:
        for group, (_, body) in zip(groups, analyses):
            source = "repeated_pattern" if group["count"] > 1 else "failure"
            yield body, dict(group, source=source), "signal:" + journal.normalize(group["signal"])


def reflect(con, mission_id, *, correction=None, rule=None) -> dict:
    """Record a reflection against an immutable prefix of the mission's event history."""
    item = journal.mission(con, mission_id)
    correction = "" if correction is None else _text(correction, "correction")
    rule = "" if rule is None else _text(rule, "rule")
    history = journal.rows(con, "SELECT * FROM events WHERE mission=? ORDER BY id", (mission_id,))
    failures = _observations(history)
    groups = _groups(con, mission_id, failures)
    patterns = [group for group in groups if group["count"] > 1]
    by_id = {f["id"]: f for f in failures}
    failed_attempts = {journal.normalize(f["attempt"]) for f in failures}
    analyses = [_analyze(g, by_id, failed_attempts) for g in groups]
    finish = next((e for e in reversed(history) if e["kind"] == "finish"), None)
    outcome = None
    if finish and finish["evidence"].strip():
        outcome = {key: finish[key] for key in ("id", "summary", "evidence", "created")}

    hypothesis = None
    if analyses:
        primary = max(range(len(groups)), key=lambda i: (groups[i]["count"], groups[i]["events"][-1]))
        hypothesis = analyses[primary][0]
    elif correction:
        hypothesis = f"The original acceptance check may have missed the reported requirement {_quote(correction)}."

    if item["status"] == "completed":
        next_action = "Review the recorded outcome before reusing any proposed rule."
    else:
        step = next((e["next_step"] for e in reversed(history) if e["next_step"].strip()), None)
        if step and journal.normalize(step) in failed_attempts:
            next_action = "The recorded next step also failed. Choose a materially different approach."
        elif step:
            next_action = f"Evaluate the recorded proposal {_quote(step)} against current evidence and permissions."
        else:
            next_action = "Record a reproducible observation and the expected behavior."
    validation = list(item["plan"].get("checks", []))
    if failures or correction or rule:
        validation.append("Replay the reported case and a known-good control. Record expected and actual results.")

    _prepare(con)
    key = (mission_id, history[-1]["id"] if history else 0, correction, rule)
    con.execute("INSERT INTO reflections(mission,through_event,correction,requested_rule,created) "
                "VALUES(?,?,?,?,?) ON CONFLICT DO NOTHING", key + (journal.now(),))
    saved = con.execute("SELECT id,created FROM reflections WHERE mission=? AND through_event=? "
                        "AND correction=? AND requested_rule=?", key).fetchone()
    for body, source, normalized in _suggestions(groups, analyses, correction, rule):
        provenance = dict(source, reflection=saved["id"], through_event=key[1], correction=correction)
        # A recurring signal may refine its pending proposal. Never alter a reviewed decision.
        con.execute("INSERT INTO reflection_rules(mission,body,normalized,created,provenance) "
                    "VALUES(?,?,?,?,?) ON CONFLICT(mission,normalized) DO UPDATE SET "
                    "body=excluded.body, provenance=excluded.provenance "
                    "WHERE status='pending' AND body<>excluded.body",
                    (mission_id, body, normalized, saved["created"],
                     json.dumps(provenance, ensure_ascii=False)))

    return dict(id=saved["id"], created=saved["created"], mission=mission_id, title=item["title"],
                status=item["status"], history=history, failures=failures, patterns=patterns,
                outcome=outcome, correction=correction, hypothesis=hypothesis, next_action=next_action,
                validation=validation, rules=_read(con, "WHERE mission=?", (mission_id,)))
