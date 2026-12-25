"""Explainable multilingual retrieval, with optional local sentence embeddings."""
from functools import lru_cache
import hashlib
import heapq
import json
import math
import os
from pathlib import Path
import re
import sys
import unicodedata

if __package__:
    from . import relevance, setup_model as model
else:
    import relevance
    import setup_model as model

MODES = ("keyword", "concept", "semantic", "hybrid", "dense", "broad")
# A similarity is not a probability. Suppress weak nearest neighbours.
MIN_SIMILARITY = 0.48
QUESTION_WORDS = frozenset(
    "what why when which how where who did can could would should does do is am was "
    "are were has have had as an or from this that there it its our we at by you my".split())
_model_failed = False


def enabled():
    return (not _model_failed and os.getenv("WILL_OF_FIRE_LITE") != "1"
            and (model.RUNTIME / "ready").is_file())


def backend():
    return "multilingual-MiniLM-L12-v2-int8" if enabled() else "offline-concepts"


def _normalize(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


@lru_cache(maxsize=1)
def _lexicon():
    raw = json.loads(Path(__file__).with_name("concepts.json").read_text(encoding="utf-8"))
    patterns = []
    for topic, phrases in raw.items():
        variants = []
        for phrase in phrases:
            phrase = _normalize(phrase)
            escaped = re.escape(phrase)
            if phrase[0].isascii() and phrase[0].isalnum():
                escaped = r"(?<![a-z0-9])" + escaped
            if phrase[-1].isascii() and phrase[-1].isalnum():
                escaped += r"(?![a-z0-9])"
            variants.append(escaped)
        patterns.append((topic, re.compile("|".join(variants))))
    return patterns


@lru_cache(maxsize=2048)
def concepts(text):
    text = _normalize(text)
    return frozenset(topic for topic, pattern in _lexicon() if pattern.search(text))


@lru_cache(maxsize=1)
def _encoder():
    # Only load weights from this user's verified installation, never from a project.
    for name in model.FILES:
        model.checked(model.HOME / name)
    sys.path.insert(0, str(model.RUNTIME))
    try:
        import numpy as np
        import onnxruntime as ort
        from tokenizers import Tokenizer
    finally:
        sys.path.pop(0)
    ort.disable_telemetry_events()
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    opts.inter_op_num_threads = 1
    try:
        session = ort.InferenceSession(str(model.HOME / "model_quantized.onnx"), opts,
                                       providers=["CPUExecutionProvider"])
        tokenizer = Tokenizer.from_file(str(model.HOME / "tokenizer.json"))
    except Exception as error:  # Native libraries use their own exception types.
        raise RuntimeError("Could not load model files.") from error
    tokenizer.enable_truncation(max_length=128)
    tokenizer.enable_padding(pad_id=1, pad_token="<pad>")
    return np, session, tokenizer


def encode(batch):
    np, session, tokenizer = _encoder()
    encoded = tokenizer.encode_batch(batch)
    ids = np.array([t.ids for t in encoded], dtype=np.int64)
    mask = np.array([t.attention_mask for t in encoded], dtype=np.int64)
    try:
        output = session.run(None, {"input_ids": ids, "attention_mask": mask,
                                    "token_type_ids": np.zeros_like(ids)})[0]
    except Exception as error:
        raise RuntimeError("Local embedding failed.") from error
    vectors = (output * mask[:, :, None].astype(np.float32)).sum(axis=1)
    return vectors / np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-9)


def _key(text):
    return hashlib.sha256((model.REV + text).encode("utf-8")).hexdigest()


def _cache(con):
    return con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='fire_vectors'").fetchone()


def _chunks(items, size=16):
    for i in range(0, len(items), size):
        yield items[i:i + size]


def index(con, records):
    """Materialize only stored records, never query strings. Caller owns transaction."""
    if not enabled():
        raise ValueError("Run scripts/setup_model.py --install before indexing.")
    try:
        return _index(con, records)
    except (ImportError, RuntimeError, OSError, ValueError) as error:
        raise ValueError("Could not build embeddings. Check the local model setup.") from error


def _index(con, records):
    con.execute("CREATE TABLE IF NOT EXISTS fire_vectors(key TEXT PRIMARY KEY, vector BLOB NOT NULL)")
    texts = {_key(r["body"]): r["body"] for r in records}
    existing = {row[0] for row in con.execute("SELECT key FROM fire_vectors")}
    missing = [key for key in texts if key not in existing]
    for batch in _chunks(missing):
        vectors = encode([texts[key] for key in batch])
        con.executemany("INSERT INTO fire_vectors VALUES(?,?)",
                        [(key, v.astype("<f4").tobytes()) for key, v in zip(batch, vectors)])
    con.executemany("DELETE FROM fire_vectors WHERE key=?", [(k,) for k in existing - texts.keys()])
    return {"backend": backend(), "indexed": len(texts), "added": len(missing)}


