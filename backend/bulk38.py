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
            if r['SERIES'] not in ('EQ','BE','BZ') or r['DATE1'].upper() not in (date.strftime('%d-%b-%Y').upper(),day,date.strftime('%d-%m-%Y')):continue
            s=r['SYMBOL']+'.NS'
            vals=[float(r[k]) for k in ('OPEN_PRICE','CLOSE_PRICE','PREV_CLOSE','TTL_TRD_QNTY')]
            if not all(math.isfinite(v) and v>0 for v in vals):continue
            if s not in records or r['SERIES']=='EQ':records[s]=(s,day,*vals)
        except (KeyError,ValueError,OverflowError):continue
    if len(records)<minimum:raise ValueError('Incomplete or wrong-date NSE report')
    return list(records.values())

def request_report(url,timeout):
    import requests
    try:
        return requests.get(url,timeout=(5,timeout))
    except requests.Timeout:
        time.sleep(2)
        return requests.get(url,timeout=(7,timeout+10))

def download(day):
    import requests
    stamp=dt.date.fromisoformat(day).strftime('%d%m%Y')
    url='https://nsearchives.nseindia.com/products/content/sec_bhavdata_full_'+stamp+'.csv'
    try:
        r=request_report(url,12)
        r.raise_for_status()
        if r.content.startswith(b'PK'):
            return udiff(r.content,day)
        return parse(r.content.decode('utf-8-sig'),day)
    except (ValueError,requests.RequestException) as exc:
        status=getattr(getattr(exc,'response',None),'status_code',None)
        if status in (401,403,429):raise
        print('Full report failed',day,status or type(exc).__name__,'trying common CM')
    tag=day.replace('-','')
    url=f'https://nsearchives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_{tag}_F_0000.csv.zip'
    r=request_report(url,15)
    r.raise_for_status()
    return udiff(r.content,day)

def problem(exc):
    status=getattr(getattr(exc,'response',None),'status_code',None)
    if status:return 'HTTP '+str(status)
    if isinstance(exc,ValueError):return 'invalid format or incomplete report'
    return type(exc).__name__

def cache(dates,day,deadline):
    wanted=sorted(set(x for x in dates if x<=day))[-225:]
    with closing(connect()) as c,c:
        c.executescript("""CREATE TABLE IF NOT EXISTS bulk38(s TEXT,d TEXT,o REAL,p REAL,prev REAL,v REAL,PRIMARY KEY(s,d)) WITHOUT ROWID;
          CREATE INDEX IF NOT EXISTS bulk_day ON bulk38(d);""")
        c.execute('CREATE TABLE IF NOT EXISTS archive42(day TEXT PRIMARY KEY, message TEXT)')
        def status(message):
            c.execute('INSERT OR REPLACE INTO archive42 VALUES(?,?)',(day,message))
            c.commit()
        if not wanted:
            status('No benchmark calendar available')
            return {},0
        last_error=''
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
                print('NSE report unavailable',date,type(e).__name__,getattr(getattr(e,'response',None),'status_code',''))
                last_error=date+' '+problem(e)
                failures+=1
                if getattr(getattr(e,'response',None),'status_code',0) in (401,403,429) or 'Timeout' in type(e).__name__:break
            time.sleep(1)
        c.execute('DELETE FROM bulk38 WHERE d<?',(wanted[0],))
        ready=len(known.intersection(wanted))
        note=f'{ready}/{len(wanted)} sessions cached'
        if day not in wanted:note+=' · missing benchmark close'
        if last_error:note+=' · '+last_error
        if time.monotonic()>deadline and ready<len(wanted):note+=' · time limit, resumes next batch'
        status(note)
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
        self.status='No archive diagnostics'
        with closing(connect()) as db:
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='archive42'").fetchone():
                r=db.execute('SELECT message FROM archive42 WHERE day=?',(day,)).fetchone()
                if r:self.status=r[0]
        print('Bulk reports available',self.days,'symbols',len(self.pool))
    def complete(self,s):
        rows=self.pool.get(s,())
        if len(rows)<171 or len(self.dates)<171 or rows[-1][0]!=self.day:return False
        prev=None
        for bar,session in zip(reversed(rows[-171:]),reversed(self.dates[-171:])):
            if bar[0]!=session or (prev is not None and abs(prev-bar[2])>.011):return False
            prev=bar[3]
        return True
    def history(self,s,start=None):
        d=frame(self.pool.get(s),self.dates,self.day)
        if d is not None and ((start and str(d.index[0].date())<=start) or (not start and len(d)>=171)):
            self.used.add(s)
            return d
        return None

def udiff(data,day,minimum=500):
    """Read NSE CM common bhavcopy in memory. Reject partial and wrong-session data."""
    import zipfile
    records={}
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        files=[f for f in z.infolist() if f.filename.lower().endswith('.csv')]
        if len(files)!=1 or files[0].file_size>32000000:raise ValueError('Unexpected CM archive')
        with z.open(files[0]) as handle:
            for r in csv.DictReader(io.TextIOWrapper(handle,encoding='utf-8-sig')):
                try:
                    if r['TradDt'].strip()!=day or r['SctySrs'].strip() not in ('EQ','BE','BZ'):continue
                    s=r['TckrSymb'].strip().upper()+'.NS'
                    vals=[float(r[k]) for k in ('OpnPric','ClsPric','PrvsClsgPric','TtlTradgVol')]
                    if s=='.NS' or not all(math.isfinite(x) and x>0 for x in vals):continue
                    if s not in records or r['SctySrs'].strip()=='EQ':records[s]=(s,day,*vals)
                except (KeyError,ValueError,TypeError,AttributeError):continue
    if len(records)<minimum:raise ValueError('Incomplete CM archive')
    return list(records.values())
