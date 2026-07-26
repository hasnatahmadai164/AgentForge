# 06. Retry with Backoff

Model APIs fail with timeouts and rate limits all the time. A good retry waits longer after every failure, gives up after a few tries, and only retries errors that can go away. Write one with an injectable `sleep` so tests run instantly.

## Your task

Open `ex_retry_backoff.py` and replace every `raise NotImplementedError` with a working implementation. Do not edit the test file.

## Check your work

```bash
pytest exercises/06_retry_backoff -q
```

Run it before you start to see every test fail, then work through them one at a time.

## Hints

- The delay before try number `n` (starting at 0) is `base_delay * 2 ** n`.
- Do not sleep after the last failed try, just raise.
- Errors that are not in `retry_on` must pass straight through without a retry.
- Raise the last error, not a new one.

## When you are done

Compare your version with `exercises/solutions/06_retry_backoff/ex_retry_backoff.py`. Yours does not have to match, it has to pass. If the two differ, think about which one is easier to read.
