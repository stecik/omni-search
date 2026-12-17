---
name: coding-style
description: Use when writing or reviewing OmniSearch Python, Jinja, JavaScript, CSS or tests.
---

# Follow the existing boundaries

- Target Python 3.12. Use explicit imports, small functions, snake_case and the local formatting. Keep HTTP and parsing in `providers.py`, orchestration and Flask routes in `app.py`, Calibre reads in `library.py`.
- Build search rows with `item()` and reuse `normalize()`, language maps and extension sets. Use required keys for internal contracts. Handle missing upstream fields explicitly and preserve zero as distinct from unknown size.
- Catch specific transport, parsing or SQLite exceptions at the boundary that can recover. Keep provider messages safe for display. Close SQLite connections explicitly even when a transaction uses a context manager.
- Use Jinja for initial state, native DOM APIs and camelCase in `static/search.js`, existing selectors in `static/style.css`. Check [frontend](../frontend/SKILL.md) before changing markup hooks.
- Keep dependencies in `requirements.txt`. A new runtime file needs both Docker build context and copy rules. Avoid unrelated formatting churn.
