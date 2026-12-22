"""Dedicated 10:00 open to 15:30 close paper forecast.
Generated before 10:00; website publication latency is not a recorded fill.
"""
import datetime as dt
from zoneinfo import ZoneInfo
from collections import Counter
import math
import numpy as np
from autopilot46 import gate,choose,decision
from intraday45 import K,valid
IST=ZoneInfo('Asia/Kolkata')
def target(day):return dt.datetime.fromisoformat(day+'T10:00:00').replace(tzinfo=IST)

def label(r):return 'up' if r>.0050000001 else 'down' if r<-.0050000001 else 'side'

def prices(g,day):
    t=target(day)
    if t not in g.index or g.index[-1].strftime('%H:%M')!='15:25' or g.Volume.iloc[-1]<=0 or g.loc[t,'Volume']<=0:return None
    entry,end=float(g.loc[t,'Open']),float(g.Close.iloc[-1])
    return (entry,end) if 0<entry<math.inf and 0<end<math.inf else None

def forecast(groups,now,f):
    from intraday import feature
    day=str(now.date()); t=target(day)
    if not f or not t-dt.timedelta(minutes=15)<=now<t or day not in groups:return None
    g=groups[day];n=len(g)
    if not t-dt.timedelta(minutes=15)<=dt.datetime.fromisoformat(f['asof'])<=now:return None
    x=feature(g,n)
    if x is None:return None
    rows=[]
    for date,h in groups.items():
        if date>=day:continue
        pair=prices(h,date)
        h0=h[h.index<target(date)]
        a=feature(h0,n)
        if pair and a is not None:rows.append((a,label(pair[1]/pair[0]-1)))
    if len(rows)<20:return None
    X=np.array([r[0] for r in rows]); y=[r[1] for r in rows]
    distances=np.linalg.norm((X-x)/np.maximum(X.std(axis=0),.1),axis=1)
    near=[y[i] for i in np.argsort(distances)[:12]]
    base={k:(1+y.count(k))/(3+len(y)) for k in K}
    q={k:(1+near.count(k))/(3+len(near)) for k in K}
    # Shrink uncertain neighbor estimates toward the unconditional prior.
    trial={k:.5*q[k]+.5*base[k] for k in K}
    return dict(base=base,trial=trial,probs=trial,samples=len(rows))

def settle(records,symbol,groups,now):
    for r in records:
        o=r.get('ten47')
        if not o or 'actual' in o or r['symbol']!=symbol or r['day'] not in groups:continue
        t=target(r['day'])
        if now<t.replace(hour=16) or not t-dt.timedelta(minutes=15)<=dt.datetime.fromisoformat(r['created'])<t:continue
        pair=prices(groups[r['day']],r['day'])
        if pair:
            entry,end=pair
            o.update(entry=entry,end=end,actual=label(end/entry-1),verified=now.isoformat())

def report(records,now):
    seen={}
    for r in records:
        o=r.get('ten47')
        if not o or not valid(o.get('base')) or not valid(o.get('trial')):continue
        try:
            t=target(r['day']); created=dt.datetime.fromisoformat(r['created'])
            if not t-dt.timedelta(minutes=15)<=created<t or created>now:continue
            key=(r['symbol'],r['day'])
            if key not in seen or r['created']<seen[key]['created']:seen[key]=r
        except (KeyError,ValueError,TypeError):continue
    rows=[]
    for r in seen.values():
        o=r['ten47']
        if o.get('actual') in K and target(r['day']).replace(hour=16)<=dt.datetime.fromisoformat(o['verified'])<=now:
            rows.append((r['day'],o['actual'],o['base'],o['trial']))
    result=gate(rows)
    result.update(recorded=len(seen),pending=len(seen)-len(rows),
        today=[dict(symbol=r['symbol'],created=r['created'],probs=r['ten47']['trial'],samples=r['ten47'].get('samples'),
            actual=r['ten47'].get('actual')) for r in seen.values() if r['day']==str(now.astimezone(IST).date())])
    return result
