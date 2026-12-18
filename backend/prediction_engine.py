"""Experimental next observed daily close direction, not trading advice."""
import datetime as dt
import json, os, uuid
from pathlib import Path
from contextlib import closing
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
from core import connect, now, DB

COLS=['r1','r5','ma','vol']
def init_predictions():
 from continuous_learning import init_learning
 init_learning()
 with closing(connect()) as c,c:
  c.executescript('''CREATE TABLE IF NOT EXISTS forecast_details(prediction_id INTEGER PRIMARY KEY REFERENCES predictions(id), anchor_session TEXT NOT NULL, anchor_close REAL NOT NULL, direction INTEGER NOT NULL, UNIQUE(prediction_id)); CREATE TABLE IF NOT EXISTS forecast_keys(symbol TEXT, anchor_session TEXT, PRIMARY KEY(symbol,anchor_session)); CREATE TABLE IF NOT EXISTS forecast_results(prediction_id INTEGER PRIMARY KEY, actual_session TEXT, actual_close REAL); CREATE TABLE IF NOT EXISTS model_checks(version TEXT PRIMARY KEY, symbol TEXT, created TEXT, report TEXT);''')
def features(g):
 g=g.sort_values('session').copy(); p=g.close; r=p.pct_change(); g['r1']=r; g['r5']=p.pct_change(5); g['ma']=p/p.rolling(20).mean()-1; g['vol']=r.rolling(10).std(); g['target']=(p.shift(-1)>p).astype(float); g.loc[p.shift(-1).isna(),'target']=np.nan
 return g.replace([np.inf,-np.inf],np.nan).dropna(subset=COLS)
def bars():
 with closing(connect()) as c: g=pd.read_sql_query('SELECT * FROM prices ORDER BY symbol,session',c)
 # Conservative: exclude current Indian calendar day, even after close.
 return g[g.session<dt.datetime.now(ZoneInfo('Asia/Kolkata')).date().isoformat()]
