---
name: security
description: Use when reviewing OmniSearch provider inputs, links, media URLs, response headers, privacy or local deployment safeguards.
---

# Check the affected trust boundaries

- Follow untrusted query parameters through validation, request construction, persistence and rendering. Keep `TRUSTED_HOSTS`, the 8192-byte request limit and loopback port binding. Validate source IDs and slugs before any request. Use fixed provider origins and review redirects explicitly.
- Check result URLs against each adapter's expected HTTPS host and path. `item()` accepts a link from its caller. Check Webshare direct URLs separately in `direct_webshare()`, which currently requires HTTPS and a hostname. Never persist temporary direct links in the catalog.
- Keep `preview_image()` and CSP `PREVIEW_ORIGINS` aligned. Preserve Jinja escaping, DOM `textContent`, external-link isolation, no-referrer, nosniff and API no-store headers.
- Keep Calibre read-only and use bound SQL values in the catalog. Review what leaves the machine through suggestions, searches and preview loads. Keep real queries, personal paths and database contents out of logs, fixtures and reports.
- Verify with mocked requests, malformed IDs, disallowed image origins and harmless markup as text. Assert rejected input makes no provider call. Report concrete evidence and untested boundaries without contacting third parties.
