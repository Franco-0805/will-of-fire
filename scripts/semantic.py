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
    from . import setup_model as model
else:
    import setup_model as model

MODES = ("keyword", "concept", "semantic", "hybrid", "dense")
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


def rank(con, query, records, terms, limit, mode):
    if mode not in MODES:
        raise ValueError("Unknown retrieval mode.")
    if mode == "dense" and not enabled():
        raise ValueError("Dense search requires scripts/setup_model.py --install.")
    if not records:
        return []
    needle, query_terms = _normalize(query), terms(query)
    query_topics = concepts(needle) if mode in ("concept", "hybrid", "semantic") else set()
    use_model = mode in ("hybrid", "semantic", "dense") and enabled()
    if mode == "hybrid":
        query_terms -= QUESTION_WORDS
    if use_model:
        try:
            cosines = similarities(con, query, records)
        except (ValueError, ImportError, RuntimeError, OSError) as error:
            if mode == "dense":
                raise ValueError("Could not load local embeddings. Check the model setup.") from error
            global _model_failed
            _model_failed = True
            print("Local model unavailable. Falling back to offline concepts.", file=sys.stderr)
            use_model = False
    if not use_model:
        cosines = [0.0] * len(records)
    matches = []
    for row, cosine in zip(records, cosines):
        body = row["body"]
        literal = needle in _normalize(body)
        shared = query_terms & terms(body)
        topics = concepts(body) if query_topics else set()
        common = query_topics & topics
        sparse = len(common) / math.sqrt(len(query_topics) * len(topics)) if common else 0.0
        dense = cosine if cosine >= MIN_SIMILARITY else 0.0
        if mode == "keyword":
            # The pre-upgrade ranking, including its original tie-breaks.
            score = len(shared) + (len(query_terms) + 1 if literal else 0)
        elif mode == "dense":
            score = dense
        elif mode == "concept":
            score = sparse
        elif mode == "semantic":
            score = dense if use_model else sparse
        else:
            coverage = len(shared) / max(len(query_terms), 1)
            # A stray word or CJK pair in a long question is weak evidence.
            # Short lookups and exact substrings should still work for identifiers.
            if not (literal or common or dense) and len(query_terms) > 2:
                if len(shared) < 2 or coverage < 0.25:
                    continue
            score = 4.0 if literal else 0.75 * coverage + sparse + 1.5 * dense
        if score > 0:
            result = dict(row)
            result["score"] = round(score, 5)
            result["match"] = {"literal": literal, "shared_terms": sorted(shared)[:8],
                               "concepts": sorted(common), "cosine": round(cosine, 4) if use_model else None}
            matches.append((score, row["created"], row["source"], row["id"], result))
    return [r[-1] for r in heapq.nlargest(limit, matches)]