@lru_cache(maxsize=2048)
def _recent(text):
    return encode([text])[0]


@lru_cache(maxsize=32)
def _batch(texts):
    return encode(list(texts))


def similarities(con, query, records):
    np, _, _ = _encoder()
    target = _recent(query)
    stored = _cache(con)
    result = []
    for batch in _chunks(records):
        vecs, missing = {}, []
        for row in batch:
            body = row["body"]
            cached = stored and con.execute("SELECT vector FROM fire_vectors WHERE key=?", (_key(body),)).fetchone()
            if cached and isinstance(cached[0], bytes) and len(cached[0]) == 384 * 4:
                vecs[body] = np.frombuffer(cached[0], dtype="<f4")
            elif body not in missing:
                missing.append(body)
        if missing:
            vecs.update(zip(missing, _batch(tuple(missing))))
        for row in batch:
            similarity = float(target @ vecs[row["body"]])
            result.append(max(0.0, min(1.0, similarity)) if math.isfinite(similarity) else 0.0)
    return result


# A reference to a particular error code is stronger than topic similarity.
# Ordinary numbers in prose (e.g. dates or durations) are deliberately excluded.
_CODES = re.compile(r"(?<![a-z0-9_])(?:http\s*[-:]?\s*([1-5][0-9]{2})|"
                    r"sqlstate\s*[:=]?\s*([0-9a-z]{5})|((?:err|e)_[a-z0-9_]+))(?![a-z0-9_])")
_WORD = re.compile(r"[a-z0-9]+")
_SEPARATOR = re.compile(r"[，,、。！？!?；;\n]+|\.\s+")
# Minimum evidence to use a local vector on its own or to inspect a passage.
STRONG_SIMILARITY = 0.55
PASSAGE_MIN = 0.45
PASSAGE_SUPPORT = 0.60


# Check for the requested kind of measurement, not just a shared subject.
# A record may also explicitly state that no limit applies.
_UNLIMITED = re.compile(r"\b(?:unlimited|indefinitely|no limit|no expiry|never expires)\b|"
                        r"无限|無限|不限|不設限|無期限|永久|無制限|制限なし")
_NUMBER = (r"(?:\d{1,12}(?:[.,]\d{1,12})?|[零一二三四五六七八九十百千萬万兩两半]{1,12}|"
           r"\b(?:one|two|three|four|five|six|seven|eight|nine|ten|twelve|"
           r"fifteen|twenty|thirty|sixty|ninety|hundred|half|a|an))[-\s]*")
_DURATION = (r"(?:ms\b|milliseconds?\b|seconds?\b|minutes?\b|hours?\b|days?\b|"
             r"weeks?\b|months?\b|years?\b|[秒分时時天日周週年月]|小時|小时|個月|个月|か月|ヶ月)")
_MEASUREMENTS = (
    (re.compile(r"\bhow (?:long (?:does|do|can|will|should|until|before|after)|much time)\b|\bhow many " + _DURATION +
                r"|多久|多[长長][时時][间間]|(?:多少|[幾几何])(?:分[鐘钟]?|小[时時]|天|日|年|秒|時間|個月|个月)"
                r"|どれくらいの時間|どのくらいの期間"),
     re.compile(_NUMBER + _DURATION + r"|\b(?:daily|weekly|monthly|yearly|hourly)\b|每天|每週|每周|每月|每年|毎日|毎月")),
    (re.compile(r"\bhow many pixels\b|(?:多少|[幾几何]個?)(?:像素|畫素|ピクセル)"),
     re.compile(_NUMBER + r"(?:px\b|pixels?\b|像素|畫素|ピクセル)")),
    (re.compile(r"\bhow (?:much does .{0,100} cost|much is .{0,100} per )|多少钱|多少錢|いくら"),
     re.compile(r"[$€£¥￥]|\b(?:usd|eur|twd|jpy|dollars?|free)\b|元|円|免费|免費|無料")),
)


def _required_units(needle):
    return [units for request, units in _MEASUREMENTS if request.search(needle)]


def _codes(text):
    return {value for groups in _CODES.findall(text) for value in groups if value}


def _phrase(needle):
    # Keep CJK substring support but never match "API" inside "capital".
    prefix = r"(?<![a-z0-9])" if needle and _WORD.match(needle) else ""
    suffix = r"(?![a-z0-9])" if needle and _WORD.match(needle[-1]) else ""
    return re.compile(prefix + re.escape(needle) + suffix)


@lru_cache(maxsize=256)
def _alias_query(text):
    """A direct glossary lookup is different from a question that mentions a topic."""
    return frozenset(name for name, pattern in _lexicon() if pattern.fullmatch(text.strip(" ?!。！？")))


