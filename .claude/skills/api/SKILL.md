---
name: api
description: Use when changing OmniSearch Flask handlers, JSON contracts, errors, health or Webshare direct links.
---

# Maintain the HTTP contract

Read `app.py`, [API examples](../../../static/api.txt), `templates/index.html` and `static/search.js` together. Update Czech examples and Flask client tests with contract changes.

- `GET /` and `GET /api/search` share [search](../search/SKILL.md) validation. Invalid options return 400 in HTML or JSON. Source failures are reported inside `sources` so successful results remain usable.
- `GET /api/suggestions` returns an empty list for an unusable query. For a valid query, invalid kind or source choices return 400.
- `GET /api/media/<source>/<ident>` validates before the [video](../video/SKILL.md) cache. Map upstream failures to a safe 502.
- `POST /api/direct/webshare` accepts a JSON object with a 1–64 character ASCII alphanumeric string `id`. Return 400 before dispatch on malformed input. Mock `app.direct_webshare` for success and 502. Keep the public file URL usable when direct copying fails.
- Keep `GET /health` cheap and independent of databases and providers. Assert API responses retain `Cache-Control: no-store` on errors as well as successes. Exercise changed validation with a mock that must remain uncalled.
