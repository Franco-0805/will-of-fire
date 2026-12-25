"""Offline retrieval benchmark. Keep v1 labels fixed, including the difficult cases.

Call run(journal.search) or inject a compatible search function. A different corpus,
query, label or ranking cutoff requires a new fixture version.
"""

from contextlib import closing
import importlib
import sqlite3


FIXTURE = "mission-notes-v1"
LIMIT = 20
ORIGINAL = ("general", "coding", "precision")
HOLDOUT = ("product", "engineering")
SUITES = ORIGINAL + HOLDOUT

# Identities stay fixed even if the insertion order changes. Distractors include
# incidents with the same symptom but a different cause, or the same subsystem.
NOTES = (
    (1, "lesson", "The export stalls on old laptops. Stream rows instead of buffering the full workbook."),
    (2, "decision", "Keep the mobile signing certificate in the release vault under ios-distribution-2025."),
    (3, "lesson", "When storing a calendar selection, converting local midnight to UTC can roll it back one day. Save a date without a time."),
    (4, "scroll", "問い合わせフォームの送信が二重になる場合は、送信ボタンの連打を防ぐ。"),
    (5, "project", "客服工單的附件上限為 25 MiB，超過時引導使用者改貼雲端連結。"),
    (6, "decision", "Payments send the same notification more than once. Deduplicate by provider event ID before issuing a receipt."),
    (7, "lesson", "検索結果が古いときは全文検索の索引を作り直す。商品一覧のキャッシュは関係ない。"),
    (8, "lesson", "報表匯出成試算表時，客戶編號欄要指定為文字格式，才能保留開頭的零。"),
    (9, "scroll", "For staging database restores, run the db-restore-check playbook before opening access."),
    (10, "decision", "Dismissal of a modal must return keyboard focus to the control that opened it."),
    (11, "project", "通知メールの差出人を変更するには、送信元ドメインの本人確認が必要。"),
    (12, "lesson", "登入成功後又被導回登入頁時，檢查瀏覽器是否拒收跨站工作階段 Cookie。"),
    (13, "scroll", "夜間集計ジョブの手順書は集計班の共有フォルダーにある。"),
    (14, "lesson", "The first request after an idle period pays for loading the model. Warm the worker before accepting traffic."),
    (15, "project", "The Tokyo office switched its shared calendar to a Monday start. This does not change stored dates."),
    (16, "decision", "已送出的採購單若要改金額，須撤回後重新送審，不能沿用原有簽核。"),
    (17, "lesson", "討論串收到新訊息時若重新建立整個清單，捲動位置會重設。保留每則留言的固定識別碼。"),
    (18, "decision", "帳號停用後須立刻撤銷所有現有登入憑證，不能等到自然到期。"),
    (19, "scroll", "匯入失敗請先查閱資料字典第七版，再比對欄位順序。"),
    (20, "lesson", "画面を読み上げるとき、装飾用の画像は代替テキストを空にして無視させる。"),
    (21, "project", "Receipt emails can be resent manually from the order page if the buyer typed the wrong address."),
    (22, "decision", "既存の共有リンクを無効にするには、ファイルを削除せずに公開設定を非公開に戻す。"),
    (23, "lesson", "請求書の宛名に旧姓が残る場合は、利用者情報ではなく請求先の登録内容を更新する。"),
    (24, "lesson", "The nightly backup missed files added during compression. Snapshot the volume before archiving it."),
    (25, "decision", "Deleted accounts enter a thirty-day recovery window before permanent erasure."),
    (26, "lesson", "大量の画像を同時に読み込むと携帯端末のメモリが尽きる。表示範囲の写真だけ取得する。"),
    (27, "scroll", "資料庫查詢突然變慢時，先查看執行計畫，確認是否漏用了索引而逐列掃描整張表。"),
    (28, "project", "The mobile photo editor strips location metadata during upload to protect privacy."),
    (29, "decision", "有料プランを途中で解約しても、契約期間が終わるまでは機能を利用できる。"),
    (30, "lesson", "Opening the same draft in two tabs can silently overwrite edits. Reject stale revisions at save time."),
    (31, "project", "每次更新都要在測試環境驗證還原程序。備份檔一律保存九十天。"),
    (32, "decision", "目前只允許管理員邀請新成員，邀請連結兩天後失效。"),
    (33, "lesson", "A deployment can mix old HTML with new bundles. Keep the previous hashed assets available until caches expire."),
    (34, "scroll", "障害発生時の連絡先は緊急連絡網に記載。最初に当番へ電話する。"),
    (35, "lesson", "電波のない場所でも入力を失わないよう、下書きを端末に保存し、再接続時に同期する。"),
    (36, "decision", "Use a read replica for analytics so expensive reports cannot delay checkout transactions."),
    (37, "project", "文件改名後，舊網址會自動轉址三個月。"),
    (38, "lesson", "When the shopping cart shows duplicate items, inspect how anonymous and signed-in carts are merged."),
    (39, "lesson", "離職者の社内アカウントは人事台帳に登録された退職日の翌朝に停止する。"),
    (40, "scroll", "To rotate a leaked service credential, provision its replacement before revoking the old key."),
)

