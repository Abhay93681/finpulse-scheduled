# FinPulse AI Pro — Phase 1 foundation
This is a local starter, not the complete 43-section system. The original specifications are retained in MASTER_SPEC.txt and AUTONOMOUS_SPEC.txt.

## Windows PowerShell (three terminals)
1. `cd backend`; `py -m venv .venv`; `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`; `.\.venv\Scripts\python.exe -m uvicorn main:app --port 8000`
2. From project root: `cd backend`; `.\.venv\Scripts\python.exe worker.py`
3. From project root: `cd frontend`; `npm install`; `npm run dev`; open http://localhost:5173.

Worker is independent of the browser; keep its process and computer running. Run only one worker. Daily backup at 02:00 IST. No AI APIs or paid services required for this foundation.

Implemented: SQLite schema, immutable prediction records, outcome schema, real heartbeat, daily SQLite snapshot, read-only status API, React dashboard. No financial predictions are generated. Authentication, market ingestion, outcome verification, AI models, continuous learning, job recovery, autostart, deployment and regulatory review remain future phases. Do not expose this unauthenticated local API publicly. 99% is a research target, not a guarantee.

## Phase 2
Stop existing processes before copying files. Preserve existing backend/.env, .venv and finpulse.db. Install backend requirements, start API and one worker, then frontend. Optional sentiment: pip install torch transformers; set ENABLE_FINBERT=true in backend/.env and restart worker. First model download needs internet. Data is research-only, subject to source terms; daily bars may be incomplete. No prediction model or continuous learning is implemented yet. No authenticated public deployment. Check /api/data/overview and job logs. Schedules are in-memory and start fresh on restart.

## Phase 3
Install updated requirements. Optional extra models: pip install xgboost lightgbm catboost, then ENABLE_EXTRA_ML=true. Copy new settings from .env.example without replacing existing secrets. Set provider model IDs from your account; hosted AI is disabled by default because billing depends on account configuration. Enable only after confirming free quota and disabling billing where possible. Ollama can run locally with OLLAMA_MODEL set to an installed model. Explanations run every 15 minutes; experimental chronological holdout evaluation runs five minutes after startup and weekly thereafter. No live predictions, calibration, River learning or model promotion yet. API endpoints /api/ai/explanations and /api/models/performance. Repeated historical evaluations are not independent prospective evidence. Raw prices may contain corporate-action distortions. Do not use for trading.

## Phase 4
Experimental daily direction ensemble, chronological train/calibration/test partitions, model artifacts and immutable prediction history. Forecasts scheduled 08:45 IST weekdays (holiday calendar not implemented); conservative previous-weekday bar and freshness checks may skip forecasts. Current day bars excluded. Verification hourly using first subsequent historical daily bar. No 99% validated scanner, no online learning, no transaction cost modeling or corporate-action adjustment. Do not trade on these results. Keep .env, database and venv when upgrading. Install requirements again; optional extra ML packages from Phase 3. Endpoint /api/predictions/history. Start backend, worker and frontend as before. Models are experimental and historical test results are not prospective accuracy. Never load untrusted joblib files.

## Phase 5
Install updated requirements (River). Set AUTO_LEARNING=true. Restart backend and worker. Every 15 minutes the worker replays verified forecasts with immutable feature snapshots in chronological event order into per-symbol River logistic regression challengers. ADWIN monitors challenger errors. The model is rebuilt from persistent snapshots each run, not promoted to production. Older forecasts without snapshots are excluded. API: GET /api/learning/status. No new API key required. Optuna, persistent challenger artifacts and production promotion are future work. No exchange holiday or corporate action fix is included. Do not run multiple worker processes. Research only.

## Phase 6
Install updated requirements. OPTUNA_TRIALS=8 (bounded 1–30). Worker runs optimization after 10 minutes and weekly thereafter. GET /api/models/optimization shows historical research comparisons. Random forest tuning uses chronological CV with a one-row gap and a separate historical evaluation segment. Repeated runs may reuse that segment; this is not independent prospective validation. Artifacts are saved under models/research; no automatic promotion, rollback, or production suspension is implemented. Keep existing database and environment. No additional API key required.

## Phase 7
Scanner diagnostics endpoint and 15-minute worker job. Fixed 99% research threshold; nominal Wilson lower bound by symbol and direction. No opportunities are released until independent validation, effective sample size, model agreement and risk gates are implemented. No new keys or packages required. Historical bounds are descriptive only.

## Phase 8
Set MF_SCHEMES to comma-separated MFAPI scheme codes; worker fetches full available NAV history on startup and every 12 hours. Compare at /api/funds/compare; scenario calculator at /api/funds/calculator. Historical metrics are descriptive; missing history produces null. Monthly risk metrics assume zero risk-free rate. No portfolio allocation or AI fund-specific research yet. Compare like-for-like growth plans; distribution NAVs do not capture total returns. No live API or browser integration test performed.

## Phase 9
Responsive navigation, persistent theme and watchlist, symbol search, historical close chart, and existing research panels. New GET /api/data/history?symbol=RELIANCE.NS reads existing SQLite prices. No new frontend dependencies. Chart uses SVG; no live quotes or interactive chatbot. Preserve .env, database and models when updating. Run npm install and npm run build in frontend to verify locally.

Phase 9.1: NSE catalogue, batch scoring, individual NSE/BSE ticker analysis. Rankings experimental, not-up includes flat. Download EQUITY_L.csv manually if provider unavailable. MARKET_BATCH_SIZE=10 optional. No BSE catalogue or index filters yet.
