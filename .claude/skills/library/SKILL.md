---
name: library
description: Use when changing Calibre lookups, ebook matching, catalog persistence or SQLite failure handling in OmniSearch.
---

# Keep the two databases separate

- Compose mounts `CALIBRE_LIBRARY` at `/books:ro`. Python reads `CALIBRE_DB` (default `/books/metadata.db`). In `library.Library` preserve URI `mode=ro`, the short timeout and one consistent read transaction. Build the index once per search using grouped reads. Never migrate, create or repair the user's Calibre DB.
- Match only ebooks. Check normalized title and both author orders, extension stripping and known language tags. Only a unique author match with the exact single language qualifies as `owned` or, for an EPUB missing from the matched book's formats, `epub_candidate`. Ambiguous candidates stay `possible` with up to five distinct books.
- `app.save_results()` writes only to `BOOK_SEARCH_CATALOG` (default `/data/catalog.db`). Preserve the parameterized upsert by `(source, id)` and `last_seen` refresh before local filters. Existing volumes survive rebuilds. For schema edits test upgrades of a populated fixture as well as creation.
- Extend `LibraryTests` with temporary SQLite fixtures. Verify ambiguous names, missing language and non-ebooks. Test repeat updates and identical IDs across sources. Simulate each DB failing independently and assert results survive with the correct `unavailable` status.