# Category, language of the query, query, single relevant note (None = abstain).
CASES = (
    ("literal", "en", "ios-distribution-2025", 2),
    ("literal", "zh-Hant", "客服工單的附件上限", 5),
    ("literal", "ja", "夜間集計ジョブの手順書", 13),
    ("literal", "en", "db-restore-check", 9),
    ("literal", "zh-Hant", "資料字典第七版", 19),
    ("literal", "ja", "障害発生時の連絡先", 34),
    ("paraphrase", "en", "Why do customers in Tokyo see yesterday's date after saving the form?", 3),
    ("paraphrase", "en", "The billing webhook retried and a buyer got two receipts. How do we prevent that?", 6),
    ("paraphrase", "en", "Where should the cursor go after someone presses Escape to close a dialog?", 10),
    ("paraphrase", "en", "Inference is slow only when nobody has used the service for a while. Any fix?", 14),
    ("paraphrase", "zh-Hant", "密碼明明對了，網頁卻一直叫我重新輸入帳密。", 12),
    ("paraphrase", "zh-Hant", "主管已經批准訂購，後來漲價了，還要再跑一次流程嗎？", 16),
    ("paraphrase", "zh-Hant", "滑到最底下看回覆，有人一發言畫面就跳回最上面。", 17),
    ("paraphrase", "ja", "音声で操作中に飾りのアイコンまで読まれてしまう。どう直す？", 20),
    ("paraphrase", "ja", "資料を残したまま、前に配ったURLからは見られないようにしたい。", 22),
    ("paraphrase", "ja", "結婚してプロフィールを直したのに、支払いの書類だけ昔の名前なのはなぜ？", 23),
    ("cross_language", "en", "Why does the spreadsheet drop leading zeros from customer numbers?", 8),
    ("cross_language", "en", "What should happen to active sessions when an administrator disables an account?", 18),
    ("cross_language", "en", "Can subscribers still use premium features after cancelling mid-month?", 29),
    ("cross_language", "zh-Hant", "誤刪自己的帳號，還有多少時間可以救回來？", 25),
    ("cross_language", "zh-Hant", "相簿裡的照片很多，手機一開就閃退。怎麼減少記憶體用量？", 26),
    ("cross_language", "zh-Hant", "同一篇草稿開了兩個分頁，怎樣避免後存的人蓋掉別人的修改？", 30),
    ("cross_language", "zh-Hant", "山區沒有網路時填寫的內容，要怎麼等到恢復連線再上傳？", 35),
    ("cross_language", "ja", "データベースの検索が急に遅くなった。全件走査の有無はどこで調べる？", 27),
    ("cross_language", "ja", "チームに人を招待できるのは誰？招待の有効期限も知りたい。", 32),
    ("cross_language", "ja", "リリース直後に古いページからスクリプトを取得できず、画面が真っ白になる。", 33),
    ("negative", "en", "What does a premium subscription cost per seat?", None),
    ("negative", "en", "How often should I replace a smoke detector battery?", None),
    ("negative", "zh-Hant", "有沒有開放客戶用手機號碼註冊帳號？", None),
    ("negative", "zh-Hant", "台北到台中的高鐵末班車幾點開？", None),
    ("negative", "ja", "請求書は何年間保存する義務がありますか？", None),
    ("negative", "ja", "美術館に飲み物を持ち込めますか？", None),
)


