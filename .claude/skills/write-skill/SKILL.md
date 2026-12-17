---
name: write-skill
description: Use when creating, revising or testing OmniSearch project skills and their catalog.
---

# Validate routing and behavior

1. Inspect [the catalog](../../../CLAUDE.md) and actual callers. Choose a representative request and a failure case, e.g. a provider returning a valid empty page versus changed HTML. Define expected decisions and forbidden side effects before editing.
2. Extend the nearest skill or create `.claude/skills/<kebab-name>/SKILL.md`. Match YAML `name` to its folder and describe when to use it. Give a short procedure, checks and relative links. Add exactly one matching name link in the task table. Keep `AGENTS.md` a one-line pointer and `.agents/skills` a relative symlink to `../.claude/skills`. When creating it with .NET on Windows use `..\.claude\skills` and verify a file can be read through the link.
3. From the repository root with Python and PyYAML, run `python .claude/skills/write-skill/scripts/test_skills.py`. Check the changed commands and examples against current code.
4. Have a fresh independent tester try the request and edge case from the skill alone, with necessary inputs, a disposable fixture and explicit side-effect limits. Withhold the rubric and proposed solution. For this skill, trial a leaf skill without recursive evaluation.
5. Compare observed decisions and artifacts to the rubric. Fix confirmed gaps, rerun structural checks and repeat with a fresh tester. Report scenarios and any blocked checks. Structure alone cannot verify behavior.
