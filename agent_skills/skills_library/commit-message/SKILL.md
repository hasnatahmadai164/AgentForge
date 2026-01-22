---
name: commit-message
description: Write a clear git commit message from a diff or a description of changes. Use when the user asks for a commit message, a changelog line or a pull request title.
---

# Commit message

Format:

```
type: short summary in the imperative, under 60 characters

Optional body that explains why the change was made, wrapped at 72 columns.
```

Types: feat, fix, docs, test, refactor, chore.

- Describe the intent, not the file list.
- One commit should do one thing. If the diff mixes concerns, say so and suggest how to split it.
- Mention breaking changes in the body.
