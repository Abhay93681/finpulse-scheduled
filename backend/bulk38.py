"""NSE full bhavcopy cache. One report per historical session, shared by all stocks."""
import csv,datetime as dt,io,math,time,os
from contextlib import closing
from core import connect
import pandas as pd

def parse(data,day,minimum=500):
    records={}
    date=dt.date.fromisoformat(day)
    for raw in csv.DictReader(io.StringIO(data)):
        r={k.strip().upper():v.strip() for k,v in raw.items() if k and v}
        try:
            if r['SERIES'] not in ('EQ','BE','BZ') or dt.datetime.strptime(r['DATE1'],'%d-%b-%Y').date()!=date:continue
            s=r['SYMBOL']+'.NS'
            vals=[float(r[k]) for k in ('OPEN_PRICE','CLOSE_PRICE','PREV_CLOSE','TTL_TRD_QNTY')]
            if not all(math.isfinite(v) and v>0 for v in vals):continue
            if s not in records or r['SERIES']=='EQ':records[s]=(s,day,*vals)
        except (KeyError,ValueError,OverflowError):continue
    if len(records)<minimum:raise ValueError('Incomplete or wrong-date NSE report')
    return list(records.values())

def download(day):
    import requests
    stamp=dt.date.fromisoformat(day).strftime('%d%m%Y')
    url='https://nsearchives.nseindia.com/products/content/sec_bhavdata_full_'+stamp+'.csv'
    r=requests.get(url,timeout=(4,10))
    r.raise_for_status()
    return parse(r.content.decode('utf-8-sig'),day)

def cache(dates,day,deadline):
    wanted=sorted(set(x for x in dates if x<=day))[-225:]
    with closing(connect()) as c,c:
        c.executescript("""CREATE TABLE IF NOT EXISTS bulk38(s TEXT,d TEXT,o REAL,p REAL,prev REAL,v REAL,PRIMARY KEY(s,d)) WITHOUT ROWID;
          CREATE INDEX IF NOT EXISTS bulk_day ON bulk38(d);""")
        if not wanted:return {},0
        known={r[0] for r in c.execute('SELECT DISTINCT d FROM bulk38')}
        failures=0
        for date in reversed(wanted):
            if date in known:continue
            if failures>=3 or time.monotonic()>deadline:break
            try:
                rows=download(date)
                c.executemany('INSERT OR IGNORE INTO bulk38 VALUES(?,?,?,?,?,?)',rows)
                c.commit()
                known.add(date)
                failures=0
            except Exception as e:
                print('NSE report unavailable',date,type(e).__name__)
                failures+=1
                if getattr(getattr(e,'response',None),'status_code',0) in (403,429):break
            time.sleep(1)
        c.execute('DELETE FROM bulk38 WHERE d<?',(wanted[0],))
        pool={}
        for s,d,o,p,prev,v in c.execute('SELECT s,d,o,p,prev,v FROM bulk38 WHERE d>=? AND d<=? ORDER BY s,d',(wanted[0],day)):
            pool.setdefault(s,[]).append((d,o,p,prev,v))
    return pool,len(known.intersection(wanted))

def frame(rows,dates,day):
    if not rows or rows[-1][0]!=day:return None
    # Use only a contiguous series. Do not bridge missing bars or adjusted reference prices.
    valid=[]
    for bar,date in zip(reversed(rows),reversed(dates)):
        if bar[0]!=date or (valid and abs(valid[-1][3]-bar[2])>.011):break
        valid.append(bar)
    if not valid:return None
    d=pd.DataFrame(valid[::-1],columns=['date','Open','Close','Prev','Volume'])
    d.index=pd.to_datetime(d.pop('date'))
    d.attrs['source']='NSE full bhavcopy · raw close'
    return d

class Reader:
    def __init__(self,dates,day,deadline,allowance):
        self.dates,self.day,self.left=dates,day,allowance
        self.pool,self.days=cache(dates,day,deadline)
        self.used=set()
        print('Bulk reports available',self.days,'symbols',len(self.pool))
    def history(self,s,start=None):
        d=frame(self.pool.get(s),self.dates,self.day)
        if d is not None and ((start and str(d.index[0].date())<=start) or (not start and len(d)>=195)):
            self.used.add(s)
            return d
        return None
