import os, math, datetime as dt
from contextlib import closing
import numpy as np
from core import connect, now

def init_funds():
 with closing(connect()) as c,c:
  c.execute('CREATE TABLE IF NOT EXISTS fund_meta(scheme TEXT PRIMARY KEY,name TEXT,category TEXT,fetched TEXT)')

def collect_funds(codes=None):
 import requests
 codes=codes if codes is not None else list(dict.fromkeys(os.getenv('MF_SCHEMES',os.getenv('MF_SCHEME','119551')).split(',')))[:20]
 count=0; failures=[]
 for code in codes:
  code=code.strip()
  if not code.isdigit(): failures.append(code); continue
  try:
   r=requests.get(f'https://api.mfapi.in/mf/{code}',timeout=25); r.raise_for_status(); data=r.json(); meta=data['meta']; rows=[]
   for item in data['data']:
    v=float(item['nav']); day=dt.datetime.strptime(item['date'],'%d-%m-%Y').date().isoformat()
    if math.isfinite(v) and v>0 and day<=dt.date.today().isoformat(): rows.append((code,day,v,now()))
   if not rows: raise ValueError('Empty NAV history')
   with closing(connect()) as c,c:
    c.executemany('INSERT OR REPLACE INTO nav VALUES(?,?,?,?)',rows)
    c.execute('INSERT OR REPLACE INTO fund_meta VALUES(?,?,?,?)',(code,meta.get('scheme_name',code),meta.get('scheme_category','Unknown'),now()))
   count+=len(rows)
  except Exception: failures.append(code)
 if failures: raise RuntimeError(f'{count} rows saved; failed schemes: {failures}')
 return f'{count} NAV observations fetched'

def metrics(rows):
 if not rows: return {}
 dates=[dt.date.fromisoformat(r[0]) for r in rows]; v=np.array([r[1] for r in rows],dtype=float); days=(dates[-1]-dates[0]).days
 out={'latest_nav':float(v[-1]),'as_of':str(dates[-1]),'observations':len(v),'cagr':None,'volatility':None,'sharpe':None,'sortino':None,'max_drawdown':float(np.min(v/np.maximum.accumulate(v)-1)),'returns':{},'rolling_1y':None}
 if days>=365: out['cagr']=float((v[-1]/v[0])**(365.25/days)-1)
 for years in (1,3,5):
  target=dates[-1]-dt.timedelta(days=round(365.25*years)); idx=[i for i,d in enumerate(dates) if d<=target]
  if idx and (target-dates[idx[-1]]).days<=7: out['returns'][str(years)]=float((v[-1]/v[idx[-1]])**(365.25/(dates[-1]-dates[idx[-1]]).days)-1)
 # Monthly last available observations, annualized; zero risk-free assumption.
 monthly={d.strftime('%Y-%m'):x for d,x in zip(dates,v)}; keys=list(monthly); vals=np.array(list(monthly.values())); contiguous=all((int(b[:4])*12+int(b[5:]))-(int(a[:4])*12+int(a[5:]))==1 for a,b in zip(keys,keys[1:]))
 if contiguous and len(vals)>=14:
  # Drop first and last potentially incomplete months.
  ret=vals[2:-1]/vals[1:-2]-1; sd=np.std(ret,ddof=1); down=np.sqrt(np.mean(np.minimum(ret,0)**2)); out['volatility']=float(sd*np.sqrt(12)); out['sharpe']=float(np.mean(ret)/sd*np.sqrt(12)) if sd>0 else None; out['sortino']=float(np.mean(ret)/down*np.sqrt(12)) if down>0 else None
  if len(vals)>=15:
   rolling=vals[13:-1]/vals[1:-13]-1; out['rolling_1y']={'min':float(min(rolling)),'max':float(max(rolling)),'median':float(np.median(rolling)),'samples':len(rolling)}
 return out

def fund_overview():
 with closing(connect()) as c:
  result=[]
  for r in c.execute('SELECT DISTINCT scheme FROM nav ORDER BY scheme'):
   code=r[0]; meta=c.execute('SELECT * FROM fund_meta WHERE scheme=?',(code,)).fetchone(); rows=c.execute('SELECT day,value FROM nav WHERE scheme=? ORDER BY day',(code,)).fetchall(); result.append({'scheme':code,'name':meta['name'] if meta else code,'category':meta['category'] if meta else 'Unknown',**metrics(rows)})
 return result

def calculate(kind,amount,annual_rate,months,initial=0):
 rate=(1+annual_rate/100)**(1/12)-1; balance=initial if kind=='swp' else (amount if kind=='lumpsum' else 0); withdrawn=0
 for _ in range(months):
  balance*=1+rate
  if kind=='sip': balance+=amount
  if kind=='swp': payment=min(balance,amount); balance-=payment; withdrawn+=payment
 return {'final_balance':round(balance,2),'withdrawn':round(withdrawn,2),'contributed':amount*months if kind=='sip' else amount if kind=='lumpsum' else initial,'assumption':'Constant effective annual return; month-end cash flows; no tax, fees or inflation.'}

_catalogue=[]
_catalogue_at=0
def search_funds(q):
 import requests,time
 global _catalogue,_catalogue_at
 if not _catalogue or time.monotonic()-_catalogue_at>86400:
  r=requests.get('https://api.mfapi.in/mf',timeout=20); r.raise_for_status(); _catalogue=r.json(); _catalogue_at=time.monotonic()
 return [x for x in _catalogue if q.casefold() in x.get('schemeName','').casefold()][:50]
