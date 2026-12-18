"""Prospective daily research ledger. Only publish before the next session opens."""
import datetime as dt,json
from contextlib import closing
from zoneinfo import ZoneInfo
from core import connect,now
IST=ZoneInfo('Asia/Kolkata')
def init_ledger():
 with closing(connect()) as c,c:
  c.executescript('''CREATE TABLE IF NOT EXISTS forward_v2(symbol TEXT,anchor TEXT,created TEXT,close REAL,direction TEXT,payload TEXT,PRIMARY KEY(symbol,anchor)); CREATE TABLE IF NOT EXISTS forward_outcome_v2(symbol TEXT,anchor TEXT,actual_session TEXT,actual_close REAL,actual_direction TEXT,correct INTEGER,PRIMARY KEY(symbol,anchor)); CREATE TRIGGER IF NOT EXISTS forward_v2_no_update BEFORE UPDATE ON forward_v2 BEGIN SELECT RAISE(ABORT,'immutable forecast'); END; CREATE TRIGGER IF NOT EXISTS forward_v2_no_delete BEFORE DELETE ON forward_v2 BEGIN SELECT RAISE(ABORT,'immutable forecast'); END;''')
def direction(change):return 'up' if change>.005 else 'down' if change<-.005 else 'side'
def record_forward():
 from market_scanner import analyze
 local=dt.datetime.now(IST)
 if local.weekday()>=5 or local.time()<dt.time(16,0):return 'Waiting for completed weekday session'
 with closing(connect()) as c: symbols=[r[0] for r in c.execute('SELECT DISTINCT symbol FROM prices LIMIT 20')]
 count=0
 for symbol in symbols:
  # Existing scanner excludes current day: use a fresh completed daily frame instead.
  import yfinance as yf
  import pandas as pd
  from market_scanner import score_frame
  try:
   d=yf.Ticker(symbol).history(period='5y',interval='1d',auto_adjust=False,timeout=12)
   if d.empty:continue
   f=pd.DataFrame({'session':[str(i.date()) for i in d.index],'close':d.Close.to_numpy()}).dropna()
   f=f[(f.session<=local.date().isoformat()) & (f.close>0)]
   if f.empty or f.iloc[-1].session!=local.date().isoformat():continue
   r=score_frame(f)
   if not r:continue
   anchor=f.iloc[-1].session; close=float(f.iloc[-1].close)
   pred=max(('up','down','side'),key=lambda k:r['p_'+k])
   if dt.datetime.now(IST).date()!=local.date():break
   with closing(connect()) as c,c:
    count+=c.execute('INSERT OR IGNORE INTO forward_v2 VALUES(?,?,?,?,?,?)',(symbol,anchor,now(),close,pred,json.dumps(r))).rowcount
  except Exception:
   import logging;logging.exception('Forward forecast failed: %s',symbol)
 return f'{count} new prospective experimental forecasts'
def verify_forward():
 import yfinance as yf
 local=dt.datetime.now(IST); cutoff=local.date() if local.time()>=dt.time(16) else local.date()-dt.timedelta(days=1)
 with closing(connect()) as c: rows=c.execute('SELECT f.* FROM forward_v2 f LEFT JOIN forward_outcome_v2 o USING(symbol,anchor) WHERE o.symbol IS NULL AND f.anchor<?',(cutoff.isoformat(),)).fetchall()
 count=0
 for r in rows:
  try:
   d=yf.Ticker(r['symbol']).history(start=r['anchor'],end=(cutoff+dt.timedelta(days=1)).isoformat(),auto_adjust=False,timeout=12)
   d=d[d.index.date>dt.date.fromisoformat(r['anchor'])]
   if d.empty:continue
   first=d.iloc[0]; price=float(first.Close)
   if price<=0 or float(first.get('Stock Splits',0))!=0 or float(first.get('Dividends',0))!=0:continue
   actual=direction(price/r['close']-1)
   with closing(connect()) as c,c:count+=c.execute('INSERT OR IGNORE INTO forward_outcome_v2 VALUES(?,?,?,?,?,?)',(r['symbol'],r['anchor'],str(d.index[0].date()),price,actual,int(actual==r['direction']))).rowcount
  except Exception:
   import logging;logging.exception('Forward verification failed')
 return f'{count} prospective outcomes verified'
def ledger():
 with closing(connect()) as c:
  rows=[dict(r) for r in c.execute('SELECT f.*,o.actual_session,o.actual_close,o.actual_direction,o.correct FROM forward_v2 f LEFT JOIN forward_outcome_v2 o USING(symbol,anchor) ORDER BY created DESC LIMIT 100')]
  n=c.execute('SELECT count(*) FROM forward_v2').fetchone()[0]; v,k=c.execute('SELECT count(*),coalesce(sum(correct),0) FROM forward_outcome_v2').fetchone()
 return dict(total=n,verified=v,accuracy=k/v if v else None,rows=rows)
