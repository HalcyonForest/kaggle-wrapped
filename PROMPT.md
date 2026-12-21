# Kaggle Wrapped for ChatGPT and coding agents

Copy a [ready-to-use English prompt](README.md#paste-this-into-chatgpt-codex-or-another-ai-agent). The agent needs a Kaggle handle and a year. If the handle is missing, ask only for that handle. A public profile link works too. For a numeric Kaggle ID, use `--user-id NUMBER` in place of `--user YOUR_HANDLE`.

## Run the report

Use the built-in Sparse Signal template for every export. If the `sparse-signal-design` skill is available, apply it automatically. The standalone release already includes the artwork. The single raw Python file from the source tree requires sibling files. Use a fresh output directory and return only paths the current run produced.

1. Use the supplied standalone `kaggle_wrapped.py`, [download it](https://github.com/HalcyonForest/kaggle-wrapped/releases/latest/download/kaggle_wrapped.py) or download the [source ZIP](https://github.com/HalcyonForest/kaggle-wrapped/archive/refs/heads/main.zip) and work in its extracted directory. Review the code before running it.
2. Use Python 3.10+ in a working directory for this task. Pass the Kaggle username as a single argument. Use only letters, digits, underscores and hyphens. Choose `--lang ru` or `--lang en` to match the user.
3. Default to public mode with `--user`. Do not ask for secrets, read credentials, open personal browser history, upload files to third parties or submit anything on Kaggle.

```bash
python3 kaggle_wrapped.py --user YOUR_HANDLE --year 2026 --lang en --png --out reports
```

Read the generated JSON. Check the handle, `start`, `end`, `mode`, `warnings` and flags for partial data. By default one command generates Wrapped and searches for a Digital Twin. Allow a few minutes on a slow connection. Return the Wrapped PNG, the `-twin.png` when generated, the standalone HTML and a brief recap. If Chrome is unavailable, the HTML includes download buttons. Use `--wrapped-only` if the user requests only the standard card.

When `twin.status` is `matched`, include `twin.username`, `twin.shared` and `twin.candidates`. Describe it as the closest match among the profiles compared. Mention the head-to-head counts if present. Treat organization as a self-reported affiliation. Label any distance by its basis (city centers or capitals). Keep hidden locations unknown. Do not call the similarity score a percentage. When unavailable, use `twin.reason` to explain why and return Wrapped. A saved JSON without a match can only regenerate Wrapped offline. Never claim to have generated a file you cannot return.

Cover active days, global Competitions peak, best finish by the lowest rank divided by team count, medals by competition and deadline year, personal entries if known, longest daily submission streak and first/last dated ranks. Use actual UTC dates. A year in progress has no final rank yet. Use `ranking.peak` for the dated peak and `best_finish` for the best finish. Never substitute the first row of `finished` or a lifetime record. Rebuild older JSON with the current script to refresh the winner. If running code is impossible, compare the unrounded rank / teams ratios for valid counts and show the smallest as a percentage. Keep the current profile header rank separate. For public data, label the count as ranked finishes. Passive visits and personal entries may be unknown. Treat missing values as unknown and incomplete counts as lower bounds.

## If the agent cannot reach Kaggle

- If the user supplied a Kaggle Wrapped JSON, work offline. Run `python3 kaggle_wrapped.py --from-json FILE.json --year 2026 --lang en --png --out reports` with the requested year and language. If code execution is unavailable, summarize the JSON directly.
- Otherwise give the user the single-file download link above and the public command with their real handle filled in. Ask for the resulting JSON only after they have reviewed it for private information.
- If they prefer screenshots, use the visible profile, ranking and competition results. Clearly mark any missing metrics and dates. Avoid inferring streaks from a partial calendar or counting all-time medals as annual medals.
