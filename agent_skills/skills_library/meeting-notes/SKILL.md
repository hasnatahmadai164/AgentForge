---
name: meeting-notes
description: Turn a raw meeting transcript or rough notes into clean minutes with decisions, action items and open questions. Use when the user pastes a transcript, asks for meeting minutes, or wants a recap of a call.
---

# Meeting notes

## Steps

1. Read the whole transcript before writing anything.
2. List attendees only if they are named in the text. Do not guess names.
3. Write a summary of at most five sentences.
4. Extract decisions as short statements, each one something the group actually agreed on.
5. Extract action items as `owner - task - due date`. If the owner or date was not said, write `unassigned` or `no date`.
6. Finish with open questions that nobody answered.

## Output format

```
## Summary
...
## Decisions
- ...
## Action items
- owner - task - due
## Open questions
- ...
```

Keep the tone neutral. Never invent a deadline.
