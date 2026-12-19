# FinPulse 3.2 | Scheduled research

This is an update for the existing 3.1 scheduled repository. Extract the ZIP outside the project. From the project root, run the extracted install32.py with Python 3.10 or later. It checks for conflicting changes, copies and stages the listed files only. Review git diff --cached --stat, then commit and push main. No credentials are requested. Use git revert on the update commit if rollback is needed.

## Publish and check

1. In GitHub Actions choose FinPulse morning and intraday, Run workflow, main. A green scan should trigger Publish FinPulse dashboard. The publish job must also be green. If the scan fails, inspect its logs before republishing.
2. Open the Space. Confirm 3.2, check System timestamps and coverage, then try SBIN in Markets and AI Assistant. Intraday shows feed timestamps by company. Morning and weekend snapshots can include news without a fresh price. Past daily forecasts stay unchanged.
3. Keep HF_DATASET, HF_WRITE_TOKEN, HF_SPACE_TOKEN in repository secrets. Never put a token in a VITE variable. Keep the dataset private. The static dashboard is public. It publishes selected research, stock catalogue, sampled price charts, headlines, fund summaries and aggregate model diagnostics. Use data only where redistribution is permitted.
4. Optional repository variables under Settings → Secrets and variables → Actions → Variables. ENABLE_FINBERT=true enables CPU FinBERT in the daily job, including after-close cached headline analysis. It adds downloads and runtime. On failure the classifier uses headline rules. MF_SCHEMES accepts up to 20 comma-separated numeric MFAPI scheme codes. Without it, 8 sample codes are attempted. The fund display uses provider names and NAV dates. Funds normally refresh after 16:00 IST. Invalid or missing data can leave gaps. Cached entries are labelled.
5. Check GitHub usage and minutes. The scanner uses 4 workers, with 24 rotating company news feeds per run. No new paid API key is required. Rate limits, provider outages, failed jobs, holidays and delayed runners can reduce coverage. Scheduled time is a target. The Refresh button fetches the last published snapshot.

## What the screen means

Weekday scan targets in IST are 07:00, 08:30, 09:00, 09:30, 09:50, 10:30, 12:00, 14:30 and 21:00. The existing 16:17 daily job also attempts verification. Weekend briefing targets are 07:00 and 21:00. At 10:00 inspect the time of the individual bar. A 09:50 bar expires at 10:05. Expired calls leave the intraday lists. With delayed prices the lists can be empty.

Markets searches the saved NSE catalogue plus the watchlist. Directory matches do not imply available prices. Saved chart history is capped at 500 symbols. Intraday attempts 127 configured symbols. These are research groups, not a maintained index membership list. Sector movement is the median opening move for at least three stocks with the same bar end. The daily scanner still rotates at most 120 symbols per day.

Intraday uses the last completed 5-minute bar to the last 5-minute bar ending at 15:30 IST. This is a research reference, not an executable price. Beyond ±0.5% counts as up or down. The baseline uses 12 nearest historical sessions from at least 15 full days. No signal means the leading directional estimate is below 60%, its lead is below 15 percentage points, the leading class is sideways, or data is unavailable. These are display thresholds, not measured confidence. Daily top lists remain rankings and show the threshold decision separately.

New intraday records freeze the baseline, available context and forecast. Settlement requires a matching bar price and full session after 16:00. A separate logistic model retrains from prior verified observations using volume, price, time, volatility, Nifty, international changes, sector and news features. It needs 150 eligible outcomes over 5 dates and all classes. Its predictions run in parallel first. Context estimates can replace the baseline only after 300 paired forecasts over 10 dates, more than 2% lower log loss and no accuracy decline. The gate is reassessed on later scans. Old records without features remain in summary history. The daily model has its own learning rules. Multiple calls per company are correlated. Scores do not measure investment returns.

News is filtered by timestamp and company rules. Classification can still be wrong. Global changes are daily bars with individual dates. The English/Hinglish research assistant uses guided keyword questions and stored model outputs, with no external chat service. A general purpose conversational model is not included. SIP calculations are hypothetical. NAV results do not predict future returns.

## Verification

Run python -m unittest discover -s tests -v from backend with requirements installed. At the project root run npm ci --prefix static-ui then npm run build --prefix static-ui -- --base=./. A static preview needs snapshot.json from the publish step. Local checks used fixtures. They do not establish live accuracy, provider availability, runner timing or market-hour delivery.
