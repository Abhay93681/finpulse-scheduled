"""FinPulse 3.2. Independent, expiring five-minute research snapshots."""
import datetime as dt
import json, os, re
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
import intelligence32 as smart
from research40 import missing

IST = ZoneInfo('Asia/Kolkata')
FILE = 'intraday-v1.json'
NAMES = dict(SBIN='State Bank of India', TCS='Tata Consultancy Services',
    RELIANCE='Reliance Industries', INFY='Infosys', HDFCBANK='HDFC Bank',
    ICICIBANK='ICICI Bank', ITC='ITC Limited', BHARTIARTL='Bharti Airtel',
    LT='Larsen & Toubro', AXISBANK='Axis Bank', MARUTI='Maruti Suzuki',
    SUNPHARMA='Sun Pharmaceutical', WIPRO='Wipro', TATASTEEL='Tata Steel',
    NTPC='NTPC Limited')
NAMES={**{s:s for s in smart.SECTOR},**NAMES}
NEWS_TARGETS=set(NAMES)
GLOBAL = {'S&P 500':'^GSPC','Nasdaq':'^IXIC','Nikkei':'^N225','Hang Seng':'^HSI','Nifty 50':'^NSEI'}
LABELS = ('down','side','up')

def clock():
    return dt.datetime.now(IST)

def phase(t):
    if t.weekday() >= 5: return 'Weekend briefing'
    minute = t.hour*60+t.minute
    if minute < 555: return 'Pre-market'
    if minute < 930: return 'Intraday'
    return 'After hours'

def direction(move):
    return 'up' if move > .0050000001 else 'down' if move < -.0050000001 else 'side'

def bars(df,t):
    if df.empty or df.index.tz is None: return {}
    df=df[['Open','Close','Volume']].copy().sort_index()
    df.index=df.index.tz_convert(IST)
    df=df[~df.index.duplicated(keep='last')].replace([np.inf,-np.inf],np.nan).dropna()
    df=df[(df.Open>0)&(df.Close>0)&(df.Volume>=0)&(df.index+pd.Timedelta(minutes=5)<=t)]
    mins=df.index.hour*60+df.index.minute
    df=df[(mins>=555)&(mins<=925)&(mins%5==0)&(df.index.second==0)&(df.index.dayofweek<5)]
    return {str(day):frame for day,frame in df.groupby(df.index.date)}

def feature(g,n):
    part=g.iloc[:n]
    if len(part)!=n or part.index[0].strftime('%H:%M')!='09:15' or part.index[-1]-part.index[0]!=pd.Timedelta(minutes=5*(n-1)):return
    if part.Volume.sum()<=0 or part.Volume.iloc[-1]<=0:return
    p=part.Close.iloc[-1]
    return [100*(p/part.Open.iloc[0]-1),100*(p/part.Open.iloc[-min(n,4)]-1),np.log1p(part.Volume.sum())]

def comparable(g,n):
    # Missing intermediate bars AFTER the cutoff do not affect the opening
    # features or final reference. Require the exact final bar and opening path.
    if len(g)<=n or g.index[-1].strftime('%H:%M')!='15:25' or g.Volume.iloc[-1]<=0:return False
    return True

def forecast(groups,t):
    day=str(t.date())
    if phase(t)!='Intraday' or day not in groups:return None
    g=groups[day]
    end=g.index[-1]+pd.Timedelta(minutes=5)
    n=len(g)
    if n<2 or t-end>=dt.timedelta(minutes=15) or end.hour*60+end.minute>900:return None
    x=feature(g,n)
    if x is None:return None
    history=[]
    for date,h in sorted(groups.items()):
        if date>=day or not comparable(h,n):continue
        f=feature(h,n)
        if f is not None:history.append((f,h.Close.iloc[-1]/h.Close.iloc[n-1]-1))
    if len(history)<15:return None
    X,y=map(np.asarray,zip(*history))
    distance=np.linalg.norm((X-x)/np.maximum(X.std(axis=0),.1),axis=1)
    near=y[np.argsort(distance)[:12]]
    votes=[direction(r) for r in near]
    probs={k:(1+votes.count(k))/(3+len(near)) for k in LABELS}
    winners=[k for k in probs if probs[k]==max(probs.values())]
    risk=float(np.std(y)*100)
    return dict(day=day,asof=end.isoformat(),price=float(g.Close.iloc[-1]),move=float(x[0]),
        volume=int(g.Volume.sum()),samples=len(history),sigma=risk,
        risk='High' if risk>=1.5 else 'Moderate' if risk>=.75 else 'Lower',
        probs=probs,call=winners[0] if len(winners)==1 else 'tie',
        expires=(end+dt.timedelta(minutes=15)).isoformat())

