# FinPulse 3.4 for the scheduled 3.3 project

Extract the ZIP outside your repository. From your existing project root run the installer with the backend Python. It backs up affected files outside the repo, checks for local edits, installs and stages only the patch. It never pushes. Inspect git diff --cached before committing. If you edited one of these files, merge it manually. Keep the backup outside Git. The database and tokens are untouched.

Run tests and build from your project root in PowerShell before committing

    Push-Location backend
    .\.venv\Scripts\python.exe -m unittest discover -s tests
    Pop-Location
    npm ci --prefix static-ui
    npm run build --prefix static-ui -- --base=./
    git diff --cached --stat
    git commit -m "FinPulse 3.4 forecast verification and news fallback"
    git push origin main

Run Publish FinPulse dashboard on main after push. Existing history remains intact. Daily learning is scheduled weekdays at 16:17 IST and requires a completed current close. GitHub may delay runs. A successful daily job triggers publishing. A weekend publish can show older prices. New technical and walk-forward results arrive with newly generated daily forecasts. Never backfill a prediction after observing the outcome.

## Coverage

Optional GitHub Actions variable DAILY_PRIORITY takes up to 20 comma-separated tickers, e.g. SBIN,TCS,RELIANCE,TMPV,TMCV. The daily job attempts up to 120 symbols, prioritizing these, core names and Nifty 50 with rotation through Nifty 500 and the rest. When constituent feeds fail, a fixed research list plus catalogue rotation is used. Market data, sufficient history and class variation are required. No full-market or uninterrupted data guarantee.

For a separate local lookup using internet access, run from project root

    .\backend\.venv\Scripts\python.exe backend/check34.py SBIN

Replace SBIN with an NSE ticker. The command uses a completed close aligned with the benchmark. This one-off estimate uses price history only. It does not enter the verified ledger. The static site searches saved snapshots and has no on-demand Python server.

## Evidence

Stock research shows three chronological 20-observation holdouts when sufficient history is available. The baseline fits only earlier labels, compares with the training majority and reports multiclass Brier score summed across classes. This uses provider-adjusted history, which can be revised. The 20-session range compares closing prices. Neither changes live rankings.

Learning lab compares confidence bands with realized accuracy and counts direction errors. This measures calibration without automatically changing probabilities. Existing adaptive and news model promotion thresholds remain. The daily verifier waits for a matching subsequent benchmark date. Missing benchmark data can delay verification. The paper simulator uses strong upward forecasts, next reported open and same-day close, equal trade weights and editable assumed round-trip costs. It does not execute orders, model liquidity or know whether publication preceded the open. Previously verified rows without opens are excluded.

News uses GDELT first. On failure, a same-origin scheduled Google News RSS cache is checked. Each publish requests up to ten core stocks and twelve rotating company queries, dependent on feed availability. Results are filtered to 72 hours. These display-only results cannot rewrite saved forecasts. If both feeds fail, saved news and the Google News link remain. No new API key. Existing GitHub and hosting quotas apply.

Tests use synthetic data. No measured improvement or guaranteed trading accuracy. Existing 3.3 setup including private dataset and Space permissions is required.
