"""Reversible, per-query dismissals. The caller owns the database and transaction."""
import hashlib
import json
import unicodedata


_LOOKUP = {
    "memory": "SELECT * FROM memories WHERE id=?",
    "event": "SELECT * FROM events WHERE id=?",
    "rule": "SELECT * FROM reflection_rules WHERE id=? AND status='approved'",
}


def _query_key(query):
    if not isinstance(query, str) or not 1 <= len(query.strip()) <= 4000:
        raise ValueError("Provide a search query of 1–4000 characters.")
    text = " ".join(unicodedata.normalize("NFKC", query).casefold().split())
    return hashlib.sha256(text.encode()).digest()


def _exists(con, name):
    return con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone()


def _fingerprint(con, source, ident):
    if source not in _LOOKUP or (source == "rule" and not _exists(con, "reflection_rules")):
        return None
    row = con.execute(_LOOKUP[source], (ident,)).fetchone()
    if row is None:
        return None
    # Include creation time and mission as well as text, in case SQLite reuses an ID.
    return hashlib.sha256(json.dumps(tuple(row), separators=(",", ":")).encode()).digest()


def excluded(con, query):
    """Return current (source, id) exclusions without migrating or mutating the journal."""
    key = _query_key(query)
    if not _exists(con, "search_dismissals"):
        return set()
    rows = con.execute("SELECT source, record_id, fingerprint FROM search_dismissals WHERE query_key=?",
                       (key,))
    return {(source, ident) for source, ident, mark in rows
            if mark == _fingerprint(con, source, ident)}


def set_dismissed(con, query, source, record_id, dismissed=True):
    """Dismiss an existing result or restore it, leaving the original row intact."""
    key = _query_key(query)
    if not isinstance(source, str) or source not in _LOOKUP:
        raise ValueError("Choose memory, event or rule as the source.")
    if type(record_id) is not int or not 0 < record_id < 2**63:
        raise ValueError("Use a positive integer record ID.")
    if not isinstance(dismissed, bool):
        raise ValueError("dismissed must be a boolean.")
    mark = _fingerprint(con, source, record_id)
    if mark is None:
        raise ValueError("Unknown or unapproved rule ID." if source == "rule"
                         else f"Unknown {source} ID. Check the source and ID in search results.")

    args = (key, source, record_id, mark)
    changed = False
    if dismissed:
        con.execute("""CREATE TABLE IF NOT EXISTS search_dismissals(
            query_key BLOB NOT NULL, source TEXT NOT NULL, record_id INTEGER NOT NULL,
            fingerprint BLOB NOT NULL, PRIMARY KEY(query_key,source,record_id)) WITHOUT ROWID""")
        changed = con.execute("""INSERT INTO search_dismissals VALUES(?,?,?,?)
            ON CONFLICT(query_key,source,record_id) DO UPDATE SET fingerprint=excluded.fingerprint
            WHERE fingerprint<>excluded.fingerprint""", args).rowcount == 1
    elif _exists(con, "search_dismissals"):
        changed = con.execute("""DELETE FROM search_dismissals
            WHERE query_key=? AND source=? AND record_id=? AND fingerprint=?""", args).rowcount == 1
    return dict(source=source, id=record_id, dismissed=dismissed, changed=changed)
