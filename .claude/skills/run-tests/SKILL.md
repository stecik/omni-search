---
name: run-tests
description: Use when writing, selecting or running OmniSearch offline unit, Flask or rendering tests.
---

# Exercise the real path with isolated inputs

From the repository root with Python 3.12 and `requirements.txt` installed in an isolated environment, run a focused case then the suite.

```sh
python -m unittest -v test_search.SearchApiTests.test_legacy_single_value_filters_remain_scalars
python -m unittest -v test_search
```

With uv, prefix the interpreter with `uv run --no-project --python 3.12 --with-requirements requirements.txt`. The app image excludes `test_search.py`. Use a clean process with no personal DB overrides or mounted library. Existing search tests can instantiate `Library` even with catalog writes mocked.

- Add cases to the nearest `unittest.TestCase` in `test_search.py`. Use short synthetic HTML, XML or JSON fixtures. Mock where consumed, e.g. `providers.requests.Session` for both FastShare responses or `app.search_provider` for Flask requests. Mock every selected source.
- Use `app.test_client()`, assert status, fields and ordering, and parse HTML via BeautifulSoup for links, attributes and selected values. Use `subTest` for malformed inputs. Assert rejected requests never reach the provider.
- Patch `app.Library` and `app.save_results` when irrelevant. For persistence, redirect `app.CALIBRE` and `app.CATALOG` to separate paths in `TemporaryDirectory`. Clear `app.cached_video_details.cache_clear()` before and after cache-sensitive tests.
- Observe the expected regression failure before fixing it. Record commands, pass/fail counts and gaps. HTML assertions leave interaction untested, so use [frontend](../frontend/SKILL.md) for browser checks.