def settle(records,symbol,groups,t):
    for row in records:
        if row['symbol']!=symbol or row.get('actual') or row['day'] not in groups:continue
        g=groups[row['day']]
        if row.get("created") and dt.datetime.fromisoformat(row["created"])>=g.index[-1]:continue
        if not comparable(g,1) or g.index[-1]+pd.Timedelta(minutes=35)>t:continue
        idx=pd.Timestamp(row['asof'])-pd.Timedelta(minutes=5)
        if idx not in g.index or not np.isclose(g.loc[idx,'Close'],row['price'],atol=.005,rtol=0):continue
        row.update(actual=direction(g.Close.iloc[-1]/row['price']-1),end_price=float(g.Close.iloc[-1]),verified=t.isoformat())

def evidence(symbol,t):
    from v3 import articles,aliases
    from news_intelligence import classify
    from news33 import relevant,key
    name=NAMES[symbol]
    s=symbol+'.NS'
    raw,ok=articles(dict(name=name,symbol=s))
    items={}
    for url,title,published,_ in raw:
        try:when=parsedate_to_datetime(published).astimezone(IST)
        except (TypeError,ValueError,OverflowError):continue
        if not dt.timedelta(0)<=t-when<=dt.timedelta(hours=48):continue
        if relevant(symbol,title) and any(re.search(r'\b'+re.escape(a)+r'\b',title,re.I) for a in aliases(s,name)):
            items[key(title)]=dict(title=title,url=url,at=when.isoformat(),tone=classify(title))
    return sorted(items.values(),key=lambda r:r['at'],reverse=True)[:8],ok

def history(symbol,interval):
    import yfinance as yf
    ticker=yf.Ticker(symbol)
    def get(period):
        return ticker.history(period=period,interval=interval,auto_adjust=False,timeout=8,raise_errors=True)
    if interval!='5m':return get('5d')
    try:
        df=get('60d')
        if not df.empty:return df
    except Exception as exc:
        if 'RateLimit' in type(exc).__name__ or '429' in str(exc):raise
    return get('1mo')

def index_row(name):
    try:
        p=history(GLOBAL[name],'1d').Close.dropna()
        if len(p)>=2 and np.isfinite(p.iloc[-2:]).all() and p.iloc[-2]>0:
            return dict(name=name,day=str(p.index[-1].date()),move=float((p.iloc[-1]/p.iloc[-2]-1)*100))
    except Exception as exc:print(name,type(exc).__name__)

def scan(symbol,t):
    try:news,ok=evidence(symbol,t) if symbol in NEWS_TARGETS else ([],False)
    except Exception as exc:
        print(symbol,'news',type(exc).__name__)
        news,ok=[],False
    groups={}
    if t.weekday()<5 and t.hour*60+t.minute>=555:
        try:groups=bars(history(symbol+'.NS','5m'),t)
        except Exception as exc:print(symbol,'bars',type(exc).__name__)
    return symbol,news,ok,groups

CATALOGUE=[]

