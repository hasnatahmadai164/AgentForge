# 01. Reciprocal Rank Fusion

Hybrid search runs a keyword search and a vector search, then merges the two ranked lists. Reciprocal rank fusion (RRF) is the simplest merge that works well. Each document gets `1 / (k + rank)` from every list it appears in, with rank starting at 1, and the scores are added up.

## Your task

Open `ex_rrf_fusion.py` and replace every `raise NotImplementedError` with a working implementation. Do not edit the test file.

## Check your work

```bash
pytest exercises/01_rrf_fusion -q
```

Run it before you start to see every test fail, then work through them one at a time.

## Hints

- Documents that appear in several lists should rise to the top.
- When two documents have the same score, keep the one that showed up first.
- A `defaultdict(float)` makes the scoring short.

## When you are done

Compare your version with `exercises/solutions/01_rrf_fusion/ex_rrf_fusion.py`. Yours does not have to match, it has to pass. If the two differ, think about which one is easier to read.
