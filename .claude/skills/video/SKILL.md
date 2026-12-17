---
name: video
description: Use when changing OmniSearch thumbnails, video metadata, language tracks, cache behavior or lazy detail loading.
---

# Keep previews usable without details

1. Start with `providers.item()` and `preview_image()`. Keep filename hints separate from confirmed tracks. A subtitle-only label must not become the spoken language. Check [security](../security/SKILL.md) before adding an image origin.
2. Trace `MEDIA_SOURCES` and `api_media()` in `app.py` to `providers.video_details()`. Webshare uses XML streams, FastShare uses HTML fields and YouTube uses the embedded player response. Validate IDs by source. For FastShare extract the decoded final path segment, reject unsafe slugs and quote once for the upstream request.
3. Preserve the 512-entry cache keyed by source, ID, safe slug and 900-second time bucket. Keep the template's `data-media-url` limited to supported rows including YouTube audio. In `static/search.js`, load near the viewport with at most three active detail requests. Leave initial facts visible if details fail.
4. In `VideoResultTests` use synthetic tracks, missing fields, cropped dimensions and invalid image URLs. Check malformed slugs return 400 before fetching. Exercise image failure, backup thumbnail, extension fallback and unavailable metadata in the [browser](../frontend/SKILL.md).
