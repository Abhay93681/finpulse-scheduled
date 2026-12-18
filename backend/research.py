"""Historical experimental evaluation only. No live trading signals."""
import json, os
from contextlib import closing
from core import connect,now

def init_research():
 with closing(connect()) as c,c: c.execute('CREATE TABLE IF NOT EXISTS research_runs(id INTEGER PRIMARY KEY, created TEXT, report TEXT)')
def evaluate():
 import pandas as pd
 import numpy as np
 from sklearn.ensemble import RandomForestClassifier
 from sklearn.linear_model import LogisticRegression
 from sklearn.metrics import accuracy_score,brier_score_loss
 with closing(connect()) as c: df=pd.read_sql_query('SELECT symbol,session,close,volume FROM prices ORDER BY symbol,session',c)
 reports=[]
 for symbol,g in df.groupby('symbol'):
  g=g.sort_values('session').iloc[:-1].copy() # omit potentially unfinished latest bar
  p=g.close; r=p.pct_change(); g['r1']=r; g['r5']=p.pct_change(5); g['ma']=p/p.rolling(20).mean()-1; g['vol']=r.rolling(10).std(); g['target']=(p.shift(-1)>p).astype(int)
  g=g.iloc[:-1].replace([np.inf,-np.inf],np.nan).dropna(); n=len(g); split=int(n*.7)
  if n<100: continue
  cols=['r1','r5','ma','vol']; train=g.iloc[:split-1]; test=g.iloc[split:]
  if train.target.nunique()<2: continue
  models={'logistic':LogisticRegression(max_iter=1000),'random_forest':RandomForestClassifier(n_estimators=100,max_depth=4,random_state=42,n_jobs=1)}
  if os.getenv('ENABLE_EXTRA_ML','false').lower()=='true':
   from xgboost import XGBClassifier
   from lightgbm import LGBMClassifier
   from catboost import CatBoostClassifier
   models.update(xgboost=XGBClassifier(n_estimators=80,max_depth=3,n_jobs=1),lightgbm=LGBMClassifier(n_estimators=80,max_depth=3,n_jobs=1,verbosity=-1),catboost=CatBoostClassifier(iterations=80,depth=3,verbose=False,thread_count=1,allow_writing_files=False))
  for name,model in models.items():
   model.fit(train[cols],train.target); prob=model.predict_proba(test[cols])[:,1]
   reports.append(dict(symbol=symbol,model=name,train_rows=len(train),test_rows=len(test),test_start=str(test.session.iloc[0]),test_end=str(test.session.iloc[-1]),accuracy=float(accuracy_score(test.target,prob>=.5)),brier=float(brier_score_loss(test.target,prob)),baseline=float((test.target==int(train.target.mean()>=.5)).mean())))
 if not reports: raise RuntimeError('Insufficient historical data')
 with closing(connect()) as c,c: c.execute('INSERT INTO research_runs(created,report) VALUES(?,?)',(now(),json.dumps(reports)))
 return f'{len(reports)} experimental evaluations; no validated live signals'
def research_overview():
 with closing(connect()) as c: row=c.execute('SELECT * FROM research_runs ORDER BY id DESC LIMIT 1').fetchone()
 return {'status':'Experimental historical holdout; not calibrated or prospective','created':row['created'] if row else None,'results':json.loads(row['report']) if row else []}
