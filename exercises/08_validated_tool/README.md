# 08. A Tool That Fails Politely

When a tool raises an exception, many agent loops crash. When it returns an error message, the model can read it and try again. Write a LangChain tool that validates its input and always returns text.

## Your task

Open `ex_validated_tool.py` and replace every `raise NotImplementedError` with a working implementation. Do not edit the test file.

## Check your work

```bash
pytest exercises/08_validated_tool -q
```

Run it before you start to see every test fail, then work through them one at a time.

## Hints

- `@tool` turns the function into a tool, and the docstring is what the model reads, so make it clear.
- Accepted units are `c`, `f` and `k` in any letter case.
- Nothing can be colder than absolute zero (-273.15 C). Return an error message for that.
- Round results to 2 decimals. Return text such as `98.6 F` or `error: unknown unit x`.

## When you are done

Compare your version with `exercises/solutions/08_validated_tool/ex_validated_tool.py`. Yours does not have to match, it has to pass. If the two differ, think about which one is easier to read.