def generate_predictions():
 from sklearn.linear_model import LogisticRegression
 from sklearn.ensemble import RandomForestClassifier, VotingClassifier
 from sklearn.metrics import accuracy_score,brier_score_loss,precision_score,f1_score
 import joblib
 count=0; today=dt.datetime.now(ZoneInfo('Asia/Kolkata')).date()
 for symbol,g in bars().groupby('symbol'):
  f=features(g); labeled=f.dropna(subset=['target']); n=len(labeled); a=int(n*.6); b=int(n*.8)
  if n<150 or f.empty: continue
  last=f.iloc[-1]; anchor=str(last.session)
  if (today-dt.date.fromisoformat(anchor)).days>4: continue
  if (dt.datetime.now(dt.timezone.utc)-dt.datetime.fromisoformat(last.fetched)).total_seconds()>7200: continue
  with closing(connect()) as c:
   if c.execute('SELECT 1 FROM forecast_keys WHERE symbol=? AND anchor_session=?',(symbol,anchor)).fetchone(): continue
  train=labeled.iloc[:a-1]; cal=labeled.iloc[a:b-1]; test=labeled.iloc[b:]
  if any(x.target.nunique()<2 for x in (train,cal,test)): continue
  models=[('lr',LogisticRegression(max_iter=1000)),('rf',RandomForestClassifier(n_estimators=100,max_depth=4,n_jobs=1,random_state=42))]
  if os.getenv('ENABLE_EXTRA_ML','false').lower()=='true':
   from xgboost import XGBClassifier
   from lightgbm import LGBMClassifier
   from catboost import CatBoostClassifier
   models += [('xgb',XGBClassifier(n_estimators=80,max_depth=3,n_jobs=1)),('lgb',LGBMClassifier(n_estimators=80,max_depth=3,n_jobs=1,verbosity=-1)),('cat',CatBoostClassifier(iterations=80,depth=3,verbose=False,thread_count=1,allow_writing_files=False))]
  model=VotingClassifier(models,voting='soft'); model.fit(train[COLS],train.target.astype(int))
  calibrator=LogisticRegression(); calibrator.fit(model.predict_proba(cal[COLS])[:,1].reshape(-1,1),cal.target.astype(int))
  def prob(x): return calibrator.predict_proba(model.predict_proba(x)[:,1].reshape(-1,1))[:,1]
  p=prob(test[COLS]); pred=p>=.5; report=dict(test_rows=len(test),accuracy=float(accuracy_score(test.target,pred)),brier=float(brier_score_loss(test.target,p)),precision=float(precision_score(test.target,pred,zero_division=0)),f1=float(f1_score(test.target,pred,zero_division=0)),baseline=float((test.target==int(train.target.mean()>=.5)).mean()),test_start=str(test.session.iloc[0]),test_end=str(test.session.iloc[-1]))
  # Do not issue a retrospective forecast if the next session has already begun.
  # Only publish before 09:15 IST, on a weekday; holidays may defer verification.
  local=dt.datetime.now(ZoneInfo('Asia/Kolkata'))
  if local.weekday()>=5 or local.time()>=dt.time(9,15): continue
  if anchor>=local.date().isoformat(): continue
  # Avoid forecasting from an older bar if a weekday has elapsed (holiday abstention).
  previous=local.date()-dt.timedelta(days=1)
  while previous.weekday()>=5: previous-=dt.timedelta(days=1)
  if anchor!=previous.isoformat(): continue
  version=uuid.uuid4().hex; folder=DB.parent/'models'; folder.mkdir(exist_ok=True)
  joblib.dump({'model':model,'calibrator':calibrator,'features':COLS,'report':report},folder/(version+'.joblib'))
  probability=float(prob(f.iloc[[-1]][COLS])[0])
  with closing(connect()) as c,c:
   if not c.execute('INSERT OR IGNORE INTO forecast_keys VALUES(?,?)',(symbol,anchor)).rowcount: continue
   c.execute('INSERT INTO model_checks VALUES(?,?,?,?)',(version,symbol,now(),json.dumps(report)))
   pid=c.execute('INSERT INTO predictions(symbol,created,horizon,probability,model_version) VALUES(?,?,?,?,?)',(symbol,now(),'next observed daily close',probability,version)).lastrowid
   c.execute('INSERT INTO forecast_details VALUES(?,?,?,?)',(pid,anchor,float(last.close),int(probability>=.5)))
   c.execute("INSERT INTO learning_features VALUES(?,?)",(pid,json.dumps({k:float(last[k]) for k in COLS})))
  count+=1
 return f'{count} new experimental forecasts; publication only before market open'
def verify_predictions():
 count=0
 with closing(connect()) as c,c:
  rows=c.execute('SELECT p.id,p.symbol,p.created,d.* FROM predictions p JOIN forecast_details d ON d.prediction_id=p.id LEFT JOIN outcomes o ON o.prediction_id=p.id WHERE o.prediction_id IS NULL').fetchall()
  cutoff=dt.datetime.now(ZoneInfo('Asia/Kolkata')).date().isoformat()
  for r in rows:
   bar=c.execute('SELECT session,close FROM prices WHERE symbol=? AND session>? AND session<? ORDER BY session LIMIT 1',(r['symbol'],r['anchor_session'],cutoff)).fetchone()
   if not bar: continue
   actual=int(bar['close']>r['anchor_close']); correct=int(actual==r['direction'])
   if c.execute('INSERT OR IGNORE INTO outcomes VALUES(?,?,?)',(r['id'],now(),correct)).rowcount:
    c.execute('INSERT INTO forecast_results VALUES(?,?,?)',(r['id'],bar['session'],bar['close'])); count+=1
 return f'{count} forecasts verified'
def forecast_overview():
 with closing(connect()) as c:
  return [dict(r) for r in c.execute('SELECT p.*,d.anchor_session,d.anchor_close,d.direction,o.correct,o.verified,r.actual_session,r.actual_close,m.report FROM predictions p JOIN forecast_details d ON d.prediction_id=p.id LEFT JOIN outcomes o ON o.prediction_id=p.id LEFT JOIN forecast_results r ON r.prediction_id=p.id LEFT JOIN model_checks m ON m.version=p.model_version ORDER BY p.id DESC LIMIT 100')]
