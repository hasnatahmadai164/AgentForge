# 10. Retrieval Metrics

You cannot improve a retriever you do not measure. Implement the three metrics used most often to compare search results against a set of known relevant documents.

## Your task

Open `ex_retrieval_metrics.py` and replace every `raise NotImplementedError` with a working implementation. Do not edit the test file.

## Check your work

```bash
pytest exercises/10_retrieval_metrics -q
```

Run it before you start to see every test fail, then work through them one at a time.

## Hints

- `recall_at_k`: the share of relevant documents found in the first k results.
- `precision_at_k`: the share of the first k results that are relevant. When fewer than k results exist, divide by k anyway.
- `mean_reciprocal_rank`: for each query take `1 / position` of the first relevant result (position starts at 1, use 0 if none), then average over queries.
- Return 0.0 instead of dividing by zero.

## When you are done

Compare your version with `exercises/solutions/10_retrieval_metrics/ex_retrieval_metrics.py`. Yours does not have to match, it has to pass. If the two differ, think about which one is easier to read.
