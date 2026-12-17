---
name: review
description: Use when performing an independent read-only OmniSearch review or reassessing fixes.
---

# Review a change against the request

Inspect status, staged and unstaged diffs, new files and the requested base range. Separate pre-existing issues. Read callers, fixtures and documentation. Do not edit files or delegate another review.

- Trace a normal result and a failed source through filters, persistence, HTML and JSON. Check page limits, unknown sizes, duplicates, partial failures and single-value API compatibility.
- Check timeouts and request counts across selected sources, categories and visible media. Watch for per-result SQL, eager detail calls or stale suggestions. Distinguish measured regressions from hypotheses.
- Apply [security](../security/SKILL.md) to touched boundaries. For UI changes, check accessible keyboard use, responsive rendering and failures. Check Docker inclusion for new runtime files.
- Compare [test](../run-tests/SKILL.md) evidence to each acceptance case, including a negative control. For guidance edits, follow the linked procedure against actual repository paths and commands.

Lead with actionable findings ordered by severity. Give file and line, trigger, impact and a fix or test for each. State explicitly if clean and list unresolved questions or coverage gaps. Recheck the revised scope after corrections.
