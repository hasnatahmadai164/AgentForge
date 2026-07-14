# 03. PII Redactor

Before text goes to a model or into a log, personal data should be replaced with placeholders. Write a redactor for emails and phone numbers that also reports what kinds of data it found.

## Your task

Open `ex_pii_redactor.py` and replace every `raise NotImplementedError` with a working implementation. Do not edit the test file.

## Check your work

```bash
pytest exercises/03_pii_redactor -q
```

Run it before you start to see every test fail, then work through them one at a time.

## Hints

- Use `re.sub` with a function, or call it once per pattern.
- Phone numbers can be written as `415-555-0134`, `(415) 555-0134` or `+1 415 555 0134`.
- Do not touch short numbers such as counts or prices.

## When you are done

Compare your version with `exercises/solutions/03_pii_redactor/ex_pii_redactor.py`. Yours does not have to match, it has to pass. If the two differ, think about which one is easier to read.
