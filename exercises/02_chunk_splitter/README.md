# 02. Overlapping Chunk Splitter

RAG systems cut documents into chunks before embedding them. Overlap keeps a sentence that sits on a boundary from being lost. Write a splitter that moves a window over the text.

## Your task

Open `ex_chunk_splitter.py` and replace every `raise NotImplementedError` with a working implementation. Do not edit the test file.

## Check your work

```bash
pytest exercises/02_chunk_splitter -q
```

Run it before you start to see every test fail, then work through them one at a time.

## Hints

- The window start moves forward by `size - overlap` each step.
- Stop when a window reaches the end of the text, so you never return a chunk that is only overlap.
- Raise `ValueError` when `size <= 0`, when `overlap < 0`, or when `overlap >= size`, otherwise the loop never ends.

## When you are done

Compare your version with `exercises/solutions/02_chunk_splitter/ex_chunk_splitter.py`. Yours does not have to match, it has to pass. If the two differ, think about which one is easier to read.
