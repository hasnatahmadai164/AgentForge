# 05. Sliding Window Rate Limiter

Every public API needs a rate limit. A sliding window counts the requests of the last `window` seconds for each key. Write one that takes a clock function, so tests do not need to sleep.

## Your task

Open `ex_rate_limiter.py` and replace every `raise NotImplementedError` with a working implementation. Do not edit the test file.

## Check your work

```bash
pytest exercises/05_rate_limiter -q
```

Run it before you start to see every test fail, then work through them one at a time.

## Hints

- Keep a `deque` of timestamps per key.
- Drop timestamps older than `now - window` before you count.
- A refused request must not be recorded, otherwise a caller who keeps retrying never gets back in.
- A request exactly `window` seconds old is already out of the window.

## When you are done

Compare your version with `exercises/solutions/05_rate_limiter/ex_rate_limiter.py`. Yours does not have to match, it has to pass. If the two differ, think about which one is easier to read.
