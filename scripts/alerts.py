"""Read-only checks to consider before starting a task. No stored text grants authority."""
import re

if __package__:
    from . import feedback, journal, relevance, semantic
else:
    import feedback
    import journal
    import relevance
    import semantic


_GENERIC = frozenset("fix repair resolve debug investigate issue bug problem error test check "
                     "project task mission add new update create change implement user feature".split())
_GENERIC_CJK = re.compile("修复|修復|问题|問題|排查|检查|檢查|修正|調査|確認|项目|項目|專案|任務|任务|"
                          "プロジェクト|更新|新增|添加|追加|用户|用戶|使用者|ユーザー|功能|機能")


def _terms(text):
    # Remove generic CJK words before splitting. Otherwise "更新用户" yields
    # three overlapping pairs and can outweigh the actual subject of a task.
    return journal.terms(_GENERIC_CJK.sub(" ", text)) - _GENERIC


def _compact(text, limit=240):
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit - 1] + "…"


def _supported(query, hit, identifiers):
    """A warning interrupts work, so require stronger evidence than for a search."""
    body = journal.normalize(hit["body"])
    if identifiers and identifiers.isdisjoint(relevance.identifiers(body)):
        return False
    match = hit["match"]
    if match["basis"] in ("short_concept", "clear_leader", "distinct_vector"):
        return False
    # Two mission titles can start with the same project label. Check that
    # the actual task, or a symptom in the observation, also matches.
    prefix, sep, task = query.partition(":")
    if prefix and sep and task.strip() and body.startswith(prefix + sep):
        rest = body[len(prefix) + 1:]
        if not (_terms(task) & _terms(rest) or semantic.concepts(task) & semantic.concepts(rest)):
            return False
    if match["basis"] in ("vector", "supporting_passage") and not any(
            match.get(key) for key in ("concepts", "shared_terms", "identifiers", "product_topics")):
        return max(match["cosine"], match.get("passage_cosine", 0)) >= 0.70
    return True


def _candidates(con, active_lessons, excluded):
    if active_lessons:
        for event in journal.failure_events(con):
            row = active_lessons.get(event["lesson_id"])
            if (not row or ("memory", row["id"]) in excluded or ("event", event["id"]) in excluded
                    or not event["evidence"].strip()):
                continue
            # Search only what happened. Template labels and an untested
            # alternative should not trigger a warning for an unrelated task.
            title, attempt, evidence = event["title"], event["summary"], event["evidence"]
            yield dict(row, body=" | ".join((title, attempt, evidence)), event_id=event["id"],
                       summary=attempt, evidence=evidence, next_step=event["next_step"])

    rules = journal.records(con, "rule")
    if rules:
        approved = dict(con.execute("SELECT id,evidence FROM reflection_rules WHERE status='approved'"))
        for row in rules:
            evidence = approved.get(row["id"], "")
            if row["source"] == "rule" and ("rule", row["id"]) not in excluded and evidence.strip():
                yield dict(row, summary=row["body"], evidence=evidence, next_step="")


def _later_evidence(con, hit, active_lessons, excluded):
    # Chronology alone does not establish that the proposed alternative worked.
    later = {}
    checks = con.execute("""SELECT id,kind,summary,evidence,created FROM events WHERE mission=? AND id>?
                           AND kind IN ('checkpoint','result','finish') ORDER BY id""",
                         (hit["mission"], hit["event_id"]))
    for check in checks:
        if ("event", check["id"]) in excluded or not check["evidence"].strip():
            continue
        if check["kind"] == "finish":
            # finish logs the event, then the mission's last lesson. Never
            # substitute an older note when this exact lesson was retired.
            closing = con.execute("""SELECT t.title, max(m.id) FROM missions t JOIN memories m ON t.id=m.mission
                WHERE t.id=? AND t.status='completed' AND m.kind='lesson' AND m.created>=?
                GROUP BY t.id""", (hit["mission"], check["created"])).fetchone()
            if closing:
                title, ident = closing
                row = active_lessons.get(ident)
                prefix = title + " | "
                if row and ("memory", ident) not in excluded and row["body"].startswith(prefix):
                    later["completion"] = dict(id=ident, event_id=check["id"],
                                               lesson=_compact(row["body"][len(prefix):]),
                                               evidence=_compact(check["evidence"]))
        elif ("subsequent_evidence" not in later
              and journal.normalize(check["evidence"]) != journal.normalize(hit["evidence"])):
            later["subsequent_evidence"] = dict(id=check["id"], kind=check["kind"],
                                                summary=_compact(check["summary"]),
                                                evidence=_compact(check["evidence"]))
    return later


def index_records(con):
    """Include the same unlabelled observation text used to rank warnings."""
    lessons = {row["id"]: row for row in journal.records(con, "lesson")}
    return [row for row in _candidates(con, lessons, set()) if row["source"] == "memory"]


def preview(con, query, limit=3):
    """Rank visible failures and approved rules. Count only matching observations."""
    if type(limit) is not int or limit < 0:
        raise ValueError("Use a non-negative integer warning limit.")
    excluded = feedback.excluded(con, query)
    normalized = journal.normalize(query)
    if not limit or not _terms(normalized):
        return []
    active_lessons = {row["id"]: row for row in journal.records(con, "lesson")}
    candidates = list(_candidates(con, active_lessons, excluded))
    if not candidates:
        return []
    # Dismissing a failure must never turn that approach back into advice.
    # Use historical attempts only for suppression, never as returned evidence.
    failed = {(mission, journal.normalize(attempt)) for mission, attempt in
              con.execute("SELECT mission,summary FROM events WHERE kind='fail'")}
    hits = semantic.rank(con, query, candidates, _terms, len(candidates), "hybrid")
    identifiers = relevance.identifiers(normalized)
    warnings = {}
    for hit in hits:
        if not _supported(normalized, hit, identifiers):
            continue
        failure = hit["source"] == "memory"
        kind = "failure" if failure else "rule"
        key = kind, journal.normalize(hit["evidence" if failure else "summary"])
        if key in warnings:
            warnings[key]["occurrences"] += 1
            continue
        if len(warnings) >= min(limit, 10):
            continue
        warning = dict(kind=kind, source=hit["source"], id=hit["id"], mission=hit["mission"],
                       summary=_compact(hit["summary"]), evidence=_compact(hit["evidence"]),
                       next_step=_compact(hit["next_step"]), occurrences=1)
        if failure:
            warning["event_id"] = hit["event_id"]
            if (hit["mission"], journal.normalize(hit["next_step"])) in failed:
                warning.update(next_step_failed=True, next_step="")
            warning.update(_later_evidence(con, hit, active_lessons, excluded))
        warnings[key] = warning
    return list(warnings.values())
