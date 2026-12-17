---
name: workflow
description: Use when implementing OmniSearch features, fixes, refactors or test changes.
---

# Deliver a scoped change

1. Check status and existing work. Read [coding-style](../coding-style/SKILL.md), the relevant domain skills and [run-tests](../run-tests/SKILL.md). Standalone reviews, questions and skill authoring skip this loop.
2. Write a short spec and plan under unique matching names in `docs/specs/<task>.md` and `docs/plans/<task>.md`. Capture user outcome, boundaries, observable success and failure cases, files and checks. Trace one representative request through its consumers and correct assumptions before coding.
3. For a defect, follow [fix-bug](../fix-bug/SKILL.md). First run a failing test that isolates the expected behavior. For preserved behavior, characterize it before refactoring. For test-only work, demonstrate sensitivity with a negative control.
4. Implement the smallest complete change, update affected Czech docs and run focused then full checks. For UI changes, exercise [frontend](../frontend/SKILL.md) flows in a browser with mock data.
5. Give a fresh independent reviewer the request, spec, plan, exact diff scope including untracked files, check evidence and [review](../review/SKILL.md). Verify findings. For each confirmed defect, add a regression, fix, rerun affected checks and obtain fresh review. Explain dismissed findings.
6. Only after successful verification and clean independent review, remove the exact spec and plan this task created if still yours and unchanged by others. Keep unfinished or shared documents. Check final status and summarize results, evidence, remaining risks and any unavailable checks or review.
