---
name: json-validator
description: Check whether a piece of text is valid json and point to the exact error position. Use when the user pastes json, a config file or an api payload and asks if it is valid or why it fails to parse.
---

# JSON validator

Use the bundled script, do not eyeball brackets:

```
scripts/validate_json.py < payload.json
```

It prints a json report: `valid` plus, on failure, the `line`, `column` and `message` of the first error.

When it fails, show the offending line, explain the mistake in plain words (trailing comma, single quotes, unquoted key) and give the corrected snippet.
