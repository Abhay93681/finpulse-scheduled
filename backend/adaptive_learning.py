"""Prospective, pooled three-class learner. No retroactive forecasts or trade execution."""
import datetime as dt
import json, math, os, re, logging, time
from contextlib import closing
from email.utils import parsedate_to_datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from core import connect
from news_intelligence import classify

IST = ZoneInfo('Asia/Kolkata')
CLASSES = ('down', 'side', 'up')
MIN_TRAIN = 60
MIN_TRAIN_SESSIONS = 3
MIN_SHADOW = 100
MIN_SHADOW_SESSIONS = 10
FEATURES = ('r1','r5','r20','ma20','vol20','p_down','p_side','p_up',
            'news_available','news_positive','news_negative','news_uncertain','news_balance')
log = logging.getLogger(__name__)

def clock():
    return dt.datetime.now(dt.timezone.utc)

def stamp(t):
    return t.astimezone(dt.timezone.utc).isoformat()

def init_adaptive():
    with closing(connect()) as c,c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS fp_open34(symbol TEXT,anchor TEXT,entry REAL,PRIMARY KEY(symbol,anchor));
        CREATE TABLE IF NOT EXISTS adaptive_forecasts(
          symbol TEXT NOT NULL, anchor TEXT NOT NULL, created TEXT NOT NULL,
          close REAL NOT NULL, direction TEXT NOT NULL, features TEXT NOT NULL,
          price_probs TEXT NOT NULL, shadow_probs TEXT, published_probs TEXT NOT NULL,
          model TEXT NOT NULL, train_rows INTEGER NOT NULL, news TEXT NOT NULL,
          PRIMARY KEY(symbol,anchor));
        CREATE TABLE IF NOT EXISTS adaptive_outcomes(
          symbol TEXT NOT NULL, anchor TEXT NOT NULL, verified TEXT NOT NULL,
          session TEXT, actual_close REAL, actual_direction TEXT, correct INTEGER, reason TEXT,
          PRIMARY KEY(symbol,anchor));
        CREATE TABLE IF NOT EXISTS adaptive_attempts(
          kind TEXT, symbol TEXT, anchor TEXT, attempted TEXT, status TEXT, detail TEXT,
          PRIMARY KEY(kind,symbol,anchor));
        CREATE INDEX IF NOT EXISTS adaptive_date_idx ON adaptive_forecasts(anchor);
        CREATE INDEX IF NOT EXISTS adaptive_verified_idx ON adaptive_outcomes(verified);
        """)
        for table in ('adaptive_forecasts','adaptive_outcomes'):
            for op in ('UPDATE','DELETE'):
                c.execute(f"CREATE TRIGGER IF NOT EXISTS {table}_no_{op.lower()} BEFORE {op} ON {table} BEGIN SELECT RAISE(ABORT,'immutable prospective record'); END")

def direction(change):
    return 'up' if change > .0050000001 else 'down' if change < -.0050000001 else 'side'

def winner(probs):
    return max(CLASSES,key=lambda k:probs[k])

def probability(model, x):
    p = model.predict_proba(np.asarray([x],dtype=float))[0]
    return {CLASSES[int(k)]:float(v) for k,v in zip(model.classes_,p)}

def source_history(symbol, **kwargs):
    import yfinance as yf
    return yf.Ticker(symbol).history(interval='1d',auto_adjust=False,actions=True,timeout=12,**kwargs)

def clean_bars(raw, end):
    if raw.empty or 'Close' not in raw:
        return pd.DataFrame()
    d=raw.copy()
    d['session']=[str(i.date()) for i in d.index]
    close=pd.to_numeric(d.Close,errors='coerce')
    d=d[(d.session<=end)&(close>0)&np.isfinite(close)]
    return d.sort_values('session').drop_duplicates('session',keep='last').reset_index(drop=True)

def price_frame(d):
    """Past labels only; final row has no target. Adjusted close for features."""
    p=pd.to_numeric(d['Adj Close'] if 'Adj Close' in d else d.Close,errors='coerce')
    r=p.pct_change(fill_method=None)
    x=pd.DataFrame({'r1':r,'r5':p.pct_change(5,fill_method=None),
                    'r20':p.pct_change(20,fill_method=None),'ma20':p/p.rolling(20).mean()-1,
                    'vol20':r.rolling(20).std()})
    y=p.shift(-1)/p-1
    target=y.map(lambda z:CLASSES.index(direction(z)) if pd.notna(z) else np.nan)
    x=x.replace([np.inf,-np.inf],np.nan)
    return x,target

def fitted_price(d):
    from sklearn.preprocessing import StandardScaler
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    x,target=price_frame(d)
    training=x.join(target.rename('y')).dropna()
    if len(training)<150 or x.iloc[-1].isna().any() or set(training.y)!={0,1,2}:return None
    model=make_pipeline(StandardScaler(),LogisticRegression(C=.2,max_iter=300))
    model.fit(training[x.columns].to_numpy(),training.y.astype(int))
    latest=x.iloc[-1]
    probs=probability(model,latest.to_numpy())
    from research40 import blend
    return dict(latest),blend(probs,training.y.astype(int).tolist())

def parse_timestamp(value):
    try:
        try:t=dt.datetime.fromisoformat(value)
        except ValueError:t=parsedate_to_datetime(value)
        return t.astimezone(dt.timezone.utc) if t.tzinfo else None
    except (TypeError,ValueError,OverflowError):return None

def news_index(asof):
    """Only headlines already fetched and published by forecast time."""
    with closing(connect()) as c:
        rows=c.execute('SELECT title,url,published,fetched,sentiment,score FROM news WHERE fetched>=? AND fetched<=?',
                       (stamp(asof-dt.timedelta(hours=48)),stamp(asof))).fetchall()
        successful=c.execute("SELECT finished FROM jobs WHERE name IN ('collect_news','collect_company_news') AND status='success' AND finished<=? ORDER BY finished DESC LIMIT 1",(stamp(asof),)).fetchone()
    recent=parse_timestamp(successful[0]) if successful else None
    available=bool(recent and dt.timedelta(0)<=asof-recent<=dt.timedelta(minutes=30))
    valid=[]
    for row in rows:
        pub=parse_timestamp(row['published']); fetched=parse_timestamp(row['fetched'])
        if pub and fetched and asof-dt.timedelta(hours=48)<=pub<=fetched<=asof:valid.append(dict(row))
    if valid:
        import news33
        with closing(connect()) as c:
            catalogue=c.execute('SELECT symbol,name FROM market_universe').fetchall()
        lookup=news33.lookup_for(catalogue)
        for r in valid:r['tags']=news33.tags(lookup,r['title'])
    valid.sort(key=lambda x:parse_timestamp(x['published']),reverse=True)
    return available,valid

ALIASES={'RELIANCE.NS':['Reliance Industries'],'TCS.NS':['TCS','Tata Consultancy Services'],
         'INFY.NS':['Infosys'],'HDFCBANK.NS':['HDFC Bank'],'ICICIBANK.NS':['ICICI Bank'],
         'SBIN.NS':['State Bank of India','SBI'],'BHARTIARTL.NS':['Bharti Airtel','Airtel']}
def company_news(symbol,name,index):
    available,headlines=index
    normalized=re.sub(r'\b(limited|ltd|private)\b','',name or '',flags=re.I).strip(' .')
    aliases=ALIASES.get(symbol,[]) + ([normalized] if len(normalized)>=4 and normalized.upper()!=symbol.split('.')[0] else [])
    from v3 import aliases as names
    aliases=names(symbol,name)
    pattern=r'(?<!\w)(?:'+'|'.join(re.escape(a) for a in aliases)+r')(?!\w)' if aliases else None
    matched=[]; seen=set()
    for row in headlines:
        title=row['title'] or ''
        key=re.sub(r'\s+',' ',title.lower()).strip()
        from news33 import relevant as matches, key as news_key
        key=news_key(title)
        if 'tags' in row and row['tags']!=[symbol.split('.')[0]]:continue
        if not str(row.get('url','')).startswith('https://') or not matches(symbol,title) or not pattern or not re.search(pattern,title,re.I) or key in seen:continue
        if re.search(r'share price.*(chart|live)|top \d+ stocks|shopping',title,re.I):continue
        seen.add(key)
        # FinBERT classification is only used if already present at snapshot time.
        label=(row['sentiment'] or '').lower()
        if label not in ('positive','negative','neutral') or (row['score'] or 0)<.8:
            label=classify(title); method='headline rules'
        else: method='FinBERT'
        if label=='neutral':label='uncertain'
        matched.append({k:row[k] for k in ('title','url','published')}|{'label':label,'method':method})
    counts={k:sum(r['label']==k for r in matched) for k in ('positive','negative','uncertain')}
    return {'feed_available':available,'matched':len(matched),'counts':counts,'headlines':matched[:20]}

def feature_vector(features,probs,news):
    counts=news['counts']; n=news['matched']
    vals={**features,**{'p_'+k:v for k,v in probs.items()},
          'news_available':float(news['feed_available']),
          **{'news_'+k:math.log1p(v) for k,v in counts.items()},
          'news_balance':(counts['positive']-counts['negative'])/max(1,n)}
    return [float(vals[k]) for k in FEATURES]

def metrics(rows,field):
    pairs=[(json.loads(r[field]),r['actual_direction']) for r in rows if r[field] and r['actual_direction'] in CLASSES]
    if not pairs:return {'rows':0,'accuracy':None,'log_loss':None,'balanced_accuracy':None}
    recalls=[sum(winner(p)==k for p,a in pairs if a==k)/sum(a==k for p,a in pairs) for k in CLASSES if any(a==k for p,a in pairs)]
    return {'rows':len(pairs),'accuracy':sum(winner(p)==k for p,k in pairs)/len(pairs),
            'log_loss':sum(-math.log(max(1e-12,p[k])) for p,k in pairs)/len(pairs),
            'balanced_accuracy':sum(recalls)/3 if len(recalls)==3 else None}

def training_state(asof,fit=False):
    with closing(connect()) as c:
        rows=c.execute("""SELECT f.symbol,f.anchor,f.created,f.features,f.price_probs,f.shadow_probs,o.actual_direction,o.verified FROM adaptive_forecasts f
             JOIN adaptive_outcomes o USING(symbol,anchor) WHERE o.actual_direction IS NOT NULL
             AND o.verified<=?1 AND f.created<o.verified
             AND f.anchor IN (SELECT DISTINCT anchor FROM adaptive_outcomes WHERE actual_direction IS NOT NULL AND verified<=?1 ORDER BY anchor DESC LIMIT 30)
             ORDER BY o.verified DESC""",(stamp(asof),)).fetchall()
    days=sorted({r['anchor'] for r in rows},reverse=True)
    shadow=[r for r in rows if r['shadow_probs'] and r['anchor'] in days[:30]]
    paired_price=metrics(shadow,'price_probs'); paired_shadow=metrics(shadow,'shadow_probs')
    shadow_days=len({r['anchor'] for r in shadow})
    usable=[r for r in rows if len(json.loads(r['features']))==len(FEATURES)]
    usable_days={r['anchor'] for r in usable}
    ready=len(usable)>=MIN_TRAIN and len(usable_days)>=MIN_TRAIN_SESSIONS and {r['actual_direction'] for r in usable}==set(CLASSES)
    # Compare both models on the same resolved forecasts and weight each date equally.
    grouped={}
    for row in shadow:grouped.setdefault(row['anchor'],[]).append(row)
    daily=[(metrics(group,'price_probs')['log_loss'],metrics(group,'shadow_probs')['log_loss']) for group in grouped.values()]
    wins=sum(y<x for x,y in daily)
    consistent=bool(daily and wins*2>=len(daily) and sum(y for _,y in daily)<sum(x for x,_ in daily))
    gate=bool(consistent and ready and len(shadow)>=MIN_SHADOW and shadow_days>=MIN_SHADOW_SESSIONS
              and paired_shadow['log_loss']<paired_price['log_loss']*.98
              and paired_shadow['accuracy']>=paired_price['accuracy']
              and paired_shadow['balanced_accuracy'] is not None
              and paired_shadow['balanced_accuracy']>=paired_price['balanced_accuracy'])
    enabled=os.getenv('AUTO_LEARNING','true').lower()=='true'
    report={'session_wins':wins,'consistent':consistent,'training_rows':len(usable),'training_sessions':len(usable_days),'classes':sorted({r['actual_direction'] for r in usable}),'training_symbols':len({r['symbol'] for r in usable}),
            'ready':ready,'enabled':enabled,'active':gate and enabled,'shadow_sessions':shadow_days,
            'price':paired_price,'challenger':paired_shadow,'min_train':MIN_TRAIN,
            'min_train_sessions':MIN_TRAIN_SESSIONS,'min_shadow':MIN_SHADOW,'min_shadow_sessions':MIN_SHADOW_SESSIONS,
            'last_verified':rows[0]['verified'] if rows else None}
    model=None
    if fit and ready and enabled:
        from sklearn.preprocessing import StandardScaler
        from sklearn.linear_model import LogisticRegression
        from sklearn.pipeline import make_pipeline
        model=make_pipeline(StandardScaler(),LogisticRegression(C=.15,max_iter=400))
        from collections import Counter
        sizes=Counter(r['anchor'] for r in usable)
        weight=np.array([len(usable)/(len(sizes)*sizes[r['anchor']]) for r in usable])
        try:
            model.fit(np.array([json.loads(r['features']) for r in usable]),[CLASSES.index(r['actual_direction']) for r in usable],
                      standardscaler__sample_weight=weight,logisticregression__sample_weight=weight)
        except Exception as exc:
            log.warning('Adaptive fit failed %s; incumbent retained',type(exc).__name__)
            model=None
            report['active']=False
    return model,report

def attempt(kind,symbol,anchor,status,detail,t):
    with closing(connect()) as c,c:
        c.execute('INSERT OR REPLACE INTO adaptive_attempts VALUES(?,?,?,?,?,?)',(kind,symbol,anchor,stamp(t),status,str(detail)[:180]))

def catalog(c):
    return """SELECT symbol,max(name) AS name FROM (
      SELECT symbol,name FROM market_universe
      UNION ALL SELECT DISTINCT symbol,NULL FROM prices
      UNION ALL SELECT symbol,NULL FROM market_scores_v3
    ) GROUP BY symbol"""

def record_adaptive(history=source_history, get_time=clock, batch=None,selection=None,feed_ok=None):
    start=get_time(); local=start.astimezone(IST); anchor=local.date().isoformat()
    if local.weekday()>=5 or local.time()<dt.time(16):
        return 'Waiting for same-day completed weekday close (16:00 IST)'
    batch=batch or max(1,min(60,int(os.getenv('FORWARD_BATCH_SIZE','30'))))
    with closing(connect()) as c:
        rows=c.execute(f"""SELECT u.symbol,u.name FROM ({catalog(c)}) u
         LEFT JOIN adaptive_forecasts f ON f.symbol=u.symbol AND f.anchor=?
         LEFT JOIN adaptive_attempts a ON a.kind='record' AND a.symbol=u.symbol AND a.anchor=?
         WHERE f.symbol IS NULL AND (a.attempted IS NULL OR a.attempted<?)
         ORDER BY a.attempted IS NOT NULL,a.attempted,(SELECT max(prev.anchor) FROM adaptive_forecasts prev WHERE prev.symbol=u.symbol),u.symbol LIMIT ?""",
         (anchor,anchor,stamp(start-dt.timedelta(minutes=30)),batch)).fetchall()
    if selection is not None:rows=selection
    if not rows:return "0 new forecasts; no unrecorded eligible symbols in this batch"
    learner,report=training_state(start,fit=True)
    import news33
    import news36
    with closing(connect()) as db:
        import feedback43,forward44,lab45,autopilot46
        models45=None; gate46={}
        if report['enabled']:
            try:
                samples45=lab45.load(db,start)
                gate46=autopilot46.daily(samples45)
                models45=lab45.train(samples45)
            except Exception as err:
                gate46={}
                log.warning('Trial models unavailable %s; incumbent retained',type(err).__name__)
        w44=forward44.report(db,start)['weights'] if report['enabled'] else None
        offsets,_=feedback43.state(db,start) if report['enabled'] else ({},None)
        comparison=news33.table(db,start)
        event_report=news36.report(db,start)
        import model41
        calibration=model41.report(db,start,fit=report['enabled'])
    import intelligence47
    model47=None; gates47={}
    calendar47=getattr(history,'calendar47',[])
    if calendar47:
        try:
            with closing(connect()) as db,db:
                data47,count47=intelligence47.load(db,anchor,stamp(start))
                gates47=intelligence47.paired(db,stamp(start))
            if report['enabled']:
                model47,review47=intelligence47.train(data47)
            else:
                review47=dict(reason='Automatic learning disabled',ready=False)
            review47.update(symbols=count47,at=stamp(start))
            with closing(connect()) as db,db:
                db.execute('INSERT OR REPLACE INTO fp_review47 VALUES(?,?)',(anchor,json.dumps(review47,allow_nan=False)))
        except Exception as err:
            log.warning('Historical challenger unavailable %s; incumbent retained',type(err).__name__)
    news=news_index(start)
    from collections import defaultdict
    by_symbol=defaultdict(list)
    for article in news[1]:
        tags=article.get('tags',[])
        if len(tags)==1:by_symbol[tags[0]].append(article)
    saved=0; failures=0
    for row in rows:
        symbol=row['symbol']
        if getattr(history,'defer',lambda s:False)(symbol):continue
        if get_time().astimezone(IST).date()!=local.date():break
        try:
            d=clean_bars(history(symbol,period='2y'),anchor)
            if d.empty or d.iloc[-1].session!=anchor:raise ValueError('Current completed daily bar unavailable')
            fitted=fitted_price(d)
            if fitted is None:raise ValueError('Insufficient history or class diversity')
            technical,price=fitted; headlines=company_news(symbol,row['name'],(news[0],by_symbol[symbol.split('.')[0]]))
            headlines['price_source']=d.attrs.get('source','Daily price feed')
            if feed_ok is not None:headlines["feed_available"]=symbol in feed_ok or bool(headlines['matched'])
            x=feature_vector(technical,price,headlines)
            headlines['news33']=news33.experiment(headlines['headlines'],start,price,comparison)
            event=headlines['event36']=news36.freeze(headlines['headlines'],start,price,event_report)
            shadow=probability(learner,x) if learner is not None else None
            chosen=shadow if shadow and report['active'] else price
            model='adaptive-v1' if shadow and report['active'] else 'price-v1'
            if model=='price-v1' and report['enabled'] and comparison['qualified'] and headlines['news33']['trial']:
                chosen=headlines['news33']['trial']
                model='news-blend-v1'
            if model=='price-v1' and report['enabled'] and event_report['qualified'] and event['trial']:
                chosen=event['trial']
                model='events-v36'
            if selection is not None:
                import v3
                try:extra=v3.research(d)
                except Exception as err:
                    log.warning('Long horizons unavailable %s %s',symbol,type(err).__name__)
                    extra=({}, {})
                try:
                    import audit34
                    extra[0].update(audit34.diagnostics(d))
                except Exception as err:log.warning('Diagnostics skipped %s %s',symbol,type(err).__name__)
            if model=='price-v1':model='price-v40'
            pair=model41.freeze(calibration,chosen,report['enabled'])
            if pair:
                headlines['cal41']=pair
                if pair['active']:
                    chosen=pair['trial']
                    model+='+cal41'
            # Never overwrite a published probability with this unvalidated experiment.
            trial43=feedback43.predict(offsets,chosen,event.get('strength',0))
            if report['enabled']:
                try:
                    context=getattr(history,'context45',lambda row:(None,None))(row)
                    headlines['lab45']=lab45.freeze(x,d,context,event,models45,chosen)
                except Exception as err:log.warning('Trial unavailable %s %s',symbol,type(err).__name__)
            if w44:
                headlines['forward44']=forward44.freeze(d,chosen,trial43,event,w44)
            if trial43:headlines['online43']=trial43
            item=headlines.get('lab45')
            if item:
                item['control46']=dict(chosen)
                selected=autopilot46.choose(chosen,item.get('trial'),gate46)
                if selected is not chosen:
                    chosen=selected
                    model+=' + validated ensemble 46'
                    item['promoted46']=True
            samples47=[]
            if calendar47 and selection is not None:
                try:
                    samples47,x47,risk47=intelligence47.features(d,calendar47)
                    review,selected47=intelligence47.freeze(chosen,model47,x47,risk47,event,gates47,report['enabled'])
                    headlines['int47']=review
                    if selected47 is not chosen:
                        chosen=selected47
                        model+=' + validated 47'
                except Exception as err:
                    log.warning('47 experiment skipped %s %s',symbol,type(err).__name__)
            created=get_time()
            if created.astimezone(IST).date()!=local.date():break
            with closing(connect()) as c,c:
                inserted=c.execute('INSERT OR IGNORE INTO adaptive_forecasts VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
                    (symbol,anchor,stamp(created),float(d.iloc[-1].Close),winner(chosen),
                     json.dumps(x),json.dumps(price),json.dumps(shadow) if shadow else None,
                     json.dumps(chosen),model,report['training_rows'] if learner is not None else 0,json.dumps(headlines))).rowcount
                if inserted and selection is not None:v3.save(c,symbol,anchor,stamp(created),d,extra)
                if inserted and samples47:
                    try:
                        intelligence47.init(c)
                        intelligence47.save(c,symbol,anchor,stamp(created),samples47)
                    except Exception as err:log.warning('Historical cache skipped %s %s',symbol,type(err).__name__)
                saved+=inserted
            attempt('record',symbol,anchor,'recorded','',created)
        except Exception as exc:
            failures+=1; attempt('record',symbol,anchor,'unavailable',exc,get_time());log.warning('Forecast %s: %s',symbol,exc)
        if history is source_history:time.sleep(.25)
    return f'{saved} new forecasts / {len(rows)} attempted; {failures} unavailable; learner sees {report["training_rows"]} verified snapshots'

def verify_adaptive(history=source_history,get_time=clock,batch=None,calendar=None):
    t=get_time(); local=t.astimezone(IST)
    cutoff=(local.date() if local.time()>=dt.time(16) else local.date()-dt.timedelta(days=1)).isoformat()
    batch=batch or max(1,min(100,int(os.getenv('FORWARD_VERIFY_BATCH_SIZE','60'))))
    with closing(connect()) as c:
        rows=c.execute("""SELECT f.* FROM adaptive_forecasts f LEFT JOIN adaptive_outcomes o USING(symbol,anchor)
            LEFT JOIN adaptive_attempts a ON a.kind='verify' AND a.symbol=f.symbol AND a.anchor=f.anchor
            WHERE o.symbol IS NULL AND f.anchor<? AND (a.attempted IS NULL OR a.attempted<?)
            ORDER BY a.attempted IS NOT NULL, json_extract(f.news,'$.event36.preview39') IS NULL,
                     f.symbol NOT IN ('BEL.NS','SBIN.NS','TCS.NS'),a.attempted,f.anchor,f.symbol LIMIT ?""",
            (cutoff,stamp(t-dt.timedelta(minutes=30)),batch)).fetchall()
    verified=invalid=0
    for r in rows:
        symbol,anchor=r['symbol'],r['anchor']
        try:
            d=clean_bars(history(symbol,start=anchor,end=(dt.date.fromisoformat(cutoff)+dt.timedelta(days=1)).isoformat()),cutoff)
            later=d[d.session>anchor] if not d.empty else d
            if later.empty:
                attempt('verify',symbol,anchor,'pending','Next completed bar unavailable',get_time());continue
            first=later.iloc[0]; price=float(first.Close); session=first.session
            if calendar is not None:
                expected=next((day for day in calendar if anchor<day<=cutoff),None)
                if anchor not in calendar or not expected or session!=expected:
                    attempt('verify',symbol,anchor,'pending','Benchmark or matching target session missing',get_time())
                    continue
            reason=None
            if not math.isfinite(price) or price<=0:raise ValueError('Invalid outcome price')
            original=d[d.session==anchor]
            if original.empty:
                attempt('verify',symbol,anchor,'pending','Missing anchor, retry later',get_time());continue
            if not math.isclose(float(original.iloc[0].Close),r['close'],rel_tol=.001):
                reason='Anchor revised or missing'
            if any(pd.isna(first.get(k,0)) or float(first.get(k,0))!=0 for k in ('Stock Splits','Dividends','Capital Gains')):
                reason='Corporate action on target session'
            if (dt.date.fromisoformat(session)-dt.date.fromisoformat(anchor)).days>7:
                reason='Next observed bar more than seven days later'
            if 'Prev' in d and (abs(price/r['close']-1)>.25 or abs(first.Prev-r['close'])>.011):
                reason='Bulk reference mismatch or exceptional move'
            actual=None if reason else direction(price/r['close']-1)
            with closing(connect()) as c,c:
                count=c.execute('INSERT OR IGNORE INTO adaptive_outcomes VALUES(?,?,?,?,?,?,?,?)',
                   (symbol,anchor,stamp(get_time()),session,price,actual,int(actual==r['direction']) if actual else None,reason)).rowcount
                if count and actual and calendar is not None:
                    entry=pd.to_numeric(first.get('Open',0),errors='coerce')
                    if pd.notna(entry) and math.isfinite(entry) and entry>0:
                        c.execute('INSERT OR IGNORE INTO fp_open34 VALUES(?,?,?)',(symbol,anchor,entry))
            verified+=count if actual else 0;invalid+=count if reason else 0
            attempt('verify',symbol,anchor,'excluded' if reason else 'verified',reason or '',get_time())
        except Exception as exc:attempt('verify',symbol,anchor,'unavailable',exc,get_time());log.warning('Verification %s: %s',symbol,exc)
        if history is source_history:time.sleep(.25)
    return f'{verified} newly verified; {invalid} excluded; {len(rows)} checked'

def overview(q='',limit=100,offset=0):
    t=clock(); today=t.astimezone(IST).date().isoformat()
    _,report=training_state(t)
    with closing(connect()) as c:
        total,unique=c.execute('SELECT count(*),count(DISTINCT symbol) FROM adaptive_forecasts').fetchone()
        verified,correct,excluded=c.execute('SELECT count(actual_direction),coalesce(sum(correct),0),count(reason) FROM adaptive_outcomes').fetchone()
        universe=c.execute(f'SELECT count(*) FROM ({catalog(c)})').fetchone()[0]
        confusion=[dict(r) for r in c.execute('SELECT f.direction AS predicted,o.actual_direction AS actual,count(*) AS n FROM adaptive_forecasts f JOIN adaptive_outcomes o USING(symbol,anchor) WHERE o.actual_direction IS NOT NULL GROUP BY f.direction,o.actual_direction')]
        anchor=c.execute('SELECT max(anchor) FROM adaptive_forecasts').fetchone()[0]
        today_count=c.execute('SELECT count(*) FROM adaptive_forecasts WHERE anchor=?',(anchor,)).fetchone()[0]
        failures=c.execute("SELECT count(*) FROM adaptive_attempts WHERE kind='record' AND anchor=? AND status='unavailable'",(anchor,)).fetchone()[0]
        where="WHERE (f.symbol LIKE ? OR f.anchor LIKE ?)"
        count=c.execute(f'SELECT count(*) FROM adaptive_forecasts f {where}',('%'+q+'%','%'+q+'%')).fetchone()[0]
        rows=[dict(r) for r in c.execute(f"""SELECT f.symbol,f.anchor,f.created,f.close,f.direction,f.model,f.train_rows,
            f.news,f.published_probs,o.actual_direction,o.actual_close,o.session AS actual_session,o.correct,o.reason
            FROM adaptive_forecasts f LEFT JOIN adaptive_outcomes o USING(symbol,anchor)
            {where} ORDER BY f.anchor DESC,f.symbol LIMIT ? OFFSET ?""",('%'+q+'%','%'+q+'%',limit,offset))]
        ranks=[dict(r) for r in c.execute("""SELECT f.symbol,f.anchor,f.close,f.direction,f.published_probs,f.model,f.news
            FROM adaptive_forecasts f LEFT JOIN adaptive_outcomes o USING(symbol,anchor)
            WHERE f.anchor=? AND o.symbol IS NULL""",(anchor,))]
    def unpack(r):
        r['probs']=json.loads(r.pop('published_probs')); news=json.loads(r.pop('news'))
        r['news_count']=news['matched'];r['news_counts']=news['counts'];r['news_available']=news['feed_available']
        return r
    rows=[unpack(r) for r in rows];ranks=[unpack(r) for r in ranks]
    # Pending forecasts from latest anchor only. Show date; never promise strong signals.
    if anchor and (t.astimezone(IST).date()-dt.date.fromisoformat(anchor)).days>4:ranks=[]
    by_direction={}
    for k in CLASSES:
        predictions=sum(r['n'] for r in confusion if r['predicted']==k)
        actuals=sum(r['n'] for r in confusion if r['actual']==k)
        hits=sum(r['n'] for r in confusion if r['actual']==r['predicted']==k)
        by_direction[k]={'predictions':predictions,'actuals':actuals,'correct':hits,'precision':hits/predictions if predictions else None,'recall':hits/actuals if actuals else None}
    return {'total':total,'unique':unique,'verified':verified,'correct':correct,'excluded':excluded,'by_direction':by_direction,
            'pending':total-verified-excluded,'accuracy':correct/verified if verified else None,
            'universe':universe,'anchor':anchor,'today_count':today_count,'today_unavailable':failures,
            'rows':rows,'matching':count,'offset':offset,'learning':report,
            'up':sorted(ranks,key=lambda r:r['probs']['up'],reverse=True)[:5],
            'down':sorted(ranks,key=lambda r:r['probs']['down'],reverse=True)[:5]}
