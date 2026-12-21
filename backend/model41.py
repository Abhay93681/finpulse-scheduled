"""Day-balanced probability correction. Freeze each trial before observing its outcome."""
import json, math, datetime as dt
from collections import defaultdict
from news36 import evaluate
K=('down','side','up')
def apply(base,scale):
    temp,*bias=scale
    p={k:max(1e-9,base[k])**temp*math.exp(b) for k,b in zip(K,bias)}
    return {k:x/sum(p.values()) for k,x in p.items()}

def score(groups,idx):
    parts=[evaluate(g,idx) for g in groups.values()]
    return {k:sum(x[k] for x in parts)/len(parts) for k in ('accuracy','loss','brier')} if parts else {}

def train(groups):
    n=sum(map(len,groups.values()))
    if n<60 or len(groups)<3 or {r[2] for g in groups.values() for r in g}!=set(K):return None
    # Bounded temperature and three shrunk class offsets. Every session has equal weight.
    import numpy as np
    sample=[(r,1/(len(groups)*len(g))) for g in groups.values() for r in g]
    logp=np.log(np.maximum(1e-9,[[r[1][k] for k in K] for r,_ in sample]))
    # Centering does not change softmax.
    logp-=logp.mean(axis=1,keepdims=True)
    y=np.eye(3)[[K.index(r[2]) for r,_ in sample]]
    w=np.array([weight for _,weight in sample])[:,None]
    prior=np.array([1.,0.,0.,0.])
    params=prior.copy()
    penalty=np.array([.04,.18,.18,.18])
    step=1/(.68+.5*float((w*logp**2).sum()))
    for _ in range(42):
        z=params[0]*logp+params[1:]
        q=np.exp(z-z.max(axis=1,keepdims=True))
        diff=w*(q/q.sum(axis=1,keepdims=True)-y)
        grad=np.r_[(diff*logp).sum(),diff.sum(axis=0)]+penalty*(params-prior)
        params=np.clip(params-step*grad,[.35,-.15,-.15,-.15],[1.2,.15,.15,.15])
    return params.tolist()

def report(db,now,fit=False):
    groups=defaultdict(list); trials=defaultdict(list)
    stamp=now.astimezone(dt.timezone.utc).isoformat()
    day=now.astimezone(dt.timezone(dt.timedelta(hours=5,minutes=30))).date().isoformat()
    rows=db.execute("""SELECT f.anchor,f.published_probs,o.actual_direction,json_extract(f.news,'$.cal41')
        FROM adaptive_forecasts f JOIN adaptive_outcomes o USING(symbol,anchor)
        WHERE o.actual_direction IN ('up','down','side') AND o.session>f.anchor
        AND f.created<o.verified AND o.verified<=? AND o.session<=? AND f.anchor<?
        ORDER BY f.anchor DESC,f.symbol""",(stamp,day,day))
    for anchor,raw,y,record in rows:
        if len(groups)>=30 and anchor not in groups:break
        pair=json.loads(record) if record else {}
        base=pair.get('control') or json.loads(raw)
        row=(anchor,base,y,pair.get('trial'))
        groups[anchor].append(row)
        if row[3]:trials[anchor].append(row)
    a,b=score(trials,1),score(trials,3)
    n=sum(map(len,trials.values()))
    wins=sum(evaluate(g,3)['loss']<evaluate(g,1)['loss'] for g in trials.values())
    # Do not improve aggregate loss at the expense of balanced direction accuracy.
    def balanced(i):
        byclass=defaultdict(list)
        for group in trials.values():
            for r in group:byclass[r[2]].append(max(K,key=r[i].get)==r[2])
        return sum(sum(g)/len(g) for g in byclass.values())/3 if len(byclass)==3 else None
    a['balanced']=balanced(1)
    b['balanced']=balanced(3)
    qualified=bool(n>=300 and len(trials)>=15 and wins*2>len(trials) and
        b['loss']<.98*a['loss'] and b['brier']<a['brier'] and b['accuracy']>=a['accuracy']
        and a['balanced'] is not None and b['balanced']>=a['balanced'])
    return dict(n=n,days=len(trials),wins=wins,control=a,trial=b,qualified=qualified,
        scale=train(groups) if fit else None,rows=sum(map(len,groups.values())),sessions=len(groups))

def freeze(info,p,enabled):
    if not enabled or info['scale'] is None:return None
    return dict(control=dict(p),trial=apply(p,info['scale']),scale=info['scale'],active=info['qualified'])

def allowance():
    import os
    try:return max(10,min(500,int(os.getenv('FP_DAILY_LIMIT') or 500)))
    except ValueError:return 300
