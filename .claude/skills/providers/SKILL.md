---
name: providers
description: Use when adding or repairing an OmniSearch search source, parser or provider suggestion adapter.
---

# Integrate one source

1. Trace `NAMES`, `SEARCHERS` and `search_provider()` in `providers.py`. Register the same stable key in both maps. Keep the adapter signature `(query, kinds, page)` and return `(rows, more, partial)`. Update [API examples](../../../static/api.txt) and supported sources in [README](../../../README.md).
2. Keep fixed HTTPS endpoints, bounded timeouts, status checks and format checks. Preserve provider-specific paging. Webshare queries deduplicated categories, FastShare uses one token session and two row layouts, YouTube merges and slices deduplicated search variants. eDisk uses JSON and Datoid uses HTML.
3. Validate source-specific links and identifiers before calling `item()`. Let `search_provider()` drop empty entries, restrict kinds while retaining archives and deduplicate by ID within this source. Derive `more` from provider paging before local filtering.
4. Distinguish a valid empty response from an unrecognized page. Raise `UpstreamError` with safe Czech text for an unusable response. Keep surviving batches and set `partial` when only some subrequests fail.
5. Check [search](../search/SKILL.md) and [video](../video/SKILL.md) separately before enabling suggestions or details. Both dispatchers have fallback branches that assume a specific provider. Test both successful and malformed fixtures, a timeout, duplicate IDs and page two with mocked transport.
