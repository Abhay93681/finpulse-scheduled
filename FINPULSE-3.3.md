# FinPulse 3.3 | Stock news and price outlook

Update for FinPulse 3.2 scheduled repository. Extract into a separate folder. Run install33.py from the existing repository root using its backend Python. This checks main, stages the patch files only and stops if these paths contain other edits. Review git diff --cached --stat, commit and push main. Run FinPulse morning and intraday, then check Publish FinPulse dashboard in Actions. To undo, revert the update commit. No database reset or new API keys.

## How to use News

1. Search a symbol such as SBIN.NS or a company name. When several listings match, choose one. Keyword search works across all saved companies when the stock field is empty. Tone and 6, 24, 48 or 72 hour filters affect the list only.
2. Find latest requests English-language GDELT DOC results for the selected company, using its name and ticker in a public query. The request goes from the browser to GDELT only on click. The service may be unavailable, delayed, rate limited or blocked. The timestamp is its first-seen time. Web results are temporary and never enter the private training ledger. Google News opens an external search. The regular Refresh button reloads the published snapshot.
3. Optional GitHub repository variable NEWS_PRIORITY can list up to ten comma-separated symbols from the existing 127-stock watchlist, e.g. SBIN,TCS,INFY. These get feed checks along with the rotating batch from the next scan. This does not expand price coverage. An indexed listing may have no eligible quote, prediction or story.
4. The scheduled feed exports up to 1,800 distinct headlines from the previous 72 hours at publication. Source-suffix duplicates and common chart and exam pages are filtered. Company aliases and rule-based tone can make mistakes. Optional daily FinBERT annotations appear when available.

## Reading the estimate

The current news outlook is a research cross-check. Single-company positive or negative headline weights halve every 12 hours over 48 hours. Unknown, conflicting and weak evidence can leave no clear direction. An upward or downward lean requires news agreement with an unexpired price model direction of at least 60% and a 15-point lead. Opposing news suppresses the combined signal. These are heuristic thresholds. The model percentage is the recorded estimate, not a new probability based on a browser search. The News view expires intraday estimates at their stated expiry and daily estimates at the next weekday close, conservatively including exchange holidays. It never rewrites the old daily ranking.

The new scheduled evaluation stores a fixed headline bucket at daily forecast creation. Only verified earlier outcomes enter a pooled frequency estimate. Each tone needs at least 30 observations and 10 dates. The trial uses 85% price probabilities and 15% smoothed observed class frequencies for that tone. The trial can replace price-v1 only with AUTO_LEARNING enabled, 200 paired results across 20 or more anchor dates, over 2% lower log loss and no accuracy decline. Existing active adaptive forecasts take precedence. The News panel shows sample size, sessions and the two scores. This observational comparison is not a causal estimate. Related stocks and repeated news may overlap. No return or accuracy is guaranteed.

## Checks

From backend run python -m unittest discover -s tests -v with project dependencies. From the project root run npm ci --prefix static-ui and npm run build --prefix static-ui -- --base=./. The frontend needs a published snapshot. Local browser checks use simulated provider responses. Live GDELT delivery, market-hour scheduling, new paired accuracy and investment performance remain unverified.
