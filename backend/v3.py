"""Scheduled research extensions. No changes to historical forecast rows."""
import datetime as dt
import csv,io,json,math,os,re,time
from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
from core import connect,now
import adaptive_learning as a
import coverage35
import pandas as pd
import numpy as np

def init():
    with closing(connect()) as c,c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS fp_open34(symbol TEXT,anchor TEXT,entry REAL,PRIMARY KEY(symbol,anchor));
        CREATE TABLE IF NOT EXISTS fp_index(symbol TEXT PRIMARY KEY,tier INTEGER,sector TEXT);
        CREATE TABLE IF NOT EXISTS fp_research(symbol TEXT,anchor TEXT,technical TEXT,PRIMARY KEY(symbol,anchor));
        CREATE TABLE IF NOT EXISTS fp_long(symbol TEXT,anchor TEXT,h INTEGER,created TEXT,close REAL,probs TEXT,PRIMARY KEY(symbol,anchor,h));
        CREATE TABLE IF NOT EXISTS fp_results(symbol TEXT,anchor TEXT,h INTEGER,session TEXT,actual TEXT,price REAL,PRIMARY KEY(symbol,anchor,h));
        CREATE TABLE IF NOT EXISTS fp_calendar(day TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS fp_runs(day TEXT PRIMARY KEY,payload TEXT);
        CREATE TABLE IF NOT EXISTS fp_rotation(symbol TEXT PRIMARY KEY,attempted TEXT);
        CREATE INDEX IF NOT EXISTS fp_previous ON adaptive_forecasts(symbol,anchor);
        """)
        for table in ['fp_long','fp_results','fp_research']:
            for op in ['UPDATE','DELETE']:
                c.execute(f"CREATE TRIGGER IF NOT EXISTS lock_{table}_{op} BEFORE {op} ON {table} BEGIN SELECT RAISE(ABORT,'immutable research'); END")

def indices():
    import requests
    members={}
    for n in (500,50):
        try:
            url=f'https://www.niftyindices.com/IndexConstituent/ind_nifty{n}list.csv'
            r=requests.get(url,timeout=9);r.raise_for_status()
            rows=list(csv.DictReader(io.StringIO(r.content.decode('utf-8-sig'))))
            if len(rows)<n*.9:raise ValueError('Incomplete constituents')
            for row in rows:
                members[row['Symbol'].strip()+'.NS']=(n,row['Industry'].strip())
        except Exception as e:print('Index feed',n,type(e).__name__)
    if len(members)>=450 and sum(v[0]==50 for v in members.values())>=45:
        with closing(connect()) as c,c:
            c.execute('DELETE FROM fp_index')
            c.executemany('INSERT INTO fp_index VALUES(?,?,?)',[(k,*v) for k,v in members.items()])
        return 'updated'
    return 'cached or unavailable'

def select(day):
    with closing(connect()) as c:
        rows=c.execute("""SELECT u.symbol,u.name,coalesce(i.tier,999) tier,i.sector FROM market_universe u
          LEFT JOIN fp_index i USING(symbol) LEFT JOIN fp_rotation r USING(symbol)
          LEFT JOIN adaptive_forecasts f ON f.symbol=u.symbol AND f.anchor=?
          WHERE f.anchor IS NULL AND (r.attempted IS NULL OR r.attempted<>?)
          ORDER BY r.attempted IS NOT NULL,r.attempted,u.symbol""",(day,day)).fetchall()
        used=c.execute('SELECT count(*) FROM fp_rotation WHERE attempted=?',(day,)).fetchone()[0]
    from intelligence32 import SECTOR
    focus=[s.strip().upper().removesuffix(".NS")+".NS" for s in os.getenv("DAILY_PRIORITY","").split(",") if s.strip()][:20]
    preferred=set(a.ALIASES)|set(focus)|{"BEL.NS","ITC.NS","TMPV.NS","TMCV.NS","LT.NS","NTPC.NS"}
    rows=sorted(rows,key=lambda r: (r["symbol"] not in focus,r["symbol"] not in preferred))
    if not any(r["tier"] in (50,500) for r in rows):
        core=[r for r in rows if r["symbol"] in preferred or r["symbol"][:-3] in SECTOR]
        other=[r for r in rows if r not in core]
        return coverage35.arrange(core[:90]+other[:30]+core[90:]+other[30:])[:max(0,coverage35.capacity()-used)]
    first=[r for r in rows if r['tier']==50 or r['symbol'] in preferred]
    middle=[r for r in rows if r['tier']==500 and r['symbol'] not in preferred]
    rest=[r for r in rows if r['tier']==999 and r['symbol'] not in preferred]
    # Retain a broad-market allocation when the index lists are present.
    quota=max(15,coverage35.capacity()//5)
    return coverage35.arrange(first+rest[:quota]+middle+rest[quota:])[:max(0,coverage35.capacity()-used)]

def aliases(symbol,name):
    if symbol=='BEL.NS':return ['Bharat Electronics','BEL']
    if symbol=='ITC.NS':return ['ITC','ITC Limited']
    if symbol=='LT.NS':return ['Larsen & Toubro','Larsen and Toubro']
    base=re.sub(r'\b(limited|ltd|private|incorporated)\b','',name or '',flags=re.I).strip(' .')
    names=list(a.ALIASES.get(symbol,[]))
    if len(base)>=4:names.append(base)
    t=symbol.split('.')[0]
    if len(t)>=5 and t not in ('INDIA','POWER','VALUE','GREEN','FIRST','UNION','INDIAN','CENTRAL','ORIENT','CAPITAL','GLOBAL'):names.append(t)
    return list(dict.fromkeys(names))

def articles(row):
    import requests,feedparser
    names=aliases(row['symbol'],row['name'])
    if not names:return [],False
    q='('+' OR '.join('"'+x+'"' for x in names[:3])+') (stock OR shares OR results OR contract OR earnings OR penalty OR guidance) when:2d'
    try:
        r=requests.get('https://news.google.com/rss/search',params={'q':q,'hl':'en-IN','gl':'IN','ceid':'IN:en'},timeout=7)
        r.raise_for_status()
        feed=feedparser.parse(r.content)
        if not feed.entries and feed.bozo:return [],False
        return [(x.link,x.title,x.get('published',''),now()) for x in feed.entries[:12] if x.get('link','').startswith('https://') and x.get('title')],True
    except Exception:return [],False

def gather(rows):
    with ThreadPoolExecutor(max_workers=3) as pool:results=list(pool.map(articles,rows))
    records=[r for items,ok in results for r in items]
    with closing(connect()) as c,c:
        c.executemany('INSERT OR IGNORE INTO news(url,title,published,fetched) VALUES(?,?,?,?)',records)
    method='Headline rules'
    if records and os.getenv('ENABLE_FINBERT','false').lower()=='true':
        try:
            from transformers import pipeline
            classifier=pipeline('text-classification',model='ProsusAI/finbert',device=-1)
            titles=list(dict.fromkeys(r[1] for r in records))[:180]
            labels=classifier(titles,truncation=True,max_length=128,batch_size=8)
            with closing(connect()) as c,c:
                c.executemany('UPDATE news SET sentiment=?,score=? WHERE title=?',[(l['label'],float(l['score']),t) for t,l in zip(titles,labels)])
            method='FinBERT + rules'
        except Exception as e:print('FinBERT unavailable',type(e).__name__)
    return {r['symbol'] for r,(_,ok) in zip(rows,results) if ok},method

def indicators(d):
    p=d['Adj Close'] if 'Adj Close' in d else d.Close
    r=p.pct_change(fill_method=None)
    change=p.diff()
    gain=change.clip(lower=0).rolling(14).mean()
    loss=(-change.clip(upper=0)).rolling(14).mean()
    vol=d.get('Volume',pd.Series(0.,index=p.index))
    return pd.DataFrame(dict(r1=r,r5=p.pct_change(5,fill_method=None),r20=p.pct_change(20,fill_method=None),
       rsi=(100*gain/(gain+loss).replace(0,np.nan)).fillna(50),
       macd=(p.ewm(span=12,adjust=False).mean()-p.ewm(span=26,adjust=False).mean())/p,
       volume=(vol/vol.rolling(20).mean().replace(0,np.nan)).fillna(1),volatility=r.rolling(20).std())).replace([np.inf,-np.inf],np.nan)

def research(d):
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    from sklearn.pipeline import make_pipeline
    x=indicators(d)
    if not np.isfinite(x.iloc[-1]).all():return {},{}
    p=d['Adj Close'] if 'Adj Close' in d else d.Close
    forecasts={}
    for h in (5,20):
        target=(p.shift(-h)/p-1).replace([np.inf,-np.inf],np.nan)
        z=x.join(target.rename('y')).dropna()
        labels=[a.CLASSES.index(a.direction(y)) for y in z.y]
        if len(z)<150 or len(set(labels))<2:continue
        model=make_pipeline(StandardScaler(),LogisticRegression(C=.07,max_iter=300))
        model.fit(z[x.columns].to_numpy(),labels)
        from research40 import blend
        forecasts[h]=blend(a.probability(model,x.iloc[-1].to_numpy()),labels)
    return {k:float(v) for k,v in x.iloc[-1].items()},forecasts

def save(c,s,anchor,created,d,info):
    technical,forecasts=info
    c.execute('INSERT OR IGNORE INTO fp_research VALUES(?,?,?)',(s,anchor,json.dumps(technical)))
    c.executemany('INSERT OR IGNORE INTO fp_long VALUES(?,?,?,?,?,?)',[(s,anchor,h,created,float(d.iloc[-1].Close),json.dumps(p)) for h,p in forecasts.items()])
    bars=[]
    for _,r in d.tail(252).iterrows():
        v=float(r.get('Volume',0))
        bars.append((s,r.session,float(r.Close),v if math.isfinite(v) else 0,created))
    c.executemany('INSERT OR REPLACE INTO prices VALUES(?,?,?,?,?)',bars)

def settle(c,rows,dates,d):
    for r in rows:
        days=[s for s in dates if s>r['anchor']]
        if len(days)<r['h']:continue
        goal=days[r['h']-1]
        span=d[(d.session>=r['anchor'])&(d.session<=goal)]
        if span.empty or list(span.session)!=[r['anchor']]+days[:r['h']]:continue
        bad=not math.isclose(float(span.iloc[0].Close),r['close'],rel_tol=.001) or span.iloc[0].session!=r['anchor']
        bad=bad or any((span[k].iloc[1:].fillna(1)!=0).any() for k in ('Stock Splits','Dividends','Capital Gains') if k in span)
        if 'Prev' in span and (span.Close.pct_change().abs()>.25).any():bad=True
        price=float(span.iloc[-1].Close)
        c.execute('INSERT OR IGNORE INTO fp_results VALUES(?,?,?,?,?,?)',(r['symbol'],r['anchor'],r['h'],goal,None if bad else a.direction(price/r['close']-1),price))

def run(day):
    init()
    mode=indices()
    # Retry at most 40 missing symbols on a later same-day run. Keep issued rows immutable.
    with closing(connect()) as db,db:
        cutoff=a.stamp(a.clock()-dt.timedelta(minutes=45))
        db.execute("""DELETE FROM fp_rotation WHERE attempted=? AND symbol IN (
          SELECT t.symbol FROM adaptive_attempts t LEFT JOIN adaptive_forecasts f USING(symbol,anchor)
          WHERE t.kind='record' AND t.anchor=? AND t.status='unavailable' AND f.symbol IS NULL
          AND t.attempted<? ORDER BY t.symbol NOT IN ('SBIN.NS','TCS.NS'),t.attempted LIMIT 40)""",(day,day,cutoff))
    rows=select(day)
    cache={}
    deadline=time.monotonic()+1500
    bulk=None
    paused=False
    def hist(s,**kw):
        nonlocal paused
        if bulk is not None and s!='^NSEI' and s not in cache:
            bars=bulk.history(s,kw.get('start'))
            if bars is not None:return bars
            if kw.get('start') and time.monotonic()>deadline-650:raise TimeoutError('Settlement deferred')
            if bulk.left<=0 and s not in ('SBIN.NS','TCS.NS','BEL.NS'):raise ValueError('Bulk history incomplete, individual feed budget reached')
            bulk.left-=1
        if s not in cache:
            if time.monotonic()>deadline:raise TimeoutError('Batch time budget')
            if paused:raise TimeoutError('Individual provider rate limit')
            try:raw=a.source_history(s,period='2y')
            except Exception as exc:
                if 'RateLimit' in type(exc).__name__ or '429' in str(exc):
                    paused=True
                    print('Rate limit: stopping individual prices for this batch')
                raise
            if raw.empty:raise ValueError('Daily feed returned no rows')
            cache[s]=raw
            try:
                df=a.clean_bars(cache[s],day)
                if s!='^NSEI' and len(df):
                    with closing(connect()) as db,db:
                        db.executemany('INSERT OR REPLACE INTO prices(symbol,session,close,volume,fetched) VALUES(?,?,?,?,?)',
                            [(s,str(r.session),float(r.Close),float(r.Volume),now()) for r in df.tail(252).itertuples()])
            except Exception as exc:print('Chart skipped',s,type(exc).__name__)
            time.sleep(.25)
        return cache[s]
    dates=[]
    try:
        dates=list(a.clean_bars(hist('^NSEI'),day).session)
    except Exception:print('Benchmark unavailable, longer horizon checks deferred')
    # Reserve time for today's high-priority data, even with a settlement backlog.
    for row in rows:
        if row['symbol'] not in ('SBIN.NS','TCS.NS'):continue
        try:hist(row['symbol'])
        except Exception as exc:print('Priority retry scheduled',row['symbol'],type(exc).__name__)
    def settle_history(symbol,**kw):
        if time.monotonic()>deadline-750 and symbol not in cache and not (bulk and symbol in bulk.pool):raise TimeoutError('Verification deferred')
        return hist(symbol,**kw)
    if not dates or dates[-1]!=day:
        cache.pop('^NSEI',None)
        try:dates=list(a.clean_bars(hist('^NSEI'),day).session)
        except Exception:print('Verification waiting for benchmark')
    if not dates or dates[-1]!=day:
        # Only infer a calendar if both priority listings independently agree.
        frames=[list(a.clean_bars(cache[s],day).session) for s in ('SBIN.NS','TCS.NS') if s in cache and 'Close' in cache[s]]
        if len(frames)==2 and len(frames[0])>=195 and frames[0][-225:]==frames[1][-225:] and frames[0][-1]==day:
            # For archive discovery only. Never settle on a proxy calendar.
            archive_dates=frames[0]
        else:archive_dates=dates
    else:archive_dates=dates
    if os.getenv('FP_BROAD')=='1':
        from bulk38 import Reader
        import model41
        bulk=Reader(archive_dates,day,time.monotonic()+390,model41.allowance())
        # Process complete bulk histories before individual fallbacks. Keep priority rotating fairly.
        rows.sort(key=lambda r:(r['symbol'] not in ('SBIN.NS','TCS.NS','BEL.NS'),not bulk.complete(r['symbol'])))
    if bulk:
        for s in ('SBIN.NS','TCS.NS'):
            if s in cache:
                check=a.clean_bars(cache[s],day)
                if check.empty or check.session.iloc[-1]!=day or len(check)<195:cache.pop(s,None)
    if dates:print(a.verify_adaptive(history=settle_history,batch=2*coverage35.capacity(),calendar=dates))
    if dates:
        with closing(connect()) as c,c:
            pending=c.execute("""SELECT f.* FROM fp_long f LEFT JOIN fp_results o USING(symbol,anchor,h)
             WHERE o.symbol IS NULL ORDER BY f.anchor""").fetchall()
        due={}
        for r in pending:
            if r['anchor'] in dates and len(dates)-dates.index(r['anchor'])>r['h']:due.setdefault(r['symbol'],[]).append(r)
        for s,group in due.items():
            if time.monotonic()>deadline-650:break
            try:
                d=a.clean_bars(hist(s,start=min(r['anchor'] for r in group)),day)
                if not d.empty:
                    with closing(connect()) as c,c:settle(c,group,dates,d)
            except Exception as e:print('Long check deferred',s,type(e).__name__)
    import quality48
    if dates and dates[-1]==day:
        with closing(connect()) as db,db:
            warmed=quality48.warm(db,day,dates,cache,bulk)
        print('Historical caches warmed from fetched histories:',warmed)
    if not rows:
        if dates and dates[-1]==day:
            with closing(connect()) as db,db:
                _,_,review=quality48.prepare(db,day,a.clock(),os.getenv('AUTO_LEARNING','true').lower()=='true')
            print('Historical review:',review.get('reason'))
        print('No new symbols. Verifications and learning review processed.')
        return
    # Include names with timely headlines in the fallback budget, after core names.
    import news33
    lookup=news33.lookup_for(rows)
    with closing(connect()) as db:
        since=a.stamp(a.clock()-dt.timedelta(hours=48))
        tagged={s+'.NS' for (title,) in db.execute('SELECT title FROM news WHERE fetched>=? AND title IS NOT NULL',(since,)) for s in news33.tags(lookup,title)}
    rows.sort(key=lambda r:0 if r['symbol'] in ('SBIN.NS','TCS.NS') else 1 if r['symbol']=='BEL.NS' or r['symbol'] in a.ALIASES or r['tier']==50 else 2 if r['symbol'] in tagged else 3)
    ok,method=gather(rows[:120])
    if bulk:
        import model41
        bulk.left=model41.allowance()
        # Reserve individual requests for priority names when the exchange archive is incomplete.
        for s in ('SBIN.NS','TCS.NS'):
            if s in cache and cache[s].empty:cache.pop(s,None)
    def fetch(s,**kw):
        if paused and s not in cache and not (bulk and bulk.complete(s)):raise TimeoutError('Provider paused')
        if time.monotonic()>deadline and s not in cache:raise TimeoutError('Time limit')
        with closing(connect()) as c,c:c.execute('INSERT OR REPLACE INTO fp_rotation VALUES(?,?)',(s,day))
        if s in ('SBIN.NS','TCS.NS'):
            try:
                d=a.clean_bars(hist(s),day)
                if len(d)>=180 and d.session.iloc[-1]==day:return cache[s] if s in cache else hist(s)
            except Exception:pass
            cache.pop(s,None)
            time.sleep(1)
        return hist(s)
    if bulk:
        # Avoid repeated full-catalogue failures after upstream outages.
        ready=[];missing=[]
        for row in rows:
            s=row['symbol']
            if s in cache or s in ('SBIN.NS','TCS.NS','BEL.NS') or bulk.complete(s):ready.append(row)
            else:missing.append(row)
        # Previously failed rows must not consume the first slots on every recovery run.
        with closing(connect()) as c:
            tried={row[0] for row in c.execute("SELECT symbol FROM adaptive_attempts WHERE anchor=? AND kind='record' AND status='unavailable'",(day,))}
        missing.sort(key=lambda row:row['symbol'] in tried)
        # Cached outcomes do not require another provider request. Keep the budget
        # available for unseen symbols and never retry unavailable rows indefinitely.
        rows=ready+([] if paused else missing[:bulk.left])
        rows.sort(key=lambda r:r['symbol'] not in ('SBIN.NS','TCS.NS','BEL.NS'))
    from statistics import median
    market=None
    if len(dates)>1 and dates[-1]==day:
        ref=a.clean_bars(cache['^NSEI'],day)
        if ref.Close.iloc[-2]>0:
            move=float(ref.Close.iloc[-1]/ref.Close.iloc[-2]-1)
            if math.isfinite(move):market=move
    sectors={}
    if market is not None:
        with closing(connect()) as db:
            for sec,s,r in db.execute("""SELECT i.sector,p.symbol,1.0*p.close/q.close-1 FROM prices p
             JOIN prices q ON q.symbol=p.symbol JOIN fp_index i ON i.symbol=p.symbol
             WHERE p.session=? AND q.session=? AND q.close>0 AND p.close>0 AND i.sector IS NOT NULL""",(day,dates[-2])):
                if sec and sec!='Other' and abs(r)<.25:sectors.setdefault(sec,{})[s]=r
    def context45(row):
        peers=[r for s,r in sectors.get(row['sector'],{}).items() if s!=row['symbol']]
        return market,median(peers) if len(peers)>=5 else None
    fetch.context45=context45
    fetch.calendar47=dates if dates and dates[-1]==day else []
    fetch.defer=lambda s: (paused or time.monotonic()>deadline) and s not in cache and not (bulk and bulk.complete(s))
    print(a.record_adaptive(history=fetch,selection=rows,feed_ok=ok))
    with closing(connect()) as c,c:
        c.execute('INSERT OR REPLACE INTO fp_runs VALUES(?,?)',(day,json.dumps(dict(index=mode,pricePaused=paused,archiveStatus=bulk.status if bulk else 'Bulk disabled',bulkDays=bulk.days if bulk else 0,bulkSymbols=len(bulk.used) if bulk else 0,limit=coverage35.capacity(),queries=min(120,len(rows)),feeds=len(ok),method=method))))
        c.execute("DELETE FROM prices WHERE session < date(?, '-400 days')",(day,))

def snapshot(c,state):
    anchor=state['anchor']
    run=c.execute('SELECT payload FROM fp_runs WHERE day=?',(anchor,)).fetchone()
    latest={}
    for r in c.execute("""SELECT f.*,o.actual_direction,o.reason,u.name,i.sector,t.technical FROM adaptive_forecasts f
        LEFT JOIN adaptive_outcomes o USING(symbol,anchor) LEFT JOIN market_universe u USING(symbol)
        LEFT JOIN fp_index i USING(symbol) LEFT JOIN fp_research t USING(symbol,anchor)
        WHERE f.anchor=?""",(anchor,)):
        n=json.loads(r['news'])
        headlines=[dict(title=h['title'],label=h['label'],method=h['method'],published=h['published'],url=h['url']) for h in n['headlines'] if h['url'].startswith('https://')][:4]
        latest[r['symbol']]=dict(symbol=r['symbol'],name=r['name'],sector=r['sector'],close=r['close'],headlines=headlines,
          event36=n.get('event36'),matched=n['matched'],technical=json.loads(r['technical'] or '{}'),model=r['model'],counts=n['counts'],
          horizons={1:json.loads(r['published_probs'])},created=r['created'],pending=r['actual_direction'] is None and not r['reason'])
    for r in c.execute('SELECT * FROM fp_long WHERE anchor=?',(anchor,)):
        if r['symbol'] in latest:latest[r['symbol']]['horizons'][r['h']]=json.loads(r['probs'])
    report={}
    for h in (5,20):
        right=done=excluded=total=0
        for r in c.execute('SELECT f.probs,o.actual,o.session FROM fp_long f LEFT JOIN fp_results o USING(symbol,anchor,h) WHERE h=?',(h,)):
            total+=1
            if r['actual']:
                done+=1;right+=int(a.winner(json.loads(r['probs']))==r['actual'])
            elif r['session']:excluded+=1
        report[h]=dict(total=total,verified=done,excluded=excluded,accuracy=right/done if done else None)
    errors=[dict(r) for r in c.execute("""SELECT f.symbol,f.anchor,f.direction,o.actual_direction,o.session,o.actual_close,
      round((o.actual_close/f.close-1)*100,2) move FROM adaptive_forecasts f JOIN adaptive_outcomes o USING(symbol,anchor)
      WHERE correct=0 ORDER BY o.verified DESC LIMIT 30""")]
    # Sort only predictions with the named class as the most likely outcome.
    for k in ('up','down'):
        state[k]=[r for r in state[k] if r['direction']==k]
        if anchor and (a.clock().astimezone(a.IST).date()-dt.date.fromisoformat(anchor)).days<=4:
            state[k]=sorted([dict(symbol=s,close=r['close'],probs=r['horizons'][1]) for s,r in latest.items()
              if r['pending'] and a.winner(r['horizons'][1])==k],key=lambda r:r['probs'][k],reverse=True)[:5]
    import audit34
    from research40 import review,calibration
    job=c.execute("SELECT detail FROM jobs WHERE name='scheduled_run' ORDER BY id DESC LIMIT 1").fetchone()
    trigger=job[0][len('Trigger: '):] if job and (job[0] or '').startswith('Trigger: ') else 'Unknown'
    trigger,_,run_id=trigger.partition('|')
    return dict(trigger=trigger,runId=run_id if run_id.isdigit() else None,cal41=calibration(c,a.clock()),news40=review(c,a.clock()),audit=audit34.summary(c),anchor=anchor,run=json.loads(run[0]) if run else {},stocks=list(latest.values()),report=report,errors=errors)
