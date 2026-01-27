# Skill template

Copy this folder into `skills_library/`, rename it to your skill name and edit `SKILL.md`.

```
my-skill/
  SKILL.md        required, frontmatter plus instructions
  scripts/        optional, small programs the agent can run
  references/     optional, longer docs loaded only when needed
```

Rules the loader enforces:

- the folder name and the `name` field must match
- names use lowercase letters, digits and single hyphens, up to 64 characters
- the description is required and at most 1024 characters

Run the authoring toolkit in `04_skill_authoring_toolkit` to lint a skill before you share it.
