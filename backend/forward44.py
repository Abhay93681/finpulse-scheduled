"""Prequential model averaging. Never substitute a trial for a ledger forecast."""
import datetime as dt
import json,math
from collections import defaultdict
from zoneinfo import ZoneInfo
from model41 import K,score
from news36 import evaluate
IST=ZoneInfo('Asia/Kolkata')
NAMES=('published','frequency','adaptive','event')
def weights(losses):
    # One observation per issue date. Shrink toward equal weights and forget old errors.
    raw={k:math.exp(-3*sum(.97**i*v for i,v in enumerate(losses[k]))/
                     (5+sum(.97**i for i in range(len(losses[k]))))) for k in NAMES}
    return {k:v/sum(raw.values()) for k,v in raw.items()}

def freeze(frame,p,adaptive,event,w):
    series=frame['Adj Close'] if 'Adj Close' in frame else frame.Close
    r=series.pct_change(fill_method=None).dropna().tail(120)
    counts=[int((r<-.0050000001).sum()),int((r.abs()<=.0050000001).sum()),int((r>.0050000001).sum())]
    freq={k:(1+n)/(3+len(r)) for k,n in zip(K,counts)}
    inputs=dict(published=p,frequency=freq,adaptive=adaptive or p,event=event.get('preview39') or p)
    q={c:sum(w[k]*inputs[k][c] for k in NAMES) for c in K}
    return dict(inputs=inputs,trial=q)

def strong(p):
    a,b=sorted(p,key=p.get,reverse=True)[:2]
    return a if a!='side' and p[a]>=.60 and p[a]-p[b]>=.15-1e-12 else None

def report(db,now):
    groups=defaultdict(list)
    risks=defaultdict(list)
    missing=signals=hits=0
    sql="""SELECT f.anchor,f.created,o.session,o.verified,o.actual_direction,
       json_extract(f.news,'$.forward44'),t.entry,o.actual_close
       FROM adaptive_forecasts f JOIN adaptive_outcomes o USING(symbol,anchor)
       LEFT JOIN fp_open34 t USING(symbol,anchor)
       WHERE o.reason IS NULL AND o.actual_direction IN ('up','down','side')
       AND o.session>f.anchor AND o.verified<=? AND json_type(f.news,'$.forward44')='object'
       ORDER BY f.anchor DESC,f.symbol"""
    for anchor,created,target,verified,y,raw,entry,close in db.execute(sql,(now.astimezone(dt.timezone.utc).isoformat(),)):
        issued=dt.datetime.fromisoformat(created).astimezone(IST)
        resolved=dt.datetime.fromisoformat(verified).astimezone(IST)
        if str(issued.date())!=anchor or issued.hour<16 or resolved>now or resolved<dt.datetime.fromisoformat(target+'T16:00:00').replace(tzinfo=IST):continue
        if len(groups)>=60 and anchor not in groups:break
        obj=json.loads(raw)
        p=obj['inputs'];q=obj['trial']
        groups[anchor].append((anchor,p['published'],y,q,p['frequency'],p['adaptive'],p['event']))
        side=strong(q)
        if side:
            signals+=1;hits+=int(side==y)
        if side=='up':
            if entry and close and 0<entry<math.inf and 0<close<math.inf:risks[target].append(close/entry-1)
            else:missing+=1
    ls={k:[evaluate(g,i)['loss'] for g in groups.values()] for k,i in zip(NAMES,(1,4,5,6))}
    count=sum(map(len,groups.values()))
    scores=[score(groups,i) for i in (1,3,4)]
    wins=sum(evaluate(g,3)['loss']<evaluate(g,1)['loss'] for g in groups.values())
    capital=peak=1.;dd=0.
    for d in sorted(risks):
        capital*=1+sum(risks[d])/len(risks[d])-.002
        peak=max(peak,capital)
        dd=min(dd,capital/peak-1)
    passes=bool(count>=300 and len(groups)>=20 and wins*2>len(groups)
        and all(scores[1]['accuracy']>s['accuracy'] and scores[1]['brier']<s['brier']
        and scores[1]['loss']<s['loss'] for s in (scores[0],scores[2])))
    return dict(weights=weights(ls),n=count,dates=len(groups),scores=scores,wins=wins,passes=passes,
                signals=signals,hits=hits,days=len(risks),missing=missing,net=capital-1 if risks else None,
                drawdown=dd if risks else None)
