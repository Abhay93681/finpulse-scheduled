"""Frozen out-of-sample trials. No live orders, no replacement of published history."""
import datetime as dt
import json,math,statistics
from collections import defaultdict
from zoneinfo import ZoneInfo
from model41 import K
from forward44 import strong
IST=ZoneInfo('Asia/Kolkata')

def dashboard(state):
    d=state.get('by_direction',{})
    recalls=[d.get(k,{}).get('recall') for k in K]
    return dict(balanced=sum(recalls)/3 if None not in recalls else None,
                precision=d.get('up',{}).get('precision'),up=d.get('up',{}).get('predictions',0),
                hits=d.get('up',{}).get('correct',0),verified=state.get('verified',0))

def portfolio(records):
    byday=defaultdict(list)
    missing=0
    for r in records:
        if not r.get('paper45') or not r.get('actual'):continue
        p=r.get('entry45')
        if not p or not r.get('end_price'):missing+=1;continue
        byday[r['day']].append(r['end_price']/p-1-.002)
    equity=peak=1.;dd=0.
    for day in sorted(byday):
        equity*=1+statistics.mean(byday[day])
        peak=max(peak,equity);dd=min(dd,equity/peak-1)
    return dict(days=len(byday),trades=sum(map(len,byday.values())),missing=missing,
                net=equity-1 if byday else None,drawdown=dd if byday else None)

def mark_entry(records,symbol,groups,now):
    for r in records:
        if r['symbol']!=symbol or not r.get('created') or not r.get('paper45') or r.get('entry45'):continue
        day=r['day'];g=groups.get(day)
        t=dt.datetime.fromisoformat(day+'T10:00:00').replace(tzinfo=IST)
        if g is None or now<t+dt.timedelta(minutes=5) or t not in g.index:continue
        if not t-dt.timedelta(minutes=15)<=dt.datetime.fromisoformat(r['asof'])<=dt.datetime.fromisoformat(r['created'])<t:continue
        x=float(g.loc[t,'Open'])
        if 0<x<math.inf and g.loc[t,'Volume']>0:r['entry45']=x

def candidate(records,now):
    cutoff=now.replace(hour=10,minute=0,second=0,microsecond=0)
    if now>=cutoff or now<cutoff-dt.timedelta(minutes=15):return
    chosen={r['symbol'] for r in records if r['day']==str(now.date()) and r.get('paper45')}
    for r in records:
        if r['day']!=str(now.date()) or r['symbol'] in chosen or r.get('created')!=now.isoformat():continue
        if not cutoff-dt.timedelta(minutes=15)<=dt.datetime.fromisoformat(r['asof'])<=now:continue
        if r.get('signal')=='up' and r.get('call')=='up':
            r['paper45']=True;chosen.add(r['symbol'])

def soften(p,t):
    q={k:max(p[k],1e-9)**(1/t) for k in K}
    return {k:v/sum(q.values()) for k,v in q.items()}

def load(db,now):
    sql="""SELECT f.anchor,f.created,o.verified,o.session,o.actual_direction,
    json_extract(f.news,'$.lab45'),f.published_probs FROM adaptive_forecasts f
    JOIN adaptive_outcomes o USING(symbol,anchor) WHERE o.reason IS NULL AND
    o.session>f.anchor AND o.actual_direction IN ('up','side','down') AND
    json_type(f.news,'$.lab45')='object' AND o.verified<=?
    ORDER BY f.anchor DESC,f.symbol"""
    data=defaultdict(list)
    for day,issued,checked,end,y,raw,p in db.execute(sql,(now.astimezone(dt.timezone.utc).isoformat(),)):
        if day not in data and len(data)>=60:break
        start=dt.datetime.fromisoformat(issued).astimezone(IST)
        stamp=dt.datetime.fromisoformat(checked)
        if str(start.date())!=day or start.hour<16 or stamp>now or stamp<dt.datetime.fromisoformat(end+'T16:00:00').replace(tzinfo=IST):continue
        item=json.loads(raw)
        data[day].append((item,y,item.get('control46',json.loads(p))))
    return data

def train(data):
    n=sum(map(len,data.values()))
    if len(data)<5 or n<300:return None
    import numpy as np
    from sklearn.linear_model import LogisticRegression
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    x=[];y=[];w=[]
    for group in data.values():
        for item,label,_ in group:
            x.append(item['x']);y.append(label);w.append(n/len(data)/len(group))
    if any(y.count(k)<20 for k in K):return None
    linear=make_pipeline(StandardScaler(),LogisticRegression(C=.08,max_iter=250))
    tree=HistGradientBoostingClassifier(max_iter=35,max_leaf_nodes=7,min_samples_leaf=40,
        l2_regularization=5,learning_rate=.06,random_state=45,early_stopping=False)
    linear.fit(x,y,logisticregression__sample_weight=np.array(w))
    tree.fit(x,y,sample_weight=np.array(w))
    past=[[ (i['raw'],label) for i,label,_ in group if 'raw' in i] for group in data.values()]
    past=[g for g in past if g]
    temp=1.
    if len(past)>=10 and sum(map(len,past))>=300:
        def loss(t):
            return statistics.mean(statistics.mean(-math.log(soften(p,t)[y]) for p,y in g) for g in past)
        temp=min((1.,1.15,1.35,1.6,.9),key=loss)
    return linear,tree,temp

def freeze(x,prices,context,event,models,p):
    volume=prices.get('Volume')
    ratio=0.
    if volume is not None:
        mean=float(volume.iloc[-21:-1].mean())
        if mean>0 and math.isfinite(float(volume.iloc[-1])):ratio=min(10.,float(volume.iloc[-1])/mean)
    market,sector=context
    features=x+[float(event.get('strength') or 0),ratio,market or 0.,int(market is not None),
                sector or 0.,int(sector is not None),x[0]-(market or 0.)]
    obj={'x':features}
    if models:
        linear,tree,temp=models
        def estimate(m):return dict(zip(m.classes_.tolist(),map(float,m.predict_proba([features])[0])))
        a,b=estimate(linear),estimate(tree)
        raw={k:(a[k]+b[k]+p[k])/3 for k in K}
        obj.update(linear=a,tree=b,raw=raw,temp=temp,trial=soften(raw,temp))
    return obj

def report(data):
    rows=[(item,label,p) for group in data.values() for item,label,p in group if 'trial' in item]
    def metrics(name):
        hit=up=right=0;loss=0.;by=defaultdict(list)
        for x,y,base in rows:
            p=x[name] if name else base
            call=max(K,key=p.get)
            hit+=call==y;by[y].append(int(call==y))
            loss+=sum((p[k]-int(k==y))**2 for k in K)
            if strong(p)=='up':up+=1;right+=y=='up'
        return dict(accuracy=hit/len(rows),balanced=statistics.mean(statistics.mean(z) for z in by.values()) if len(by)==3 else None,
                    brier=loss/len(rows),up=up,right=right)
    return dict(dates=len(data),learned=sum(map(len,data.values())),paired=len(rows),
        pairedDates=sum(any('trial' in x for x,_,_ in g) for g in data.values()),
        scores=[metrics(k) for k in (None,'linear','tree','trial')] if rows else [])
