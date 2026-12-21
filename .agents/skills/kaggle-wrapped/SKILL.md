---
name: kaggle-wrapped
description: "Create, refresh or export Kaggle Wrapped and Your Digital Twin cards and reports. Use automatically for requests like 'make my Kaggle Wrapped', 'сделай мой Kaggle Wrapped', 'итоги года на Kaggle', or a PNG from a saved Wrapped JSON. Skip unrelated competition analysis."
---

# Kaggle Wrapped

Use the repository's Sparse Signal design by default. The renderer in `share.js` and `report.html` draws the mountain, submission calendar and rank chart from the same data. It also ships inside the standalone release.

- Follow [the report workflow](../../../PROMPT.md). From the project root, run the official script with `--user` for a public handle, `--user-id` for a numeric Kaggle ID, or `--from-json` for a saved report. Use a fresh output directory, the requested year, `--lang en` or `--lang ru`, and `--png`.
- Run once for both cards. Return the Wrapped PNG, the Digital Twin PNG when matched, and the HTML. Report the sample size or the reason a match was unavailable. Use `--wrapped-only` for a Wrapped-only request. Offline rebuilds reuse the saved match. If no browser is available, offer the HTML file with its Download PNG button. Never substitute an invented screenshot or hand-drawn chart.
- Check the dated annual peak and the best relative finish in the JSON. Avoid all-time records in an annual recap. Preserve missing values, partial-data warnings and team attribution.
- For design changes, use the installed `$sparse-signal-design` skill when available. Keep ivory paper, near-black dotwork and one green square at the measured peak. Check at 1080 × 1350 and at phone width.
