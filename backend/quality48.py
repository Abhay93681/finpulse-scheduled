"""Reuse completed histories and audit genuinely forward outcomes; never store holdings."""
import datetime as dt
import json, math, hashlib
from collections import defaultdict
from zoneinfo import ZoneInfo
IST=ZoneInfo('Asia/Kolkata')

def warm(c,day,calendar,cache,bulk=None,limit=250,at=None):
    import intelligence47 as m
    import adaptive_learning as a
    if not calendar or calendar[-1]!=day:return 0
    m.init(c)
    at=at or a.clock()
    if at.astimezone(IST).date().isoformat()!=day or at.astimezone(IST).hour<16:return 0
    exists={r[0] for r in c.execute('SELECT symbol FROM fp_history47 WHERE anchor>=?',(day,))}
    symbols=(set(cache)|set(getattr(bulk,'used',[])))-exists-{'^NSEI'}
    saved=0
    for s in sorted(symbols,key=lambda x:hashlib.sha256((day+x).encode()).digest())[:limit]:
        try:
            raw=cache[s] if s in cache else bulk.history(s)
            if raw is None or not ('Prev' in raw or ('Dividends' in raw and 'Stock Splits' in raw)):continue
            d=a.clean_bars(raw,day)
            if d.empty or d.session.iloc[-1]!=day:continue
            rows,_,_=m.features(d,calendar)
            if rows:
                m.save(c,s,day,a.stamp(at),rows)
                saved+=1
        except (TypeError,ValueError,KeyError,IndexError,AttributeError):continue
    return saved

def prepare(c,day,at,enabled):
    """Can be called when all existing forecasts are already frozen."""
    import intelligence47 as m
    import adaptive_learning as a
    m.init(c)
    stamp=a.stamp(at)
    data,n=m.load(c,day,stamp)
    gates=m.paired(c,stamp)
    if enabled:
        try:model,report=m.train(data)
        except Exception as exc:model,report=None,dict(ready=False,reason='Historical fit failed: '+type(exc).__name__,rows=len(data))
    else:model,report=None,dict(ready=False,reason='Automatic learning disabled',rows=len(data))
    report.update(symbols=n,at=stamp,days=len({r[0] for r in data}),pipeline=48)
    c.execute('INSERT OR REPLACE INTO fp_review47 VALUES(?,?)',(day,json.dumps(report,allow_nan=False)))
    return model,gates,report

def review_needed(c,day):
    tables={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if 'fp_review47' not in tables:return True
    row=c.execute('SELECT payload FROM fp_review47 WHERE anchor=?',(day,)).fetchone()
    try:
        if not row:return True
        review=json.loads(row[0])
        if review.get('pipeline')!=48:return True
        # If the scan built substantially more data after the review, train once
        # against that new cache in the recovery slot, without editing forecasts.
        cached=c.execute("SELECT count(*) FROM fp_history47 WHERE anchor>=date(?,'-30 days') AND anchor<=?",(day,day)).fetchone()[0]
        return min(cached,250)>=review.get('symbols',0)+20
    except (ValueError,TypeError):return True

def snapshot(c,at):
    """Recent verified outcomes, same sample for model and always-side comparator."""
    from intraday45 import valid
    day=at.astimezone(IST).date().isoformat()
    cutoff=at.astimezone(dt.timezone.utc).isoformat()
    stocks=defaultdict(lambda:dict(n=0,correct=0,up=0,upHits=0,down=0,downHits=0,side=0,brierSum=0.,days=set()))
    for s,anchor,created,session,checked,y,call,raw in c.execute("""SELECT f.symbol,f.anchor,f.created,o.session,o.verified,o.actual_direction,f.direction,f.published_probs
        FROM adaptive_forecasts f JOIN adaptive_outcomes o USING(symbol,anchor)
        WHERE o.reason IS NULL AND o.actual_direction IN ('up','down','side') AND o.verified<=?
        AND f.anchor>=date(?,'-100 days') AND o.session>f.anchor AND o.session<=? AND f.created<o.verified""",(cutoff,day,day)):
        try:
            issued=dt.datetime.fromisoformat(created)
            verified=dt.datetime.fromisoformat(checked)
            if not issued.tzinfo or not verified.tzinfo:continue
            local=issued.astimezone(IST)
            if str(local.date())!=anchor or local.hour<16 or verified<dt.datetime.fromisoformat(session+'T16:00:00').replace(tzinfo=IST) or verified>at:continue
            p=json.loads(raw)
            if not valid(p) or call not in p or p[call]!=max(p.values()):continue
        except (TypeError,ValueError,KeyError):continue
        r=stocks[s];r['n']+=1;r['correct']+=int(call==y);r['side']+=int(y=='side');r['days'].add(anchor)
        if call=='up':r['up']+=1;r['upHits']+=int(y=='up')
        if call=='down':r['down']+=1;r['downHits']+=int(y=='down')
        r['brierSum']+=sum((p[k]-(k==y))**2 for k in p)/3
    def metrics(r):
        return dict(n=r['n'],accuracy=r['correct']/r['n'] if r['n'] else None,
            baseline=r['side']/r['n'] if r['n'] else None,
            upCalls=r['up'],upPrecision=r['upHits']/r['up'] if r['up'] else None,
            downCalls=r['down'],downPrecision=r['downHits']/r['down'] if r['down'] else None,
            brier=r['brierSum']/r['n'] if r['n'] else None,days=len(r['days']))
    total={k:sum(r[k] for r in stocks.values()) for k in ('n','correct','side','up','upHits','down','downHits','brierSum')}
    total['days']=set().union(*(r['days'] for r in stocks.values()))
    return dict(stocks={s:metrics(r) for s,r in stocks.items()},overall=metrics(total),windowDays=100,asof=cutoff)
