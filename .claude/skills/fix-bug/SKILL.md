---
name: fix-bug
description: Use when isolating an OmniSearch failure or preparing a regression fix.
---

# Find the first incorrect value

1. Reduce the report to a synthetic query, source, kind, page and expected row or status. Record actual behavior. Keep diagnosis-only requests read-only.
2. Compare the raw fixture, provider parser, `item()`, `search_provider()`, `app.search()`, HTML/JSON and any later JavaScript update. Stop where the value first diverges. A successful empty page, a partial source, a failed source and a filtered-out row have different causes.
3. For example, if a Czech result disappears, check `language` versus `subtitle_languages` before changing the language filter. For stale video data, isolate the cache from the parser.
4. For a fix, reproduce with a failing [test](../run-tests/SKILL.md) at the responsible layer. Include a nearby valid case. If reproduction fails, report what remains uncertain and avoid speculative changes.
5. Correct the cause, verify the original symptom and adjacent case, then resume [workflow](../workflow/SKILL.md) at verification.
