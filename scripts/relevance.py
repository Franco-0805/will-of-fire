"""Additional evidence for multilingual project retrieval. No database writes."""
from functools import lru_cache
import json
import math
from pathlib import Path
import re
import unicodedata

# Complete project identifiers are much more specific than their component words.
# Preserve dots, hyphens and underscores. A prose period is not part of a name.
_IDENTIFIER = re.compile(
    r"(?<![a-z0-9_-])(?:--[a-z][a-z0-9-]+|[a-z][a-z0-9]*(?:[._/][a-z0-9]+)+|"
    r"[a-z]{2,15}-[0-9]{2,})(?![a-z0-9_-])")
# Opposites and easily confused operations. Other actions are positive signals only.
_FAMILIES = (
    {"export", "import"}, {"upload", "download"}, {"sign in", "sign out"},
    {"upgrade", "downgrade", "roll back"}, {"install", "uninstall"},
    {"encrypt", "decrypt"}, {"compress", "decompress"}, {"grant access", "revoke access"},
)
_EXPLICIT = frozenset({"export", "bulk operation", "restore configuration", "restore from backup",
                       "reset password", "sign out", "rotate credentials", "scan qr code"})
_QUESTIONS = re.compile(r"[?？]|\b(?:how|which|what|can|should|where|when)\b|"
                        r"怎么|怎麼|如何|能否|可以|怎样|怎樣|どこ|どう|いつ|手順")
_REQUESTS = (
    (re.compile(r"\b(?:what|which) (?:[a-z]+ ){0,2}(?:rate|percentage)\b|"
                r"百分之几|百分之幾|税率|稅率|為替レート|汇率|匯率|何パーセント"),
     re.compile(r"%|\brate\b|percent|税率|稅率|為替|汇率|匯率|パーセント|百分之")),
    (re.compile(r"\b(?:how many (?:[kmgt]i?)?bytes|(?:size|storage) limit)\b|"
                r"容量制限|容量上限|大小限制|檔案上限|最大.{0,4}容量"),
     re.compile(r"\b\d+(?:\.\d+)?\s*(?:[kmgt]i?b|[kmgt]?bytes?)\b|"
                r"\d+\s*(?:[kmgt]i?b|バイト|字节|位元組)|unlimited|不限|無制限")),
    (re.compile(r"\b(?:keyboard shortcut|shortcut key|hotkey)\b|快捷[键鍵]|快速鍵|ショートカットキー"),
     re.compile(r"\b(?:ctrl|alt|cmd|command|shift|esc|escape|enter|space|tab|f\d{1,2})\b|"
                r"⌘|⌥|快捷[键鍵]|快速鍵|ショートカット|hotkey|shortcut")),
)


def _normalize(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


@lru_cache(maxsize=2)
def _patterns(filename):
    glossary = json.loads(Path(__file__).with_name(filename).read_text(encoding="utf-8"))
    patterns = []
    for action, aliases in glossary.items():
        # Never interpret e.g. the first half of "sync_roster.kt" as a command.
        variants = []
        for alias in aliases:
            value = _normalize(alias)
            lo = r"(?<![a-z0-9_])" if value[0].isascii() else ""
            hi = r"(?![a-z0-9_])" if value[-1].isascii() else ""
            variants.append(lo + re.escape(value) + hi)
        patterns.append((action, re.compile("|".join(variants))))
    return patterns


@lru_cache(maxsize=1024)
def actions(normalized):
    return frozenset(key for key, pattern in _patterns("actions.json") if pattern.search(normalized))


@lru_cache(maxsize=1024)
def topics(normalized):
    return frozenset(key for key, pattern in _patterns("product_topics.json") if pattern.search(normalized))


def identifiers(text):
    return {symbol for symbol in _IDENTIFIER.findall(text) if len(symbol) >= 5}


class Request:
    def __init__(self, normalized):
        self.question = bool(_QUESTIONS.search(normalized))
        self.operations = actions(normalized)
        self.topics = topics(normalized)
        self.symbols = identifiers(normalized)
        self.requirements = [support for trigger, support in _REQUESTS if trigger.search(normalized)]

    def check(self, body):
        """Return exclusion reason, matching operations and complete identifiers."""
        operations = actions(body) if self.operations else frozenset()
        symbols = self.symbols.intersection(identifiers(body)) if self.symbols else set()
        overlap = self.operations & operations
        reason = None
        if self.requirements and not all(pattern.search(body) for pattern in self.requirements):
            reason = "missing_detail"
        elif self.question and (self.operations & _EXPLICIT) - operations:
            reason = "missing_operation"
        elif any(self.operations & family and operations & family and not overlap & family
                 for family in _FAMILIES):
            reason = "different_operation"
        return reason, sorted(overlap), sorted(symbols)


def outlier(cosines):
    """A clear leader among distinct alternatives can rescue a nonliteral query."""
    if len(set(cosines)) < 6:
        return None
    best = max(range(len(cosines)), key=cosines.__getitem__)
    value = cosines[best]
    others = cosines[:best] + cosines[best + 1:]
    if value < 0.42 or value - max(others) < 0.15:
        return None
    mean = sum(others) / len(others)
    spread = math.sqrt(sum((v - mean) ** 2 for v in others) / len(others))
    return best if value - mean >= 3 * spread else None


def recover(operations, symbols, question, cosine, lead, clear_leader, pieces, shared, coverage):
    """Look for corroboration where a whole-note score was inconclusive."""
    if symbols and (not question or len(shared) >= 3 or cosine >= 0.45):
        return "identifier"
    if clear_leader and (not pieces or min(pieces) >= 0.30):
        return "clear_leader"
    if operations and (cosine >= 0.42 or (len(shared) >= 2 and coverage >= 0.20)):
        return "operation_support"
    if pieces and lead > 0:
        # A close topical match to one clause cannot rescue an unrelated second clause.
        strong_parts = min(pieces) >= 0.45 and max(pieces) >= 0.55
        consistent = (sum(x >= 0.40 for x in pieces) >= 2 and max(pieces) >= 0.50
                      and min(pieces) >= 0.30)
        if strong_parts or (consistent and cosine >= 0.45):
            return "clause_agreement"
    return None
