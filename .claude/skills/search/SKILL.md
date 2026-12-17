---
name: search
description: Use when changing OmniSearch query validation, filters, source selection, sort order, pagination or suggestions.
---

# Keep search behavior consistent

- Follow `FILTERS` → `search_options()` → `search()` in `app.py` for both HTML and JSON. Trim queries, require 2–180 characters with a nonempty normalized key and pages 1–10. Default to ebooks and descending size.
- Read repeated values via `getlist()`. Validate every choice, deduplicate in request order and discard `all` when specific choices exist. Expand legacy `cs-en` for filtering and checkboxes while keeping the original API selection. A single selection is a scalar, multiple selections are arrays.
- With all sources and only ebooks, skip YouTube. Keep provider counts and save the combined batch before filtering by language and extension. Sort the current page with unknown sizes last in either size direction. Carry all selections and sort through page links even if local filters empty the page. Honor provider `more` up to `MAX_PAGE`.
- For suggestions, restrict calls to enabled FastShare and YouTube sources. Default ebook requests with all sources use FastShare alone. Interleave batches, deduplicate normalized keys, skip the query itself and return at most eight. Preserve successful suggestions when another source fails.
- Extend `SearchApiTests` and compare JSON to parsed pagination links. Cover mixed valid/invalid choices, repeated filters, empty results with a next page and the final page. Check [frontend](../frontend/SKILL.md) for stale autocomplete responses.
