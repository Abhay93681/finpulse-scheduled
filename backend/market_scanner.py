"""Separate experimental next-session ranking; not validated trade signals."""
import os, re, csv, io, datetime as dt
from contextlib import closing
from pathlib import Path
from zoneinfo import ZoneInfo
from core import connect, now

def init_market():
 with closing(connect()) as c,c:
  c.executescript('''CREATE TABLE IF NOT EXISTS market_universe(symbol TEXT PRIMARY KEY,name TEXT,exchange TEXT,last_attempt TEXT); CREATE TABLE IF NOT EXISTS market_scores_v3(symbol TEXT PRIMARY KEY,anchor TEXT,payload TEXT,updated TEXT); CREATE TABLE IF NOT EXISTS market_scores(symbol TEXT PRIMARY KEY,anchor TEXT,close REAL,p_up REAL,test_rows INTEGER,brier REAL,updated TEXT);''')

def refresh_universe():
 import requests
 path=Path(__file__).parent/'EQUITY_L.csv'
 raw=path.read_text(encoding='utf-8-sig') if path.exists() else requests.get('https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv',timeout=30).text
 rows=[]
 for r in csv.DictReader(io.StringIO(raw)):
  r={k.strip():v.strip() for k,v in r.items() if k and v}
  if r.get('SYMBOL') and r.get('SERIES') in ('EQ','BE','BZ'): rows.append((r['SYMBOL']+'.NS',r.get('NAME OF COMPANY',r['SYMBOL']),'NSE'))
 if not rows: raise RuntimeError('NSE list unavailable; download EQUITY_L.csv manually')
 with closing(connect()) as c,c: c.executemany('INSERT INTO market_universe(symbol,name,exchange) VALUES(?,?,?) ON CONFLICT(symbol) DO UPDATE SET name=excluded.name',rows)
 return f'{len(rows)} NSE symbols imported'

def score_frame(df):
 import numpy as np
 import pandas as pd
 from sklearn.linear_model import LogisticRegression
 from sklearn.ensemble import RandomForestClassifier
 from sklearn.preprocessing import StandardScaler
 from sklearn.pipeline import make_pipeline
 from sklearn.metrics import log_loss
 c=df.close.astype(float); r=c.pct_change(); f=pd.DataFrame(index=df.index)
 for n in (1,5,10,20,60): f[f'ret{n}']=c.pct_change(n)
 for n in (10,20,50): f[f'ma{n}']=c/c.rolling(n).mean()-1
 f['vol']=r.rolling(20).std(); gain=r.clip(lower=0).rolling(14).mean(); loss=(-r.clip(upper=0)).rolling(14).mean()
 f['rsi']=gain/(gain+loss).replace(0,np.nan); f['macd']=(c.ewm(span=12).mean()-c.ewm(span=26).mean())/c
 future=c.shift(-1)/c-1; y=pd.Series(np.where(future>.005,2,np.where(future<-.005,0,1)),index=c.index).where(future.notna())
 f=f.replace([np.inf,-np.inf],np.nan).dropna(); labeled=f.join(y.rename('target')).dropna(); n=len(labeled); a=int(n*.6); b=int(n*.8)
 if n<400 or f.index[-1]!=df.index[-1]:return None
 train,cal,test=labeled.iloc[:a-1],labeled.iloc[a:b-1],labeled.iloc[b:]; cols=list(f.columns)
 if any(set(x.target)!={0,1,2} for x in (train,cal,test)):return None
 models=[make_pipeline(StandardScaler(),LogisticRegression(max_iter=500)),RandomForestClassifier(n_estimators=100,min_samples_leaf=15,random_state=42,n_jobs=1)]
 for m in models:m.fit(train[cols],train.target.astype(int))
 def raw(x):return np.mean([m.predict_proba(x) for m in models],axis=0)
 calibrator=LogisticRegression(max_iter=500).fit(raw(cal[cols]),cal.target.astype(int))
 probs=calibrator.predict_proba(raw(test[cols])); actual=test.target.astype(int).to_numpy(); prior=train.target.value_counts(normalize=True).reindex([0,1,2]).to_numpy(); baseline=np.tile(prior,(len(test),1))
 loss=log_loss(actual,probs,labels=[0,1,2]); base=log_loss(actual,baseline,labels=[0,1,2]); acc=float((probs.argmax(axis=1)==actual).mean()); baseacc=float((actual==prior.argmax()).mean()); pred=calibrator.predict_proba(raw(f.iloc[[-1]]))[0]
 return dict(p_down=float(pred[0]),p_side=float(pred[1]),p_up=float(pred[2]),test_rows=len(test),log_loss=float(loss),baseline_loss=float(base),accuracy=acc,baseline_accuracy=baseacc,eligible=bool(loss<base and acc>baseacc and len(test)>=80))