def update(state,t):
    records=state.setdefault('records',[])
    global NEWS_TARGETS
    cache=state.setdefault('feeds',{})
    priority={s.strip().upper().removesuffix('.NS') for s in os.getenv('NEWS_PRIORITY','').split(',')}
    NEWS_TARGETS=set(sorted(NAMES,key=lambda s:cache.get(s,{}).get('checked',''))[:24])
    NEWS_TARGETS.update(sorted(priority & set(NAMES))[:10])
    if t.weekday()<5 and 480<=t.hour*60+t.minute<555:NEWS_TARGETS=set(NAMES)
    NEWS_TARGETS.update({'SBIN','TCS','RELIANCE','INFY','HDFCBANK'} & set(NAMES))
    with ThreadPoolExecutor(max_workers=4) as pool:
        indices=[r for r in pool.map(index_row,GLOBAL) if r]
        order=sorted(NAMES,key=lambda s:s not in ('SBIN','TCS'))
        results=list(pool.map(lambda s:scan(s,t),order))
    done=clock()
    print('Scanned',len(results),'with bars',sum(bool(g) for _,_,_,g in results))
    for s,news,ok,_ in results:
        if s in NEWS_TARGETS:
            previous={n['title']:n for n in cache.get(s,{}).get('news',[]) if n.get('method')=='FinBERT'}
            for n in news:
                if n['title'] in previous:n.update(tone=previous[n['title']]['tone'],method='FinBERT')
            cache[s]=dict(checked=done.isoformat(),ok=ok,news=news if ok else cache.get(s,{}).get('news',[]))
    if done.hour>=16:smart.finbert(cache)
    from news33 import relevant
    results=[(s,[n for n in cache.get(s,{}).get('news',[]) if relevant(s,n['title']) and 0<=(done-dt.datetime.fromisoformat(n['at'])).total_seconds()<=172800],
              cache.get(s,{}).get('ok',False),groups) for s,_,_,groups in results]
    import ten47
    rows=[]
    seen={(r['symbol'],r['asof']) for r in records}
    for s,news,ok,groups in results:
        import lab45
        lab45.mark_entry(records,s,groups,done)
        settle(records,s,groups,done)
        ten47.settle(records,s,groups,done)
        f=forecast(groups,done)
        trial=ten47.forecast(groups,done,f)
        if trial and not any(r['symbol']==s and r['day']==str(done.date()) and r.get('ten47') for r in records):
            f['ten47']=trial
        rows.append(dict(symbol=s,name=NAMES[s],sector=smart.SECTOR.get(s,'Other'),news=news,feed=ok,
                         checked=cache.get(s,{}).get('checked'),forecast=f,
                         reason=missing(groups,done) if not f and phase(done)=="Intraday" else None))
    from news33 import lookup_for,tags
    import impact39
    lookup=lookup_for(CATALOGUE or [dict(symbol=s+'.NS',name=name) for s,name in NAMES.items()])
    for r in rows:
        r['news']=[n for n in r['news'] if tags(lookup,n['title'])==[r['symbol']]]
    smart.context(rows,indices)
    learning=smart.learn(records,rows,str(done.date()),done)
    impact=impact39.compare(records,done)
    for r in rows:impact39.apply(r,lookup,done,impact)
    import intraday45,autopilot46
    policy=autopilot46.intraday(records,done)
    try:
        intraday45.add_trials(records,rows,done)
    except Exception as exc:
        policy.update(eligible=False,reason='Trial training failed; incumbent retained')
        print('Trial training failed',type(exc).__name__)
    existing={(r['symbol'],r['asof']):r for r in records if r['day']==str(done.date())}
    for row in rows:
        s,f=row['symbol'],row['forecast']
        if f and (s,f['asof']) in existing:
            row['forecast']=existing[s,f['asof']]
        elif f and (s,f['asof']) not in seen:
            issued=clock()
            if issued.date()!=done.date() or issued>=dt.datetime.fromisoformat(f['expires']) or phase(issued)!='Intraday':
                row['forecast']=None
                row['reason']='Forecast expired during calculation'
                continue
            if f.get('ten47') and issued>=ten47.target(f['day']):f.pop('ten47')
            autopilot46.apply_intraday(f,policy)
            records.append(dict(symbol=s,created=issued.isoformat(),**f))
            lab45.candidate(records,issued)
    done=clock()

    verified=[r for r in records if r.get('actual') and r['call']!='tie']
    signals=[r for r in verified if r.get('signal') in ('up','down')]
    import lab45
    state['view']=dict(ten47=ten47.report(records,done),autopilot46=policy,source46=dict(event=os.getenv('GITHUB_EVENT_NAME','Unknown'),run=os.getenv('GITHUB_RUN_ID',''),at=done.isoformat(),attempt=os.getenv('GITHUB_RUN_ATTEMPT','1')),audit45=intraday45.report(records,done),paper45=lab45.portfolio(records),impact39=impact,learning=learning,signalCount=len(signals),signalCorrect=sum(r['call']==r['actual'] for r in signals),
        funds=state.get('funds',{}),at=done.isoformat(),phase=phase(done),indices=indices,rows=rows,
        total=len(records),verified=len(verified),correct=sum(r['actual']==r['call'] for r in verified),
        recent=[{k:r[k] for k in ('symbol','asof','price','call','actual','end_price')} for r in verified[-12:]][::-1])
    print('Intraday',len(records),'recorded',len(verified),'verified',sum(bool(r['forecast']) for r in rows),'current')

def load(api,repo,token,info=None):
    from huggingface_hub import hf_hub_download
    info=info or api.dataset_info(repo)
    if not info.private:raise ValueError('Private dataset required')
    state={}
    if any(f.rfilename==FILE for f in info.siblings):
        path=hf_hub_download(repo_id=repo,filename=FILE,repo_type='dataset',revision=info.sha,token=token)
        state=json.loads(Path(path).read_text(encoding='utf8'))
        if not isinstance(state.get('records'),list):raise ValueError('Invalid intraday archive')
    return info.sha,state

if __name__=='__main__':
    from huggingface_hub import HfApi
    repo,token=os.environ['HF_DATASET'],os.environ['FP_TOKEN']
    api=HfApi(token=token)
    rev,state=load(api,repo,token)
    from cloud import restore
    import tempfile,sqlite3
    from contextlib import closing
    with tempfile.TemporaryDirectory() as tmp:
        db=Path(tmp)/'catalog.db'
        restore(db,revision=rev)
        with closing(sqlite3.connect(db)) as c:
            for s,name in c.execute('SELECT symbol,name FROM market_universe'):
                CATALOGUE.append(dict(symbol=s,name=name))
                if name and s.removesuffix('.NS') in NAMES:NAMES[s.removesuffix('.NS')]=name
    current=clock()
    if not state.get('funds',{}).get('items') or (current.hour>=16 and state.get('funds',{}).get('at','')[:10]!=str(current.date())):
        state['funds']=smart.fund_snapshot(state.get('funds',{}),current)
    update(state,clock())
    print('Fresh estimates',sum(bool(r['forecast']) for r in state['view']['rows']))
    api.upload_file(path_or_fileobj=json.dumps(state,allow_nan=False).encode(),path_in_repo=FILE,
        repo_id=repo,repo_type='dataset',parent_commit=rev,commit_message='FinPulse intraday research')
