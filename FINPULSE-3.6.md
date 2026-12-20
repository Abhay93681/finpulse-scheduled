# FinPulse 3.6 • Daily news experiment

Install from the existing 3.5 Git root on Windows. Save the ZIP in Downloads. Run the following in PowerShell.

    $dest = Join-Path $env:TEMP ("fp36-" + [guid]::NewGuid())
    Expand-Archive -LiteralPath "$HOME\Downloads\FinPulse_3_6_Update.zip" -DestinationPath $dest -ErrorAction Stop
    .\backend\.venv\Scripts\python.exe "$dest\install36.py"
    git diff --cached --stat

The installer checks for local edits, backs up affected originals to a temporary folder and stages only the update. Keep that backup. No changes to workflows, secrets or stored forecasts. Review the diff. If any step fails stop before pushing.

    Push-Location backend
    .\.venv\Scripts\python.exe -m unittest discover -s tests
    Pop-Location
    npm ci --prefix static-ui
    npm run build --prefix static-ui -- --base=./
    git diff --cached --check
    git commit -m "FinPulse 3.6 verified daily news experiment"
    git push origin main

Run Publish FinPulse dashboard on main. Verify 3.6 and News impact in Learning lab. After a successful weekday close batch check News for a recorded stock. Earlier forecasts keep their original probabilities. The weekend time check remains intact.

## How to interpret the numbers

The news page includes up to 72 hours of stories. A displayed article may concern multiple companies, arrive after the forecast or be unrelated to this instrument. Browser-only results and publishing-only news never enter the training ledger. The daily job imports eligible intraday cache entries, general feeds and daily company RSS available by the cutoff. Intraday scans prioritize SBI, TCS, Reliance, Infosys and HDFC Bank alongside rotating queries. External feeds can fail. Missing data is not a neutral return.

The new component applies only to next-session close versus the anchor close, with a ±0.5% sideways band. It does not make an intraday or multi-week probability adjustment. It reads up to 20 recent deduplicated single-company headlines per forecast within 48 hours. English rules look for earnings, orders, regulatory, credit and guidance events. Headline rules can misread context. Opposite signs cancel the experiment. Contributions decay by half every 12 hours. Repeated events of a type and sign count once. Evidence is capped, and weak evidence is excluded.

For 30 verified eligible examples, five dates, all three price outcomes and at least five positive and five negative examples, a regularized coefficient is learned from earlier outcomes. It scales the signed event score. Up and down probabilities are multiplied by exp(delta) and exp(-delta), respectively, then all three classes are normalized. Delta is bounded to ±0.25 in log-weight units. When there is no positive fitted weight there is no event trial. The last 20,000 verified rows are considered.

The experiment records its candidate before the outcome. Only matched price and event forecasts count. To qualify it needs 200 paired results across 20 forecast dates, more than 2% lower log loss, a lower multiclass Brier score and no drop in accuracy. The existing adaptive and tone models take precedence if already active. The published model tag events-v36 identifies use of the new component. The rules are design choices, not proof of improved performance or statistical significance. Outcomes can be correlated across companies. Review data quality and performance across different markets.

Offline tests use fixtures. Live effects depend on deployment, eligible data and many future closes. Never treat the displayed probability as a guarantee or as a measured success rate.