def _passages(query, records, cosines):
    """Recheck a bounded number of borderline notes against their individual clauses."""
    best = heapq.nlargest(5, (i for i, c in enumerate(cosines)
                              if PASSAGE_MIN <= c < STRONG_SIMILARITY), key=cosines.__getitem__)
    fragments = []
    for i in best:
        pieces = [s.strip() for s in _SEPARATOR.split(records[i]["body"]) if len(s.strip()) >= 6]
        if len(pieces) >= 2:
            fragments.extend((i, piece) for piece in pieces[:6])
    scores = {}
    if fragments:
        target = _recent(query)
        for batch in _chunks(fragments):
            vectors = _batch(tuple(piece for _, piece in batch))
            for (i, _), vector in zip(batch, vectors):
                score = float(target @ vector)
                if math.isfinite(score):
                    scores[i] = max(scores.get(i, 0.0), min(score, 1.0))
    return scores


def _clause_support(query, records, cosines):
    """Compare distinct pieces of a multipart question with a bounded shortlist."""
    parts = list(dict.fromkeys(p.strip() for p in _SEPARATOR.split(query) if len(p.strip()) >= 6))[:4]
    if len(parts) < 2:
        return {}
    top = heapq.nlargest(4, (i for i, c in enumerate(cosines) if c >= 0.27),
                         key=cosines.__getitem__)
    if not top:
        return {}
    queries = _batch(tuple(parts))
    # Also include the whole record. A single clause may support two questions.
    items = []
    for i in top:
        text = records[i]["body"]
        pieces = [p.strip() for p in _SEPARATOR.split(text) if len(p.strip()) >= 6]
        items.extend((i, part) for part in dict.fromkeys([text] + pieces[:5]))
    scores = {i: [0.0] * len(parts) for i in top}
    for batch in _chunks(items):
        vectors = _batch(tuple(text for _, text in batch))
        for (i, _), sims in zip(batch, vectors @ queries.T):
            scores[i] = [max(old, min(1.0, float(new))) if math.isfinite(new) else old
                         for old, new in zip(scores[i], sims)]
    return scores


def _evidence(literal, codes, query_terms, shared, common, aliases, alias_terms, cosine, passage, lead):
    """Choose a reason for surfacing this result, or abstain."""
    if literal:
        return "phrase"
    if codes:
        return "error_code"
    if common & aliases:
        return "glossary_lookup"
    if cosine >= STRONG_SIMILARITY:
        return "vector"
    if cosine >= PASSAGE_MIN and passage >= PASSAGE_SUPPORT:
        return "supporting_passage"
    if cosine >= 0.50 and lead >= 0.10:
        return "distinct_vector"
    if len(common) >= 2:
        return "multiple_concepts"
    # Adjacent CJK bigrams often describe a single word. A lone broad alias
    # such as "containers" should not be enough evidence for a full question.
    if common and len(query_terms) > 2 and shared <= alias_terms:
        return None
    words = {t for t in shared if _WORD.fullmatch(t)}
    informative = {t for t in words if len(t) >= 4 or any(c.isdigit() for c in t)}
    coverage = len(shared) / max(1, len(query_terms))
    if len(informative) >= 2 or (informative and len(shared - words) >= 2):
        return "multiple_terms"
    if len(shared) >= 2 and coverage >= 0.30:
        return "term_coverage"
    if shared and shared == query_terms:
        return "all_terms"
    if common and len(query_terms) <= 2 and len(shared) >= 1:
        return "short_concept"
    return None


