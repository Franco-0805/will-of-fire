# Will of Fire · Retrieval and workflow checks

[English](../README.md) · [日本語](../README.ja.md) · [繁體中文](../README.zh-Hant.md)

A teammate saved a note in one language. Someone else asks about the same issue in another. Will the right note come back first? What if the note only sounds relevant?

## Reproduce the comparison

From the source folder, run the following commands. No project, API key or network is required. The last two commands use vectors if you completed [model setup](cli.md#optional-local-model) for this Python interpreter. Check the returned `backend` before comparing runs.

```sh
WILL_OF_FIRE_LITE=1 python3 -B scripts/fire.py benchmark
WILL_OF_FIRE_LITE=1 python3 -B scripts/fire.py benchmark --suite coding
python3 -B scripts/fire.py --json benchmark
python3 -B scripts/fire.py --json benchmark --suite coding
```

Each mode starts with the same synthetic notes in a fresh in-memory SQLite database. The benchmark bypasses project discovery and never reads project memory. JSON includes each query, expected ID, predicted IDs, rank and scores by category. The short report omits individual results.

- [General v1](../scripts/benchmark.py) contains 40 notes and 32 questions in English, Japanese and Traditional Chinese. Six questions use literal terms, ten use paraphrases, ten cross languages and six have no answer. We used this suite during development to check the effect of filtering weak keyword matches.
- [Coding v1](../scripts/coding_cases.py) contains 28 notes and 24 independently drafted questions. English, Japanese, Simplified Chinese and Traditional Chinese each have one literal query, two cross-language queries, one paraphrase and two unanswerable questions. This second suite was scored after the ranking design was fixed.

## Measured results

Local CPU run with Python 3.13, NumPy 2.5.5, ONNX Runtime 1.32.0 and tokenizers 0.23.3. The optional encoder was the [quantized multilingual MiniLM model](https://huggingface.co/Xenova/paraphrase-multilingual-MiniLM-L12-v2/tree/2c4055b12046f11709e9df2c122e59ffbdc2f900). Versions and CPU kernels can affect borderline scores.

| General v1 | First result | Top three | MRR@20 | False matches ↓ |
| --- | ---: | ---: | ---: | ---: |
| Original keywords | 6/26 | 8/26 | 0.256 | 4/6 |
| Glossary alone | 0/26 | 0/26 | 0.000 | 0/6 |
| Hybrid without vectors | 6/26 | 6/26 | 0.231 | 0/6 |
| Vectors alone | 16/26 | 16/26 | 0.615 | 1/6 |
| Hybrid with vectors | 16/26 | 17/26 | 0.635 | 1/6 |

| Coding v1 | First result | Top three | MRR@20 | False matches ↓ |
| --- | ---: | ---: | ---: | ---: |
| Original keywords | 8/16 | 10/16 | 0.563 | 8/8 |
| Glossary alone | 1/16 | 1/16 | 0.063 | 2/8 |
| Hybrid without vectors | 5/16 | 5/16 | 0.313 | 2/8 |
| Vectors alone | 12/16 | 12/16 | 0.750 | 3/8 |
| Hybrid with vectors | 13/16 | 13/16 | 0.813 | 4/8 |

The first three metrics use answerable queries only. A query has one labeled target. MRR@20 averages its reciprocal rank, with zero for a missing target. A false match means any returned note for an unanswerable question, even if the note concerns a related subject. Lower is better in the final column.

In the coding set, hybrid search with vectors put the labeled note first on seven of eight cross-language queries. It still returned a note for half the questions with no answer. The default lightweight hybrid filtered out many weak matches and missed some useful ones. Try `--mode keyword` for a broad search, especially for a fragment of an error message. Always inspect the underlying evidence.

## What the workflow checks measure

The same report runs seven checks in a separate synthetic journal. They cover failure capture, keeping pending rules out of searches, denying approval without evidence, detecting recurrence across missions, finding approved rules, hiding revoked rules and recovering the last checkpoint's next step. All seven passed in the reference run. The checks use simulated review decisions and never change your project.

These are small tests of retrieval and journal behavior. They cannot establish how often an agent will complete real work, whether a rule is correct, or how much time it saves. To measure those outcomes, compare equivalent tasks in separate fresh sessions with and without memory. Keep the model, tool access, starting files and acceptance tests fixed. Record completion, repeated failed approaches, corrections and verification failures. Report misses and sample sizes alongside any improvement.
