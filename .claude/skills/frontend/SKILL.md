---
name: frontend
description: Use when changing or checking OmniSearch Jinja pages, CSS, accessibility, autocomplete, previews or clipboard actions.
---

# Check the rendered search flow

- Trace `templates/index.html` → `static/search.js` → `static/style.css`. Keep the GET form and pagination functional without JavaScript. Match names, IDs, labels, `data-*` hooks and hidden states across files. Keep visible copy in Czech.
- Preserve multi-select behavior for `all`, specific choices and restored pages. Check keyboard focus, Escape, arrow selection, Enter and ARIA state. Keep recent searches local and tolerate blocked storage. Delay a mocked suggestion response and verify it cannot replace newer input.
- Check zero, partial and full selection, per-row copying, newline-separated unique links for JDownloader and the manual textarea when clipboard access fails. Mock clipboard writes and direct-link responses. Ensure errors restore the button.
- Use Flask client and BeautifulSoup assertions for markup. For behavior and layout, render synthetic results in an isolated browser at narrow and desktop widths. Stub Flask provider and database calls and block external thumbnail requests. Check long Czech names, empty and partial results, failed previews, back navigation and console errors.
- Report which paths and viewports were exercised. If only markup was checked, disclose the browser gap.