def rank(con, query, records, terms, limit, mode, diagnostics=None):
    global _model_failed
    previous = mode == "previous"
    if previous:
        mode = "hybrid"
    if mode not in MODES:
        raise ValueError("Unknown retrieval mode.")
    if mode == "dense" and not enabled():
        raise ValueError("Dense search requires scripts/setup_model.py --install.")
    needle, query_terms = _normalize(query), terms(query)
    if not needle:
        raise ValueError("Provide a nonempty search query.")
    if not records:
        return []
    query_topics = concepts(needle) if mode in ("concept", "hybrid", "semantic", "broad") else set()
    use_model = mode in ("hybrid", "semantic", "dense", "broad") and enabled()
    if mode in ("hybrid", "broad"):
        query_terms -= QUESTION_WORDS
    phrase, codes = _phrase(needle), _codes(needle)
    units = _required_units(needle) if mode == "hybrid" else []
    aliases = _alias_query(needle) if mode == "hybrid" and query_topics else set()
    alias_terms = set()
    if query_topics and mode == "hybrid":
        for name, pattern in _lexicon():
            if name in query_topics:
                for hit in pattern.finditer(needle):
                    alias_terms.update(terms(hit.group()))
    advanced = mode == "hybrid" and not previous
    request = relevance.Request(needle) if advanced else None
    passages, clauses = {}, {}
    if use_model:
        try:
            cosines = similarities(con, query, records)
            if mode == "hybrid":
                passages = _passages(query, records, cosines)
                if advanced:
                    clauses = _clause_support(query, records, cosines)
        except (ValueError, ImportError, RuntimeError, OSError) as error:
            if mode == "dense":
                raise ValueError("Could not load local embeddings. Check the model setup.") from error
            _model_failed = True
            print("Local model unavailable. Falling back to offline concepts.", file=sys.stderr)
            use_model = False
            passages, clauses = {}, {}
    if not use_model:
        cosines = [0.0] * len(records)
    runner_up = heapq.nlargest(2, cosines)[-1]
    outlier = relevance.outlier(cosines) if advanced and use_model else None
    matches = []
    rejected = {}

    def reject(reason):
        rejected[reason] = rejected.get(reason, 0) + 1

    for i, (row, cosine) in enumerate(zip(records, cosines)):
        body = row["body"]
        norm = _normalize(body)
        literal = bool(phrase.search(norm)) if mode == "hybrid" else needle in norm
        shared = query_terms & terms(body)
        topics = concepts(body) if query_topics else set()
        common = query_topics & topics
        sparse = len(common) / math.sqrt(len(query_topics) * len(topics)) if common else 0.0
        dense = cosine if cosine >= MIN_SIMILARITY else 0.0
        reason = mode
        operations, symbols, product = [], [], []
        if mode == "keyword":
            score = len(shared) + (len(query_terms) + 1 if literal else 0)
        elif mode == "dense":
            score = dense
        elif mode == "concept":
            score = sparse
        elif mode == "semantic":
            score = dense if use_model else sparse
        elif mode == "broad":
            # Keep the original v1 hybrid baseline for explicit wider searches.
            coverage = len(shared) / max(len(query_terms), 1)
            if not (literal or common or dense) and len(query_terms) > 2:
                if len(shared) < 2 or coverage < 0.25:
                    reject("weak_signal")
                    continue
            score = 4.0 if literal else 0.75 * coverage + sparse + 1.5 * dense
        else:
            if codes and not codes.issubset(_codes(norm)):
                reject("different_code")
                continue
            if units and not _UNLIMITED.search(norm) and not all(pattern.search(norm) for pattern in units):
                reject("missing_measurement")
                continue
            reason = _evidence(literal, codes, query_terms, shared, common, aliases, alias_terms,
                               cosine, passages.get(i, 0), cosine - runner_up)
            if use_model and reason == "multiple_terms" and cosine < 0.35 and len(shared) * 4 < len(query_terms):
                reason = None
            coverage = len(shared) / max(len(query_terms), 1)
            if advanced and not literal:
                conflict, operations, symbols = request.check(norm)
                if conflict:
                    reject(conflict)
                    continue
                if request.topics:
                    product = sorted(request.topics & relevance.topics(norm))
                    if product and not reason and (not use_model or cosine >= 0.35):
                        reason = "product_topic"
                if (use_model and reason == "multiple_terms" and cosine < 0.40
                        and not symbols and coverage < 0.50):
                    reason = None
                if not reason:
                    reason = relevance.recover(
                        operations, symbols, request.question, cosine, cosine - runner_up,
                        i == outlier, clauses.get(i, []), shared, coverage)
            if not reason:
                reject("topic_only" if common else "weak_signal")
                continue
            # Keep secondary signals small. A shared word must not outweigh a
            # substantially closer semantic result from another language.
            if len(shared) == 1 and len(query_terms) > 2:
                coverage = 0.0
            score = 4.0 if literal else (cosine + 0.25 * coverage + 0.18 * sparse
                                         + 0.25 * passages.get(i, 0) + 0.50 * bool(codes))
            if advanced and not literal:
                score += 0.30 * min(3, len(symbols)) + 0.08 * min(2, len(operations)) + 0.15 * bool(product)
                if i in clauses:
                    score += 0.10 * (min(clauses[i]) + sum(clauses[i]) / len(clauses[i]))
        if score <= 0:
            reject("weak_signal")
            continue
        result = dict(row)
        result["score"] = round(score, 5)
        result["match"] = {"literal": literal, "shared_terms": sorted(shared)[:8],
                           "concepts": sorted(common), "cosine": round(cosine, 4) if use_model else None,
                           "basis": reason}
        if advanced:
            result["match"].update(operations=operations, identifiers=symbols, product_topics=product)
            if i in clauses:
                result["match"]["clause_cosines"] = [round(v, 4) for v in clauses[i]]
        if i in passages:
            result["match"]["passage_cosine"] = round(passages[i], 4)
        matches.append((score, row["created"], row["source"], row["id"], result))
    if diagnostics is not None:
        diagnostics.update(rejected=rejected, qualifying=len(matches))
    return [r[-1] for r in heapq.nlargest(limit, matches)]
