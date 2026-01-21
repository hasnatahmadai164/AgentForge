---
name: code-review
description: Review a code diff or file for bugs, risky changes, missing tests and unclear naming. Use when the user shares code, a pull request or a diff and asks for a review, feedback or a second opinion.
---

# Code review

Review in this order and stop to flag anything blocking first:

1. Correctness: logic errors, off by one, unhandled errors, wrong assumptions about input.
2. Safety: injection, unsafe file or shell use, secrets in code, missing auth checks.
3. Tests: is the new behaviour covered, are edge cases tested.
4. Readability: names, function size, comments that explain why instead of what.

Use the checklist in `references/checklist.md` for the full list of things to look for.

## How to report

Group findings as **blocking**, **should fix** and **nit**. For each one give the line or function, what is wrong, and a concrete fix. Do not rewrite the whole file unless asked. If the code is fine, say so in one sentence.