def analyze(symbol):
 import yfinance as yf
 import pandas as pd
 if not re.fullmatch(r'[A-Z0-9&_.-]{1,40}\.(NS|BO)',symbol): raise ValueError('Invalid symbol')
 df=yf.Ticker(symbol).history(period='5y',interval='1d',auto_adjust=True,timeout=15)
 if df.empty:return None
 frame=pd.DataFrame({'session':[str(i.date()) for i in df.index],'close':df.Close.to_numpy()})
 local=dt.datetime.now(ZoneInfo('Asia/Kolkata')); today=local.date(); cutoff=today if local.time()>=dt.time(16) else today-dt.timedelta(days=1); frame=frame[(frame.session<=cutoff.isoformat()) & (frame.close>0)].dropna()
 if frame.empty:return None
 last=frame.iloc[-1]; anchor=last.session
 if (today-dt.date.fromisoformat(anchor)).days>4:return None
 result=score_frame(frame)
 if result is None:return None
 import json
 payload=dict(symbol=symbol,anchor=anchor,close=float(last.close),**result)
 with closing(connect()) as c,c: c.execute('INSERT OR REPLACE INTO market_scores_v3 VALUES(?,?,?,?)',(symbol,anchor,json.dumps(payload),now()))
 return payload

def scan_batch():
 import time
 with closing(connect()) as c: rows=c.execute('SELECT symbol FROM market_universe ORDER BY last_attempt IS NOT NULL,last_attempt LIMIT ?',(max(1,min(30,int(os.getenv('MARKET_BATCH_SIZE','10')))),)).fetchall()
 count=0
 for row in rows:
  s=row[0]
  with closing(connect()) as c,c: c.execute('UPDATE market_universe SET last_attempt=? WHERE symbol=?',(now(),s))
  try: count+=analyze(s) is not None
  except Exception:
    import logging
    logging.exception("Market scan failed for %s",s)
  time.sleep(2)
 return f'{count}/{len(rows)} stocks scored'

def rankings():
 import json
 cutoff=(dt.datetime.now(ZoneInfo('Asia/Kolkata')).date()-dt.timedelta(days=4)).isoformat()
 with closing(connect()) as c:
  total=c.execute('SELECT count(*) FROM market_universe').fetchone()[0]
  anchor=c.execute('SELECT max(anchor) FROM market_scores_v3 WHERE anchor>=?',(cutoff,)).fetchone()[0]
  rows=[dict(json.loads(r[0]),name=r[1]) for r in c.execute('SELECT s.payload,u.name FROM market_scores_v3 s JOIN market_universe u USING(symbol) WHERE anchor=?',(anchor,))]
 def ranked(k):return sorted([r for r in rows if r['eligible'] and r[k]>=.70],key=lambda r:r[k],reverse=True)[:5]
 def experimental(k):return sorted(rows,key=lambda r:r[k],reverse=True)[:5]
 return dict(total=total,scored=len(rows),anchor=anchor,up=ranked('p_up'),down=ranked('p_down'),experimental_up=experimental('p_up'),experimental_down=experimental('p_down'))

def search(q):
 with closing(connect()) as c:return [dict(r) for r in c.execute('SELECT symbol,name,exchange FROM market_universe WHERE symbol LIKE ? OR name LIKE ? ORDER BY symbol LIMIT 100',('%'+q+'%','%'+q+'%'))]