def _populate(con, notes):
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA temp_store=MEMORY")
    con.execute("""CREATE TABLE memories (
        id INTEGER PRIMARY KEY, mission TEXT, kind TEXT NOT NULL,
        body TEXT NOT NULL, created TEXT NOT NULL)""")
    con.executemany(
        "INSERT INTO memories (id, kind, body, created) VALUES (?, ?, ?, ?)",
        ((n, kind, body, f"2025-01-01T00:00:{n:02d}+00:00") for n, kind, body in notes),
    )
    con.commit()


def _metrics(rows):
    ranks = [r["rank"] for r in rows if r["expected_id"] is not None]
    negatives = [r for r in rows if r["expected_id"] is None]
    n = len(ranks)
    returned = sum(bool(r["predicted_ids"]) for r in rows)
    correct = sum(rank == 1 for rank in ranks)
    false = sum(bool(r["predicted_ids"]) for r in negatives)
    return {
        "cases": len(rows), "positives": n, "negatives": len(negatives),
        "correct_first": correct, "false_matches": false,
        "top1": correct / n if n else None,
        "first_result_precision": correct / returned if returned else None,
        "unanswered_positives": sum(not r["predicted_ids"] for r in rows if r["expected_id"] is not None),
        "recall_at_3": sum(rank <= 3 for rank in ranks if rank) / n if n else None,
        "mrr": sum(1 / rank for rank in ranks if rank) / n if n else None,
        "false_match_rate": false / len(negatives) if negatives else None,
    }


def fixture(suite):
    if suite == "general":
        return FIXTURE, NOTES, CASES
    if suite not in SUITES:
        raise ValueError("Unknown benchmark suite.")
    module = importlib.import_module(("." if __package__ else "") + suite + "_cases", __package__)
    return suite + "-notes-v1", module.NOTES, module.CASES


def compare(search):
    """Micro-average individual cases without mixing the suites' note pools."""
    modes = ("previous", "hybrid")
    reports = {key: run(search, modes, key) for key in SUITES}

    def aggregate(suites):
        return {mode: _metrics([row for key in suites
                                for row in reports[key]["modes"][mode]["predictions"]])
                for mode in modes}

    return {
        "reference": "f38c7ed",
        "original": aggregate(ORIGINAL), "holdout": aggregate(HOLDOUT),
        "all": aggregate(SUITES),
        "suites": {key: aggregate((key,)) for key in SUITES},
        "caveats": reports["general"]["caveats"],
    }


def format_comparison(report):
    """Print both denominators so stricter filtering cannot hide lost answers."""
    lines = [f"Will of Fire · {report['backend']} · baseline {report['reference']}",
             "                     First correct ↑     False matches ↓",
             "                     Before   After      Before   After"]

    def ratio(data, numerator, denominator):
        return f"{data[numerator]}/{data[denominator]}"

    for label in ("original", "holdout", "all"):
        group = report[label]
        fields = [ratio(group[m], key, denom) for key, denom in
                  (("correct_first", "positives"), ("false_matches", "negatives"))
                  for m in ("previous", "hybrid")]
        lines.append(f"{label.title():<21}{fields[0]:<9}{fields[1]:<11}{fields[2]:<9}{fields[3]}")
    lines.append("Synthetic retrieval only. Use --json before benchmark for per-suite metrics.")
    return "\n".join(lines) + "\n"


