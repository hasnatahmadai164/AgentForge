# 09. Get JSON Out of a Model Reply

Models wrap JSON in prose, markdown fences and apologies. Write the function every structured output pipeline needs: find the JSON object in a reply and parse it.

## Your task

Open `ex_json_extraction.py` and replace every `raise NotImplementedError` with a working implementation. Do not edit the test file.

## Check your work

```bash
pytest exercises/09_json_extraction -q
```

Run it before you start to see every test fail, then work through them one at a time.

## Hints

- Look for a fenced block first (three backticks, optionally followed by `json`).
- Otherwise find the first `{` and scan forward counting braces until they balance. Skip braces that sit inside strings, and watch for escaped quotes.
- Raise `ValueError` when nothing parses. Only dictionaries count, a bare list or number is not an answer here.

## When you are done

Compare your version with `exercises/solutions/09_json_extraction/ex_json_extraction.py`. Yours does not have to match, it has to pass. If the two differ, think about which one is easier to read.
