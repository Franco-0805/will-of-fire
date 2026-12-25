"""Deterministic mission planning. A plan suggests work and grants no authority."""

import re
import unicodedata


# Highest matching scope wins. ASCII boundaries also match English inside CJK text.
_RULES = (
    ("S", "high impact",
     r"(?<![a-z])(?:prod(?:uction)?|irreversible|outage|data loss|security incident|disaster recovery)(?![a-z])"
     r"|本番|生產環境|生产环境|正式環境|线上环境|線上環境|不可逆|資料遺失|数据丢失|資安事件|安全事件"),
    ("A", "system change",
     r"(?<![a-z])(?:architectures?|redesign|rewrite|migrat(?:e|ion|ing)s?|distributed|cross[- ]service|multi[- ]repo|system[- ]wide)(?![a-z])"
     r"|アーキテクチャ|再設計|移行|分散システム|全面重構|全面重构|架構|架构|遷移|迁移|分散式|分布式|跨服務|跨服务"),
    ("B", "implementation or integration",
     r"(?<![a-z])(?:implement|build|features?|integrat(?:e|ion)|refactor|debug|diagnose|api|end[- ]to[- ]end)(?![a-z])"
     r"|実装|連携|リファクタリング|原因調査|機能|實作|實現|实现|開發|开发|建置|構建|构建|功能|整合|集成|重構|重构|排查"),
    ("D", "small editorial change",
     r"(?<![a-z])(?:typos?|spelling|punctuation|whitespace|formatting|rename|grammar)(?![a-z])"
     r"|誤字|脱字|誤植|表記ゆれ|名前変更|錯字|错字|標點|标点|拼寫|拼写|重新命名|重命名|格式化"),
)

_COMPONENTS = (
    r"front[- ]?end|前端|フロントエンド",
    r"back[- ]?end|後端|后端|バックエンド",
    r"database|資料庫|数据库|データベース",
    r"mobile app|行動應用|移动应用|モバイルアプリ",
)

# Strategy, independent responsibilities, retry ceiling, acceptance checks.
_PLANS = {
    "D": ("Make the smallest requested edit.", ("Editor",), 2,
          ("Review the changed lines for unintended edits.",)),
    "C": ("Complete one bounded task and check the result.", ("Owner",), 2,
          ("Compare the result with the request.", "Check a relevant edge case.")),
    "B": ("Reproduce or define the target behavior, then implement in steps.", ("Implementer",), 3,
          ("Exercise the target behavior.", "Run relevant regression checks.")),
    "A": ("Agree on interfaces, split independent work, then integrate.",
          ("Designer", "Implementer", "Reviewer"), 4,
          ("Verify each component.", "Check the integrated result against the requirements.")),
    "S": ("Assess impact and recovery in parallel. Stage changes only with authorization.",
          ("Coordinator", "Risk reviewer", "Validation lead"), 5,
          ("Confirm scope and authorization.", "Check the recovery plan.",
           "Validate in isolation before any live change.")),
}


def _estimate(title: str):
    text = unicodedata.normalize("NFKC", title).casefold()
    count = sum(bool(re.search(pattern, text)) for pattern in _COMPONENTS)
    for grade, label, pattern in _RULES:
        if (grade == "A" and count >= 3) or (grade == "B" and count >= 2):
            return grade, f"Scope spans {count} distinct components."
        match = re.search(pattern, text)
        if match:
            return grade, f"Matched {label} keyword '{match.group()}'."
    return "C", "No specific size or risk signal. Start with one bounded task."


def plan(title: str, grade: str = "auto") -> dict:
    """Suggest an English plan. A caller may override the estimated grade."""
    if not isinstance(title, str) or not title.strip():
        raise ValueError("A nonempty mission title is required.")
    grade = grade.strip().upper() if isinstance(grade, str) else ""
    if grade == "AUTO":
        grade, reason = _estimate(title)
    elif grade in _PLANS:
        reason = f"Manual grade override ({grade})."
    else:
        raise ValueError("Grade must be auto, S, A, B, C or D.")
    strategy, roles, limit, checks = _PLANS[grade]
    return dict(grade=grade, strategy=strategy, roles=list(roles), retry_limit=limit,
                reason=reason, checks=list(checks))
