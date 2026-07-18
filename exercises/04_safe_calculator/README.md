# 04. Safe Calculator

Agents often get a calculator tool, and the lazy way to build one is `eval`, which lets a model (or an attacker hiding in a document) run any code. Build it on the `ast` module instead and only allow plain arithmetic.

## Your task

Open `ex_safe_calculator.py` and replace every `raise NotImplementedError` with a working implementation. Do not edit the test file.

## Check your work

```bash
pytest exercises/04_safe_calculator -q
```

Run it before you start to see every test fail, then work through them one at a time.

## Hints

- `ast.parse(expr, mode='eval')` gives you a tree. Walk it yourself.
- Allow numbers, `+ - * / // % **`, unary minus and parentheses (parentheses vanish in the tree).
- Raise `ValueError` for names, calls, attributes, strings and division by zero.
- Cap the exponent, because `9 ** 9 ** 9` will freeze your machine.

## When you are done

Compare your version with `exercises/solutions/04_safe_calculator/ex_safe_calculator.py`. Yours does not have to match, it has to pass. If the two differ, think about which one is easier to read.
