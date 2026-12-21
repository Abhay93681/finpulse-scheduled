"""Diagnostics only. No backtest or simulated trade can enter the learner."""
import json
from collections import defaultdict
import adaptive_learning as a

def strong(p):
    x,y,_=sorted(p,key=p.get,reverse=True)
    return x!='side' and p[x]>=.60 and p[x]-p[y]>=.15-1e-12

def historical(d):
    # Fit at three successive cutoffs and predict 20 one-day observations each.
    import numpy as np
    from sklearn.pipeline import make_pipeline
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    x,y=a.price_frame(d)
    z=x.join(y.rename('target')).dropna()
    if len(z)<210:return None
    scores=[]
    for start in range(len(z)-60,len(z),20):
        train=z.iloc[:start]
        test=z.iloc[start:start+20]
        if train.target.nunique()!=3:return None
        m=make_pipeline(StandardScaler(),LogisticRegression(C=.2,max_iter=300))
        m.fit(train[x.columns],train.target.astype(int))
        p=m.predict_proba(test[x.columns])
        from research40 import blend
        labels=train.target.astype(int).tolist()
        for row,label in zip(p,test.target.astype(int)):
            row=np.array(list(blend(dict(zip(a.CLASSES,row)),labels).values()))
            scores.append((int(row.argmax()==label),int(train.target.mode().iloc[0]==label),
                           float(((row-np.eye(3)[label])**2).sum())))
    acc,base,brier=np.mean(scores,axis=0)
    return dict(n=len(scores),accuracy=float(acc),baseline=float(base),brier=float(brier))

def diagnostics(d):
    import math
    v=d.Volume if 'Volume' in d else None
    old=d.Close.iloc[-21:-1]
    ratio=None
    if v is not None and v.iloc[-21:-1].mean()>0:
        ratio=float(v.iloc[-1]/v.iloc[-21:-1].mean())
        if not math.isfinite(ratio):ratio=None
    close=d.Close.iloc[-1]
    move='Above range' if close>old.max() else 'Below range' if close<old.min() else 'Inside range'
    return dict(walk=historical(d),volumeRatio=ratio,range20=move)

def summary(c):
    groups=defaultdict(list)
    signals=[]
    trades=[]
    dates=set()
    models=defaultdict(list)
    misses=defaultdict(int)
    for r in c.execute("""SELECT f.*,o.actual_direction AS truth,o.session AS target,o.actual_close AS exit_price,
        t.entry FROM adaptive_forecasts f JOIN adaptive_outcomes o USING(symbol,anchor)
        LEFT JOIN fp_open34 t USING(symbol,anchor) WHERE o.actual_direction IS NOT NULL"""):
        p=json.loads(r['published_probs'])
        k=a.winner(p)
        correct=int(k==r['truth'])
        dates.add(r['target'])
        groups[int(p[k]*10) if p[k]<.9 else 9].append((p[k],correct))
        models[r['model']].append(correct)
        if not correct:misses[k+' → '+r['truth']]+=1
        if strong(p):
            signals.append(correct)
            if k=='up' and r['entry'] and r['entry']>0:
                trades.append(r['exit_price']/r['entry']-1)
    mean=lambda x:sum(x)/len(x) if x else None
    return dict(sessions=len(dates),signalCount=len(signals),signalAccuracy=mean(signals),
      bins=[dict(low=k*10,n=len(g),pred=mean([x[0] for x in g]),actual=mean([x[1] for x in g])) for k,g in sorted(groups.items())],
      models=[dict(model=k,n=len(g),accuracy=mean(g)) for k,g in sorted(models.items())],
      mistakes=dict(misses),trades=len(trades),gross=mean(trades))

def rss_cache(catalogue,now):
    """Small rotating fallback. Only publicly available company names leave the job."""
    from concurrent.futures import ThreadPoolExecutor
    import v3,news33
    priority=set(a.ALIASES)|{'BEL.NS','ITC.NS','TMPV.NS','TMCV.NS'}
    fixed=[r for r in catalogue if r['symbol'] in priority]
    rest=[r for r in catalogue if r['symbol'] not in priority]
    start=(int(now.timestamp()//1800)*12)%max(1,len(rest))
    selected=fixed+(rest[start:]+rest[:start])[:12]
    with ThreadPoolExecutor(max_workers=3) as pool:
        feeds=list(pool.map(v3.articles,selected))
    rows=[dict(url=url,title=title,published=published) for feed,ok in feeds for url,title,published,_ in feed]
    return dict(at=now.isoformat(),checked=[r['symbol'].split('.')[0] for r,(_,ok) in zip(selected,feeds) if ok],
                news=news33.index(rows,catalogue,None,now))
