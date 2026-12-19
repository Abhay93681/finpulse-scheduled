# FinPulse 3.1 · Morning and intraday research

Patch for the FinPulse 3.0 scheduled repository on main. Preserve your existing repository, secrets and private dataset. Extract at the repository root with .github included. Only replace the files in this archive. Review local edits before replacing files. Never upload .env or database files to GitHub.

## First run

1. Commit and push the patch including all three workflow files. GitHub Actions must be enabled on the default branch.
2. Under Actions choose FinPulse morning and intraday, Run workflow, main. A successful scan triggers Publish FinPulse dashboard. Check both runs. Publishing by itself only rebuilds the UI from saved results.
3. Open the Space and check Intraday, the timestamp, feed count and verification totals. Before the first scan it shows a waiting message. Refresh reloads the snapshot only.
4. Keep existing HF_DATASET, HF_WRITE_TOKEN and HF_SPACE_TOKEN secrets. The dataset must remain private. The scanner stores intraday-v1.json separately from ledger.db.gz. The static Space publishes company news links, index changes, estimates and up to 12 recent verified results. Only use feeds and publish data where your provider terms permit it.

## Schedule in IST

Weekdays 07:00, 08:30, 09:00, 09:30, 09:50, 10:30, 12:00, 14:30, 16:17 and 21:00. Weekends 07:00 and 21:00. The 16:17 daily job first attempts settlement and then runs the existing daily learning pipeline. News and index updates run outside market hours too. Holidays without current bars produce no new intraday calls. Jobs use the actual execution time. Scheduling, builds, data providers and hosting can delay or skip results. Check GitHub Actions usage against your included minutes. No paid data API is configured. Disable the morning workflow to stop extra scheduled scans.

## Interpreting the dashboard

At 10:00 IST check Intraday, the observation time and expiry. A bar ending 09:50 expires at 10:05. A delayed feed may leave no eligible forecasts. The scheduled countdown is a target. During pre-market and weekends use the dated prior daily outlook with the separate company briefing. No fresh intraday forecast before two completed bars. No trading or order placement.

The intraday watchlist has 15 companies in backend/intraday.py. Global context uses daily bars for five indices. News uses title matching and sentiment rules over the last 48 hours. Headlines and global indices are context only. Coverage is incomplete.

Every scan refits a distance-based classifier from up to one month of same-time historical five-minute bars per symbol. It requires 15 complete historical sessions. Opening move, recent momentum and log cumulative volume are standardized. The nearest 12 sessions vote with one extra vote per class for smoothing. Percentages are experimental, uncalibrated estimates. Variability is the standard deviation of remaining-session returns, with cutoffs 0.75% and 1.5%. Neither metric measures guaranteed performance.

The target is the return from the displayed completed bar to the last five-minute bar ending 15:30, not the official exchange closing price or a user's execution price. Moves beyond ±0.5% count as up or down. Ties have no call. Verification starts after 16:00 with matching anchor prices and a full 75-bar day. Missing or revised bars may stay pending beyond the provider window. Accuracy includes only verified records and overlapping calls are correlated. Intraday outcomes are tracked separately and do not train the daily adaptive model. The daily ledger retains its own verification and promotion rules.

## Checks

From backend with existing dependencies installed run python -m unittest discover -s tests -v. From repository root run npm ci --prefix static-ui then npm run build --prefix static-ui -- --base=./. The browser requires a published snapshot to display results. To roll back, revert the patch commit. Keep the private archive for later analysis.
