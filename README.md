# ![Kaggle Wrapped](assets/kaggle-wrapped.png)

Turn your year in Kaggle Competitions into a **1080 × 1350 PNG card** and an **interactive HTML report** with a rank chart, submission calendar, and competition results. All you need for a public report is your Kaggle username.

## Paste this into ChatGPT, Codex, or another AI agent

Replace `YOUR_HANDLE` with your Kaggle username. Use an agent that can run Python and reach Kaggle.

```text
Create my Kaggle Wrapped for 2026 using https://github.com/HalcyonForest/kaggle-wrapped.

Run this command with public data only:
python3 kaggle_wrapped.py --user YOUR_HANDLE --year 2026 --lang en --png

Send me the PNG card, interactive HTML report, and a short English recap.
Include active days, first and last recorded Competitions ranks, peak rank,
best team finish, medals, ranked finishes, and longest submission streak.

Use the actual UTC dates. Distinguish active days from visits and ranked
finishes from personal entries. Flag missing data. If Kaggle is unreachable,
ask for a Kaggle Wrapped JSON export or profile screenshots. Never ask for keys.
```

[Download the standalone script](https://github.com/HalcyonForest/kaggle-wrapped/releases/latest/download/kaggle_wrapped.py) · [Agent instructions](PROMPT.md) · [Download the source ZIP](https://github.com/HalcyonForest/kaggle-wrapped/archive/refs/heads/main.zip)

If your agent cannot open GitHub, attach the standalone script to your message. If it cannot run Python or reach Kaggle, [run the public command locally](#run-locally) and share the resulting JSON after reviewing it. Screenshots can also help, but a partial calendar may leave the longest streak unknown.

**Keep API tokens, credential files, cookies, and browser history out of chat.**

## Run locally

Use Python 3.10 or later. No extra packages are required. Download the standalone script above or open the extracted source folder. If you use the source files, keep `report.html`, `share.js`, and `visits.py` alongside `kaggle_wrapped.py`.

```bash
# Public profile. No credentials required.
python3 kaggle_wrapped.py --user YOUR_HANDLE --year 2026 --lang en --png

# Your own account with Kaggle credentials configured locally.
python3 kaggle_wrapped.py --year 2026 --lang en --png

# Rebuild a report offline from a previous Kaggle Wrapped export.
python3 kaggle_wrapped.py --from-json reports/YOUR_HANDLE-2026-public.json --lang en --png
```

Open the HTML file in `reports/` to explore your results offline. The green square marks your best recorded rank. Vertical lines mark UTC deadlines for ranked finishes. Hover over a line or use the arrow keys on the chart to see all results for that date. Each square in the calendar represents one day. Larger, darker squares indicate more submissions. The same folder contains the JSON data. Public reports have a `-public` suffix. Running the same command again updates the files. Use `--out` to choose another folder.

The `--png` flag uses an installed Chrome or Chromium browser to save the card. If automatic export is unavailable, open the HTML report and click **Download PNG**. The card counts all attempts. The successful submissions filter applies only to the interactive report.

## How the numbers work

All dates use UTC. The report covers January 1 through December 31 of the selected year, or through today for a year in progress. If you omit `--year`, the script uses the current year for live data and the saved year for a JSON export.

| Metric | How it is calculated |
| --- | --- |
| Active days | Distinct days with activity on the profile calendar or personal submissions. The public calendar covers roughly the past year, so older reports may be incomplete. |
| Global rank | First, last, and best recorded Competitions ranks within the period, each with its date. Lower numbers are better. For a report ending today, the profile rank and pool size give the current Top percentage (100 × rank / pool size). This percentage applies only to the current rank. If the pool size is unavailable, the profile rank appears separately when it differs from the latest dated rank. |
| Best finish and medals | The best finish is the lowest team rank across Featured and Research competitions, falling back to all categories if neither is available. Earlier deadlines break ties. All ranked finishes and medals still count by competition deadline. A team finish can count without a personal submission. A medal may be awarded in a later year. |
| Competitions entered | Competitions with at least one personal submission during the period, including ongoing contests. This count requires local authentication. Public reports show ranked finishes instead. |
| Longest submission streak | Consecutive UTC days with at least one attempt across any competition. Multiple submissions on one day count once. Ties go to the earliest streak. Public reports use the available calendar. Account reports also show a separate streak for submissions marked `COMPLETE`. |

For example, if you submitted to the same competition on December 31, 2025 and January 1, 2026, only the January submission counts toward your 2026 streak. If the competition ends in 2027, your personal entry counts in 2026 and the finish belongs to 2027.

## Personal submissions and visits

To include personal entries, submission dates by competition, and successful attempts, run the script on your own device without `--user`. You can [create a token in Kaggle settings](https://www.kaggle.com/settings). The script supports these credential sources.

- `KAGGLE_API_TOKEN` or the pair `KAGGLE_USERNAME` and `KAGGLE_KEY`
- `~/.kaggle/access_token` or `~/.kaggle/kaggle.json`, with support for `KAGGLE_CONFIG_DIR`
- A configured Kaggle CLI with `auth print-access-token`

Kaggle’s activity calendar misses days when you only viewed pages. To count visits, explicitly supply a local history file from Chrome or Chromium (`History`), Firefox (`places.sqlite`), or Safari (`History.db`).

```bash
python3 kaggle_wrapped.py --year 2026 --lang en --history "/path/to/History"
```

Repeat `--history` to combine files. Only the count of distinct days with visits to `kaggle.com` or `www.kaggle.com` appears in the report. It depends on the history retained on those devices and cannot identify which account was signed in.

Review the HTML and JSON before sharing. They include your handle, activity dates, and competition names. If you enter private competitions, check the card for sensitive details too.

## Data sources

The script uses the [Kaggle API](https://github.com/Kaggle/kaggle-cli/blob/main/docs/competitions.md) to read account competitions and submissions. It sends credentials only to `api.kaggle.com`. Public profile data comes from the website endpoints `GetProfile`, `GetUserActivity`, `GetUserRankingHistory`, and `ListSearchContent`. These endpoints can change, and private results may be missing. The script makes no competition submissions and keeps reports local.

## Test and build

From the source directory, run the offline tests and build the standalone script in `dist/kaggle_wrapped.py`.

```bash
python3 -m unittest -v
python3 build_single.py
```
