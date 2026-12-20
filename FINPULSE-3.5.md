# FinPulse 3.5 • Update for scheduled 3.4

## Install on Windows
Keep the ZIP in Downloads. Open PowerShell in the existing 3.4 Git root.

    $dest = Join-Path $env:TEMP ("fp35-" + [guid]::NewGuid())
    Expand-Archive -LiteralPath "$HOME\Downloads\FinPulse_3_5_Update.zip" -DestinationPath $dest -ErrorAction Stop
    .\backend\.venv\Scripts\python.exe "$dest\install35.py"
    git diff --cached --stat

The installer backs up changed originals outside Git and stages the listed files only. If it detects edits or staged files, review them first. It does not upload or deploy. Keep the original database, venv and secrets. If files were already copied manually, matching project files can still be staged.

Test before pushing. Run each step only if the previous one succeeds.

    Push-Location backend
    .\.venv\Scripts\python.exe -m unittest discover -s tests
    Pop-Location
    npm ci --prefix static-ui
    npm run build --prefix static-ui -- --base=./
    git diff --cached --check
    git commit -m "FinPulse 3.5 coverage, news, AMFI and comparisons"
    git push origin main

Run Publish FinPulse dashboard on main. Confirm the new version, NAV directory and Forecast coverage on Learning lab. The existing FinPulse daily learning workflow runs on weekdays at 16:17 IST, subject to runner delays. It needs a completed same-day close. A dashboard publish alone cannot create new forecasts.

## Changes and limits

- Scheduled daily limit defaults to 300 attempts. Optional GitHub Actions variable FP_DAILY_LIMIT accepts 120 to 500. DAILY_PRIORITY accepts up to 20 comma-separated NSE tickers. SBI and TCS have early fetch and retry logic. Old rows stay unchanged. With 2,648 listings even 300 successes would cover only 11.33% that day. The rest rotate. Monitor quota, timeouts, availability and rate limits. Lower the variable if jobs hit the timeout. No new paid service is required.
- Market count uses the published universe. Availability counts distinguish 1, 5 and 20 sessions. An error in longer horizons no longer discards a valid one-day forecast. Missing bars or classes still prevent estimates. The displayed expiry is an approximate weekday close and may be early on exchange holidays. Benchmark dates control outcome verification.
- Each publish merges scheduled Google News RSS with the saved headlines. Find latest also tries GDELT for up to six seconds. Provider failures can still occur. Display news never rewrites forecasts. Existing adaptive activation rules remain in force.
- AMFI directory uses https://portal.amfiindia.com/spages/NAVAll.txt from https://www.amfiindia.com/net-asset-value/nav-download and downloads only when the funds page opens in the browser. The workflow fetches the report at publication. Search by plan, scheme name or code. Read the NAV date. The historical comparison remains separate for the configured plans. The directory depends on upstream availability.
- Assistant examples include Compare SBI vs TCS, SBIN 5 din, TCS 20 sessions and INFY accuracy. Local rules and model data handle these questions. There is no open-ended cloud chat service or secret in frontend code.
- Review the daily job log, System and Learning lab after the first completed market scan. Check forecast counts, delayed outcomes, realized accuracy, costs and missing classes. A model must demonstrate better loss and no accuracy decline over paired outcomes before activation. An activated model can still lose money. Neither software tests nor coverage prove profitability.
- Offline checks used controlled fixtures including two consecutive simulated trading sessions. The test portfolio, simulated NAV and news are never shipped as real predictions. No live financial validation or trading is included.
