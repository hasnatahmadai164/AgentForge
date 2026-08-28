# Exercises

The `exercises/` folder is for practice. Each exercise gives you a function or class with the body missing, a test file, and a short README with hints. Your job is to make the tests pass.

## How to work

```bash
pytest exercises/01_rrf_fusion
```

You will see failures with `NotImplementedError`. Open `exercises/01_rrf_fusion/ex_rrf_fusion.py`, write the code, run the tests again. Do not edit the test files, they are the specification.

To run all of them:

```bash
make exercises
```

Reference solutions are in `exercises/solutions/NN_name/`. Try first, then compare. Yours does not need to look the same, it needs to pass and be easy to read.

## The list

| # | Topic | You practice |
| --- | --- | --- |
| 01 | Reciprocal rank fusion | merging ranked lists for hybrid search |
| 02 | Chunk splitter | windows, overlap and off by one errors |
| 03 | PII redactor | regular expressions and what not to match |
| 04 | Safe calculator | walking an `ast` instead of calling `eval` |
| 05 | Rate limiter | sliding windows and injectable clocks |
| 06 | Retry with backoff | exponential delays and injectable sleep |
| 07 | Reflection loop | a LangGraph loop with a hard round limit |
| 08 | Validated tool | LangChain tools that return errors as text |
| 09 | JSON extraction | pulling an object out of a model reply |
| 10 | Retrieval metrics | recall, precision and reciprocal rank |

They go from plain Python to LangGraph. 01 to 06 and 09 to 10 need no model at all. 07 uses the scripted fake model, so it does not need a key either.

## For teachers

`make check-solutions` runs the same tests against the reference solutions. CI does this on every change, so an exercise whose tests cannot be satisfied is caught right away. `scripts/check_repo.py` also checks that every stub still contains `NotImplementedError` and every solution does not.

To add an exercise, copy an existing folder, change the number and module name, write the stub, the tests and the solution, and run both `make exercises` (it should fail) and `make check-solutions` (it should pass).
