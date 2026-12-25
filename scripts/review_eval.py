"""Exercise the skill's evidence check separately from the local ranker.

Only synthetic fixtures are used. Reviewers see no expected answers or rankings.
"""
from contextlib import closing
import hashlib
import json
import sqlite3

if __package__:
    from . import benchmark, journal, semantic
else:
    import benchmark
    import journal
    import semantic


def _key(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:12]


def build(suite):
    name, notes, cases = benchmark.fixture(suite)
    questions, answers = [], {}
    with closing(sqlite3.connect(":memory:")) as con:
        benchmark._populate(con, notes)
        for _, _, query, expected in cases:
            hits = journal.search(con, query, limit=3)
            key = _key(query)
            candidates = sorted((hit["body"] for hit in hits), key=_key)
            target = next((body for ident, _, body in notes if ident == expected), None)
            questions.append({"key": key, "question": query, "candidates": candidates})
            answers[key] = target
    questions.sort(key=lambda case: case["key"])
    digest = _key(json.dumps(questions, ensure_ascii=False))
    return {"fixture": name, "backend": semantic.backend(), "pack": digest, "questions": questions}, answers


def score(pack, answers, raw):
    """Grade one exact supporting excerpt or an explicit abstention per case."""
    try:
        response = json.loads(raw, object_pairs_hook=_unique)
    except (json.JSONDecodeError, RecursionError) as error:
        raise ValueError("Provide a JSON object with pack and reviews on stdin.") from error
    if not isinstance(response, dict) or response.get("pack") != pack["pack"]:
        raise ValueError("Review pack mismatch. Use the same suite, version and model setup.")
    decisions = response.get("reviews")
    if not isinstance(decisions, dict) or set(decisions) != set(answers):
        raise ValueError("Return exactly one review per question, using null to abstain.")
    correct = wrong = missed = refused = false_match = 0
    for item in pack["questions"]:
        key = item["key"]
        excerpt, target = decisions[key], answers[key]
        if excerpt is None:
            if target is None:
                refused += 1
            else:
                missed += 1
            continue
        if not isinstance(excerpt, str) or not excerpt.strip():
            raise ValueError(f"Use a supporting excerpt or null for {key}.")
        matches = [body for body in item["candidates"] if excerpt in body]
        if len(matches) != 1:
            raise ValueError(f"Excerpt for {key} must occur in exactly one candidate.")
        if target is None:
            false_match += 1
        elif target == matches[0]:
            correct += 1
        else:
            wrong += 1
    return {"fixture": pack["fixture"], "backend": pack["backend"], "pack": pack["pack"],
            "supported_target": correct, "wrong_target": wrong, "missed_target": missed,
            "correct_abstention": refused, "false_match": false_match,
            "limit": "Checks the source identity and exact excerpt. Human review is needed to assess entailment."}


def _unique(items):
    obj = dict(items)
    if len(obj) != len(items):
        raise ValueError("Duplicate review key.")
    return obj