def run(search, modes=("keyword", "hybrid", "semantic"), suite="general"):
    """Evaluate a journal.search-compatible callable on the same fresh data per mode."""
    name, notes, cases = fixture(suite)
    categories = list(dict.fromkeys(case[0] for case in cases))
    positives = sum(case[3] is not None for case in cases)
    report = {
        "fixture": name,
        "limit": LIMIT,
        "counts": {"memories": len(notes), "cases": len(cases), "positives": positives,
                   "negatives": len(cases) - positives},
        "caveats": [
            "Small, synthetic, manually labeled fixture. Scores do not predict real project accuracy.",
            "Each positive has one target. Top-1, recall@3 and MRR@20 exclude negatives. "
            "A missing target scores zero. Other plausible results receive no credit.",
            "First-result precision counts correct top results over all queries returning any result.",
            "Any returned note counts as a false match for an unanswerable query. "
            "Rates with no eligible cases are null.",
        ],
        "modes": {},
    }
    for mode in modes:
        predictions = []
        with closing(sqlite3.connect(":memory:")) as con:
            _populate(con, notes)
            for i, (category, language, query, expected) in enumerate(cases, 1):
                found = search(con, query, kind=None, limit=LIMIT, history=False, mode=mode)
                ids = [r["id"] for r in found[:LIMIT]]
                predictions.append({
                    "case": i, "category": category, "language": language, "query": query,
                    "expected_id": expected, "predicted_ids": ids,
                    "rank": ids.index(expected) + 1 if expected is not None and expected in ids else None,
                })
        report["modes"][mode] = {
            **_metrics(predictions),
            "categories": {
                name: _metrics([r for r in predictions if r["category"] == name])
                for name in categories
            },
            "predictions": predictions,
        }
    return report


def workflow_checks():
    """Exercise reflection and its review gates independently of the retrieval fixture."""
    from types import SimpleNamespace

    if __package__:
        from . import journal, reflection, strategy
    else:
        import journal
        import reflection
        import strategy

    signal = "Roundtrip lost the leading zero in 007"
    step = "Parse identifiers as strings"
    checks = {}
    with closing(sqlite3.connect(":memory:")) as con, con:
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA temp_store=MEMORY")
        con.execute("PRAGMA foreign_keys=ON")
        con.executescript(journal.SCHEMA)

        def incident(title, attempt):
            item = journal.start(con, title, "benchmark", strategy.plan(title))
            failure = SimpleNamespace(command="fail", attempt=attempt, reason=signal, next=step)
            journal.change(con, failure, item)
            return reflection.reflect(con, item["id"])

        def matches():
            return journal.search(con, signal, kind="rule", mode="keyword")

        first = incident("Debug customer import", "Infer column types")
        checks["failure_recorded"] = (
            len(first["failures"]) == 1 and first["failures"][0]["evidence"] == signal
            and journal.mission(con, first["mission"])["failures"] == 1
        )
        pending = reflection.rules(con, "pending")
        checks["pending_rule_hidden"] = (
            len(pending) == 1 and pending[0]["mission"] == first["mission"] and not matches()
        )
        checks["approval_requires_evidence"] = False
        if pending:
            try:
                reflection.review(con, pending[0]["id"], "approve")
            except ValueError:
                checks["approval_requires_evidence"] = (
                    reflection.rules(con, "pending") == pending and not matches()
                )

        second = incident("Debug archive export", "Convert IDs to integers")
        checks["cross_mission_recurrence"] = any(
            group["count"] == 2 and group["signal"] == signal and
            any(e["mission"] == first["mission"] for e in group["related_events"])
            for group in second["patterns"]
        )
        checks["approved_rule_found"] = checks["revoked_rule_hidden"] = False
        if second["rules"]:
            ident = second["rules"][0]["id"]
            proof = "Fixture 007 and control 123 preserved as text."
            approved = reflection.review(con, ident, "approve", proof)
            hits = matches()
            checks["approved_rule_found"] = (
                approved["status"] == "approved" and len(hits) == 1
                and hits[0]["body"] == approved["body"]
            )
            reflection.review(con, ident, "revoke", "Import format changed.")
            revoked = reflection.rules(con, "revoked")
            checks["revoked_rule_hidden"] = (
                not matches() and any(r["id"] == ident and r["evidence"] == proof for r in revoked)
            )

        # Recover the first mission's latest step, not the other mission's or a stale retry.
        followup = "Check the archived customer list"
        checkpoint = SimpleNamespace(command="checkpoint", done="Retained identifier text",
                                     evidence="007 remained 007", next=followup)
        journal.change(con, checkpoint, journal.mission(con, first["mission"]))
        resumed = reflection.reflect(con, first["mission"])
        checks["next_step_recovered"] = (
            followup in resumed["next_action"] and step not in resumed["next_action"]
        )
    return {"passed": sum(checks.values()), "total": len(checks), "checks": checks}
