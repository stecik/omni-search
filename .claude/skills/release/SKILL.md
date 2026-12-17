---
name: release
description: Use when preparing or verifying an OmniSearch local Docker Compose build, update or rollback.
---

# Verify a local release

1. Check the requested target and scope. Use [git](../git/SKILL.md) for requested repository operations. Run [tests](../run-tests/SKILL.md) on the host. Review `.dockerignore` and Dockerfile `COPY` together. Only allowlisted runtime files reach the image.
2. Run `docker compose config --quiet` and `docker compose ps` from the root. Check override files, existing service and prior image ID. Keep port 8094 on loopback, UID/GID 10001, `/books:ro` and the separate `catalog` volume. Preserve any previous image needed for rollback and back up catalog data before schema changes.
3. For a build alone run `docker compose build omni-search`. For a requested local rollout run `docker compose up -d --build`. Check `docker compose ps` for health, then verify `http://127.0.0.1:8094/health` returns JSON with `status` equal to `ok` and `/` renders without a query.
4. If unhealthy, inspect scoped, redacted logs. Restore the prior compatible image and configuration for rollback, recheck health and preserve all volumes. Never use `down -v` for an update. Report the running image and checks separately from untested provider access.
