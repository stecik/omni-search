# OmniSearch

Local Czech search for ebooks, audiobooks and video. Flask serves Jinja pages and a JSON API. Providers supply links for JDownloader and optional video details. See [setup](./README.md) and [API examples](./static/api.txt).

## Project skills

Start code and test edits with workflow. Read the relevant skills below. For questions, standalone checks and reviews, go straight to the task and keep the tree unchanged.

| Task | Skills |
| --- | --- |
| Implement or refactor | [workflow](./.claude/skills/workflow/SKILL.md), [coding-style](./.claude/skills/coding-style/SKILL.md) |
| Diagnose a regression | [fix-bug](./.claude/skills/fix-bug/SKILL.md) |
| Add a source or repair a parser | [providers](./.claude/skills/providers/SKILL.md) |
| Change filters, sorting, paging or autocomplete | [search](./.claude/skills/search/SKILL.md) |
| Change HTTP endpoints or direct links | [api](./.claude/skills/api/SKILL.md) |
| Match Calibre books or update the SQLite catalog | [library](./.claude/skills/library/SKILL.md) |
| Change previews, tracks or lazy video details | [video](./.claude/skills/video/SKILL.md) |
| Change or verify the UI and clipboard behavior | [frontend](./.claude/skills/frontend/SKILL.md) |
| Write or run tests | [run-tests](./.claude/skills/run-tests/SKILL.md) |
| Review changes or check trust boundaries | [review](./.claude/skills/review/SKILL.md), [security](./.claude/skills/security/SKILL.md) |
| Work with Git or release locally with Docker | [git](./.claude/skills/git/SKILL.md), [release](./.claude/skills/release/SKILL.md) |
| Add or improve agent guidance | [write-skill](./.claude/skills/write-skill/SKILL.md) |

## Rules

- Work on `develop` by default. Reserve `main` for stable releases. Follow the Git skill before committing or pushing.
- Keep user-facing text and API examples in Czech. Preserve existing work and limit changes to the task.
- Keep the service on loopback and Calibre read-only. Keep `.env`, local catalogs, `audiobook-audit/`, private queries and direct URLs out of commits and reports.
- Test with synthetic responses and disposable databases. A live search sends queries to third parties and can write the catalog.
- Edit `.claude/skills/` only for skill content. `.agents/skills` links to the same directory.
